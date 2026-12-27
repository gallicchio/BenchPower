/* board_model.c: the chips at the ends of the controller's wires, from their data sheets and not from the firmware: five expanders, 22 monitors
 * with their alarms, 20 electronic fuses, four converters, two ADCs, two multiplexers, and a board on every connector that draws what it is told to.
 * Its wiring is the schematic's netlist (sim_wiring.h). It counts what must never happen (breaches), and every test ends by asking for the count. */
#define _GNU_SOURCE
#include "board_model.h"
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "board_tables.h"
#include "sim_wiring.h"

/* ---- what is on the bench */
static struct { double ohms, amps, back; } load[N_OUTLET];      /* a resistor and a constant current; back: a voltage that a board puts on the outlet */
static double vin[16], cc_rd[4][2], dplus[8], dminus[8], temp_c[4] = {35, 35, 35, 25}, v_in = 12.0;
static int deaf_at, deaf_after, deaf_times;                /* one chip that misses some transfers and then answers again */
static bool button, host = true, dead[128 * 2], qwiic_there = true;
bool flash_broken;
static char breaches[2000];
static unsigned n_breach;
static unsigned long resets;
static uint64_t press_at, gone_at;  /* a finger that comes while a command waits; the cable pulled then */
static bool press_in_flash, press_in_status;
static unsigned flash_writes;
void model_flash_writes(void) { flash_writes++; if (press_in_flash) press_at = model_us() + 10000, press_in_flash = false; }

void breach(const char *what)
{
    n_breach++;
    if (strlen(breaches) + strlen(what) + 4 < sizeof breaches && !strstr(breaches, what))
        strcat(strcat(breaches, *breaches ? "; " : ""), what);
}

/* ---- the chips' registers */
static struct { uint16_t out, config, pol; } x[N_EXPANDER];
bool in_command;
static bool no_reset[N_EXPANDER], reset_at_config[N_EXPANDER], reset_in_command[N_EXPANDER], no_lock[4], keeps_lock[4], stuck_lock[4];
static int mute_bus = -1, mute_addr, mute_reg;
static struct { uint16_t config, mask, limit; bool alarm; double v, i, sum, sum_i, left; bool bus; unsigned count; } mon[N_MONITOR];
static struct { uint8_t r[8]; bool alive; double v; } conv[4];
static struct { bool open, ov; double v; uint64_t over, hot; } fuse[24];         /* 0 to 15 as the outlets; 20 to 23: a port's second fuse */
static bool dropped, ctl_low;             /* the controller pulls ALLOFF_N down */
static double alloff_v = 3.3, alloff_s = ALLOFF_S;      /* the wire's time constant: the board's, or what a test asks for ("wire") */
static double jack_v[N_OUTLET];         /* the capacitors behind each fuse */
static double out_v[N_OUTLET], out_i[N_OUTLET], rail_i, input_i;

/* ALLOFF_N has 3.4 k and 100 nF (ALLOFF_S, from the netlist): it falls at once and rises in a third of a millisecond. The expanders come out of their reset at 0.7 of 3.3 V (TCA6416A, VIH at the most), and the
 * controller may read "high" from 0.8 V on (RP2350, VIL at the most): between the two it sees a wire that is up and chips that do not answer. */
static bool alloff_pulled(void) { return button || ctl_low || mon[MON_IN].alarm || mon[MON_5V].alarm; }
static bool held_plain(unsigned c) { (void)c; return alloff_v < 0.7 * 3.3; }
double model_alloff_volts(void) { return alloff_v; }

/* an expander's line as the board sees it: driven, or what its resistor does */
static bool line_plain(unsigned l)
{
    unsigned c = l / 16, bit = 1u << l % 16;
    if (!(x[c].config & bit))
        return x[c].out & bit;
    return w_pulled_up[l];
}
static bool on_plain(unsigned f)
{
    unsigned o = f < 20 ? f : f - 16;
    return line_plain(f < 20 ? w_enable[f] : w_psv[f - 20]) && !mon[o].alarm;
}
static double lockout_plain(unsigned p) { return line_plain(w_unlock[p]) ? 99 : 5.69; }
static double at_input(int k);
static double input_plain(unsigned k) { return at_input((int)k) / INPUT_GAIN; }
static bool apart_plain(unsigned o) { return line_plain(w_data[o]); }
static bool closed_plain(unsigned n) { return line_plain(w_contact[n]); }
wires_t wires = {line_plain, held_plain, on_plain, lockout_plain, input_plain, apart_plain, closed_plain};
FILE *model_says;
static bool line(unsigned l) { return wires.line(l); }
int model_drives(unsigned c, unsigned bit) { return x[c].config >> bit & 1 ? -1 : x[c].out >> bit & 1; }
bool model_alarm(unsigned m) { return mon[m].alarm; }
bool model_button(void) { return button; }
void (*model_pressed)(void);
static bool driven_low(unsigned l) { return !(x[l / 16].config >> l % 16 & 1) && !(x[l / 16].out >> l % 16 & 1); }

static void converter_reset(int s)
{
    static const uint8_t def[8] = {0xd2, 0, 0xe4, 0x01, 0x03, 0xe0, 0x20, 0x03};
    memcpy(conv[s].r, def, 8);
}
#define SUPPLY_BLEED(o) (1 / (1 / w_bleed[o] + 1 / 47.4e3))        /* beside a port's divider */
static double converter_set(int s)
{
    static const double ratio[4] = {0.2256, 0.1128, 0.0752, 0.0564};
    return (0.045 + 1.129e-3 * (conv[s].r[0] | (conv[s].r[1] & 3) << 8)) / ratio[conv[s].r[4] & 3];
}

/* A board that charges its capacitors behind a switch of its own, as ECP5-white-rabbit does behind its TPS2121: it wakes at 2.65 V, waits, and lets them rise at its own rate. */
static struct { double farad, slew, wait, waited, v, amps; } starts[N_OUTLET];
static bool charging(void)
{
    for (unsigned o = 0; o < N_OUTLET; o++)
        if (starts[o].farad > 0 && out_v[o] > 2.65 && starts[o].v < out_v[o] - 0.01)
            return true;
    return false;
}
static void run_start(unsigned o, double v, double dt)
{
    starts[o].amps = 0;
    if (starts[o].farad <= 0)
        return;
    if (v < 2.65) {
        starts[o].v = starts[o].waited = 0;
    } else if ((starts[o].waited += dt) >= starts[o].wait && starts[o].v < v) {
        const double up = fmin(starts[o].slew * dt, v - starts[o].v);
        starts[o].v += up;
        starts[o].amps = starts[o].farad * up / dt;
    }
}

