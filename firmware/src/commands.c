#include "commands.h"
#include <ctype.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "analog.h"
#include "board.h"
#include "errors.h"
#include "hal.h"
#include "inputs.h"
#include "monitor.h"
#include "outlet.h"
#include "panel.h"
#include "settings.h"
#include "util.h"
#include "version.h"

/* The parser at the end of this file is BenchRF's: the two boards read a line alike. */
#define MOST 36
#define RAW 99                      /* takes the rest of the line as it is */
typedef struct { int n; const char *v[MOST]; const char *rest; } args;
typedef struct { const char *name; void (*run)(args *a); int least, most; } command;

/* ---- answers */

static bool answered, began;        /* this command has said something; this line has */
static unsigned to;                 /* who sent the line that is being done, and gets its answer */

static void say(const char *s, size_t n)
{
    if (to == FROM_DEBUG)
        hal_debug_write(s, n);
    else
        hal_write(s, n);
}
static void put(const char *s)
{
    if (!answered && began)
        say(";", 1);
    answered = began = true;
    say(s, strlen(s));
}
static void item(const char *s, bool first)
{
    if (!first)
        put(",");
    put(s);
}
static void put_int(long v)
{
    char t[16];
    snprintf(t, sizeof t, "%ld", v);
    put(t);
}
static void put_num(float v, int decimals, bool first)
{
    char t[24];
    item(fmt_fixed(t, (double)v, decimals), first);
}
static void put_on(bool on) { put(on ? "ON" : "OFF"); }

/* ---- parameters */

static bool get_on(const char *s, bool *on)
{
    if (same_word(s, "ON") || !strcmp(s, "1"))
        *on = true;
    else if (same_word(s, "OFF") || !strcmp(s, "0"))
        *on = false;
    else
        return err(E_ILLEGAL, "ON or OFF, not %s", s);
    return true;
}

static bool get_index(const char *s, int most, const char *what, int *v)
{
    if (!parse_int(s, 1, most, v))
        return err(E_RANGE, "%s is 1 to %d, not %s", what, most, s);
    --*v;
    return true;
}

static bool get_value(const char *s, const char *unit, double lo, double hi, float *v)
{
    double x;
    char a[24], b[24];
    if (!parse_number(s, unit, &x))
        return err(E_DATA_TYPE, "a number in %s, not %s", unit, s);
    if ((float)x < (float)lo || (float)x > (float)hi)           /* as floats: a limit of 3.3f is 3.2999999, and "3.3" is to pass */
        return err(E_RANGE, "%s to %s %s, not %s", fmt_sig(a, lo, 4), fmt_sig(b, hi, 4), unit, s);
    *v = (float)x;
    return true;
}

static bool get_outlet(const char *s, bool monitors_too, unsigned *o)
{
    char n[8];
    for (unsigned k = 0; k < (monitors_too ? N_MONITOR : N_OUTLET); k++) {
        outlet_name(k, n);
        if (same_word(s, n)) {
            *o = k;
            return true;
        }
    }
    return err(E_ILLEGAL, "USB1 to USB8, OUT1 to OUT8, SUP1 to SUP4%s, not %s", monitors_too ? ", RAIL5 or INPUT" : "", s);
}

static int get_byte(const char *s)
{
    char *end;
    long v = strtol(s, &end, 0);
    return !isdigit((unsigned char)*s) || *end || v > 255 ? -1 : (int)v;
}

/* ---- what the three kinds of outlet share */

static void put_state(unsigned o)
{
    if (outlets[o].on)
        put("ON");
    else if (outlets[o].tripped != WHY_NONE)
        put("TRIPPED,"), put(why_words[outlets[o].tripped]);
    else
        put("OFF");
}

static void switch_it(unsigned base, int most, const char *what, args *a)
{
    int n;
    bool on;
    if (get_index(a->v[0], most, what, &n) && get_on(a->v[1], &on))
        on ? outlet_on(base + (unsigned)n) : outlet_off(base + (unsigned)n);
}

