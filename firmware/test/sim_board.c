/* sim_board.c: hal.h on a PC, and board_model.c behind it. The firmware's core runs here as a program of this computer: quick, and good for what it decides.
 * What it does with the RP2350 itself is proved in ../emu.
 *
 *     benchpower-sim          the first line names two pseudo-terminals: the board's serial port, and its debug UART. Commands on standard input
 *                             change what is connected and what is broken: `help` */
#define _GNU_SOURCE
#include <fcntl.h>
#include <poll.h>
#include <pty.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>
#include <termios.h>
#include <time.h>
#include <unistd.h>
#include "board.h"
#include "board_model.h"
#include "board_pins.h"
#include "board_tables.h"
#include "commands.h"
#include "hal.h"

/* ---- time: the PC's, plus what a test skips */
static uint64_t skipped;
uint64_t hal_us(void)
{
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (uint64_t)t.tv_sec * 1000000 + (uint64_t)t.tv_nsec / 1000 + skipped;
}
uint64_t model_us(void) { return hal_us(); }

static bool fell, was_up = true;
static void look(void)                                  /* the board up to now, and the pin's own latch */
{
    model_physics();
    bool up = model_alloff_volts() > 0.8;
    fell |= was_up && !up;
    was_up = up;
}
void hal_delay_us(uint32_t us)
{
    for (uint32_t k = 0; k < us; k += 100) {            /* simulated time only: nothing waits */
        skipped += us - k < 100 ? us - k : 100;
        look();
    }
}
void front_run(uint32_t us, bool firmware)
{
    if (!firmware)
        hal_delay_us(us);
    for (uint64_t end = hal_us() + us; firmware && hal_us() < end; board_task())
        hal_delay_us(200);
}
void front_restart(void) { board_start(); }
void front_host(bool there) { (void)there; }
int front_side(const char *line)
{
    if (strcmp(line, "uart damage"))
        return 0;
    commands_spoilt(FROM_DEBUG);                        /* what hal_rp2350.c says when a character has no stop bit, or more came than it could keep */
    return 1;
}

/* ---- the buses */
bool hal_i2c(unsigned bus, uint8_t addr, const uint8_t *w, size_t nw, uint8_t *r, size_t nr)
{
    skipped += 25 * (nw + nr + 2);                      /* 400 kHz */
    look();
    bool ok = !(nw || !nr) || chip_start(bus, addr, false, false);
    for (size_t k = 0; ok && k < nw; k++)
        ok = chip_write(bus, w[k], !nr && k + 1 == nw);
    if (ok && nr)
        ok = chip_start(bus, addr, true, nw > 0);
    for (size_t k = 0; ok && k < nr; k++)
        r[k] = chip_read(bus, k + 1 == nr);
    chip_stop(bus);
    return ok;
}
void hal_adc_sync(uint32_t low_us)
{
    hal_delay_us(low_us);
    adc_sync(low_us, ADC_CLOCK_HZ);
}
void hal_adc_spi(unsigned c, const uint8_t *out, uint8_t *in, size_t n)
{
    uint8_t r[30];
    adc_select(c, r);
    memcpy(in, r, n < 30 ? n : 30);
    skipped += 32;                                      /* 240 bits at 8 MHz */
    adc_deselect(c, out, 8 * (unsigned)n);
}
unsigned hal_analog(unsigned mux, unsigned ch)
{
    double v = model_channel(mux, ch);
    return v < 0 ? 0 : v >= 3.3 ? 4095 : (unsigned)(v / 3.3 * 4096);
}

