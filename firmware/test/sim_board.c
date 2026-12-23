/* sim_board.c: hal.h on a PC. The chips at the ends of the controller's wires, from their data sheets and not from the firmware:
 * five expanders, 22 monitors with their alarms, 20 electronic fuses, four converters, two ADCs, two multiplexers, and a board on
 * every connector that draws what it is told to.
 *
 *     benchpower-sim          the first line names a pseudo-terminal: the board's serial port. Commands on standard input
 *                             change what is connected and what is broken: `help`
 *
 * It counts what must never happen (breaches), and every test ends by asking for the count. */
#define _GNU_SOURCE
#include <fcntl.h>
#include <math.h>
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
#include "board_pins.h"
#include "board_tables.h"
#include "commands.h"
#include "hal.h"
#include "outlet.h"
#include "sim_wiring.h"

/* ---- time: the PC's, plus what a test skips */
static uint64_t skipped;
uint64_t hal_us(void)
{
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (uint64_t)t.tv_sec * 1000000 + (uint64_t)t.tv_nsec / 1000 + skipped;
}
static void physics(void);
void hal_delay_us(uint32_t us)
{
    for (uint32_t k = 0; k < us; k += 100) {            /* simulated time only: nothing waits */
        skipped += us - k < 100 ? us - k : 100;
        physics();
    }
}

/* ---- what is on the bench */
static struct { double ohms, amps, back; } load[N_OUTLET];      /* a resistor and a constant current; back: a voltage that a board puts on the outlet */
static double vin[16], cc_rd[4][2], dplus[8], dminus[8], temp_c[4] = {35, 35, 35, 25}, v_in = 12.0;
static bool button, host = true, dead[128 * 2], qwiic_there = true;
static char breaches[2000];
static unsigned n_breach;
static unsigned long resets;
static uint64_t press_at;           /* a finger that comes while a command waits */

static void breach(const char *what)
{
    n_breach++;
    if (strlen(breaches) + strlen(what) + 4 < sizeof breaches && !strstr(breaches, what))
        strcat(strcat(breaches, *breaches ? "; " : ""), what);
}

/* ---- the chips' registers */
static struct { uint16_t out, config, pol; } x[N_EXPANDER];
static bool in_command, no_reset[N_EXPANDER], reset_at_config[N_EXPANDER], reset_in_command[N_EXPANDER], no_lock[4];
static int mute_bus = -1, mute_addr, mute_reg;
static struct { uint16_t config, mask, limit; bool alarm; double v, i; uint64_t next; } mon[N_MONITOR];
static struct { uint8_t r[8]; bool alive; double v; } conv[4];
static struct { bool open; double v; uint64_t over, hot; } fuse[24];         /* 0 to 15 as the outlets; 20 to 23: a port's second fuse */
static bool pin_low[48], dropped, fell;
static double jack_v[N_OUTLET];         /* the capacitors behind each fuse */

static bool alloff_low(void) { return button || pin_low[PIN_ALLOFF_N] || mon[MON_IN].alarm || mon[MON_5V].alarm; }

/* an expander's line as the board sees it: driven, or what its resistor does */
static bool line(unsigned l)
{
    unsigned c = l / 16, bit = 1u << l % 16;
    if (!(x[c].config & bit))
        return x[c].out & bit;
    return w_pulled_up[l];
}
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

static double drawn(unsigned o, double v)
{
    double i = v > 0.05 ? load[o].amps * fmin(1, v / 0.5) : 0;
    return i + (load[o].ohms > 0 ? v / load[o].ohms : 0);
}

/* One electronic fuse, TPS259474L (SLVSFC9C 7.3.5): rises at 0.43 V/ms. Over its limit it is a circuit breaker with a timer, and stays open. At twice the
 * limit it opens at once, for 30 us, and then conducts again AT its limit: that is not latched until it gets too hot (47 W: about 5 ms, est) or its monitor
 * has seen the current. */