static void state_q(unsigned base, int most, const char *what, args *a)
{
    int n;
    if (!a->n)
        for (n = 0; n < most; n++) {
            if (n)
                put(",");
            put(outlets[base + (unsigned)n].on ? "ON" : outlets[base + (unsigned)n].tripped != WHY_NONE ? "TRIPPED" : "OFF");
        }
    else if (get_index(a->v[0], most, what, &n))
        put_state(base + (unsigned)n);
}

static void limit(unsigned base, int most, const char *what, args *a)
{
    int n;
    float v;
    if (get_index(a->v[0], most, what, &n) && get_value(a->v[1], "A", base == SUP1 ? 0.05 : 0.02, (double)outlet_limit_most(base + (unsigned)n), &v))
        outlet_limit(base + (unsigned)n, v);
}

static void limit_q(unsigned base, int most, const char *what, args *a)
{
    int n;
    if (get_index(a->v[0], most, what, &n))
        put_num(outlets[base + (unsigned)n].limit, 3, true);
}

static void cycle(unsigned base, int most, const char *what, args *a)
{
    int n, ms = 500;
    if (!get_index(a->v[0], most, what, &n))
        return;
    if (a->n > 1 && !parse_int(a->v[1], 10, 60000, &ms)) {
        err(E_RANGE, "10 to 60000 ms");
        return;
    }
    if (outlet_off(base + (unsigned)n)) {
        board_wait_ms((unsigned)ms);
        outlet_on(base + (unsigned)n);
    }
}

#define KIND(name, base, most, what) \
    static void name##_c(args *a) { switch_it(base, most, what, a); } \
    static void name##_q(args *a) { state_q(base, most, what, a); } \
    static void name##_limit_c(args *a) { limit(base, most, what, a); } \
    static void name##_limit_q(args *a) { limit_q(base, most, what, a); } \
    static void name##_cycle_c(args *a) { cycle(base, most, what, a); }
KIND(port, USB1, 8, "a port")
KIND(out, OUT1, 8, "an output")
KIND(supply, SUP1, 4, "a supply")

static void ports_q(args *a) { (void)a; put("8"); }
static void outs_q(args *a) { (void)a; put("8"); }
static void supplies_q(args *a) { (void)a; put("4"); }
static void off_c(args *a) { (void)a; everything_off(WHY_NONE); }
static void stop_q(args *a) { (void)a; put_int((long)stops); item(why_words[stop_why], false); }
static void stop_clear_c(args *a)
{
    int n;
    if (!parse_int(a->v[0], 0, 1000000000, &n))
        err(E_DATA_TYPE, "the number that :STOP? gives");
    else
        stop_clear((unsigned)n);
}

/* ---- USB ports */

static void data_c(args *a)
{
    int p;
    bool on;
    if (get_index(a->v[0], 8, "a port", &p) && get_on(a->v[1], &on))
        port_data(p, on);
}
static void data_q(args *a) { int p; if (get_index(a->v[0], 8, "a port", &p)) put_on(ports[p].data); }

static void swap_c(args *a)
{
    int p;
    bool on;
    if (get_index(a->v[0], 8, "a port", &p) && get_on(a->v[1], &on))
        port_swap(p, on);
}
static void swap_q(args *a) { int p; if (get_index(a->v[0], 8, "a port", &p)) put_on(ports[p].swap); }

static void source_c(args *a)
{
    int p;
    if (!get_index(a->v[0], 8, "a port", &p))
        return;
    if (same_word(a->v[1], "RAIL"))
        port_source(p, FROM_RAIL);
    else if (same_word(a->v[1], "SUPPLY") || same_word(a->v[1], "SUPP"))
        port_source(p, FROM_SUPPLY);
    else
        err(E_ILLEGAL, "RAIL or SUPPly, not %s", a->v[1]);
}
static void source_q(args *a) { int p; if (get_index(a->v[0], 8, "a port", &p)) put(ports[p].from == FROM_SUPPLY ? "SUPPLY" : "RAIL"); }

static void unlock_c(args *a)
{
    int p;
    bool on;
    if (get_index(a->v[0], 8, "a port", &p) && get_on(a->v[1], &on))
        port_unlock(p, on);
}
static void unlock_q(args *a) { int p; if (get_index(a->v[0], 8, "a port", &p)) put_on(ports[p].unlocked); }

