#include "board.h"
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "analog.h"
#include "board_pins.h"
#include "commands.h"
#include "errors.h"
#include "hal.h"
#include "inputs.h"
#include "lines.h"
#include "monitor.h"
#include "outlet.h"
#include "panel.h"
#include "settings.h"

#define HOST_GONE_US 5000000        /* a PC that restarts its USB is back within this */

static uint64_t seen;               /* when the PC was last there */
static bool ever, dropped;          /* it has been, or outputs were on already: so it was before a restart */
static uint64_t heard;              /* when the last line was done */
static bool busy, silent;           /* a line is being done; the watch has run out and nothing has come since */

void board_start(void)
{
    settings_load();
    ever = outlets_start();
    dropped = false;
    seen = hal_us();
    board_heard(false);                 /* after a restart the watch starts again: what is kept is kept in the flash */
    inputs_start();
}

void board_heard(bool begins)
{
    heard = hal_us();
    busy = begins;
    silent = false;
}

static bool anything_on(void)
{
    for (unsigned o = 0; o < N_OUTLET; o++)
        if (outlets[o].on)
            return true;
    for (int n = 0; n < 8; n++)
        if (line_state(contact_line[n]) != 0)       /* one that cannot be told counts as closed */
            return true;
    for (int n = 0; n < 2; n++)
        if (line_state(qwiic_line[n]) != 0)
            return true;
    return false;
}

/* The PC is there while its 5 V reaches the isolator. A PC asleep, or one that hangs, keeps that up: then the outputs hold, whatever is chosen there.
 * For that there is the watch (second review, 2026-12-24): with :HOST:WATCH n, n seconds without a line from anybody switch everything off. With nothing on
 * it does nothing, so that a unit left alone does not collect stops. */
static void host_watch(void)
{
    if (kept.watch_s && !busy && !silent && hal_us() - heard > 1000000ull * kept.watch_s) {
        silent = true;
        if (anything_on()) {
            everything_off(WHY_HOST);
            err(E_ALL_OFF, "no command for %u s (:HOST:WATCH)", (unsigned)kept.watch_s);
        }
    }
    if (hal_get(PIN_HOST_PRESENT)) {
        seen = hal_us();
        ever = true;
        dropped = false;
    } else if (ever && !dropped && kept.drop_with_host && hal_us() - seen > HOST_GONE_US) {
        dropped = true;
        everything_off(WHY_HOST);
        err(E_ALL_OFF, "the PC went away");
    }
}

void board_task(void)
{
    hal_poll();
    outlets_task();
    host_watch();
    commands_task();
    panel_task();
}

void board_wait_ms(uint32_t ms)
{
    uint64_t end = hal_us() + 1000ull * ms;
    while (hal_us() < end)
        board_task();
}

void board_reset(void)
{
    outlets_reset();
    for (int n = 0; n < 8; n++)
        contact_set(n, false);
    panel_find(-1);
}

/* Off is to mean off: a contact that may still be closed, or a socket that may still have its 3.3 V, takes everything with it by the wire. */
static bool no_answer(bool on, const char *what, int n)
{
    err(E_HARDWARE, "the expander of %s %d does not answer", what, n + 1);
    if (!on && !held_off())
        everything_off(WHY_LOST);
    return false;
}

bool contact_set(int n, bool closed)
{
    if (closed && !may_switch("a contact"))
        return false;
    return line_drive(contact_line[n], closed) || no_answer(closed, "contact", n);
}
int contact_state(int n) { return line_state(contact_line[n]) == 1; }
bool qwiic_power(int n, bool on)
{
    if (on && !may_switch("Qwiic power"))
        return false;
    return line_drive(qwiic_line[n], on) || no_answer(on, "Qwiic socket", n);
}
int qwiic_powered(int n) { return line_state(qwiic_line[n]) == 1; }

bool probe_restart(int n, bool to_bootloader)
{
    unsigned run = n ? PIN_PRB2_RUN : PIN_PRB1_RUN;
    if (to_bootloader)
        hal_pull_low(PIN_PRB_BOOT_N, true);         /* shared by the two: only the one that restarts looks at it */
    hal_pull_low(run, true);
    hal_delay_us(2000);
    hal_pull_low(run, false);
    if (to_bootloader) {
        hal_delay_us(20000);
        hal_pull_low(PIN_PRB_BOOT_N, false);
    }
    return true;
}

bool hub_restart(char which)
{
    unsigned line = which == 'A' ? L_HUBA_RST_N : L_HUBC_RST_N;
    int first = which == 'A' ? 0 : 4;
    if (!ports_data_held(first, true))              /* it reads D+ and D- as straps when it wakes: nothing of a board's may be on them (second review, 2026-12-24) */
        return false;
    if (!line_drive(line, false)) {
        ports_data_held(first, false);
        return err(E_HARDWARE, "the expander does not answer");
    }
    hal_delay_us(1000);
    bool ok = line_float(line);                     /* its resistor to the 3.3 V rail's power-good holds it up */
    hal_delay_us(1000);                             /* the straps are read at the edge and held 1.4 us at the most (its table of reset timing) */
    return ports_data_held(first, false) && ok;
}

static int fault(char *out, size_t size, const char *what)
{
    size_t n = strlen(out);
    snprintf(out + n, size - n, "%s%s", n ? "," : "", what);
    return 1;
}

int board_test(char *out, size_t size)
{
    int bad = 0;
    char n[16];
    *out = 0;
    for (unsigned x = 0; x < N_EXPANDER; x++)
        if (!lines_answer(x)) {
            sprintf(n, "X%u", x + 1);
            bad += fault(out, size, n);
        }
    for (unsigned m = 0; m < N_MONITOR; m++)
        if (!monitor_answers(m)) {
            outlet_name(m, n);
            bad += fault(out, size, strcat(n, ":MON"));
        }
    for (unsigned c = 0; c < 2; c++)
        if (!inputs_answer(c))
            bad += fault(out, size, c ? "ADC2" : "ADC1");
    for (unsigned t = 0; t < N_TEMP; t++) {
        float v = analog_celsius(t);
        if (!(v > -20 && v < 90)) {
            sprintf(n, "TEMP%u", t + 1);
            bad += fault(out, size, n);
        }
    }
    float r5 = analog_rail5(), r3 = analog_rail3(), in = monitor_read(MON_IN) ? readings[MON_IN].v : 0;
    if (!(r5 > 4.7f && r5 < 5.5f))                      /* the ADC's reference is the 3.3 V rail, 3.21 to 3.45 V: a rail of 5.03 V reads 4.79 at the worst (second review) */
        bad += fault(out, size, "5V");
    if (!(r3 > 3.1f && r3 < 3.5f))
        bad += fault(out, size, "3V3");
    if (!(in > 10.8f && in < 13.2f))
        bad += fault(out, size, "12V");
    return bad;
}