static double drawn(unsigned o, double v)
{
    double i = (v > 0.05 ? load[o].amps * fmin(1, v / 0.5) : 0) + (v > 2.65 ? starts[o].amps : 0);
    return i + (load[o].ohms > 0 ? v / load[o].ohms : 0);
}

/* One electronic fuse, TPS259474L (SLVSFC9C 7.3.5): rises at 0.43 V/ms. Over its limit it is a circuit breaker with a timer, and stays open. At twice the
 * limit it opens at once, for 30 us, and then conducts again AT its limit: that is not latched until it gets too hot (47 W: about 5 ms, est) or its monitor
 * has seen the current. What opened over its lock closes again only under 1.09 / 1.20 of it (V OV(F) and V OV(R), typical). Whether the comparator remembers through
 * "off", when most of the chip sleeps, the sheet does not say: here it forgets, and keeps_lock is the other answer. */
static void run_fuse(int f, bool enabled, double from, double limit, double lockout, unsigned o, double dt)
{
    fuse[f].ov = from > lockout || (fuse[f].ov && (from > lockout * 1.09 / 1.20 || (f >= 20 && stuck_lock[f - 20])));
    if (!enabled) {
        fuse[f].ov = fuse[f].ov && f >= 20 && keeps_lock[f - 20];
        fuse[f].open = false;
        fuse[f].v = 0;
        fuse[f].over = fuse[f].hot = 0;
        return;
    }
    if (fuse[f].ov || from < 2.7 || fuse[f].open)
        fuse[f].v = 0;
    else
        fuse[f].v = fmin(from, fuse[f].v + 430 * dt);
    double i = drawn(o, fuse[f].v);
    if (i > 2 * limit || (fuse[f].hot && i > limit)) {          /* and once there, it stays at its limit until the load takes less */
        fuse[f].v *= limit / i;
        fuse[f].hot += (uint64_t)(dt * 1e6);
        if (fuse[f].hot > 5000)
            fuse[f].open = true;
    } else if (i > limit) {
        fuse[f].over += (uint64_t)(dt * 1e6) + 1;
        if (fuse[f].over > 3000)
            fuse[f].open = true;
    } else {
        fuse[f].over = fuse[f].hot = 0;
    }
    if (fuse[f].open)
        fuse[f].v = 0;
}

/* The jack behind it: the fuse fills its capacitors, and blocks what stands higher there; then only the load, the bleeder and the monitor's 830 k empty them. */
static double jack(unsigned o, double feed, double dt)
{
    double v = jack_v[o];
    v -= (v / w_bleed[o] + v / 830e3 + drawn(o, v)) / w_farad[o] * dt;
    jack_v[o] = fmax(fmax(v, 0), feed);
    return fmax(jack_v[o], load[o].back);
}

/* An INA226, SBOS547C: a shunt conversion, which weighs all of its time alike (figure 5-1: the first zero at 1 / its time), then a bus conversion, and so on. The limit is compared
 * after every single shunt conversion (figure 6-1); what can be read is the mean of as many as it was told to average. Compared with a real one on 2026-12-25 (real_ina226/): a write to the
 * configuration does NOT clear a latched alarm, though the sheet's text says so (its table of the register does not). To write one under a live line stays a breach here, for a chip that follows the text. */
static void convert(unsigned m, double v, double i, double dt)
{
    static const double us[8] = {140, 204, 332, 588, 1100, 2116, 4156, 8244};
    static const unsigned of[8] = {1, 4, 16, 64, 128, 256, 512, 1024};
    const uint16_t c = mon[m].config;
    if ((c & 7) != 7)
        return;
    for (double rest = dt * 1e6; rest > 1e-6;) {
        const double t = fmin(rest, mon[m].left);
        rest -= t;
        mon[m].left -= t;
        if (!mon[m].bus)
            mon[m].sum += i * t;
        if (mon[m].left > 1e-6)
            return;
        if (!mon[m].bus) {
            const double mean = mon[m].sum / us[c >> 3 & 7], code = mean * w_monitors[m].shunt_10uohm * 1e-5 / 2.5e-6;
            mon[m].sum = 0;
            mon[m].sum_i += mean;
            if (mon[m].mask & 0x8000 && code > mon[m].limit)
                mon[m].alarm = true;
            else if (!(mon[m].mask & 1))
                mon[m].alarm = false;
        } else if (++mon[m].count >= of[c >> 9 & 7]) {
            mon[m].v = v;
            mon[m].i = mon[m].sum_i / mon[m].count;
            mon[m].sum_i = mon[m].count = 0;
        }
        mon[m].bus = !mon[m].bus;
        mon[m].left = us[mon[m].bus ? c >> 6 & 7 : c >> 3 & 7];
    }
}
static void convert_anew(unsigned m)                    /* a write to its configuration breaks off what runs */
{
    static const double us[8] = {140, 204, 332, 588, 1100, 2116, 4156, 8244};
    mon[m].sum = mon[m].sum_i = mon[m].count = 0;
    mon[m].bus = false;
    mon[m].left = us[mon[m].config >> 3 & 7];
}

/* A USB2514B reads D+ and D- of each port as it comes out of its reset: both high, and that port is disabled until the next reset. The model has no boards on the
 * data lines, so it counts every port whose switch was closed at that moment. */
static unsigned hub_strapped[2];
static void hubs_wake(void)
{
    static bool was[2] = {true, true};
    static const unsigned rst[2] = {W_HUBA_RST_N, W_HUBC_RST_N};
    for (unsigned h = 0; h < 2; h++) {
        bool up = line(rst[h]);
        for (unsigned p = 4 * h; up && !was[h] && p < 4 * h + 4; p++)
            hub_strapped[h] += !wires.apart(p);
        was[h] = up;
    }
}

/* A step: half a millisecond; and an eighth of the all-off wire's time constant while the button is down or the wire rises. With 3.4 k the wire passes from "the
 * controller reads high" to "the expanders answer" in 0.3 ms, which a step of 0.5 ms never showed (second review, 2026-12-24) */