static void run_fuse(int f, bool enabled, double from, double limit, double lockout, unsigned o, double dt)
{
    if (!enabled) {
        fuse[f].open = false;
        fuse[f].v = 0;
        fuse[f].over = fuse[f].hot = 0;
        return;
    }
    if (from > lockout || from < 2.7 || fuse[f].open)
        fuse[f].v = 0;
    else
        fuse[f].v = fmin(from, fuse[f].v + 430 * dt);
    double i = drawn(o, fuse[f].v);
    if (i > 2 * limit) {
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

static void convert(unsigned m, double v, double i, uint64_t now)
{
    if (mon[m].config == 0 || now < mon[m].next)
        return;
    mon[m].next = now + 472;
    mon[m].v = v;
    mon[m].i = i;
    double code = i * w_monitors[m].shunt_10uohm * 1e-5 / 2.5e-6;
    if (mon[m].mask & 0x8000 && code > mon[m].limit)
        mon[m].alarm = true;
    else if (!(mon[m].mask & 1))
        mon[m].alarm = false;
}

static double out_v[N_OUTLET], out_i[N_OUTLET], rail_i, input_i;

static void physics(void)
{
    static uint64_t then;
    static bool was_low = true, was_fed[4];
    uint64_t now = hal_us();
    if (now - then < 100 && then)
        return;
    double dt = then ? fmin(0.0005, (double)(now - then) * 1e-6) : 0.0001;
    if (then && now - then > 20000)
        then = now - 20000;                             /* 20 ms at the most are followed step by step */
    do {
        then = then ? then + (uint64_t)(dt * 1e6) : now;
        if (press_at && then >= press_at) {
            button = then < press_at + 5000;
            press_at = button ? press_at : 0;
        }
        bool low = alloff_low();
        if (low)
            for (int c = 0; c < N_EXPANDER; c++)
                if (!no_reset[c])
                    x[c].out = x[c].config = 0xffff, x[c].pol = 0, dropped = false;
        if (low && !was_low)
            resets++, fell = true;
        was_low = low;
        rail_i = 0;
        input_i = 0.5;
        for (int s = 0; s < 4; s++) {
            unsigned o = SUP1 + (unsigned)s;
            bool en = line(w_enable[o]) && !mon[o].alarm;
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
            convert(o, out_v[o], out_i[o], then);
        }
        for (unsigned o = 0; o < SUP1; o++) {
            bool c = o >= 4 && o < 8, en = line(w_enable[o]) && !mon[o].alarm;
            double v;
            run_fuse((int)o, en, o < 8 ? 5.10 : v_in, o >= 8 ? FUSE_12V : c ? FUSE_USBC : FUSE_USBA, o < 8 ? 5.69 : 99, o, dt);
            v = fuse[o].v;
            if (c) {
                int s = (int)o - 4;
                bool unlocked = line(w_unlock[o - 4]);
                run_fuse(20 + s, line(w_psv[o - 4]) && !mon[o].alarm, conv[s].v, FUSE_SUP, unlocked || no_lock[s] ? 99 : 5.69, o, dt);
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
            convert(o, out_v[o], out_i[o], then);
        }
        input_i += rail_i * 5.10 / 0.92 / v_in;
        convert(MON_5V, 5.10, rail_i, then);
        convert(MON_IN, v_in, input_i, then);
        for (unsigned l = 0; l < 24; l++)
            if (driven_low(w_cc[l / 6][l / 3 % 2][l % 3]))
                breach("a CC pull-up driven low");
        if (out_v[0] < 0)
            breach("impossible");
        for (unsigned o = 0; o < 8; o++)
            if (!dropped && !line(w_data[o]) && !line(w_enable[o]) && !(o >= 4 && line(w_psv[o - 4])))
                breach("data connected to a port that is off");
        dt = fmin(0.0005, (double)(now - then) * 1e-6);
    } while (now > then + 20);
}

/* ---- I2C */

static bool expander_io(int c, const uint8_t *w, size_t nw, uint8_t *r, size_t nr)
{
    static uint8_t at[N_EXPANDER];
    if (alloff_low() && !no_reset[c])
        return !nr && !nw;                              /* held in reset: no answer */
    if (in_command && reset_in_command[c])
        reset_in_command[c] = false, x[c].out = x[c].config = 0xffff, dropped = true;
    if (nw)
        at[c] = w[0];
    if (nw && w[0] > 7)
        breach("an expander register that is not one");
    uint16_t *reg[4] = {0, &x[c].out, &x[c].pol, &x[c].config};
    for (size_t k = 1; k < nw; k++) {
        unsigned a = (at[c] & 6u) | ((at[c] + k - 1) & 1);
        if (k == 1 && a / 2 == 3 && reset_at_config[c]) {       /* it lost its supply for a moment, just before this write */
            reset_at_config[c] = false;
            x[c].out = x[c].config = 0xffff;
            dropped = true;
        }
        if (a < 2)
            continue;
        uint16_t *p = reg[a / 2];
        *p = a & 1 ? (uint16_t)((*p & 0x00ff) | w[k] << 8) : (uint16_t)((*p & 0xff00) | w[k]);
    }
    uint16_t in = 0;
    for (unsigned b = 0; b < 16; b++)
        in |= (uint16_t)(line((unsigned)c * 16 + b) << b);
    for (size_t k = 0; k < nr; k++) {
        unsigned a = (at[c] & 6u) | ((at[c] + k) & 1);
        uint16_t v = a < 2 ? in : *reg[a / 2];
        r[k] = (uint8_t)(a & 1 ? v >> 8 : v);
    }
    return true;
}

static bool on_line(unsigned m)
{
    if (m >= N_OUTLET)
        return false;
    return line(w_enable[m]) || (m >= 4 && m < 8 && line(w_psv[m - 4]));
}

static bool monitor_io(unsigned m, const uint8_t *w, size_t nw, uint8_t *r, size_t nr)
{
    static uint8_t at[N_MONITOR];
    if (nw)
        at[m] = w[0];
    if (nw == 3) {
        uint16_t v = (uint16_t)(w[1] << 8 | w[2]);
        if (w[0] == 0) {
            if (mon[m].alarm && on_line(m))
                breach("an alarm cleared while its outlet's line is high: it comes on again");
            mon[m].config = v;
            mon[m].alarm = false;
        } else if (w[0] == 6)
            mon[m].mask = v;
        else if (w[0] == 7)
            mon[m].limit = v;
        else
            breach("a write to a monitor register that is read-only");
    }
    if (nr == 2) {
        double c = mon[m].i * w_monitors[m].shunt_10uohm * 1e-5 / 2.5e-6;
        uint16_t v = 0;
        switch (at[m]) {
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
        r[0] = (uint8_t)(v >> 8);
        r[1] = (uint8_t)v;
    }
    return true;
}

static bool converter_io(int s, const uint8_t *w, size_t nw, uint8_t *r, size_t nr)
{
    static uint8_t at[4];
    if (!conv[s].alive)
        return false;
    if (nw)
        at[s] = w[0];
    double before = converter_set(s);
    for (size_t k = 1; k < nw; k++) {
        unsigned a = at[s] + (unsigned)k - 1;
        if (a > 6)
            breach("a converter register that is not writable");
        else {
            if (a == 4 && conv[s].r[6] & 0x80 && w[k] != conv[s].r[4])
                breach("a converter's range changed while it is on");
            if (a == 6 && w[k] & 0x80 && !(conv[s].r[6] & 0x80) && conv[s].r[5] & 0x40)
                breach("a converter switched on with its over-current flag unmasked (7.6.5)");
            conv[s].r[a] = w[k];
        }
    }
    double after = converter_set(s);
    if (conv[s].r[6] & 0x80 && after != before && after > 21)
        breach("a converter above 21 V");
    for (size_t k = 0; k < nr; k++) {
        unsigned a = at[s] + (unsigned)k;
        r[k] = a < 8 ? conv[s].r[a] : 0xff;
        if (a == 7)
            conv[s].r[7] = 0x03;
    }
    return true;
}

static bool i2c(unsigned bus, uint8_t addr, const uint8_t *w, size_t nw, uint8_t *r, size_t nr);
static unsigned glitches, misreads, reads_done, unsaid;
static struct { int bus, addr; unsigned byte, bits, times; } wrong;
bool hal_i2c(unsigned bus, uint8_t addr, const uint8_t *w, size_t nw, uint8_t *r, size_t nr)
{
    skipped += 25 * (nw + nr + 2);                      /* 400 kHz */
    physics();
    if (glitches && glitches--)
        return false;
    bool ok = i2c(bus, addr, w, nw, r, nr);
    if (ok && nr > wrong.byte && wrong.times && (int)bus == wrong.bus && addr == wrong.addr)
        r[wrong.byte] ^= (uint8_t)wrong.bits, wrong.times--;
    if (ok && nw > 1 && unsaid && unsaid--)
        return false;                                   /* it arrived, and the answer did not */
    if (ok && nr && misreads && ++reads_done % misreads == 0)
        r[nr - 1] ^= 0x04;
    return ok;
}

static bool i2c(unsigned bus, uint8_t addr, const uint8_t *w, size_t nw, uint8_t *r, size_t nr)
{
    if (bus >= BUS_QW1) {                               /* a sensor on Qwiic 1 that answers with what was last written to it */
        static uint8_t mem = 0x5a;
        if (!line(w_qwiic[bus - BUS_QW1]) || !qwiic_there || bus != BUS_QW1 || addr != 0x44)
            return false;
        if (nw)
            mem = w[nw - 1];
        for (size_t k = 0; k < nr; k++)
            r[k] = (uint8_t)(mem + k);
        return true;
    }
    if (dead[bus * 128 + addr])
        return false;
    if ((int)bus == mute_bus && addr == mute_addr && nw && w[0] == mute_reg)
        return false;
    for (int c = 0; c < N_EXPANDER; c++)
        if (w_expanders[c].bus == bus && w_expanders[c].addr == addr)
            return expander_io(c, w, nw, r, nr);
    for (unsigned m = 0; m < N_MONITOR; m++)
        if (w_monitors[m].bus == bus && w_monitors[m].addr == addr)
            return monitor_io(m, w, nw, r, nr);
    for (int s = 0; s < 4; s++)
        if (w_supplies[s].bus == bus && w_supplies[s].addr == addr)
            return converter_io(s, w, nw, r, nr);
    breach("an I2C address with no chip");
    return false;
}

/* ---- the ADCs */
static struct { uint16_t reg[0x40], answer; } adc[2];
static uint64_t adc_ready;
static void adc_reset(int c) { memset(&adc[c], 0, sizeof adc[c]); adc[c].reg[0] = 0x2800; adc[c].reg[1] = adc[c].answer = 0x05ff; adc[c].reg[2] = 0x0510; adc[c].reg[3] = 0xff0e; }
static int stale = -1;                                  /* one that has stopped converting */
static unsigned adc_torn;                               /* frames still to come with one bit wrong */

void hal_adc_sync(uint32_t low_us)
{
    if (low_us >= 256) {
        adc_reset(0);
        adc_reset(1);
    }
    hal_delay_us(low_us);
    adc_ready = hal_us() + 3072;
}
static double hidden_gain(int i) { return 1 + 0.01 * ((i * 7) % 5 - 2); }     /* what calibration is for */

static int joined[2] = {-1, -1};
static double at_input(int k)                           /* a wire drives an input hard; an open one follows what it is joined to */
{
    if (joined[0] >= 0 && (k == joined[0] || k == joined[1]))
        return fabs(vin[joined[0]]) > fabs(vin[joined[1]]) ? vin[joined[0]] : vin[joined[1]];
    return vin[k];
}

void hal_adc_spi(unsigned c, const uint8_t *out, uint8_t *in, size_t n)
{
    uint8_t r[30] = {(uint8_t)(adc[c].answer >> 8), (uint8_t)adc[c].answer};
    if (dead[c])
        memset(r, 0xff, sizeof r);
    if (n != 30)
        breach("an ADC frame that is not ten words");
    for (int k = 0; !dead[c] && k < 8; k++) {
        double v = (at_input(8 * (int)c + k) / INPUT_GAIN * hidden_gain((int)c * 8 + k) + 0.0002) / 1.2 * 8388608;
        int32_t code = (int32_t)fmax(-8388608, fmin(8388607, floor(v + 0.5)));
        r[3 + 3 * k] = (uint8_t)(code >> 16);
        r[4 + 3 * k] = (uint8_t)(code >> 8);
        r[5 + 3 * k] = (uint8_t)code;
    }
    uint16_t cmd = (uint16_t)(out[0] << 8 | out[1]), a = cmd >> 7 & 0x3f;
    adc[c].answer = adc[c].reg[1];
    adc[c].reg[1] = (uint16_t)((adc[c].reg[1] & 0xff00) | (stale == (int)c ? 0 : 0xff));      /* DRDY0 to 7 */
    if ((cmd & 0xe000) == 0)                            /* NULL: the status word as it is now stands in the next answer; a bit is up while its reading is new */
        adc[c].answer = adc[c].reg[1];
    if ((cmd & 0xe000) == 0xa000)
        adc[c].answer = adc[c].reg[a];
    if ((cmd & 0xe000) == 0x6000) {
        adc[c].reg[a] = (uint16_t)(out[3] << 8 | out[4]);
        adc[c].answer = (uint16_t)(0x4000 | (cmd & 0x1fff));
    }
    adc[c].reg[1] = (uint16_t)((adc[c].reg[1] & ~0x0700) | (adc[c].reg[2] & 0x0700));
    uint32_t sum = 0xffff;                              /* the CRC as long division, a bit at a time: written apart from the firmware's */
    for (int b = 0; b < 27 * 8; b++) {
        unsigned bit = r[b / 8] >> (7 - b % 8) & 1, top = sum >> 15 & 1;
        sum = (sum << 1 & 0xffff) ^ (bit != top ? 0x1021 : 0);
    }
    if (!dead[c])
        r[27] = (uint8_t)(sum >> 8), r[28] = (uint8_t)sum;
    if (adc_torn)
        adc_torn--, r[4] ^= 0x20;
    memcpy(in, r, n);
    adc_ready += 1024;
}

unsigned hal_analog(unsigned mux, unsigned ch)
{
    unsigned which = w_channel[mux * 16 + ch];
    double v = 0;
    physics();
    if (which < 32 && which % 4 == 0)
        v = dplus[which / 4];
    else if (which < 32 && which % 4 == 1)
        v = dminus[which / 4];
    else if (which < 32) {
        static const double pull[3] = {34e3, 13.7e3, 3.4e3};
        unsigned p = which / 4 - 4, w = which % 4 - 2;
        double g = 0;
        for (int k = 0; k < 3; k++)
            if (line(w_cc[p][w][k]))
                g += 1 / pull[k];
        double rp = g > 0 ? 1 / g + 2200 : 1e9, rd = cc_rd[p][w] > 0 ? cc_rd[p][w] : 1e8;
        v = 3.3 * rd / (rd + rp);
    } else if (which < 36) {
        double t = temp_c[which - 32], r = 10e3 * exp(3380 * (1 / (t + 273.15) - 1 / 298.15));
        v = t > 900 ? 3.3 : 3.3 * r / (r + 10e3);
    } else if (which == 36)
        v = 5.10 / 2;
    else if (which == 37)
        v = 3.328 / 2;
    return (unsigned)fmax(0, fmin(4095, v / 3.3 * 4096));
}

/* ---- pins, lights, flash, host */
static unsigned probe_starts[2], probe_boots[2];
void hal_pull_low(unsigned pin, bool low)
{
    if (pin != PIN_ALLOFF_N && pin != PIN_PRB1_RUN && pin != PIN_PRB2_RUN && pin != PIN_PRB_BOOT_N)
        breach("a pin pulled low that is not open drain");
    if (pin_low[pin] && !low && (pin == PIN_PRB1_RUN || pin == PIN_PRB2_RUN))
        pin_low[PIN_PRB_BOOT_N] ? probe_boots[pin == PIN_PRB2_RUN]++ : probe_starts[pin == PIN_PRB2_RUN]++;
    pin_low[pin] = low;
    physics();
}
bool hal_fell(unsigned pin)
{
    physics();
    if (pin != PIN_ALLOFF_N)
        breach("an edge asked for of another pin");
    bool was = fell;
    fell = false;
    return was;
}
bool hal_get(unsigned pin)
{
    physics();
    if (pin == PIN_ALLOFF_N)
        return !alloff_low();
    if (pin == PIN_HOST_PRESENT)
        return host;
    if (pin == PIN_ADC_DRDY_N)
        return stale == 0 || hal_us() < adc_ready;
    breach("a pin read that is not an input");
    return false;
}
static uint32_t lights[N_LED];
void hal_leds(const uint32_t *grb, unsigned n) { memcpy(lights, grb, n * sizeof *grb); }
static uint8_t page[256];
static bool flash_broken;
bool hal_keep(const void *d, size_t n) { if (!flash_broken) memcpy(page, d, n); return true; }
void hal_kept(void *d, size_t n) { memcpy(d, page, n); }
void hal_poll(void) { hal_delay_us(50); }
static int tty = -1;
void hal_write(const char *s, size_t n)
{
    while (n) {
        ssize_t k = write(tty, s, n);
        if (k > 0)
            s += k, n -= (size_t)k;
        else
            usleep(500);
    }
}
bool hal_host(void) { return host; }
const char *hal_serial(void) { return "SIM0000000000001"; }
void hal_bootloader(void) { printf("{\"bootloader\": true}\n"); exit(0); }

/* ---- standard input */
static const char help[] =
    "load USB3 OHMS [AMPS]   what is connected: a resistor (0: none) and a constant current\n"
    "back USB3 VOLTS         a board that puts a voltage on the outlet\n"
    "vin N VOLTS             a voltage input\n"
    "bridge N M              two voltage inputs joined by solder\n"
    "cc N A|B OHMS           what a USB-C port's CC wire finds, 0: nothing\n"
    "data N DP DM            levels on a port's data wires\n"
    "temp N CELSIUS          thermistor 1 to 4; 999: broken off\n"
    "supply VOLTS            the 12 V input\n"
    "bounce N                the button goes down and up N times, 2 ms each\n"
    "button down|up; press   the all-off button; press: too short for the firmware to see; press MS: later, for 5 ms\n"
    "host on|off; qwiic on|off; flash broken|good\n"
    "dead A|B ADDR|ok        a chip on a bus that stops answering; dead ADC 1|2\n"
    "drop N                  expander N loses its registers\n"
    "glitch N; misread N     the next N transfers on a bus are refused; every Nth read has a wrong bit, 0: none\n"
    "unsaid N                the next N writes arrive, and are reported as failed\n"
    "wrong A|B ADDR BYTE BITS TIMES   these bits of this byte of a chip's next answers are wrong\n"
    "stale N|ok              ADC N has no new readings, and says so\n"
    "mute A|B ADDR REG|ok    a chip that does not answer for this register\n"
    "dropat N                expander N is reset just before the next write to its direction register\n"
    "dropin N                expander N is reset when the next command first speaks to it\n"
    "nolock N|ok             the comparator of port N's lock does not work\n"
    "noreset N|ok            the all-off wire does not reach expander N\n"
    "torn N; adcreset N      the next N frames of the ADCs have a wrong bit; ADC N starts again by itself\n"
    "forget A|B ADDR         a monitor loses its registers\n"
    "skip MS; restart        time passes; the controller starts again and the board does not\n"
    "state\n";

static bool outlet_of(const char *s, unsigned *o)
{
    char n[8];
    for (*o = 0; *o < N_OUTLET; ++*o) {
        outlet_name(*o, n);
        if (!strcmp(n, s))
            return true;
    }
    return false;
}

static bool side(char *s)
{
    char c[16] = "", a[16] = "";
    double v = 0, u = 0;
    unsigned o;
    int n, m2;
    sscanf(s, "%15s %15s", c, a);
    if (!strcmp(c, "help"))
        printf("%s", help);
    else if (!strcmp(c, "load") && outlet_of(a, &o) && sscanf(s, "%*s %*s %lf %lf", &v, &u) >= 1)
        load[o].ohms = v, load[o].amps = u;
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
                hal_delay_us(200);
                board_task();
            }
        }
    else if (!strcmp(c, "button"))
        button = !strcmp(a, "down");
    else if (!strcmp(c, "host"))
        host = !strcmp(a, "on");
    else if (!strcmp(c, "qwiic"))
        qwiic_there = !strcmp(a, "on");
    else if (!strcmp(c, "flash"))
        flash_broken = !strcmp(a, "broken");
    else if (!strcmp(s, "dead ok"))
        memset(dead, 0, sizeof dead);
    else if (!strcmp(c, "dead") && sscanf(s, "%*s %*s %i", &n) == 1 && n >= 0 && n < 128)
        dead[(*a == 'B') * 128 + (!strcmp(a, "ADC") ? n - 1 : n)] = true;
    else if (!strcmp(c, "forget") && sscanf(s, "%*s %*s %i", &n) == 1) {
        for (unsigned m = 0; m < N_MONITOR; m++)
            if (w_monitors[m].bus == (*a == 'B') && w_monitors[m].addr == n)
                mon[m].config = 0x4127, mon[m].mask = mon[m].limit = 0, mon[m].alarm = false;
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
    else if (!strcmp(c, "press") && sscanf(s, "%*s %lf", &v) == 1)
        press_at = hal_us() + (uint64_t)(v * 1000);
    else if (!strcmp(c, "press")) {                     /* down and up again before the firmware has looked */
        button = true;
        hal_delay_us(300);
        button = false;
    } else if (!strcmp(c, "skip") && sscanf(s, "%*s %lf", &v) == 1)
        for (uint64_t end = hal_us() + (uint64_t)(v * 1000); hal_us() < end; board_task())
            hal_delay_us(200);
    else if (!strcmp(c, "restart"))
        board_start();
    else if (!strcmp(c, "state")) {
        physics();
        printf("{\"breaches\": %u, \"what\": \"%s\", \"resets\": %lu, \"outlets\": {", n_breach, breaches, resets);
        for (o = 0; o < N_OUTLET; o++) {
            char name[8];
            outlet_name(o, name);
            printf("%s\"%s\": [%.3f, %.4f]", o ? ", " : "", name, out_v[o], out_i[o]);
        }
        printf("}, \"fed\": {");
        for (o = 0; o < N_OUTLET; o++) {
            char name[8];
            outlet_name(o, name);
            bool is = o < SUP1 ? fuse[o].v > 0.3 || (o >= 4 && o < 8 && fuse[16 + o].v > 0.3) : conv[o - SUP1].alive && conv[o - SUP1].r[6] & 0x80;
            printf("%s\"%s\": %d", o ? ", " : "", name, is);
        }
        printf("}, \"converting\": [");
        for (n = 0; n < 4; n++)
            printf("%s%d", n ? ", " : "", conv[n].alive && conv[n].r[6] & 0x80 ? 1 : 0);
        printf("], \"unlocked\": [%d, %d, %d, %d]", line(w_unlock[0]), line(w_unlock[1]), line(w_unlock[2]), line(w_unlock[3]));
        printf(", \"adc\": [%u, %u]", adc[0].reg[3], adc[1].reg[3]);
        printf(", \"data\": [");
        for (n = 0; n < 8; n++)
            printf("%s%d", n ? ", " : "", line(w_data[n]) ? 0 : line(w_swap[n]) ? 2 : 1);
        printf("], \"contacts\": [%d, %d, %d, %d, %d, %d, %d, %d]", line(W_CONT1), line(W_CONT2), line(W_CONT3), line(W_CONT4), line(W_CONT5), line(W_CONT6), line(W_CONT7), line(W_CONT8));
        printf(", \"probes\": [[%u, %u], [%u, %u]], \"hubs\": [%d, %d], \"lights\": [", probe_starts[0], probe_boots[0], probe_starts[1], probe_boots[1], line(W_HUBA_RST_N), line(W_HUBC_RST_N));
        for (n = 0; n < N_LED; n++)
            printf("%s%u", n ? ", " : "", lights[n]);
        printf("]}");
    } else
        return false;
    return true;
}

int main(int argc, char **argv)
{
    int slave;
    char name[64], text[300];
    struct termios raw;
    (void)argv;
    if (argc > 1) {
        fputs(help, stderr);
        return 2;
    }
    signal(SIGPIPE, SIG_IGN);
    for (int c = 0; c < N_EXPANDER; c++)
        x[c].out = x[c].config = 0xffff;
    for (int s = 0; s < 4; s++)
        converter_reset(s);
    for (unsigned m = 0; m < N_MONITOR; m++)
        mon[m].config = 0x4127;                         /* the chip's power-up value */
    adc_reset(0);
    adc_reset(1);
    cfmakeraw(memset(&raw, 0, sizeof raw));
    if (openpty(&tty, &slave, name, &raw, NULL))
        return 2;
    fcntl(tty, F_SETFL, fcntl(tty, F_GETFL) | O_NONBLOCK);
    board_start();
    printf("{\"pty\": \"%s\"}\n", name);
    fflush(stdout);
    unsigned have = 0;
    for (;;) {
        struct pollfd p[2] = {{tty, POLLIN, 0}, {0, POLLIN, 0}};
        poll(p, 2, 1);
        if (p[0].revents & POLLIN) {
            char b[256];
            ssize_t k = read(tty, b, sizeof b);
            in_command = true;
            for (ssize_t i = 0; i < k; i++)
                commands_char(b[i]);
            in_command = false;
        }
        while (p[1].revents) {
            char c;
            if (read(0, &c, 1) != 1)
                return 0;
            if (c == '\n') {
                text[have] = 0;
                have = 0;
                printf(side(text) ? "\n" : "{\"error\": \"not understood; try help\"}\n");
                fflush(stdout);
                break;
            }
            if (have < sizeof text - 1)
                text[have++] = c;
        }
        board_task();
    }
}
