/* real_ina226.c: our monitor driver (src/monitor.c) and our idea of the INA226 (test/board_model.c) against a real INA226.
 * A Linux board that carries one runs it, for instance a ZCU102, whose rails have several: see README.md here.
 *
 *     real_ina226 /dev/i2c-N ADDRESS            one chip: everything below, about a minute
 *     real_ina226 /dev/i2c-N ADDRESS look       only its numbers and what it reads now; writes nothing
 *     real_ina226 /dev/i2c-N ADDRESS pin /dev/i2c-M EXPANDER BIT     also its ALERT pin, where a TCA6416A or its like can see it (that chip is only read)
 *
 * It writes the chip's configuration, limit and mask registers and puts the old ones back, also when it is stopped by a signal.
 * Built with -DFAKE it talks to a made-up chip, right or with one planted fault (FAULT=...), so that the program itself is tried first. */
#define _GNU_SOURCE
#include <fcntl.h>
#include <math.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include "hal.h"
#include "monitor.h"

enum { CONFIG, SHUNT, BUS, MASKR = 6, LIMIT, MAKER = 0xfe, DIE = 0xff, AFF = 0x10, CVRF = 0x08, SOL_LATCH = 0x8001 };
#define PATIENT_C 0x402f
#define QUICK_C 0x4017
#define PORT 0                          /* any monitor below SUP1 runs PATIENT, SUP1 and later QUICK */

extern monitor_at *table;               /* the table of the firmware, writable (table.c): every entry is the chip under test */
static int bad, done;

#ifdef FAKE                             /* a clock of its own: the same answer on a busy computer, and at once */
static double clock_s;
static double now(void) { return clock_s; }
static void nap(double us) { clock_s += us * 1e-6; }
static void until(double t) { clock_s = fmax(clock_s, t); }
#else
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + 1e-9 * t.tv_nsec; }
static void nap(double us) { usleep((useconds_t)us); }
static void until(double t) { double d = t - now(); if (d > 300e-6) nap(d * 1e6 - 200); while (now() < t) {} }
#endif

static void say(bool ok, const char *what, const char *got) { printf("%s  %-74s %s\n", ok ? "as modelled" : "DIFFERENT  ", what, got); done++; bad += !ok; }
#define SAY(ok, what, ...) do { char g_[160]; snprintf(g_, sizeof g_, __VA_ARGS__); say(ok, what, g_); } while (0)