#define STEP_S (button || press_at || alloff_v < 3.25 ? alloff_s / 8 : charging() ? 0.00005 : 0.0005)

void model_physics(void)
{
    static uint64_t then;
    static bool was_low, was_fed[4];
    uint64_t now = model_us();
    hubs_wake();
    if (now - then < 100 && then)
        return;
    double dt = then ? fmin(STEP_S, (double)(now - then) * 1e-6) : 0.0001;
    if (then && now - then > 20000)
        then = now - 20000;                             /* 20 ms at the most are followed step by step */
    do {
        then = then ? then + (uint64_t)(dt * 1e6) : now;
        if (press_at && then >= press_at) {
            button = then < press_at + 5000;
            press_at = button ? press_at : 0;
        }
        if (gone_at && then >= gone_at)
            gone_at = 0, front_host(host = false);
        alloff_v = alloff_pulled() ? 0 : alloff_v + (3.3 - alloff_v) * (1 - exp(-dt / alloff_s));
        bool low = wires.held(0);
        for (int c = 0; c < N_EXPANDER; c++)
            if (wires.held((unsigned)c) && !no_reset[c])
                x[c].out = x[c].config = 0xffff, x[c].pol = 0, dropped = false;
        if (low && !was_low)
            resets++;
        was_low = low;
        rail_i = 0;
        input_i = 0.5;
        for (int s = 0; s < 4; s++) {
            unsigned o = SUP1 + (unsigned)s;
            bool en = wires.on(o);
            if (!en)
                converter_reset(s);
            conv[s].alive = en;
            double want = en && conv[s].r[6] & 0x80 ? converter_set(s) : 0, most = conv[s].r[2] & 0x80 ? (conv[s].r[2] & 0x7f) * 0.05 : 99;
            double to = want;
            /* the port's fuse hangs on the same output */
            double i = drawn(o, to) + (fuse[20 + s].v > 0 ? drawn(4 + (unsigned)s, fuse[20 + s].v) : 0);
            if (i > most) {                             /* it holds the current: the voltage falls to what the load makes of it */
                to = i > 0 ? to * most / i : 0;
                conv[s].r[7] |= 0x40;
            }
            /* up, it charges its capacitors; down, only the load, its bleeder and, told to, its own sink empty them */
            double sink = conv[s].v / SUPPLY_BLEED(o) + (en && !(conv[s].r[6] & 0x80) && conv[s].r[6] & 0x10 && conv[s].v > 0.5 ? 0.1 : 0) + drawn(o, conv[s].v);
            /* held at its limit it still gives that much; the capacitors, which stand before the shunt, give the rest until the voltage has come down */
            conv[s].v = to > conv[s].v ? fmin(to, conv[s].v + 5000 * dt) : fmax(to, conv[s].v - (i > most ? fmax(sink - most, 0.01) : sink) / w_farad[o] * dt);
            out_v[o] = fmax(conv[s].v, load[o].back);
            out_i[o] = drawn(o, conv[s].v) + (fuse[20 + s].v > 0 ? drawn(4 + (unsigned)s, fuse[20 + s].v) : 0);
            if (load[o].back > 23.5 && en)
                conv[s].r[7] |= 0x20;
            input_i += out_v[o] * out_i[o] / 0.93 / v_in;
            convert(o, out_v[o], out_i[o], dt);
        }
        for (unsigned o = 0; o < SUP1; o++) {
            bool c = o >= 4 && o < 8, en = wires.on(o);
            double v;
            run_start(o, fmax(fuse[o].v, c ? fuse[16 + o].v : 0), dt);
            run_fuse((int)o, en, o < 8 ? 5.10 : v_in, o >= 8 ? FUSE_12V : c ? FUSE_USBC : FUSE_USBA, o < 8 ? 5.69 : 99, o, dt);
            v = fuse[o].v;
            if (c) {
                int s = (int)o - 4;
                bool unlocked = line(w_unlock[o - 4]);
                run_fuse(20 + s, wires.on(20 + (unsigned)s), conv[s].v, FUSE_SUP, no_lock[s] ? 99 : wires.lockout((unsigned)s), o, dt);
                if (en && line(w_psv[o - 4]))
                    breach("both sources of a port enabled");
                v = fmax(v, fuse[20 + s].v);
                if (v > 5.9 && !unlocked && !no_lock[s])
                    breach("a locked port above 5.9 V");
                if (en && !was_fed[o - 4] && jack_v[o] > 5.9 && !unlocked)
                    breach("a locked port switched on with more than 5.9 V left on its jack");
                was_fed[o - 4] = en || line(w_psv[o - 4]);
            }
            out_v[o] = jack(o, v, dt);
            out_i[o] = drawn(o, v);
            if (o < 8 && fuse[o].v > 0)
                rail_i += out_i[o];
            if (o >= 8)
                input_i += out_i[o];
            convert(o, out_v[o], out_i[o], dt);
        }
        input_i += rail_i * 5.10 / 0.92 / v_in;
        convert(MON_5V, 5.10, rail_i, dt);
        convert(MON_IN, v_in, input_i, dt);
        for (unsigned l = 0; l < 24; l++)
            if (driven_low(w_cc[l / 6][l / 3 % 2][l % 3]))
                breach("a CC pull-up driven low");
        if (out_v[0] < 0)
            breach("impossible");
        static uint64_t joined[8];                      /* since when; both lines may let go in one byte, and the data switch's wire rises for 2.4 us (emulated board, 2026-12-25) */
        for (unsigned o = 0; o < 8; o++) {
            if (dropped || wires.apart(o) || line(w_enable[o]) || (o >= 4 && line(w_psv[o - 4])))
                joined[o] = 0;
            else if (!joined[o])
                joined[o] = then;
            else if (then - joined[o] >= 20)
                breach("data connected to a port that is off");
        }
        dt = fmin(STEP_S, (double)(now - then) * 1e-6);
    } while (now > then + 20);
}

/* ---- I2C: a chip hears its address, and then byte after byte */

typedef struct { int kind, which; bool read, dead_reg; unsigned pos, sent; uint8_t w[3]; } talk;
static talk on[4];
enum { K_NONE, K_EXPANDER, K_MONITOR, K_CONVERTER, K_SENSOR };
static uint8_t at_x[N_EXPANDER], at_m[N_MONITOR], at_c[4], sensor = 0x5a;
static uint16_t latch_m[N_MONITOR];
static unsigned glitches, misreads, reads_done, unsaid;
static struct { int bus, addr; unsigned byte, bits, times; } wrong;
static bool wrong_now;