static void cc_c(args *a)
{
    int p, side = 0;
    float v = 0;
    if (!get_index(a->v[0], 8, "a port", &p))
        return;
    if (!same_word(a->v[1], "OFF")) {
        double x;
        if (!parse_number(a->v[1], "A", &x) || !(x == 0.5 || x == 1.5 || x == 3)) {
            err(E_ILLEGAL, "OFF, 0.5, 1.5 or 3 A, not %s", a->v[1]);
            return;
        }
        v = (float)x;
    }
    if (a->n > 2 && !(side = same_word(a->v[2], "A") ? 1 : same_word(a->v[2], "B") ? 2 : 0)) {
        err(E_ILLEGAL, "side A or B, not %s", a->v[2]);
        return;
    }
    port_cc(p, v, side);
}
static void cc_q(args *a)
{
    int p;
    if (!get_index(a->v[0], 8, "a port", &p))
        return;
    if (ports[p].cc <= 0) {
        put("OFF");
        return;
    }
    put_num(ports[p].cc, 1, true);
    if (ports[p].cc_side)
        item(ports[p].cc_side == 1 ? "A" : "B", false);
}

static void levels_q(args *a)
{
    int p;
    if (!get_index(a->v[0], 8, "a port", &p))
        return;
    put_num(analog_volts(level_at[p][0]), 2, true);
    put_num(analog_volts(level_at[p][1]), 2, false);
    if (p >= 4) {
        put_num(analog_volts(level_at[p][2]), 2, false);
        put_num(analog_volts(level_at[p][3]), 2, false);
    }
}

static void attached_q(args *a)
{
    int p;
    if (!get_index(a->v[0], 8, "a port", &p))
        return;
    if (p < 4) {
        err(E_CONFLICT, "USB%d is USB-A and has no CC", p + 1);
        return;
    }
    if (!outlets[p].on || ports[p].cc <= 0 || ports[p].cc_side) {
        err(E_CONFLICT, "USB%d: only while it is on and offers current on both CC wires", p + 1);
        return;
    }
    put((const char *const[]){"NONE", "A", "B", "BOTH"}[port_attached(p)]);
}

static void lock_test_q(args *a)
{
    int p;
    float v;
    if (get_index(a->v[0], 8, "a port", &p) && port_lock_test(p, &v))
        put_num(v, 2, true);
}

/* ---- the programmable supplies */

static void volts_c(args *a)
{
    int s;
    float v;
    if (get_index(a->v[0], 4, "a supply", &s) && get_value(a->v[1], "V", 0.8, 20, &v))
        supply_set_volts(s, v);
}
static void volts_q(args *a)
{
    int s;
    if (!get_index(a->v[0], 4, "a supply", &s))
        return;
    if (sup[s].volts > 0)
        put_num(sup[s].volts, 3, true);
    else
        put("NONE");
}
static void ceiling_c(args *a)
{
    int s;
    float v;
    if (get_index(a->v[0], 4, "a supply", &s) && get_value(a->v[1], "V", 0.8, 20, &v))
        supply_set_ceiling(s, v);
}
static void ceiling_q(args *a) { int s; if (get_index(a->v[0], 4, "a supply", &s)) put_num(sup[s].ceiling, 3, true); }
static void ramp_c(args *a)
{
    int s;
    float v;
    if (get_index(a->v[0], 4, "a supply", &s) && get_value(a->v[1], "V/s", 0, 1000, &v))
        sup[s].ramp = v;
}
static void ramp_q(args *a) { int s; if (get_index(a->v[0], 4, "a supply", &s)) put_num(sup[s].ramp, 2, true); }
static void mode_q(args *a)
{
    int s;
    if (get_index(a->v[0], 4, "a supply", &s))
        put(!outlets[SUP1 + s].on ? "OFF" : sup[s].at != sup[s].volts ? "RAMP" : sup[s].limiting ? "CURRENT" : "VOLTAGE");
}

/* ---- measuring */