#ifdef FAKE
static struct { uint16_t c, m, l, s, latch; bool aff, cvrf; double t, sum; unsigned n; bool bus, idle; uint8_t at; } f;
static const char *fault(void) { const char *e = getenv("FAULT"); return e ? e : ""; }
#define IS(x) (!strcmp(fault(), x))
static int noise(void) { return (rand() % 7) - 3 + 71; }       /* 771, round a change of the high byte */
static void run_fake(void)
{
    static const double us[8] = {140, 204, 332, 588, 1100, 2116, 4156, 8244};
    static const unsigned of[8] = {1, 4, 16, 64, 128, 256, 512, 1024};
    for (;;) {
        double ct = us[f.bus ? f.c >> 6 & 7 : f.c >> 3 & 7] * (IS("slow") ? 1.3e-6 : 1e-6);
        if (f.idle || now() < f.t + ct) return;
        f.t += ct;
        unsigned most = of[f.c >> 9 & 7];
        if (!f.bus) {
            int s = 700 + noise();
            f.sum += s; f.n++;
            bool look = !IS("averaged") || f.n >= most, over = IS("equal") ? s >= f.l : s > f.l;
            if (look && f.m & 0x8000 && over) f.aff = true; else if (look && (!(f.m & 1) || IS("nolatch"))) f.aff = false;
            f.bus = true;
        } else {
            f.bus = false;
            if (f.n >= most) { f.s = (uint16_t)lround(f.sum / f.n); f.sum = f.n = 0; f.cvrf = true; if ((f.c & 7) == 3) f.idle = true; }
        }
    }
}
bool hal_i2c(unsigned bus, uint8_t addr, const uint8_t *w, size_t nw, uint8_t *r, size_t nr)
{
    (void)bus;
    nap(60); run_fake();
    if (addr == 0x21) { r[0] = f.aff && !IS("deadpin") ? 0x80 : 0xc0; r[1] = 0; return true; }
    f.at = w[0];
    if (nw == 3) {
        uint16_t v = (uint16_t)(w[1] << 8 | w[2]);
        if (f.at == CONFIG && v & 0x8000) { f.c = 0x4127; f.m = f.l = 0; f.aff = f.cvrf = f.bus = f.idle = false; f.sum = f.n = 0; f.t = now(); }
        else if (f.at == CONFIG) { f.c = v; if (IS("confclears")) f.aff = false; f.cvrf = false; f.bus = false; f.sum = f.n = 0; f.t = now(); f.idle = !(v & 7); }
        if (f.at == MASKR) { f.m = v & 0xfc03; if (IS("maskclears")) f.aff = false; }
        if (f.at == LIMIT) f.l = v;
    }
    if (nr == 2) {
        uint16_t v = f.at == CONFIG ? f.c : f.at == SHUNT ? f.s : f.at == BUS ? 680 : f.at == LIMIT ? f.l : f.at == MAKER ? 0x5449 : f.at == DIE ? 0x2260 : 0;
        if (f.at == MASKR) { v = (uint16_t)(f.m | (f.aff ? AFF : 0) | (f.cvrf ? CVRF : 0)); f.aff = f.cvrf = false; }
        if (IS("torn") && f.at == SHUNT && rand() % 400 == 0) v ^= 0x100;
        r[0] = (uint8_t)(v >> 8); r[1] = (uint8_t)v;
    }
    return true;
}
static void open_pin(const char *p) { (void)p; }
static void open_bus(const char *p) { (void)p; f.c = 0x4127; f.t = now(); srand(1); }
#else
#include <linux/i2c.h>
#include <linux/i2c-dev.h>
#include <sys/ioctl.h>
static int fd, fd_pin = -1;
bool hal_i2c(unsigned bus, uint8_t addr, const uint8_t *w, size_t nw, uint8_t *r, size_t nr)
{
    struct i2c_msg m[2] = {{addr, 0, (uint16_t)nw, (uint8_t *)w}, {addr, I2C_M_RD, (uint16_t)nr, r}};
    struct i2c_rdwr_ioctl_data d = {m, nr ? 2u : 1u};
    return ioctl(bus ? fd_pin : fd, I2C_RDWR, &d) == (int)d.nmsgs;
}
static void open_bus(const char *p) { fd = open(p, O_RDWR); if (fd < 0) { perror(p); exit(2); } }
static void open_pin(const char *p) { fd_pin = open(p, O_RDWR); if (fd_pin < 0) { perror(p); exit(2); } }
#endif

static uint16_t rd(uint8_t reg) { uint8_t r[2]; if (!hal_i2c(table[0].bus, table[0].addr, &reg, 1, r, 2)) { puts("no answer"); exit(2); } return (uint16_t)(r[0] << 8 | r[1]); }
static void wr(uint8_t reg, uint16_t v) { uint8_t w[3] = {reg, (uint8_t)(v >> 8), (uint8_t)v}; if (!hal_i2c(table[0].bus, table[0].addr, w, 3, 0, 0)) { puts("not taken"); exit(2); } }

static int pin_at, pin_bit = -1;         /* the expander that sees the ALERT pin */
static bool pin_low(void) { const uint8_t in = 0; uint8_t v[2]; if (!hal_i2c(1, (uint8_t)pin_at, &in, 1, v, 2)) { puts("the expander does not answer"); exit(2); } return !((v[0] | v[1] << 8) >> pin_bit & 1); }
static void anew(uint16_t config)       /* stop it, forget the old alarm, start: a write to the configuration does not clear an alarm (seen on a real one) */
{
    wr(CONFIG, config & ~7); rd(MASKR); wr(CONFIG, config);
}

static uint16_t old[8];
static bool saved;
static void put_back(void) { if (!saved) return; saved = false; wr(LIMIT, old[LIMIT]); wr(MASKR, old[MASKR] & 0xfc03); wr(CONFIG, old[CONFIG]);
    printf("put back: configuration %04x, mask %04x, limit %04x; read again %04x %04x %04x\n", old[CONFIG], old[MASKR] & 0xfc03, old[LIMIT], rd(CONFIG), rd(MASKR) & 0xfc03, rd(LIMIT)); }