static bool on_line(unsigned m)
{
    if (m >= N_OUTLET)
        return false;
    return line(w_enable[m]) || (m >= 4 && m < 8 && line(w_psv[m - 4]));
}

static void expander_put(int c, unsigned k, uint8_t v)
{
    if (!k) {
        at_x[c] = v;
        if (v > 7)
            breach("an expander register that is not one");
        return;
    }
    unsigned a = (at_x[c] & 6u) | ((at_x[c] + k - 1) & 1);
    if (k == 1 && a / 2 == 3 && reset_at_config[c]) {           /* it lost its supply for a moment, just before this write */
        reset_at_config[c] = false;
        x[c].out = x[c].config = 0xffff;
        dropped = true;
    }
    uint16_t *reg[4] = {0, &x[c].out, &x[c].pol, &x[c].config}, *p = reg[a / 2];
    if (p)
        *p = a & 1 ? (uint16_t)((*p & 0x00ff) | v << 8) : (uint16_t)((*p & 0xff00) | v);
}

static uint8_t expander_get(int c, unsigned k)
{
    uint16_t in = 0;
    for (unsigned b = 0; b < 16; b++)
        in |= (uint16_t)(line((unsigned)c * 16 + b) << b);
    unsigned a = (at_x[c] & 6u) | ((at_x[c] + k) & 1);
    uint16_t v = a < 2 ? in : a < 4 ? x[c].out : a < 6 ? x[c].pol : x[c].config;
    return (uint8_t)(a & 1 ? v >> 8 : v);
}

static void monitor_put(unsigned m, talk *t, uint8_t b)
{
    if (t->pos < 3)
        t->w[t->pos] = b;
    if (t->pos == 0)
        at_m[m] = b;
    if (t->pos > 2)
        breach("a write to a monitor that is longer than its register");
    if (t->pos != 2)
        return;                                                 /* it takes the two bytes together */
    uint16_t v = (uint16_t)(t->w[1] << 8 | t->w[2]);
    if (t->w[0] == 0) {
        if (mon[m].alarm && on_line(m))
            breach("an alarm cleared while its outlet's line is high: it comes on again");
        mon[m].config = v;
        if (v & 0x8000)                                         /* its reset */
            mon[m].config = 0x4127, mon[m].mask = mon[m].limit = 0, mon[m].alarm = false;
        convert_anew(m);
    } else if (t->w[0] == 6)
        mon[m].mask = v;
    else if (t->w[0] == 7)
        mon[m].limit = v;
    else
        breach("a write to a monitor register that is read-only");
}

static uint8_t monitor_get(unsigned m, unsigned k)
{
    if (k & 1)
        return (uint8_t)latch_m[m];
    double c = mon[m].i * w_monitors[m].shunt_10uohm * 1e-5 / 2.5e-6;
    uint16_t v = 0;
    switch (at_m[m]) {
    case 0: v = mon[m].config; break;
    case 1: v = (uint16_t)(int16_t)fmax(-32768, fmin(32767, floor(c + 0.5))); break;
    case 2: v = (uint16_t)floor(mon[m].v / 1.25e-3 + 0.5); break;
    case 6:
        v = (uint16_t)(mon[m].mask | (mon[m].alarm ? 0x10 : 0));
        if (mon[m].alarm && on_line(m))
            breach("an alarm cleared while its outlet's line is high: it comes on again");
        mon[m].alarm = false;
        break;
    case 7: v = mon[m].limit; break;
    case 0xfe: v = 0x5449; break;
    case 0xff: v = 0x2260; break;
    default: breach("a monitor register that is not used");
    }
    latch_m[m] = v;
    return (uint8_t)(v >> 8);
}

static void converter_put(int s, unsigned k, uint8_t v)
{
    if (!k) {
        at_c[s] = v;
        return;
    }
    unsigned a = at_c[s] + k - 1;
    double before = converter_set(s);
    if (a > 6)
        breach("a converter register that is not writable");
    else {
        if (a == 4 && conv[s].r[6] & 0x80 && v != conv[s].r[4])
            breach("a converter's range changed while it is on");
        if (a == 6 && v & 0x80 && !(conv[s].r[6] & 0x80) && conv[s].r[5] & 0x40)
            breach("a converter switched on with its over-current flag unmasked (7.6.5)");
        conv[s].r[a] = v;
    }
    double after = converter_set(s);
    if (conv[s].r[6] & 0x80 && after != before && after > 21)
        breach("a converter above 21 V");
}

static uint8_t converter_get(int s, unsigned k)
{
    unsigned a = at_c[s] + k;
    uint8_t v = a < 8 ? conv[s].r[a] : 0xff;
    if (a == 7 && press_in_status) {                    /* the button comes down while it answers: its enable goes with the expander, and the rest of the byte is ones */
        press_in_status = false;
        press_at = model_us(), button = true, alloff_v = 0;
        if (model_pressed)
            model_pressed();
        return 0xff;
    }
    if (a == 7)
        conv[s].r[7] = 0x03;
    return v;
}

bool bus_powered(unsigned bus) { return bus < 2 || (line(w_qwiic[bus - 2]) && qwiic_there); }

bool chip_start(unsigned bus, uint8_t addr, bool read, bool again)
{
    talk *t = &on[bus];
    uint8_t first = t->pos ? t->w[0] : 0xff;                    /* the register that a repeated start goes on from */
    model_physics();
    *t = (talk){.read = read};
    if (!again && glitches && glitches--)
        return false;
    if (bus >= 2) {                                             /* a sensor on Qwiic 1 that answers with what was last written to it */
        if (bus != 2 || !bus_powered(bus) || addr != 0x44)
            return false;
        t->kind = K_SENSOR;
        return true;
    }
    if (deaf_times && (int)(bus * 128 + addr) == deaf_at && (deaf_after ? !--deaf_after : 1)) {
        deaf_times--;
        return false;
    }
    if (dead[bus * 128 + addr])
        return false;
    wrong_now = read && wrong.times && (int)bus == wrong.bus && addr == wrong.addr;
    for (int c = 0; c < N_EXPANDER; c++)
        if (w_expanders[c].bus == bus && w_expanders[c].addr == addr) {
            if (wires.held((unsigned)c) && !no_reset[c])
                return false;                                   /* held in reset: no answer */
            if (in_command && reset_in_command[c])
                reset_in_command[c] = false, x[c].out = x[c].config = 0xffff, dropped = true;
            t->kind = K_EXPANDER, t->which = c;
        }
    for (int m = 0; m < N_MONITOR; m++)
        if (w_monitors[m].bus == bus && w_monitors[m].addr == addr)
            t->kind = K_MONITOR, t->which = m;
    for (int s = 0; s < 4; s++)
        if (w_supplies[s].bus == bus && w_supplies[s].addr == addr) {
            if (!conv[s].alive)
                return false;                                   /* its bus pins hang on its own supply */
            t->kind = K_CONVERTER, t->which = s;
        }
    if (t->kind == K_NONE)
        breach("an I2C address with no chip");
    if (read && again && (int)bus == mute_bus && addr == mute_addr && first == mute_reg)
        return false;
    t->dead_reg = (int)bus == mute_bus && addr == mute_addr;
    return t->kind != K_NONE;
}