static bool fresh(const char *name, unsigned *o)
{
    if (!get_outlet(name, true, o))
        return false;
    return monitor_read(*o) || err(E_HARDWARE, "the monitor of %s does not answer", name);
}
static void measure_q(args *a)
{
    unsigned o = 0;
    if (!fresh(a->v[0], &o))
        return;
    put_num(readings[o].v, 3, true);
    put_num(readings[o].i, 4, false);
    put_num(readings[o].v * readings[o].i, 3, false);
}
static void measure_v_q(args *a) { unsigned o = 0; if (fresh(a->v[0], &o)) put_num(readings[o].v, 3, true); }
static void measure_i_q(args *a) { unsigned o = 0; if (fresh(a->v[0], &o)) put_num(readings[o].i, 4, true); }
static void measure_p_q(args *a) { unsigned o = 0; if (fresh(a->v[0], &o)) put_num(readings[o].v * readings[o].i, 3, true); }
static void measure_peak_q(args *a)
{
    unsigned o = 0;
    if (!get_outlet(a->v[0], true, &o))
        return;
    put_num(readings[o].peak, 4, true);
    readings[o].peak = 0;
}
static void measure_all_q(args *a)
{
    char n[8];
    (void)a;
    for (unsigned o = 0; o < N_MONITOR; o++) {
        monitor_read(o);
        outlet_name(o, n);
        item(n, o == 0);
        put_num(readings[o].good ? readings[o].v : NAN, 3, false);
        put_num(readings[o].good ? readings[o].i : NAN, 4, false);
    }
}
static void measure_in_q(args *a)
{
    float v[16];
    int n = -1, average = 10;
    if (a->n && !same_word(a->v[0], "ALL") && !get_index(a->v[0], 16, "an input", &n))
        return;
    if (a->n > 1 && !parse_int(a->v[1], 1, 1000, &average)) {
        err(E_RANGE, "1 to 1000 readings in the average");
        return;
    }
    if (!inputs_read(v, (unsigned)average)) {
        err(E_HARDWARE, "the voltage inputs' ADCs do not answer");
        return;
    }
    if (n >= 0) {
        if (inputs_over >> n & 1)
            err(E_RANGE, "input %d is beyond +-%d V", n + 1, (int)INPUT_FULL);
        else
            put_num(v[n], 4, true);
        return;
    }
    for (int i = 0; i < 16; i++)
        put_num(inputs_over >> i & 1 ? NAN : v[i], 4, i == 0);
}
static void measure_t_q(args *a)
{
    (void)a;
    for (unsigned t = 0; t < N_TEMP; t++)
        put_num(analog_celsius(t), 1, t == 0);
}

static void budget_q(args *a) { (void)a; put_num(budget_watts(), 1, true); put_num(budget_most, 1, false); }
static void budget_limit_c(args *a)
{
    float v;
    if (get_value(a->v[0], "W", 10, 240, &v)) {
        if (v < budget_watts())
            err(E_BUDGET, "more than that is promised already");
        else
            budget_most = v;
    }
}

/* ---- contacts, Qwiic, probes, hubs */

static void contact_c(args *a)
{
    int n;
    bool closed;
    if (!get_index(a->v[0], 8, "a contact", &n))
        return;
    if (same_word(a->v[1], "CLOSE") || same_word(a->v[1], "CLOSED"))
        closed = true;
    else if (same_word(a->v[1], "OPEN"))
        closed = false;
    else {
        err(E_ILLEGAL, "CLOSE or OPEN, not %s", a->v[1]);
        return;
    }
    contact_set(n, closed);
}
static void contact_q(args *a) { int n; if (get_index(a->v[0], 8, "a contact", &n)) put(contact_state(n) ? "CLOSED" : "OPEN"); }
static void contact_pulse_c(args *a)
{
    int n, ms;
    if (!get_index(a->v[0], 8, "a contact", &n))
        return;
    if (!parse_int(a->v[1], 1, 60000, &ms))
        err(E_RANGE, "1 to 60000 ms");
    else if (contact_set(n, true)) {
        board_wait_ms((unsigned)ms);
        contact_set(n, false);
    }
}