/* ---- pins, lights, flash, host */
void hal_pull_low(unsigned pin, bool low)
{
    static bool run[2], boot;
    if (pin == PIN_ALLOFF_N)
        model_alloff(low);
    else if (pin == PIN_PRB_BOOT_N)
        boot = low;
    else if (pin == PIN_PRB1_RUN || pin == PIN_PRB2_RUN)
        run[pin == PIN_PRB2_RUN] = low;
    else
        breach("a pin pulled low that is not open drain");
    for (unsigned n = 0; n < 2; n++)
        model_probe(n, run[n], boot);
    look();
}
bool hal_fell(unsigned pin)
{
    look();
    if (pin != PIN_ALLOFF_N)
        breach("an edge asked for of another pin");
    bool was = fell;
    fell = false;
    return was;
}
bool hal_get(unsigned pin)
{
    look();
    if (pin == PIN_ALLOFF_N)
        return was_up;
    if (pin == PIN_HOST_PRESENT)
        return model_host();
    if (pin == PIN_ADC_DRDY_N)
        return adc_ready_n();
    breach("a pin read that is not an input");
    return false;
}
void hal_leds(const uint32_t *grb, unsigned n) { model_lights(grb, n); }
static uint8_t page[256];
bool hal_keep(const void *d, size_t n)
{
    model_flash_writes();
    if (!flash_broken)
        memcpy(page, d, n);
    hal_delay_us(45400);                                /* a sector's erasure and a page: nothing else runs meanwhile, and the pin's latch goes on */
    return true;
}
void hal_kept(void *d, size_t n) { memcpy(d, page, n); }
void hal_poll(void) { hal_delay_us(50); }
static int tty = -1, uart = -1;
static void to_port(int fd, const char *s, size_t n)
{
    while (n) {
        ssize_t k = write(fd, s, n);
        if (k > 0)
            s += k, n -= (size_t)k;
        else
            usleep(500);
    }
}
void hal_write(const char *s, size_t n) { to_port(tty, s, n); }
void hal_debug_write(const char *s, size_t n)
{
    skipped += 87 * n;                                  /* 115200 baud */
    look();
    to_port(uart, s, n);
}
bool hal_host(void) { return model_host(); }
const char *hal_serial(void) { return "SIM0000000000001"; }
void hal_bootloader(void) { printf("{\"bootloader\": true}\n"); exit(0); }

int main(int argc, char **argv)
{
    int slave, slave2;
    char name[64], name2[64], text[300];
    struct termios raw;
    (void)argv;
    if (argc > 1) {
        fputs(model_help(), stderr);
        return 2;
    }
    signal(SIGPIPE, SIG_IGN);
    model_start();
    adc_clock(ADC_CLOCK_HZ);
    cfmakeraw(memset(&raw, 0, sizeof raw));
    if (openpty(&tty, &slave, name, &raw, NULL) || openpty(&uart, &slave2, name2, &raw, NULL))
        return 2;
    fcntl(tty, F_SETFL, fcntl(tty, F_GETFL) | O_NONBLOCK);
    fcntl(uart, F_SETFL, fcntl(uart, F_GETFL) | O_NONBLOCK);
    board_start();
    printf("{\"pty\": \"%s\", \"uart\": \"%s\"}\n", name, name2);
    fflush(stdout);
    unsigned have = 0;
    for (;;) {
        struct pollfd p[3] = {{tty, POLLIN, 0}, {0, POLLIN, 0}, {uart, POLLIN, 0}};
        poll(p, 3, 1);
        for (int from = 0; from < 2; from++)
            if (p[from ? 2 : 0].revents & POLLIN) {
                char b[256];
                ssize_t k = read(from ? uart : tty, b, sizeof b);
                in_command = true;
                for (ssize_t i = 0; i < k; i++)
                    commands_char((unsigned)from, b[i]);
                in_command = false;
            }
        while (p[1].revents) {
            char c;
            if (read(0, &c, 1) != 1)
                return 0;
            if (c == '\n') {
                text[have] = 0;
                have = 0;
                printf(model_side(text) ? "\n" : "{\"error\": \"not understood; try help\"}\n");
                fflush(stdout);
                break;
            }
            if (have < sizeof text - 1)
                text[have++] = c;
        }
        board_task();
    }
}