bool chip_write(unsigned bus, uint8_t v, bool last)
{
    talk *t = &on[bus];
    if (t->dead_reg && t->pos == 0 && v == mute_reg)
        return false;
    switch (t->kind) {
    case K_EXPANDER: expander_put(t->which, t->pos, v); break;
    case K_MONITOR: monitor_put((unsigned)t->which, t, v); break;
    case K_CONVERTER: converter_put(t->which, t->pos, v); break;
    case K_SENSOR: sensor = v; break;
    default: return false;
    }
    if (t->pos == 0)
        t->w[0] = v;
    t->pos++;
    if (last && t->pos > 1 && unsaid && unsaid--)
        return false;                                           /* it arrived, and the answer did not */
    return true;
}

uint8_t chip_read(unsigned bus, bool last)
{
    talk *t = &on[bus];
    unsigned k = t->pos++;
    uint8_t v = t->kind == K_EXPANDER ? expander_get(t->which, k) : t->kind == K_MONITOR ? monitor_get((unsigned)t->which, k) :
        t->kind == K_CONVERTER ? converter_get(t->which, k) : t->kind == K_SENSOR ? (uint8_t)(sensor + k) : 0xff;
    if (wrong_now && k == wrong.byte)
        v ^= (uint8_t)wrong.bits, wrong.times--, wrong_now = false;
    if (last && bus < 2 && misreads && ++reads_done % misreads == 0)
        v ^= 0x04;
    return v;
}

void chip_stop(unsigned bus) { on[bus] = (talk){0}; }

/* ---- the ADCs (ADS131M08, SBAS950B). A reading is there every oversampling period of half the clock (8.3.7), and two of them are kept until they are fetched (8.5.1.9.1):
 * who comes late gets the old ones first. What comes when both places are full is lost here; the data sheet does not say which one is. */
static struct { uint16_t reg[0x40], answer; int kept; int32_t code[2][8]; bool new; uint64_t begun; unsigned long done; } adc[2];
static double adc_hz;
static int stale = -1;                                          /* one that has stopped converting */
static unsigned adc_torn;                                       /* frames still to come with one bit wrong */
static int32_t last_code[2][8];

static void adc_reset(int c)
{
    memset(&adc[c], 0, sizeof adc[c]);
    adc[c].reg[0] = 0x2800, adc[c].reg[1] = 0x0500, adc[c].answer = 0x05ff, adc[c].reg[2] = 0x0510, adc[c].reg[3] = 0xff0e;
    adc[c].begun = model_us();
}
static double hidden_gain(int i) { return 1 + 0.01 * ((i * 7) % 5 - 2); }     /* what calibration is for */

static int joined[2] = {-1, -1};
static double at_input(int k)                                   /* a wire drives an input hard; an open one follows what it is joined to */
{
    if (joined[0] >= 0 && (k == joined[0] || k == joined[1]))
        return fabs(vin[joined[0]]) > fabs(vin[joined[1]]) ? vin[joined[0]] : vin[joined[1]];
    return vin[k];
}

static double adc_period_us(int c) { return 1e6 * (128 << (adc[c].reg[3] >> 2 & 7)) / (adc_hz / 2); }
static void adc_follow(int c)
{
    if (adc_hz <= 0 || stale == c || dead[c])
        return;
    unsigned long n = (unsigned long)((double)(model_us() - adc[c].begun) / adc_period_us(c));
    for (; adc[c].done < n; adc[c].done++) {
        if (adc[c].kept == 2 && n - adc[c].done > 2)
            continue;
        if (adc[c].kept == 2)
            continue;
        int32_t *q = adc[c].code[adc[c].kept++];
        /* the first reading after a start is not settled yet (table 8-3: 8792 clocks, a period is 8192): it is somewhere between nothing and the voltage */
        double part = adc[c].done == 0 ? 0.9 : 1;
        for (int k = 0; k < 8; k++) {
            double v = (part * wires.input((unsigned)(8 * c + k)) * hidden_gain(c * 8 + k) + 0.0002) / 1.2 * 8388608;
            q[k] = (int32_t)fmax(-8388608, fmin(8388607, floor(v + 0.5)));
        }
    }
}

void adc_clock(double hz)
{
    if (hz != adc_hz) {
        adc_hz = hz;
        for (int c = 0; c < 2; c++)
            adc[c].begun = model_us(), adc[c].done = 0, adc[c].kept = 0;
    }
}

void adc_sync(double low_us, double clock_hz)
{
    double clocks = low_us * 1e-6 * clock_hz;
    if (clocks < 1)
        breach("a pulse on the converters' SYNC that is too short");
    for (int c = 0; c < 2; c++) {
        if (clocks >= 2048)
            adc_reset(c);
        else
            adc[c].begun = model_us(), adc[c].done = 0, adc[c].kept = 0;
    }
}

bool adc_ready_n(void)
{
    adc_follow(0);
    return dead[0] || !adc[0].kept;
}