static void qwiic_power_c(args *a) { int n; bool on; if (get_index(a->v[0], 2, "a Qwiic socket", &n) && get_on(a->v[1], &on)) qwiic_power(n, on); }
static void qwiic_power_q(args *a) { int n; if (get_index(a->v[0], 2, "a Qwiic socket", &n)) put_on(qwiic_powered(n)); }
static void qwiic_scan_q(args *a)
{
    int n;
    bool any = false;
    char t[8];
    uint8_t r;
    if (!get_index(a->v[0], 2, "a Qwiic socket", &n))
        return;
    for (unsigned at = 0x08; at < 0x78; at++)
        if (hal_i2c(BUS_QW1 + (unsigned)n, (uint8_t)at, 0, 0, &r, 1)) {
            snprintf(t, sizeof t, "0x%02x", at);
            item(t, !any);
            any = true;
        }
    if (!any)
        put("NONE");
}
static bool qwiic_bytes(args *a, int from, int *n, uint8_t *at, uint8_t *w)
{
    int v = get_byte(a->v[1]);
    if (!get_index(a->v[0], 2, "a Qwiic socket", n))
        return false;
    if (v < 0x08 || v > 0x77)
        return err(E_RANGE, "an address is 0x08 to 0x77, not %s", a->v[1]);
    *at = (uint8_t)v;
    for (int k = from; k < a->n; k++) {
        if ((v = get_byte(a->v[k])) < 0)
            return err(E_DATA_TYPE, "a byte, 0 to 255 or 0x00 to 0xff, not %s", a->v[k]);
        w[k - from] = (uint8_t)v;
    }
    return true;
}
static void qwiic_write_c(args *a)
{
    int n;
    uint8_t at, w[MOST];
    if (qwiic_bytes(a, 2, &n, &at, w) && !hal_i2c(BUS_QW1 + (unsigned)n, at, w, (size_t)(a->n - 2), 0, 0))
        err(E_HARDWARE, "no answer from 0x%02x on Qwiic %d", at, n + 1);
}
static void qwiic_read_q(args *a)
{
    int n, count;
    uint8_t at, w[MOST], r[64];
    char t[8];
    if (!parse_int(a->v[2], 1, 64, &count)) {
        err(E_RANGE, "1 to 64 bytes");
        return;
    }
    if (!qwiic_bytes(a, 3, &n, &at, w))
        return;
    if (!hal_i2c(BUS_QW1 + (unsigned)n, at, w, (size_t)(a->n - 3), r, (size_t)count)) {
        err(E_HARDWARE, "no answer from 0x%02x on Qwiic %d", at, n + 1);
        return;
    }
    for (int k = 0; k < count; k++) {
        snprintf(t, sizeof t, "0x%02x", r[k]);
        item(t, k == 0);
    }
}

static void probe_reset_c(args *a) { int n; if (get_index(a->v[0], 2, "a probe", &n)) probe_restart(n, false); }
static void probe_boot_c(args *a) { int n; if (get_index(a->v[0], 2, "a probe", &n)) probe_restart(n, true); }
static void hub_reset_c(args *a)
{
    if (same_word(a->v[0], "A") || same_word(a->v[0], "C"))
        hub_restart((char)toupper((unsigned char)*a->v[0]));
    else
        err(E_ILLEGAL, "A (USB1 to USB4) or C (USB5 to USB8), not %s", a->v[0]);
}

/* ---- the unit */

static void host_lost_c(args *a)
{
    if (same_word(a->v[0], "HOLD"))
        kept.drop_with_host = 0;
    else if (same_word(a->v[0], "DROP"))
        kept.drop_with_host = 1;
    else {
        err(E_ILLEGAL, "HOLD or DROP, not %s", a->v[0]);
        return;
    }
    if (!settings_save())
        err(E_STORAGE, "the setting is in use but not kept");
}
static void host_lost_q(args *a) { (void)a; put(kept.drop_with_host ? "DROP" : "HOLD"); }
static void host_watch_c(args *a)
{
    int s;
    if (!parse_int(a->v[0], 0, 3600, &s)) {
        err(E_RANGE, "0 (no watch) or 1 to 3600 s, not %s", a->v[0]);
        return;
    }
    if (kept.watch_s == s)              /* a program that sets it at every start does not wear the flash */
        return;
    kept.watch_s = (uint16_t)s;
    if (!settings_save())
        err(E_STORAGE, "the setting is in use but not kept");
}
static void host_watch_q(args *a) { (void)a; put_int(kept.watch_s); }