static void stopped(int s) { (void)s; exit(3); }

/* how long, from the end of the write to the configuration, until a bit of the mask register is set: read once per try, because a read clears it */
static double edge(uint16_t config, uint16_t bit, double lo, double hi)
{
    for (int k = 0; k < 11; k++) {
        const double mid = (lo + hi) / 2;
        int set = 0;
        for (int n = 0; n < 5; n++) {
            anew(config);
            const double t = now();
            until(t + mid);
            set += !!(rd(MASKR) & bit);
        }
        if (set >= 3) hi = mid; else lo = mid;
    }
    return (lo + hi) / 2;
}
static double cycle(uint16_t config)                    /* the mean of 1024 rounds */
{
    anew(config | 7 << 9);
    const double t = now();
    while (!(rd(MASKR) & CVRF)) nap(500);
    return (now() - t) / 1024;
}
/* an alarm is raised and its cause taken away; then does `act` clear it? */
static bool stays(void (*act)(uint16_t high), uint16_t low, uint16_t high)
{
    wr(CONFIG, PATIENT_C); wr(LIMIT, low); wr(MASKR, SOL_LATCH); nap(10000);
    wr(LIMIT, high); nap(10000);
    act(high);
    nap(10000);
    return rd(MASKR) & AFF;
}
static void nothing(uint16_t h) { (void)h; }
static void others(uint16_t h) { (void)h; rd(SHUNT); rd(BUS); rd(LIMIT); rd(CONFIG); rd(MAKER); }
static void write_limit(uint16_t h) { wr(LIMIT, h); }
static void write_mask(uint16_t h) { (void)h; wr(MASKR, SOL_LATCH); }
static void write_config(uint16_t h) { (void)h; wr(CONFIG, PATIENT_C); }
static void other_config(uint16_t h) { (void)h; wr(CONFIG, QUICK_C); }
static void stop_start(uint16_t h) { (void)h; wr(CONFIG, PATIENT_C & ~7); nap(5000); wr(CONFIG, PATIENT_C); }
static void mask_off_on(uint16_t h) { (void)h; wr(MASKR, 0); nap(5000); wr(MASKR, SOL_LATCH); }
static void reset(uint16_t h) { wr(CONFIG, 0x8000); nap(1000); wr(CONFIG, PATIENT_C); wr(LIMIT, h); wr(MASKR, SOL_LATCH); }
static void read_mask(uint16_t h) { (void)h; rd(MASKR); }