void adc_select(unsigned c, uint8_t *r)
{
    adc_follow((int)c);
    memset(r, 0xff, 30);
    if (dead[c])
        return;
    memset(r, 0, 30);
    if (adc[c].kept)
        memcpy(last_code[c], adc[c].code[0], sizeof last_code[c]);
    adc[c].new = adc[c].kept > 0;
    uint16_t say = adc[c].answer;
    if (say == adc[c].reg[1])
        say = (uint16_t)((say & 0xff00) | (adc[c].new ? 0xff : 0));                     /* DRDY0 to 7: up while a reading is there that nobody has fetched */
    r[0] = (uint8_t)(say >> 8), r[1] = (uint8_t)say;
    for (int k = 0; k < 8; k++) {
        r[3 + 3 * k] = (uint8_t)(last_code[c][k] >> 16);
        r[4 + 3 * k] = (uint8_t)(last_code[c][k] >> 8);
        r[5 + 3 * k] = (uint8_t)last_code[c][k];
    }
    uint32_t sum = 0xffff;                                      /* the CRC as long division, a bit at a time: written apart from the firmware's */
    for (int b = 0; b < 27 * 8; b++) {
        unsigned bit = r[b / 8] >> (7 - b % 8) & 1, top = sum >> 15 & 1;
        sum = (sum << 1 & 0xffff) ^ (bit != top ? 0x1021 : 0);
    }
    r[27] = (uint8_t)(sum >> 8), r[28] = (uint8_t)sum;
    if (adc_torn)
        adc_torn--, r[4] ^= 0x20;
}

void adc_deselect(unsigned c, const uint8_t *out, unsigned bits)
{
    if (bits != 240)
        breach("an ADC frame that is not ten words");
    if (dead[c])
        return;
    if (adc[c].kept && adc[c].new) {
        adc[c].kept--;
        memcpy(adc[c].code[0], adc[c].code[1], sizeof adc[c].code[0]);
    }
    uint16_t cmd = (uint16_t)(out[0] << 8 | out[1]), a = cmd >> 7 & 0x3f;
    adc[c].answer = adc[c].reg[1];                              /* NULL: the status word */
    if ((cmd & 0xe000) == 0xa000)
        adc[c].answer = adc[c].reg[a];
    if ((cmd & 0xe000) == 0x6000) {
        adc[c].reg[a] = (uint16_t)(out[3] << 8 | out[4]);
        adc[c].answer = (uint16_t)(0x4000 | (cmd & 0x1fff));
    }
    adc[c].reg[1] = (uint16_t)((adc[c].reg[1] & ~0x0700) | (adc[c].reg[2] & 0x0700));
}

/* ---- the slow voltages */
double model_channel(unsigned mux, unsigned ch)
{
    unsigned which = w_channel[mux * 16 + ch];
    model_physics();
    if (which < 32 && which % 4 == 0)
        return dplus[which / 4];
    if (which < 32 && which % 4 == 1)
        return dminus[which / 4];
    if (which < 32) {
        static const double pull[3] = {34e3, 13.7e3, 3.4e3};
        unsigned p = which / 4 - 4, w = which % 4 - 2;
        double g = 0;
        for (int k = 0; k < 3; k++)
            if (line(w_cc[p][w][k]))
                g += 1 / pull[k];
        double rd = cc_rd[p][w] > 0 ? cc_rd[p][w] : 1e8, down = 1 / 100e3 + 1 / (2200 + rd);        /* 100k to ground behind the 2k2 */
        return 3.3 * g / (g + down) * rd / (rd + 2200);
    }
    if (which < 36) {
        double t = temp_c[which - 32], r = 10e3 * exp(3380 * (1 / (t + 273.15) - 1 / 298.15));
        return t > 900 ? 3.3 : 3.3 * r / (r + 10e3);
    }
    return which == 36 ? 5.10 / 2 : which == 37 ? 3.328 / 2 : 0;
}

/* ---- wires, lights */
static unsigned probe_starts[2], probe_boots[2];
void model_alloff(bool low) { ctl_low = low; model_physics(); if (low) alloff_v = 0; }
bool model_host(void) { return host; }
void model_probe(unsigned n, bool run_low, bool boot_low)
{
    static bool was[2];
    if (was[n] && !run_low)
        boot_low ? probe_boots[n]++ : probe_starts[n]++;
    was[n] = run_low;
}
static uint32_t lights[N_LED];
void model_lights(const uint32_t *grb, unsigned n) { memcpy(lights, grb, (n < N_LED ? n : N_LED) * sizeof *grb); }

void model_light(unsigned k, uint32_t grb) { if (k < N_LED) lights[k] = grb; }
double model_outlet(unsigned o) { return out_v[o]; }
double model_bench(char what, unsigned n, unsigned which)
{
    switch (what) {
    case 'D': return which ? dminus[n] : dplus[n];
    case 'C': return cc_rd[n][which];
    case 'T': return temp_c[n] > 900 ? 1e9 : 10e3 * exp(3380 * (1 / (temp_c[n] + 273.15) - 1 / 298.15));
    case 'V': return at_input((int)n);
    case 'S': return v_in;
    }
    return 0;
}

void model_start(void)
{
    for (int c = 0; c < N_EXPANDER; c++)
        x[c].out = x[c].config = 0xffff;
    for (int s = 0; s < 4; s++)
        converter_reset(s);
    for (unsigned m = 0; m < N_MONITOR; m++)
        mon[m].config = 0x4127, convert_anew(m);                /* the chip's power-up value */
    adc_reset(0);
    adc_reset(1);
}