static void find_c(args *a)
{
    unsigned o = 0;
    if (same_word(a->v[0], "NONE"))
        panel_find(-1);
    else if (get_outlet(a->v[0], false, &o))
        panel_find((int)o);
}

static void calibrate_c(args *a)
{
    int n;
    float v;
    if (!get_index(a->v[0], 16, "an input", &n) || !get_value(a->v[1], "V", -35, 35, &v))
        return;
    if (!input_calibrate(n, v))
        err(E_CONFLICT, "input %d does not read near %s V: first 0 V (a wire to ground), then 1 V or more", n + 1, a->v[1]);
}
static void calibrate_save_c(args *a) { (void)a; if (!settings_save()) err(E_STORAGE, "not kept"); }
static void calibrate_clear_c(args *a)
{
    uint8_t drop = kept.drop_with_host;
    uint16_t watch = kept.watch_s;
    (void)a;
    settings_defaults();
    kept.drop_with_host = drop;
    kept.watch_s = watch;
}

static void idn_q(args *a) { (void)a; put(FW_MAKER "," FW_MODEL ","); put(hal_serial()); put("," FW_VERSION); }
static void rst(args *a) { (void)a; board_reset(); }
static void cls(args *a) { (void)a; err_clear(); }
static void opc_q(args *a) { (void)a; put("1"); }
static void tst_q(args *a)
{
    char what[240];
    (void)a;
    int bad = board_test(what, sizeof what);
    put_int(bad);
    if (bad)
        err(E_SELFTEST, "%.80s", what);
}
static void version_q(args *a) { (void)a; put(FW_VERSION); }
static void error_q(args *a) { char t[160]; (void)a; err_next(t, sizeof t); put(t); }
static void error_count_q(args *a) { (void)a; put_int((long)err_count()); }
static void bootloader(args *a)
{
    (void)a;
    say("\n", began ? 1 : 0);
    board_wait_ms(20);
    hal_bootloader();                               /* the outputs hold, for the expanders keep them; but not with :HOST:LOST DROP or a watch */
}
static void lst_q(args *a);