int main(int argc, char **argv)
{
    if (argc < 3) { puts("real_ina226 /dev/i2c-N ADDRESS [look]"); return 2; }
    setvbuf(stdout, 0, _IOLBF, 0);
    open_bus(argv[1]);
    for (unsigned m = 0; m < N_MONITOR; m++) table[m] = (monitor_at){0, (uint8_t)strtol(argv[2], 0, 0), 500};
    const uint16_t maker = rd(MAKER), die = rd(DIE);
    printf("%s %s: maker %04x, die %04x, configuration %04x, limit %04x, shunt %d, bus %.3f V\n", argv[1], argv[2], maker, die, rd(CONFIG), rd(LIMIT), (int16_t)rd(SHUNT), rd(BUS) * 1.25e-3);
    if (maker != 0x5449 || (die & 0xfff0) != 0x2260) { puts("not an INA226: nothing written"); return 2; }
    if (argc == 4) return 0;
    if (argc == 7) { open_pin(argv[4]); pin_at = (int)strtol(argv[5], 0, 0); pin_bit = atoi(argv[6]); }
    old[CONFIG] = rd(CONFIG); old[MASKR] = rd(MASKR); old[LIMIT] = rd(LIMIT);
    saved = true;
    atexit(put_back);
    signal(SIGINT, stopped); signal(SIGTERM, stopped); signal(SIGHUP, stopped); signal(SIGPIPE, stopped);

    /* what it measures now, one conversion at a time */
    wr(CONFIG, PATIENT_C); nap(20000);
    double sum = 0, sq = 0; int lo = 99999, hi = -99999;
    for (int n = 0; n < 400; n++) { nap(2400); int s = (int16_t)rd(SHUNT); sum += s; sq += (double)s * s; if (s < lo) lo = s; if (s > hi) hi = s; }
    const double mean = sum / 400, sd = sqrt(fmax(0, sq / 400 - mean * mean));
    printf("shunt at 2.1 ms a conversion: mean %.1f codes of 2.5 uV, spread %.1f rms, %d to %d\n", mean, sd, lo, hi);
    if (lo < 40) { puts("too little current here for a limit under it: take another rail"); return 2; }
    const uint16_t low = (uint16_t)(lo / 2), high = 0x7fff;

    double c = cycle(PATIENT_C) * 1e6; SAY(fabs(c / 2256 - 1) < 0.1, "a round at ports and outputs: 2116 + 140 us, within the sheet's 10 %", "%.1f us", c);
    c = cycle(QUICK_C) * 1e6; SAY(fabs(c / 472 - 1) < 0.1, "a round at the input, 5 V and the supplies: 332 + 140 us", "%.1f us", c);

    wr(LIMIT, low); wr(MASKR, SOL_LATCH);
    double a = edge(PATIENT_C, AFF, 0.2e-3, 6e-3) * 1e6, r = edge(PATIENT_C, CVRF, 0.2e-3, 6e-3) * 1e6;
    SAY(fabs(a / 2116 - 1) < 0.12 && r - a > 60 && r - a < 300, "the alarm comes at the end of the shunt's conversion, before the bus's", "alarm %.0f us, ready %.0f us", a, r);
    a = edge(QUICK_C, AFF, 0.02e-3, 2e-3) * 1e6; SAY(a > 200 && a < 480, "the same with the quick setting: 332 us", "alarm %.0f us", a);
    a = edge(PATIENT_C | 2 << 9, AFF, 0.2e-3, 60e-3) * 1e6; r = edge(PATIENT_C | 2 << 9, CVRF, 0.2e-3, 60e-3) * 1e6;
    SAY(a < 3000 && r > 30000, "told to average 16, it still alarms after a single conversion", "alarm %.0f us, ready %.0f us", a, r);

    bool s = stays(nothing, low, high); SAY(s, "an alarm stays when its cause has gone", "%s", s ? "stays" : "gone");
    s = stays(others, low, high); SAY(s, "reading the other registers leaves it", "%s", s ? "stays" : "gone");
    s = stays(write_limit, low, high); SAY(s, "writing the limit leaves it", "%s", s ? "stays" : "gone");
    s = stays(write_mask, low, high); SAY(s, "writing the mask leaves it", "%s", s ? "stays" : "gone");
    s = stays(write_config, low, high); SAY(s, "writing the configuration leaves it", "%s", s ? "stays" : "gone");
    s = stays(other_config, low, high); SAY(s, "so does another configuration", "%s", s ? "stays" : "gone");
    s = stays(stop_start, low, high); SAY(s, "and a stop and a start", "%s", s ? "stays" : "gone");
    s = stays(mask_off_on, low, high); printf("told          the mask written to 0 and back: the alarm %s\n", s ? "stays" : "is gone");
    s = stays(reset, low, high); SAY(!s, "its reset bit clears it", "%s", s ? "stays" : "gone");
    wr(LIMIT, high); wr(MASKR, SOL_LATCH); anew(PATIENT_C); nap(10000); wr(CONFIG, PATIENT_C & ~7); rd(MASKR); wr(LIMIT, low); nap(10000); s = rd(MASKR) & AFF;
    SAY(!s, "a lower limit alone raises none: it waits for the next conversion", "%s", s ? "alarm" : "none");
    if (pin_bit >= 0) {
        wr(LIMIT, high); anew(PATIENT_C); nap(10000); const bool idle = pin_low(); wr(LIMIT, low); nap(10000); const bool on = pin_low(); wr(LIMIT, high); nap(10000); const bool held = pin_low();
        wr(CONFIG, PATIENT_C); nap(10000); const bool still = pin_low(); rd(MASKR); nap(1000); const bool freed = !pin_low();
        SAY(!idle && on && held && still && freed, "the ALERT pin does what the flag does: low, held, let go when the mask is read", "%d %d %d %d, then %d", idle, on, held, still, !freed);
    }
    wr(CONFIG, PATIENT_C);
    s = stays(read_mask, low, high); SAY(!s, "reading the mask clears it", "%s", s ? "stays" : "gone");
    wr(LIMIT, low); nap(10000); rd(MASKR); nap(10000); s = rd(MASKR) & AFF; SAY(s, "cleared while the cause lasts, it comes again", "%s", s ? "again" : "never");

    /* one conversion at a time, with the limit in the middle of the noise: is it "over", or "over or equal"? */
    int over = 0, equal = 0, wrong = 0, eq_alarm = 0;
    int last = (int)lround(mean);                       /* the rail's current wanders: the limit follows its last reading */
    for (int n = 0; n < 600; n++) {
        wr(LIMIT, (uint16_t)(last + n % 5 - 2));
        anew((PATIENT_C & ~7) | 3);               /* once, then it waits */
        nap(3200);
        const bool alarm = rd(MASKR) & AFF; const int v = (int16_t)rd(SHUNT), l = rd(LIMIT);
        last = v;
        over += v > l;
        if (v == l) { equal++; eq_alarm += alarm; } else wrong += alarm != (v > l);
    }
    SAY(!wrong && over > 50, "it alarms when the reading is over the limit, and never under it", "%d wrong of 600, %d over", wrong, over);
    SAY(equal > 10 && !eq_alarm, "a reading equal to the limit is no alarm", "%d alarms at %d equal", eq_alarm, equal);

    /* our driver, as the firmware calls it */
    const float amps = (float)(mean * 2.5e-6 / 5e-3);
    for (int k = 0; k < 2; k++) {
        const unsigned m = k ? SUP1 : PORT; const char *who = k ? "driver, quick" : "driver, patient";
        char what[96];
        bool ok = monitor_answers(m) && monitor_start(m) && rd(CONFIG) == (k ? QUICK_C : PATIENT_C);
        ok = ok && monitor_limit(m, 2 * amps) && monitor_holds(m, 2 * amps) && !monitor_holds(m, amps) && fabsf(monitor_limit_now(m) / (2 * amps) - 1) < 0.01f;
        nap(20000);
        ok = ok && !monitor_alarm(m) && monitor_armed(m);
        snprintf(what, sizeof what, "%s: starts, takes a limit of twice the current, holds it, no alarm", who); SAY(ok, what, "%.3f A", (double)amps);
        ok = monitor_limit(m, amps / 2); nap(20000);
        ok = ok && monitor_start(m) && monitor_limit(m, 2 * amps) && monitor_holds(m, 2 * amps);
        nap(20000);
        const bool kept = monitor_alarm(m), after = monitor_alarm(m);
        snprintf(what, sizeof what, "%s: an alarm outlives start() and a new limit, and is told once", who); SAY(ok && kept && !after, what, "%d then %d", kept, after);
    }
    /* every reading must be one that the chip could have had: a number that changes while it is read would show here */
    int out = 0, failed = 0, crossed = 0; double least = 1e9, most = -1e9, v1 = mean, v2 = mean;      /* a torn one is 256 away from the one before AND the one after; the current itself may move */
    monitor_start(PORT);
    for (int n = 0; n < 6000; n++) { if (!monitor_read(PORT)) failed++; else { double v = readings[PORT].i * 5e-3 / 2.5e-6; least = fmin(least, v); most = fmax(most, v); out += n > 1 && fabs(v1 - v2) > 150 && fabs(v1 - v) > 150 && fabs(v - v2) < 100; crossed += floor(v / 256) != floor(v1 / 256); v2 = v1; v1 = v; } }
    SAY(!out && !failed, "6000 readings in a row, none torn, none refused", "%.0f to %.0f, %d torn, %d refused, high byte changed %d times", least, most, out, failed, crossed);

    printf("%d of %d as modelled\n", done - bad, done);
    return bad != 0;
}