/* ---- the side channel */
static const char help[] =
    "load USB3 OHMS [AMPS]   what is connected: a resistor (0: none) and a constant current\n"
    "back USB3 VOLTS         a board that puts a voltage on the outlet\n"
    "starts USB5 UF V/MS MS  a board that charges so much behind its own switch, so fast, so long after it has power; 0: none\n"
    "starts together         all of them again, at the same moment\n"
    "vin N VOLTS             a voltage input\n"
    "bridge N M              two voltage inputs joined by solder\n"
    "cc N A|B OHMS           what a USB-C port's CC wire finds, 0: nothing\n"
    "data N DP DM            levels on a port's data wires\n"
    "temp N CELSIUS          thermistor 1 to 4; 999: broken off\n"
    "supply VOLTS            the 12 V input\n"
    "bounce N                the button goes down and up N times, 2 ms each\n"
    "button down|up; press   the all-off button; press: too short for the firmware to see; press MS: later, for 5 ms; press status: while a converter next answers for its status; press flash: while the next write to the flash goes on\n"
    "host on|off; host off MS: the cable is pulled then; qwiic on|off; flash broken|good; uart damage: characters lost or damaged on the debug UART\n"
    "dead A|B ADDR|ok        a chip on a bus that stops answering; dead ADC 1|2\n"
    "deaf A|B ADDR N TIMES   from its Nth transfer on, that chip misses so many\n"
    "drop N                  expander N loses its registers\n"
    "glitch N; misread N     the next N transfers on a bus are refused; every Nth read has a wrong bit, 0: none\n"
    "unsaid N                the next N writes arrive, and are reported as failed\n"
    "wrong A|B ADDR BYTE BITS TIMES   these bits of this byte of a chip's next answers are wrong\n"
    "stale N|ok              ADC N has no new readings, and says so\n"
    "mute A|B ADDR REG|ok    a chip that does not answer for this register\n"
    "dropat N                expander N is reset just before the next write to its direction register\n"
    "dropin N                expander N is reset when the next command first speaks to it\n"
    "nolock N|ok             the comparator of port N's lock does not work\n"
    "keeplock N              the comparator of port N's lock remembers a high supply while the port is off (a good one may)\n"
    "stucklock N             it never closes again once it has opened\n"
    "noreset N|ok            the all-off wire does not reach expander N\n"
    "torn N; adcreset N      the next N frames of the ADCs have a wrong bit; ADC N starts again by itself\n"
    "forget A|B ADDR         a monitor loses its registers\n"
    "skip MS; restart        time passes; the controller starts again and the board does not\n"
    "state\n";

static void name_of(unsigned o, char *s) { sprintf(s, "%s%u", o < 8 ? "USB" : o < SUP1 ? "OUT" : "SUP", (o < SUP1 ? o % 8 : o - SUP1) + 1); }

static bool outlet_of(const char *s, unsigned *o)
{
    char n[8];
    for (*o = 0; *o < N_OUTLET; ++*o) {
        name_of(*o, n);
        if (!strcmp(n, s))
            return true;
    }
    return false;
}

const char *model_help(void) { return help; }