static const command commands[] = {
    {"*IDN?", idn_q, 0, 0}, {"*RST", rst, 0, 0}, {"*CLS", cls, 0, 0}, {"*OPC?", opc_q, 0, 0}, {"*TST?", tst_q, 0, 0}, {":LST?", lst_q, 0, 0},
    {":PORTS?", ports_q, 0, 0},
    {":PORT", port_c, 2, 2}, {":PORT?", port_q, 0, 1},
    {":PORT:LIMit", port_limit_c, 2, 2}, {":PORT:LIMit?", port_limit_q, 1, 1},
    {":PORT:CYCLe", port_cycle_c, 1, 2},
    {":PORT:DATA", data_c, 2, 2}, {":PORT:DATA?", data_q, 1, 1},
    {":PORT:SWAP", swap_c, 2, 2}, {":PORT:SWAP?", swap_q, 1, 1},
    {":PORT:SOURce", source_c, 2, 2}, {":PORT:SOURce?", source_q, 1, 1},
    {":PORT:LOCK:TEST?", lock_test_q, 1, 1},
    {":PORT:UNLock", unlock_c, 2, 2}, {":PORT:UNLock?", unlock_q, 1, 1},
    {":PORT:CC", cc_c, 2, 3}, {":PORT:CC?", cc_q, 1, 1},
    {":PORT:LEVels?", levels_q, 1, 1}, {":PORT:ATTached?", attached_q, 1, 1},
    {":OUTPUTS?", outs_q, 0, 0},
    {":OUTPut", out_c, 2, 2}, {":OUTPut?", out_q, 0, 1},
    {":OUTPut:LIMit", out_limit_c, 2, 2}, {":OUTPut:LIMit?", out_limit_q, 1, 1},
    {":OUTPut:CYCLe", out_cycle_c, 1, 2},
    {":SUPPLIES?", supplies_q, 0, 0},
    {":SUPPly", supply_c, 2, 2}, {":SUPPly?", supply_q, 0, 1},
    {":SUPPly:VOLTage", volts_c, 2, 2}, {":SUPPly:VOLTage?", volts_q, 1, 1},
    {":SUPPly:CURRent", supply_limit_c, 2, 2}, {":SUPPly:CURRent?", supply_limit_q, 1, 1},
    {":SUPPly:CEILing", ceiling_c, 2, 2}, {":SUPPly:CEILing?", ceiling_q, 1, 1},
    {":SUPPly:RAMP", ramp_c, 2, 2}, {":SUPPly:RAMP?", ramp_q, 1, 1},
    {":SUPPly:MODE?", mode_q, 1, 1},
    {":SUPPly:CYCLe", supply_cycle_c, 1, 2},
    {":OFF", off_c, 0, 0}, {":STOP?", stop_q, 0, 0}, {":STOP:CLEar", stop_clear_c, 1, 1},
    {":MEASure?", measure_q, 1, 1}, {":MEASure:VOLTage?", measure_v_q, 1, 1}, {":MEASure:CURRent?", measure_i_q, 1, 1},
    {":MEASure:POWer?", measure_p_q, 1, 1}, {":MEASure:PEAK?", measure_peak_q, 1, 1}, {":MEASure:ALL?", measure_all_q, 0, 0},
    {":MEASure:INput?", measure_in_q, 0, 2}, {":MEASure:TEMPerature?", measure_t_q, 0, 0},
    {":BUDGet?", budget_q, 0, 0}, {":BUDGet:LIMit", budget_limit_c, 1, 1},
    {":CONTact", contact_c, 2, 2}, {":CONTact?", contact_q, 1, 1}, {":CONTact:PULSe", contact_pulse_c, 2, 2},
    {":QWIic:POWer", qwiic_power_c, 2, 2}, {":QWIic:POWer?", qwiic_power_q, 1, 1}, {":QWIic:SCAN?", qwiic_scan_q, 1, 1},
    {":QWIic:WRITe", qwiic_write_c, 3, MOST}, {":QWIic:READ?", qwiic_read_q, 3, MOST},
    {":PROBe:RESet", probe_reset_c, 1, 1}, {":PROBe:BOOT", probe_boot_c, 1, 1}, {":HUB:RESet", hub_reset_c, 1, 1},
    {":HOST:LOST", host_lost_c, 1, 1}, {":HOST:LOST?", host_lost_q, 0, 0}, {":HOST:WATCH", host_watch_c, 1, 1}, {":HOST:WATCH?", host_watch_q, 0, 0},
    {":LIGHt:FIND", find_c, 1, 1},
    {":CALibrate:INput", calibrate_c, 2, 2}, {":CALibrate:SAVE", calibrate_save_c, 0, 0}, {":CALibrate:CLEar", calibrate_clear_c, 0, 0},
    {":SYSTem:ERRor?", error_q, 0, 0}, {":SYSTem:ERRor:COUNt?", error_count_q, 0, 0}, {":SYSTem:VERSion?", version_q, 0, 0},
    {":SYSTem:BOOTloader", bootloader, 0, 0},
};
#define N_COMMAND (sizeof commands / sizeof *commands)

static void lst_q(args *a)
{
    (void)a;
    for (size_t i = 0; i < N_COMMAND; i++)
        item(commands[i].name, i == 0);
}

/* ---- reading a line */

/* One word of a header against one of a name: whole, or its capitals. */
static bool word_fits(const char *name, size_t n, const char *in, size_t len)
{
    size_t caps = 0;
    while (caps < n && !islower((unsigned char)name[caps]))
        caps++;
    if (len != n && len != caps)
        return false;
    for (size_t k = 0; k < len; k++)
        if (toupper((unsigned char)name[k]) != toupper((unsigned char)in[k]))
            return false;
    return true;
}