bool model_side(char *s)
{
    char c[16] = "", a[16] = "";
    double v = 0, u = 0, w = 0;
    unsigned o;
    int n, m2;
    if (!model_says)
        model_says = stdout;
    sscanf(s, "%15s %15s", c, a);
    if (!strcmp(c, "help"))
        fprintf(model_says, "%s", help);
    else if (!strcmp(c, "load") && outlet_of(a, &o) && sscanf(s, "%*s %*s %lf %lf", &v, &u) >= 1)
        load[o].ohms = v, load[o].amps = u;
    else if (!strcmp(c, "starts") && !strcmp(a, "together"))
        for (o = 0; o < SUP1; o++)
            starts[o].v = starts[o].waited = 0;
    else if (!strcmp(c, "starts") && outlet_of(a, &o) && o < SUP1 && sscanf(s, "%*s %*s %lf %lf %lf", &v, &u, &w) == 3)
        starts[o].farad = v * 1e-6, starts[o].slew = u * 1e3, starts[o].wait = w * 1e-3, starts[o].v = starts[o].waited = 0;
    else if (!strcmp(c, "back") && outlet_of(a, &o) && sscanf(s, "%*s %*s %lf", &v) == 1)
        load[o].back = v;
    else if (!strcmp(c, "bridge") && sscanf(s, "%*s %d %d", &n, &m2) == 2 && n >= 1 && n <= 16 && m2 >= 1 && m2 <= 16)
        joined[0] = n - 1, joined[1] = m2 - 1;
    else if (!strcmp(c, "vin") && sscanf(s, "%*s %d %lf", &n, &v) == 2 && n >= 1 && n <= 16)
        vin[n - 1] = v;
    else if (!strcmp(c, "cc") && sscanf(s, "%*s %d %15s %lf", &n, a, &v) == 3 && n >= 5 && n <= 8)
        cc_rd[n - 5][*a == 'B'] = v;
    else if (!strcmp(c, "data") && sscanf(s, "%*s %d %lf %lf", &n, &v, &u) == 3 && n >= 1 && n <= 8)
        dplus[n - 1] = v, dminus[n - 1] = u;
    else if (!strcmp(c, "temp") && sscanf(s, "%*s %d %lf", &n, &v) == 2 && n >= 1 && n <= 4)
        temp_c[n - 1] = v;
    else if (!strcmp(c, "supply") && sscanf(s, "%*s %lf", &v) == 1)
        v_in = v;
    else if (!strcmp(c, "bounce") && sscanf(s, "%*s %d", &n) == 1)
        for (; n > 0; n--) {
            for (int k = 0; k < 20; k++) {
                button = k < 10;
                front_run(200, true);
            }
        }
    else if (!strcmp(c, "button"))
        button = !strcmp(a, "down");
    else if (!strcmp(c, "host") && sscanf(s, "%*s off %lf", &v) == 1)
        gone_at = model_us() + (uint64_t)(v * 1000);
    else if (!strcmp(c, "host"))
        front_host(host = !strcmp(a, "on"));
    else if (!strcmp(c, "qwiic"))
        qwiic_there = !strcmp(a, "on");
    else if (!strcmp(c, "flash"))
        flash_broken = !strcmp(a, "broken");
    else if (!strcmp(s, "dead ok"))
        memset(dead, 0, sizeof dead);
    else if (!strcmp(c, "deaf") && sscanf(s, "%*s %*s %i %d %d", &n, &deaf_after, &deaf_times) == 3 && n >= 0 && n < 128)
        deaf_at = (*a == 'B') * 128 + n;
    else if (!strcmp(c, "dead") && sscanf(s, "%*s %*s %i", &n) == 1 && n >= 0 && n < 128)
        dead[(*a == 'B') * 128 + (!strcmp(a, "ADC") ? n - 1 : n)] = true;
    else if (!strcmp(c, "forget") && sscanf(s, "%*s %*s %i", &n) == 1) {
        for (unsigned m = 0; m < N_MONITOR; m++)
            if (w_monitors[m].bus == (*a == 'B') && w_monitors[m].addr == n)
                mon[m].config = 0x4127, mon[m].mask = mon[m].limit = 0, mon[m].alarm = false, convert_anew(m);
    } else if (!strcmp(c, "drop") && sscanf(s, "%*s %d", &n) == 1 && n >= 1 && n <= N_EXPANDER)
        x[n - 1].out = x[n - 1].config = 0xffff, dropped = true;
    else if (!strcmp(s, "noreset ok"))
        memset(no_reset, 0, sizeof no_reset);
    else if (!strcmp(c, "noreset") && sscanf(s, "%*s %d", &n) == 1 && n >= 1 && n <= N_EXPANDER)
        no_reset[n - 1] = true;
    else if (!strcmp(c, "glitch") && sscanf(s, "%*s %d", &n) == 1 && n >= 0)
        glitches = (unsigned)n;
    else if (!strcmp(c, "unsaid") && sscanf(s, "%*s %d", &n) == 1 && n >= 0)
        unsaid = (unsigned)n;
    else if (!strcmp(c, "wrong") && sscanf(s, "%*s %*s %i %u %i %u", &wrong.addr, &wrong.byte, (int *)&wrong.bits, &wrong.times) == 4)
        wrong.bus = *a == 'B';
    else if (!strcmp(s, "mute ok"))
        mute_bus = -1;
    else if (!strcmp(c, "mute") && sscanf(s, "%*s %*s %i %i", &mute_addr, &mute_reg) == 2)
        mute_bus = *a == 'B';
    else if (!strcmp(c, "dropat") && sscanf(s, "%*s %d", &n) == 1 && n >= 1 && n <= N_EXPANDER)
        reset_at_config[n - 1] = true;
    else if (!strcmp(c, "dropin") && sscanf(s, "%*s %d", &n) == 1 && n >= 1 && n <= N_EXPANDER)
        reset_in_command[n - 1] = true;
    else if (!strcmp(s, "nolock ok"))
        memset(no_lock, 0, sizeof no_lock);
    else if (!strcmp(c, "nolock") && sscanf(s, "%*s %d", &n) == 1 && n >= 5 && n <= 8)
        no_lock[n - 5] = true;
    else if (!strcmp(c, "keeplock") && sscanf(s, "%*s %d", &n) == 1 && n >= 5 && n <= 8)
        keeps_lock[n - 5] = true;
    else if (!strcmp(c, "stucklock") && sscanf(s, "%*s %d", &n) == 1 && n >= 5 && n <= 8)
        keeps_lock[n - 5] = stuck_lock[n - 5] = true;
    else if (!strcmp(s, "stale ok"))
        stale = -1;
    else if (!strcmp(c, "stale") && sscanf(s, "%*s %d", &n) == 1 && n >= 1 && n <= 2)
        stale = n - 1;
    else if (!strcmp(c, "misread") && sscanf(s, "%*s %d", &n) == 1 && n >= 0)
        misreads = (unsigned)n;
    else if (!strcmp(c, "torn") && sscanf(s, "%*s %d", &n) == 1 && n >= 0)
        adc_torn = (unsigned)n;
    else if (!strcmp(c, "adcreset") && sscanf(s, "%*s %d", &n) == 1 && n >= 1 && n <= 2)
        adc_reset(n - 1);
    else if (!strcmp(s, "press flash"))
        press_in_flash = true;
    else if (!strcmp(s, "press status"))
        press_in_status = true;
    else if (!strcmp(c, "wire") && sscanf(s, "%*s %lf", &v) == 1)
        alloff_s = v * 1e-3;                            /* ms: a slower all-off wire than this board's */
    else if (!strcmp(c, "press") && sscanf(s, "%*s %lf", &v) == 1)
        press_at = model_us() + (uint64_t)(v * 1000);
    else if (!strcmp(c, "press")) {                     /* down and up again before the firmware has looked */
        button = true;
        front_run(300, false);
        button = false;
    } else if (!strcmp(c, "skip") && sscanf(s, "%*s %lf", &v) == 1)
        front_run((uint32_t)(v * 1000), true);
    else if (!strcmp(c, "restart"))
        front_restart();
    else if (!strcmp(c, "state")) {
        model_physics();
        fprintf(model_says, "{\"breaches\": %u, \"what\": \"%s\", \"resets\": %lu, \"outlets\": {", n_breach, breaches, resets);
        for (o = 0; o < N_OUTLET; o++) {
            char name[8];
            name_of(o, name);
            fprintf(model_says, "%s\"%s\": [%.3f, %.4f]", o ? ", " : "", name, out_v[o], out_i[o]);
        }
        fprintf(model_says, "}, \"fed\": {");
        for (o = 0; o < N_OUTLET; o++) {
            char name[8];
            name_of(o, name);
            bool is = o < SUP1 ? fuse[o].v > 0.3 || (o >= 4 && o < 8 && fuse[16 + o].v > 0.3) : conv[o - SUP1].alive && conv[o - SUP1].r[6] & 0x80;
            fprintf(model_says, "%s\"%s\": %d", o ? ", " : "", name, is);
        }
        fprintf(model_says, "}, \"converting\": [");
        for (n = 0; n < 4; n++)
            fprintf(model_says, "%s%d", n ? ", " : "", conv[n].alive && conv[n].r[6] & 0x80 ? 1 : 0);
        fprintf(model_says, "], \"unlocked\": [%d, %d, %d, %d]", line(w_unlock[0]), line(w_unlock[1]), line(w_unlock[2]), line(w_unlock[3]));
        fprintf(model_says, ", \"adc\": [%u, %u], \"flash_writes\": %u", adc[0].reg[3], adc[1].reg[3], flash_writes);
        fprintf(model_says, ", \"data\": [");
        for (n = 0; n < 8; n++)
            fprintf(model_says, "%s%d", n ? ", " : "", wires.apart((unsigned)n) ? 0 : line(w_swap[n]) ? 2 : 1);
        fprintf(model_says, "], \"contacts\": [%d, %d, %d, %d, %d, %d, %d, %d]", wires.closed(0), wires.closed(1), wires.closed(2), wires.closed(3), wires.closed(4), wires.closed(5), wires.closed(6), wires.closed(7));
        fprintf(model_says, ", \"probes\": [[%u, %u], [%u, %u]], \"hubs\": [%d, %d], \"strapped\": [%u, %u], \"lights\": [", probe_starts[0], probe_boots[0], probe_starts[1], probe_boots[1], line(W_HUBA_RST_N), line(W_HUBC_RST_N),
                hub_strapped[0], hub_strapped[1]);
        for (n = 0; n < N_LED; n++)
            fprintf(model_says, "%s%u", n ? ", " : "", (unsigned)lights[n]);
        fprintf(model_says, "]}");
    } else
        return front_side(s);
    return true;
}