static bool fits(const char *name, const char *in)
{
    if (*name == ':' && *in != ':' && *in != '*')   /* the first colon may be left out */
        name++;
    for (;;) {
        size_t n = strcspn(name, ":?"), k = strcspn(in, ":?");
        if (!word_fits(name, n, in, k) || name[n] != in[k])
            return false;
        name += n;
        in += k;
        if (*name == ':')
            name++, in++;
        else
            return !name[*name == '?'] && !in[*in == '?'];
    }
}

static const command *find(const char *header)
{
    for (size_t i = 0; i < N_COMMAND; i++)
        if (fits(commands[i].name, header))
            return &commands[i];
    return NULL;
}

/* One command, taken apart in place. False if it has failed. */
static bool run_one(char *s)
{
    args a = {.n = 0};
    unsigned before = err_total();
    char *p = s + strcspn(s, " \t");
    if (*p)
        *p++ = 0;
    p += strspn(p, " \t");
    a.rest = p;
    const command *c = find(s);
    if (!c)
        return err(E_UNDEFINED, "%s", s);
    if (c->most == RAW) {
        if (!*p)
            return err(E_MISSING, "%s", c->name);
    } else {
        while (*p) {                                /* commas, blanks, or both, between parameters */
            if (a.n == MOST)
                return err(E_TOO_MANY, "%s", c->name);
            if (*p == ',')
                return err(E_SYNTAX, "a parameter of %s is empty", c->name);
            a.v[a.n++] = p;
            p += strcspn(p, ", \t");
            char *gap = p;
            p += strspn(p, " \t");
            if (*p == ',') {
                p++;
                p += strspn(p, " \t");
                if (!*p)
                    return err(E_SYNTAX, "a parameter of %s is empty", c->name);
            }
            *gap = 0;
        }
        if (a.n < c->least)
            return err(E_MISSING, "%s takes %d", c->name, c->least);
        if (a.n > c->most)
            return err(E_TOO_MANY, "%s takes %d at the most", c->name, c->most);
    }
    answered = false;
    c->run(&a);
    return err_total() == before;
}

void commands_run(char *line)
{
    began = false;
    while (line) {
        line += strspn(line, " \t;");
        if (!*line)
            break;
        char *next = strchr(line, ';'), *end = line + strcspn(line, " \t;");
        char was = *end;
        *end = 0;
        const command *c = find(line);
        *end = was;
        if (c && c->most == RAW)                    /* a comment may have semicolons */
            next = NULL;
        if (next)
            *next++ = 0;
        if (!run_one(line))
            break;                                  /* what follows a command that failed is not done */
        line = next;
    }
    if (began)
        say("\n", 1);
}

/* A line from each of the two who may send them; they are done one at a time, in the order in which they end. */
static struct { char line[512]; unsigned n; bool too_long, spoilt; uint64_t at; } in[2];
#define SPOILT_US 1000000           /* a plug that goes in, or a wire that is touched, damages no line: after a second of silence the next one is taken whole */

static void spoilt(unsigned from)
{
    in[from].n = 0;
    in[from].too_long = in[from].spoilt = false;
    err(E_COMM, "characters were lost or damaged on the debug UART: a line of theirs was not done");
}

void commands_spoilt(unsigned from)
{
    in[from].spoilt = true;
    in[from].at = hal_us();
}

void commands_task(void)
{
    for (unsigned from = 0; from < 2; from++)
        if (in[from].spoilt && hal_us() - in[from].at > SPOILT_US)
            spoilt(from);
}

void commands_char(unsigned from, char c)
{
    in[from].at = hal_us();
    if (c != '\n' && c != '\r') {
        if (in[from].n < sizeof in[from].line - 1)
            in[from].line[in[from].n++] = c;
        else
            in[from].too_long = true;
        return;
    }
    const bool empty = !in[from].n && !in[from].too_long && !in[from].spoilt;
    in[from].line[in[from].n] = 0;
    in[from].n = 0;
    to = from;
    if (!empty)
        board_heard(true);
    if (in[from].spoilt)
        spoilt(from);
    else if (in[from].too_long)
        err(E_OVERRUN, "%d characters at the most: the line was not done", (int)sizeof in[from].line - 1);
    else
        commands_run(in[from].line);
    in[from].too_long = in[from].spoilt = false;
    if (!empty)
        board_heard(false);
}
