/* parts.c: what every part on BenchPower does at its pins. The pin numbers, thresholds and times are typed from the data sheets (docs/DATASHEETS.md),
 * not from gen/lib.py or the firmware; the frame of it, the I2C slave and the light are BenchRF's. What goes on behind the pins (registers, currents,
 * voltages) is ../test/board_model.c's, the same that the quick simulator has: here it hears and speaks through wires. */
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include "board.h"
#include "board_model.h"

#define SHEET(p, what, have, need) do { if ((have) < (need)) finding("timing", "%s: %s of %.0f ns, its data sheet asks for %.0f", (p)->ref, what, (double)(have) / 12, (double)(need) / 12); } while (0)
#define NEW(T) T *s = calloc(1, sizeof(T)); p->s = s
double net_goal(int n);
int net_joined(int a, int b);
static part *only(int type, int k) { for (int i = 0; i < n_parts; i++) if (parts[i]->type == type && parts[i]->index == k) return parts[i]; return NULL; }
static part *tagged(int type, int tag) { for (int i = 0; i < n_parts; i++) if (parts[i]->type == type && (parts[i]->tag & 255) == tag) return parts[i]; return NULL; }
static double goal_of(part *p, int pin) { return p->net[pin] < 0 ? 0 : net_goal(p->net[pin]); }
static void needs(part *p, int pin, double lo, double hi, const char *what)    /* a supply pin that must be at a voltage */
{
    if (p->net[pin] < 0) { finding("supply", "%s pin %d (%s) is in no net", p->ref, pin, what); return; }
    double v = pin_volts(p, pin);
    if (v < lo || v > hi) finding("supply", "%s pin %d (%s) is at %.2f V, not %.2f to %.2f", p->ref, pin, what, v, lo, hi);
}

/* ---- the RP2354A in QFN-60: data sheet 1.2.1.1. U300 is the one whose program runs; the two debug probes are only looked at from outside.
 * Or the other way round (emu.py's runs=): then a probe is `chip`, and the controller is a chip with nothing in it, T_BLANK. `ctrl` is the controller either way. */
static const u8 gpio_pin[30] = {2, 3, 4, 5, 7, 8, 9, 10, 12, 13, 14, 15, 16, 17, 18, 19, 27, 28, 29, 31, 32, 33, 34, 35, 36, 37, 40, 41, 42, 43};
enum { P_XIN = 21, P_XOUT = 22, P_RUN = 26, P_LX = 48, P_USB_DM = 51, P_USB_DP = 52, P_SS = 60 };
static u8 pin_gpio[64];
static part *chip, *ctrl;
static const double gpio_ohms[4] = {120, 60, 40, 30};           /* 2, 4, 8, 12 mA: estimates; the sheet only bounds VOL at 0.5 V */
static void chip_pin(part *p, int pin, int level) { (void)p; (void)level; chip_pad_changed(pin_gpio[pin]); }
void board_gpio(int g, int drive, int pull)
{
    if (!chip) return;
    int pin = gpio_pin[g];
    double v = 0, r = 0, vio = vcc_of(chip);
    if (drive >= 0) { v = drive ? vio : 0; r = gpio_ohms[pull >> 4 & 3]; }
    else if ((pull & 3) == 1) { v = vio; r = corner_pull; }
    else if ((pull & 3) == 2) { v = 0; r = corner_pull; }
    pin_drive(chip, pin, v, chip->on ? r : 0);
}
extern bool chip_pad_listens(int g);
bool chip_listens(int pin) { return pin == P_RUN || (chip_powered && chip_pad_listens(pin_gpio[pin])); }
int board_gpio_level(int g) { return chip && chip->on ? pin_level(chip, gpio_pin[g]) : 0; }
static event core_ev;
int chip_run_resets;                /* times that RUN has started it, the first included */
static void core_up(void *x)
{
    (void)x;
    static const u8 io[] = {1, 11, 20, 30, 38, 45}, dv[] = {6, 23, 39};
    if (pin_level(chip, P_RUN) != 1) return;
    for (unsigned i = 0; i < sizeof io; i++) needs(chip, io[i], 2.97, 3.63, "IOVDD");
    needs(chip, 44, 2.97, 3.63, "ADC_AVDD"); needs(chip, 46, 2.97, 3.63, "VREG_AVDD"); needs(chip, 49, 2.7, 5.5, "VREG_VIN"); needs(chip, 53, 3.14, 3.63, "USB_OTP_VDD");
    needs(chip, 54, 2.97, 3.63, "QSPI_IOVDD"); needs(chip, 47, -0.1, 0.1, "VREG_PGND"); needs(chip, 61, -0.1, 0.1, "GND");
    stiff_set(chip->net[P_LX], pin_volts(chip, 49) > 2.7 && pin_volts(chip, 46) > 2.7 ? 1.1 : 0);    /* the core's own regulator, through the coil */
    for (unsigned i = 0; i < sizeof dv; i++) needs(chip, dv[i], 1.05, 1.16, "DVDD");
    needs(chip, 50, 1.05, 1.16, "VREG_FB");
    if (pin_volts(chip, 6) > 1.0 && !chip_powered) { chip_powered = true; chip_run_resets++; chip_reset(0); }
}
static void chip_off(void)
{
    if (chip_powered) { chip_reset(0); chip_powered = false; }          /* the pads let go, the USB pull-up goes */
    event_off(&core_ev);
}
static void chip_run(part *p, int pin, int level) { (void)p; (void)pin; if (level && chip->on) event_at(&core_ev, now + US(500), core_up, NULL); else chip_off(); }
static void chip_power(part *p, bool on)
{
    pin_drive(p, P_RUN, vcc_of(p), on ? corner_pull : 0);               /* RUN's own pull-up */
    if (on) { for (int g = 0; g < 30; g++) board_gpio(g, -1, 2); if (pin_level(p, P_RUN) == 1) chip_run(p, P_RUN, 1); }      /* the pads' reset state: pulled down */
    else { chip_off(); stiff_set(p->net[P_LX], 0); for (int g = 0; g < 30; g++) board_gpio(g, -1, 0); }
}
int board_bootsel(void)             /* QSPI_SS: the flash is in the package, the pin is there for the button */
{
    pin_drive(chip, P_SS, vcc_of(chip), corner_pull);
    return goal_of(chip, P_SS) > 2.0;
}
bool board_crystal(void)            /* 12 MHz from XOUT through its resistor and back to XIN */
{
    for (int k = 0; k < 8; k++) {
        part *x = only(T_XTAL, k);
        if (!x || !chip) return false;
        if ((x->net[1] == chip->net[P_XIN] && net_joined(chip->net[P_XOUT], x->net[3])) || (x->net[3] == chip->net[P_XIN] && net_joined(chip->net[P_XOUT], x->net[1]))) return pin_ohms(chip, P_XOUT) < 3000;
    }
    return false;
}

/* a controller with nothing in it, or held in reset: every pad pulled down, as after a reset (data sheet 9.6), and RUN pulled up. A test may take the
 * place of its program at a pin (emu_blank_pin). */
static void blank_power(part *p, bool on)
{
    pin_drive(p, P_RUN, vcc_of(p), on ? corner_pull : 0);
    for (int g = 0; g < 30; g++) pin_drive(p, gpio_pin[g], 0, on ? corner_pull : 0);
}
void emu_blank_pin(int gpio, int low)       /* low: driven low, as hal_pull_low() does it; otherwise the pad as after a reset */
{
    if (ctrl && ctrl != chip) pin_drive(ctrl, gpio_pin[gpio], 0, low ? gpio_ohms[1] : ctrl->on ? corner_pull : 0);
}

/* the probes: what the controller does to their RUN and BOOTSEL */
static void probe_pin(part *p, int pin, int level)
{
    (void)pin;
    pin_drive(p, P_SS, 3.3, corner_pull);
    double ss = goal_of(p, P_SS);
    if (level && ss > 0.8 && ss < 2.0) finding("undefined level", "%s's QSPI_SS is at %.2f V when RUN rises", p->ref, ss);
    model_probe((unsigned)p->index, !level, ss < 0.8);
}

/* ---- an I2C slave: bit by bit, and its times in fast mode */
typedef struct i2c i2c;
struct i2c {
    int sda, scl;                   /* pins */
    int addr;
    int state, bit, ack;            /* state: 0 idle, 1 address, 2 to us, 3 from us */
    u8 sh, out;
    bool mine, reading;
    u64 sda_at, scl_up, scl_down, stop_at, start_at;
    double vih, vil;
    double ohms;                    /* how hard it pulls */
    event late;
    int low;
    part *p;
};
/* Which of the four buses a slave is on: by the controller's pins that its wires come from, through whatever is in series. */
static int near_net(int a, int b) { extern int net_near(int a, int b, int hops); return net_near(a, b, 2); }
static int bus_of(part *p, i2c *s)
{
    static const int first[4] = {0, 2, 4, 6};
    for (int k = 0; k < 4; k++) if (near_net(p->net[s->sda], ctrl->net[gpio_pin[first[k]]]) && near_net(p->net[s->scl], ctrl->net[gpio_pin[first[k] + 1]])) return k;
    return -1;
}
static struct { u64 scl_high_min, scl_low_min, period_min, rise_max; } bus_seen[4];
u64 emu_bus_time(int bus, int which) { return which == 0 ? bus_seen[bus].period_min : which == 1 ? bus_seen[bus].scl_low_min : bus_seen[bus].scl_high_min; }
double i2c_valid_ns = 300;          /* from SCL's fall until a chip has put its bit on SDA: 900 at the most (TCA6416A, tvd) */
static void i2c_put(void *x) { i2c *s = x; pin_drive(s->p, s->sda, 0, s->low && s->p->on ? s->ohms : 0); }
static void i2c_sda(part *p, i2c *s, int low) { if (low == s->low) return; s->low = low; s->p = p; event_at(&s->late, now + (u64)(i2c_valid_ns * 12), i2c_put, s); }
static void i2c_reset(part *p, i2c *s) { event_off(&s->late); s->low = 0; s->state = 0; s->mine = false; pin_drive(p, s->sda, 0, 0); }
static void i2c_pin(part *p, i2c *s, int pin, int level)
{
    if (!p->on) return;
    int bus = p->tag >> 8;
    if (bus < 0 || bus > 3) return;
    if (pin == s->sda) {
        bool high = pin_level(p, s->scl) == 1;
        s->sda_at = now;
        if (!high) return;
        if (!level) {                                                   /* START */
            if (s->state == 0 && s->stop_at) SHEET(p, "I2C bus free time", now - s->stop_at, NS(1300));
            else if (s->state) SHEET(p, "I2C repeated start set-up", now - s->scl_up, NS(600));
            if (s->state == 0) s->mine = false;
            s->state = s->mine ? 4 : 1; s->bit = 0; s->sh = 0;          /* 4: as 1, after our own transfer: a repeated start */
            s->start_at = now;
        } else {                                                        /* STOP */
            if (s->state) SHEET(p, "I2C stop set-up", now - s->scl_up, NS(600));
            if (s->mine) chip_stop((unsigned)bus);
            s->state = 0; s->mine = false; s->stop_at = now;
            i2c_sda(p, s, 0);
        }
        return;
    }
    if (level) {
        if (s->scl_down) {
            u64 lo = now - s->scl_down;
            SHEET(p, "I2C SCL low", lo, NS(1300));
            if (!bus_seen[bus].scl_low_min || lo < bus_seen[bus].scl_low_min) bus_seen[bus].scl_low_min = lo;
            if (s->state && s->scl_up && (!bus_seen[bus].period_min || now - s->scl_up < bus_seen[bus].period_min)) bus_seen[bus].period_min = now - s->scl_up;
        }
        s->scl_up = now;
        if (s->state == 0) return;
        if (now - s->sda_at < NS(100)) SHEET(p, "I2C data set-up", now - s->sda_at, NS(100));
        int v = pin_level(p, s->sda) == 1;
        if (s->bit < 8) { if (s->state != 3) s->sh = (u8)(s->sh << 1 | v); s->bit++; }
        else { s->ack = v; s->bit = 9; }
        return;
    }
    if (s->start_at) { SHEET(p, "I2C start hold", now - s->start_at, NS(600)); s->start_at = 0; }
    else if (s->scl_up) {
        u64 hi = now - s->scl_up;
        SHEET(p, "I2C SCL high", hi, NS(600));
        if (!bus_seen[bus].scl_high_min || hi < bus_seen[bus].scl_high_min) bus_seen[bus].scl_high_min = hi;
    }
    s->scl_down = now;
    if (s->state == 0) return;
    if (s->bit == 8) {                                                  /* the acknowledge comes */
        if (s->state == 1 || s->state == 4) {
            bool again = s->state == 4;
            s->reading = s->sh & 1;
            s->mine = s->sh >> 1 == s->addr;
            if (!s->mine || !chip_start((unsigned)bus, (u8)s->addr, s->reading, again)) { s->state = 0; s->mine = false; return; }
            s->state = 1;
            i2c_sda(p, s, 1);
        } else if (s->state == 2) i2c_sda(p, s, chip_write((unsigned)bus, s->sh, false));
        else i2c_sda(p, s, 0);
        return;
    }
    if (s->bit == 9) {
        s->bit = 0;
        if (s->state == 1) s->state = s->reading ? 3 : 2;
        else if (s->state == 3 && s->ack) { s->state = 0; i2c_sda(p, s, 0); return; }
        s->sh = 0;
        if (s->state == 3) s->out = chip_read((unsigned)bus, false);
    }
    if (s->state == 3) i2c_sda(p, s, !(s->out >> (7 - s->bit) & 1)); else i2c_sda(p, s, 0);
}
static void i2c_listen(part *p, i2c *s, int sda, int scl, double vil, double vih, pin_fn fn)
{
    s->sda = sda; s->scl = scl; s->ohms = 60;
    pin_listen(p, sda, vil, vih, fn); pin_listen(p, scl, vil, vih, fn);
}

/* ---- TCA6416A in RTW (SCPS194F) and TCA9539 in PW (SCPS202): the lines' pins, and RESET */
static const u8 exp_a[16] = {1, 2, 3, 4, 5, 6, 7, 8, 10, 11, 12, 13, 14, 15, 16, 17}, exp_b[16] = {4, 5, 6, 7, 8, 9, 10, 11, 13, 14, 15, 16, 17, 18, 19, 20};
static const u8 *exp_pins(part *p) { return p->type == T_EXP ? exp_a : exp_b; }
static part *expander(unsigned c) { static part *at[8]; if (!at[c]) for (int t = T_EXP; t <= T_EXP9539; t++) for (int i = 0; i < n_parts; i++) if (parts[i]->type == t && (parts[i]->tag & 255) == (int)c) at[c] = parts[i]; return at[c]; }
static void exp_drive(part *p)
{
    unsigned c = (unsigned)p->tag & 255;
    for (unsigned b = 0; b < 16; b++) {
        int d = p->on ? model_drives(c, b) : -1;
        pin_drive(p, exp_pins(p)[b], d == 1 ? vcc_of(p) : 0, d < 0 ? 0 : d ? 45 : 25);          /* VOH 2.6 V at 8 mA and 3 V, VOL 0.5 V at 8 mA: the worst; half of that */
    }
}
static void exp_pin(part *p, int pin, int level)
{
    i2c *s = p->s;
    int reset = p->type == T_EXP ? 24 : 3;
    if (pin == reset) { if (!level) { i2c_reset(p, s); model_physics(); exp_drive(p); } return; }
    if (pin == s->sda || pin == s->scl) { bool hold = pin_level(p, reset) == 0; if (!hold) { bool was = s->mine; i2c_pin(p, s, pin, level); if (was || s->mine) exp_drive(p); } }
}
static void exp_power(part *p, bool on) { (void)on; i2c_reset(p, p->s); exp_drive(p); }
static int level_pin(part *p, int pin, const char *what)       /* an address pin: tied to one of the supplies */
{
    double v = pin_volts(p, pin);
    if (v > 0.3 * vcc_of(p) && v < 0.7 * vcc_of(p)) finding("undefined level", "%s pin %d (%s) is at %.2f V", p->ref, pin, what, v);
    return v > 0.5 * vcc_of(p);
}

/* ---- INA226 (SBOS547C): the address by what A0 and A1 are tied to; ALERT is open drain */
static void mon_pin(part *p, int pin, int level) { i2c_pin(p, p->s, pin, level); }
static void mon_power(part *p, bool on) { (void)on; i2c_reset(p, p->s); }
static void mon_alert(part *p) { pin_drive(p, 3, 0, p->on && model_alarm((unsigned)p->tag & 255) ? 50 : 0); }       /* 0.4 V at 3 mA is the most */

/* ---- TPS55288 (SLVSF01B): VCC comes with EN, and its bus pins live on it */
static void conv_look(part *p) { bool on = pin_level(p, 4) == 1 && pin_volts(p, 3) > 2.7; stiff_set(p->net[19], on ? 5.2 : 0); }
static void conv_pin(part *p, int pin, int level) { if (pin == 4) conv_look(p); else i2c_pin(p, p->s, pin, level); }
static void conv_power(part *p, bool on) { (void)on; i2c_reset(p, p->s); }

/* ---- a Qwiic board: a sensor at 0x44 on the first socket */
static void sensor_pin(part *p, int pin, int level) { i2c_pin(p, p->s, pin, level); }
static void sensor_power(part *p, bool on) { (void)on; i2c_reset(p, p->s); }

/* ---- ADS131M08 (SBAS950B, table 6.6: DVDD at 2.7 to 3.6 V) */
typedef struct { u8 answer[30], got[32]; int bit; bool sel; u64 up, down, cs, di, sync_at; int next; event out; double hz; } ads;
static double clock_at(part *p, int pin)       /* what the controller's clock output brings to a pin */
{
    extern double chip_clock_out(void);
    return chip == ctrl && net_joined(p->net[pin], chip->net[gpio_pin[21]]) && chip_powered ? chip_clock_out() : 0;
}
static void ads_put(void *x) { part *p = x; ads *s = p->s; pin_drive(p, 20, s->next > 0 ? vcc_of(p) : 0, s->next < 0 || !p->on ? 0 : 50); }
static void ads_out(part *p, int v, u64 after) { ads *s = p->s; s->next = v; event_at(&s->out, now + after, ads_put, p); }
static void ads_pin(part *p, int pin, int level)
{
    ads *s = p->s;
    unsigned c = (unsigned)p->index;
    if (!p->on) return;
    if (pin == 16) {                                                    /* SYNC/RESET */
        if (!level) s->sync_at = now;
        else if (s->sync_at) { if (c == 0 && s->hz > 0) adc_sync((double)(now - s->sync_at) / 12000, s->hz); s->sync_at = 0; }
    } else if (pin == 17) {
        if (!level) {
            SHEET(p, "CS high", now - s->cs, NS(15));
            if (now - s->down < NS(16) && s->down) SHEET(p, "SCLK low before CS falls", now - s->down, NS(16));
            if (pin_level(p, 19) == 1) finding("timing", "%s is selected with SCLK high", p->ref);
            adc_select(c, s->answer);
            s->sel = true; s->bit = 0; memset(s->got, 0, sizeof s->got);
            ads_out(p, s->answer[0] >> 7, NS(50));
        } else if (s->sel) {
            SHEET(p, "SCLK falling to CS rising", now - s->down, NS(10));
            s->sel = false;
            ads_out(p, -1, NS(75));
            if (s->bit) adc_deselect(c, s->got, (unsigned)s->bit);      /* a select without a clock does nothing: the pads do that at a start */
        }
        s->cs = now;
    } else if (pin == 21) {
        if (s->sel && s->down && now - s->down < NS(10)) SHEET(p, "DIN hold", now - s->down, NS(10));
        s->di = now;
    } else if (pin == 19 && s->sel) {
        if (level) {
            if (!s->bit) SHEET(p, "CS falling to SCLK", now - s->cs, NS(16)); else { SHEET(p, "SCLK low", now - s->down, NS(20)); SHEET(p, "an SCLK period", now - s->up, NS(40)); }
            s->up = now;
            if (s->bit < 240) ads_out(p, s->answer[s->bit / 8] >> (7 - s->bit % 8) & 1, NS(20));
        } else {
            SHEET(p, "SCLK high", now - s->up, NS(20));
            SHEET(p, "DIN set-up", now - s->di, NS(5));
            if (s->bit < 240) s->got[s->bit / 8] |= (u8)((pin_level(p, 21) == 1) << (7 - s->bit % 8));
            s->bit++;
            s->down = now;
        }
    }
}
static void ads_power(part *p, bool on) { ads *s = p->s; s->sel = false; if (!on) { pin_drive(p, 20, 0, 0); pin_drive(p, 18, 0, 0); } }
static const u8 ain_p[8] = {29, 32, 1, 4, 5, 8, 9, 12}, ain_n[8] = {30, 31, 2, 3, 6, 7, 10, 11};
static void ads_tick(part *p)
{
    ads *s = p->s;
    double hz = p->on ? clock_at(p, 23) : 0;
    if (hz > 0 && (hz < 0.3e6 || hz > 8.4e6)) finding("clock", "%s: a clock of %.2f MHz, outside 0.3 to 8.4", p->ref, hz / 1e6);
    if (hz != s->hz) { s->hz = hz; if (p->index == 0) adc_clock(hz); }
    if (p->on && vcc_of(p) > 3.25) { needs(p, 15, 2.7, 3.6, "AVDD"); needs(p, 26, 1.65, 3.6, "DVDD"); }
    for (int i = 0; i < 8; i++) pin_drive(p, ain_p[i], 0, 330e3);       /* its input's own resistance at gain 1 */
}
static event ready_ev;
static void ads_ready(void *x)
{
    part *p = only(T_ADC, 0);
    (void)x;
    if (p && p->on) pin_drive(p, 18, adc_ready_n() ? vcc_of(p) : 0, 50);
    event_at(&ready_ev, now + US(10), ads_ready, NULL);
}

/* ---- 74HC4067 in TSSOP-24 (the Nexperia sheet): Z takes what is at Yn, and the two capacitors share their charge first */
typedef struct { double v0, v1, tau; u64 t; int ch; } mux;
static const u8 mux_y[16] = {9, 8, 7, 6, 5, 4, 3, 2, 23, 22, 21, 20, 19, 18, 17, 16};
static double mux_now(part *p) { mux *s = p->s; return s->v1 + (s->v0 - s->v1) * exp(-(double)(now - s->t) / 12e9 / s->tau); }
static void mux_look(part *p)
{
    extern double net_farads(int n);
    mux *s = p->s;
    int ch = p->on && pin_level(p, 15) == 0 ? (pin_level(p, 10) == 1) | (pin_level(p, 11) == 1) << 1 | (pin_level(p, 14) == 1) << 2 | (pin_level(p, 13) == 1) << 3 : -1;
    double was = mux_now(p), to = ch < 0 ? was : pin_volts(p, mux_y[ch]);
    if (ch == s->ch) { if (fabs(to - s->v1) > 1e-4) { s->v0 = was; s->v1 = to; s->t = now; } return; }
    s->ch = ch;
    if (ch < 0) { s->v0 = s->v1 = was; return; }
    double cy = net_farads(p->net[mux_y[ch]]), cz = net_farads(p->net[1]) + 45e-12, r = pin_ohms(p, mux_y[ch]);        /* 45 pF: Z's own, all channels off */
    s->v0 = (cy * to + cz * was) / (cy + cz); s->v1 = to; s->t = now;
    s->tau = fmax(1e-9, r > 1e9 ? 1 : r * (cy + cz));
}
static void mux_pin(part *p, int pin, int level) { (void)pin; (void)level; mux_look(p); }
static void mux_power(part *p, bool on) { (void)on; mux_look(p); }
double board_analog(int g)
{
    if (g < 0) return pin_volts(chip, 44);      /* ADC_AVDD */
    for (int k = 0; k < 2; k++) { part *m = only(T_MUX, k); if (m && m->net[1] == chip->net[gpio_pin[g]]) { mux_look(m); return mux_now(m); } }
    return pin_volts(chip, gpio_pin[g]);
}

/* ---- WS2812B-2020 */
typedef struct { u64 up, down; int n; u32 rgb; bool out; event ev, latch; } led_t;
long led_frames;
u64 led_low_min = NEVER, led_high_min[2] = {NEVER, NEVER}, led_high_max[2];
static void led_do(void *x) { part *p = x; led_t *s = p->s; pin_drive(p, 1, s->out ? vcc_of(p) : 0, p->on ? 100 : 0); }
static void led_latch(void *x) { part *p = x; led_t *s = p->s; if (s->n >= 24) { model_light((unsigned)p->index, s->rgb); if (p->index == 0) led_frames++; } else if (s->n) finding("LED", "%s: a frame of %d bits", p->ref, s->n); s->n = 0; }
static void led_pin(part *p, int pin, int level)
{
    led_t *s = p->s;
    (void)pin;
    if (!p->on) return;
    if (level) {
        if (p->index == 0 && s->up && s->n) { u64 lo = now - s->down; if (lo < led_low_min) led_low_min = lo; if (lo < NS(580)) SHEET(p, "a low", lo, NS(580)); }
        s->up = now;
        event_off(&s->latch);
    } else {
        u64 h = now - s->up;
        int one = h > NS(450);
        if (p->index == 0) {
            if (h < led_high_min[one]) led_high_min[one] = h;
            if (h > led_high_max[one]) led_high_max[one] = h;
            if (h < NS(220) || (h > NS(380) && h < NS(580)) || h > NS(1000)) finding("timing", "%s: a high of %.0f ns is neither a 0 (220 to 380) nor a 1 (580 to 1000)", p->ref, (double)h / 12);
        }
        if (s->n < 24) s->rgb = s->rgb << 1 | (u32)one;
        s->n++;
        s->down = now;
        event_at(&s->latch, now + US(280), led_latch, p);
    }
    if (s->n > 24 || (s->n == 24 && level)) { s->out = level; event_at(&s->ev, now + NS(150), led_do, p); }     /* the 25th bit on goes to the next */
}
static void led_power(part *p, bool on) { led_t *s = p->s; s->n = 0; s->out = false; led_do(p); (void)on; }

/* ---- SN74AHCT1G125 (SCLS378): A to Y while OE is low */
static void buf_pin(part *p, int pin, int level) { (void)pin; (void)level; bool on = p->on && pin_level(p, 1) == 0; pin_drive(p, 4, pin_level(p, 2) == 1 ? vcc_of(p) : 0, on ? 40 : 0); }
static void buf_power(part *p, bool on) { (void)on; buf_pin(p, 2, 0); }

/* ---- SN74LV1T34 (SCLS743): A to Y, and its input may stand above its supply. At 3.3 V a high is 1.36 V and a low 0.8 V; 8 ns from A to Y at the
 * most, into 15 pF (6.6) */
static void lvbuf_do(void *x) { part *p = x; pin_drive(p, 4, pin_level(p, 2) == 1 ? vcc_of(p) : 0, p->on ? 40 : 0); }
static void lvbuf_pin(part *p, int pin, int level) { (void)pin; (void)level; event_at(p->s, now + NS(8), lvbuf_do, p); }
static void lvbuf_power(part *p, bool on) { (void)on; lvbuf_do(p); }

/* ---- what is plugged into a three-pin socket. Nothing, until a test says so: then a serial terminal (a USB adapter, or a Debug Probe's UART port),
 * 3.3 V behind 50 ohm (est), that sends on one of the socket's pins and hears on another, eight bits and one stop bit. */
typedef struct {
    int out, in, tbit, rbit, nt, at, nr;
    u64 bit, edge, bit_min;
    u32 tsh, rsh;
    bool sending, receiving;
    event tev, rev;
    u8 tx[2048], rx[1 << 16];
} term_t;
static part *socket_of(const char *ref) { for (int i = 0; i < n_parts; i++) if (parts[i]->type == T_SOCKET3 && !strcmp(parts[i]->ref, ref)) return parts[i]; return NULL; }
static void term_tx(void *x)
{
    part *p = x;
    term_t *s = p->s;
    if (s->tbit == 10) {
        s->sending = false;
        if (s->at == s->nt) { s->at = s->nt = 0; return; }
        s->tsh = (u32)s->tx[s->at++] << 1 | 1u << 9;
        s->tbit = 0;
        s->sending = true;
    }
    pin_drive(p, s->out, s->tsh >> s->tbit & 1 ? 3.3 : 0, 50);
    s->tbit++;
    event_at(&s->tev, now + s->bit, term_tx, p);
}
static void term_rx(void *x)
{
    part *p = x;
    term_t *s = p->s;
    int v = pin_level(p, s->in) == 1;
    if (s->rbit == 0) {
        if (v) { s->receiving = false; return; }
        s->rsh = 0;
    } else s->rsh |= (u32)v << s->rbit;
    if (++s->rbit < 10) { event_at(&s->rev, now + s->bit, term_rx, p); return; }
    s->receiving = false;
    if (!(s->rsh >> 9)) finding("UART", "%s: a character from the board has no stop bit (bits %03x)", p->ref, s->rsh);
    else if (s->nr < (int)sizeof s->rx) s->rx[s->nr++] = (u8)(s->rsh >> 1);
}
/* ---- a board on a probe's SWD socket: an ARM serial-wire debug port (ADIv5.2, chapter B4) with one memory access port, as a Cortex-M has it.
 * 3.3 V behind 50 ohm (est), a pull-up of 40 k on SWDIO and a pull-down on SWCLK (est: what an STM32 has). It samples at SWCLK's rise, and changes what
 * it drives so long after it as the test says (20 ns, est, if it says nothing). What is written to 0x20000000 and the 255 words after it can be read back; everything else reads as 0, but the CPUID at 0xe000ed00. */
enum { W_LOST, W_RESET, W_IDLE, W_REQUEST, W_ANSWER, W_TURN, W_DATA };
typedef struct {
    part *p;
    int clk, dio, was, state, n, ones, since, out_n, next;
    u64 delay;
    event ev;
    bool swd, fresh, driving, write;
    u32 sh16, req, in, ctrl, select, rdbuff, csw, tar, mem[256];
    u64 out, edge, high_min, low_min;
    u32 good, bad;
} swd_t;
static swd_t swds[2];
static swd_t *swd_at(part *p) { for (int k = 0; k < 2; k++) if (swds[k].p == p) return &swds[k]; return NULL; }
static void swd_let_go(swd_t *w) { w->driving = false; pin_drive(w->p, w->dio, 3.3, 40e3); }
static void swd_out(void *x) { swd_t *w = x; if (w->next == 2) swd_let_go(w); else pin_drive(w->p, w->dio, w->next ? 3.3 : 0, 50); }
static u32 swd_word(swd_t *w, bool write, u32 v)
{
    u32 a = w->tar, r = 0;
    if (a >= 0x20000000 && a < 0x20000400) { if (write) w->mem[(a & 0x3ff) >> 2] = v; else r = w->mem[(a & 0x3ff) >> 2]; }
    else if (a == 0xe000ed00) r = 0x410fc241;
    if ((w->csw >> 4 & 3) == 1) w->tar += 4;
    return r;
}
static u32 swd_ap_read(swd_t *w, u32 a)
{
    if (w->select >> 24) return 0;                                      /* there is one access port */
    switch ((w->select & 0xf0) | a) {
    case 0x00: return w->csw | 0x40;
    case 0x04: return w->tar;
    case 0x0c: return swd_word(w, false, 0);
    case 0xf8: return 0xe00ff003;
    case 0xfc: return 0x24770011;
    }
    return 0;
}
static void swd_written(swd_t *w)                                       /* 32 bits and their parity have come */
{
    u32 a = w->req >> 1 & 0xc, v = w->in;
    if (!(w->req >> 1 & 1)) {
        if (a == 0) w->ctrl &= ~((v & 4 ? 1u << 5 : 0) | (v & 8 ? 1u << 7 : 0) | (v & 16 ? 2u : 0));
        else if (a == 4) w->ctrl = (w->ctrl & 0xa2) | (v & 0x50000f00);
        else if (a == 8) w->select = v;
        return;
    }
    if (w->select >> 24) return;
    switch ((w->select & 0xf0) | a) {
    case 0x00: w->csw = v & 0x37; break;
    case 0x04: w->tar = v; break;
    case 0x0c: swd_word(w, true, v); break;
    }
}
static int swd_request(swd_t *w, u32 *data)                             /* the three bits of the answer: 1 OK, 4 FAULT; 0: none at all */
{
    bool ap = w->req >> 1 & 1, read = w->req >> 2 & 1;
    u32 a = w->req >> 1 & 0xc;
    if (!w->swd) return 0;
    if (w->fresh && (ap || !read || a)) return 0;                       /* after a line reset the identification is read first, or nothing is answered */
    w->fresh = false;
    w->write = !read;
    if (!ap) {
        if (read) *data = a == 0 ? 0x2ba01477 : a == 4 ? w->ctrl | (w->ctrl >> 28 & 1) << 29 | (w->ctrl >> 30 & 1) << 31 : w->rdbuff;
        return 1;
    }
    if (w->ctrl & 0xa0) return 4;                                       /* a sticky error: nothing of an access port until it is cleared */
    if (!(w->ctrl >> 28 & 1)) { w->ctrl |= 1u << 5; return 4; }         /* the debug domain was not asked to power up */
    if (read) { *data = w->rdbuff; w->rdbuff = swd_ap_read(w, a); }     /* posted: this answer is the last read's */
    return 1;
}
static void swd_clock(swd_t *w, int level)
{
    if (level < 0 || level == w->was) return;
    if (w->edge) { u64 d = now - w->edge; if (level) { if (d < w->low_min) w->low_min = d; } else if (d < w->high_min) w->high_min = d; }
    w->edge = now;
    w->was = level;
    if (!level) return;
    int v = pin_level(w->p, w->dio) == 1;
    if (w->state == W_ANSWER) {
        if (w->n < w->out_n) { w->next = w->out >> w->n++ & 1; event_at(&w->ev, now + w->delay, swd_out, w); return; }
        w->next = 2; event_at(&w->ev, now + w->delay, swd_out, w);
        w->good++;
        w->state = W_TURN;                                              /* one clock in which nobody drives */
        return;
    }
    if (w->state == W_TURN) { w->state = w->write && w->out_n == 3 && (w->out & 7) == 1 ? W_DATA : W_IDLE; w->n = 0; w->in = 0; w->ones = 0; return; }
    w->ones = v ? w->ones + 1 : 0;
    w->sh16 = w->sh16 >> 1 | (u32)v << 15;
    if (w->ones >= 50) { w->state = W_RESET; w->fresh = true; w->since = 0; w->ctrl = 0; w->select = 0; return; }
    if (++w->since == 16 && w->sh16 == 0xe79e) w->swd = true;           /* JTAG to SWD */
    switch (w->state) {
    case W_RESET: if (!v) w->state = W_IDLE; break;
    case W_IDLE: if (v) { w->state = W_REQUEST; w->req = 1; w->n = 1; } break;
    case W_REQUEST:
        w->req |= (u32)v << w->n;
        if (++w->n < 8) break;
        if ((w->req & 0xc1) != 0x81 || (__builtin_popcount(w->req >> 1 & 15) & 1) != (int)(w->req >> 5 & 1)) { w->state = W_LOST; w->bad++; break; }
        { u32 data = 0; int ack = swd_request(w, &data);
          if (!ack) { w->state = W_LOST; w->bad++; break; }
          w->out = (u64)ack; w->out_n = 3;
          if (ack == 1 && !w->write) { w->out |= (u64)data << 3 | (u64)(__builtin_popcount(data) & 1) << 35; w->out_n = 36; }
          w->state = W_ANSWER; w->n = 0; w->driving = true; }
        break;
    case W_DATA:
        if (w->n < 32) { w->in |= (u32)v << w->n++; break; }
        if ((__builtin_popcount(w->in) & 1) != v) { w->ctrl |= 1u << 7; w->bad++; } else swd_written(w);
        w->state = W_IDLE;
        break;
    }
}
int emu_swd(const char *ref, int clk, int dio, double ns)               /* a board goes into the socket, that answers so long after the clock; under 0: out of it */
{
    part *p = socket_of(ref);
    swd_t *w = p ? swd_at(p) : NULL;
    if (!p) return 0;
    if (w) { event_off(&w->ev); pin_drive(p, w->dio, 0, 0); pin_drive(p, w->clk, 0, 0); w->p = NULL; }
    if (ns < 0) return 1;
    w = swd_at(NULL);
    if (!w) return 0;
    *w = (swd_t){.p = p, .clk = clk, .dio = dio, .was = -1, .high_min = NEVER, .low_min = NEVER, .delay = (u64)(ns * 12)};
    pin_drive(p, clk, 0, 40e3);
    swd_let_go(w);
    return 1;
}
double emu_swd_seen(const char *ref, int what)      /* 0: answers given; 1: requests that were not understood, and data with a wrong parity; 2, 3: SWCLK's shortest high and low, ns; 4: it is in SWD */
{
    part *p = socket_of(ref);
    swd_t *w = p ? swd_at(p) : NULL;
    if (!w) return -1;
    return what == 0 ? w->good : what == 1 ? w->bad : what == 2 ? (double)w->high_min / 12 : what == 3 ? (double)w->low_min / 12 : w->swd;
}
u32 emu_swd_word(const char *ref, int k) { part *p = socket_of(ref); swd_t *w = p ? swd_at(p) : NULL; return w ? w->mem[k & 255] : 0; }

static void socket_pin(part *p, int pin, int level)
{
    swd_t *w = swd_at(p);
    if (w) { if (pin == w->clk) swd_clock(w, level); return; }
    term_t *s = p->s;
    if (!s || pin != s->in) return;
    if (s->edge && now - s->edge < s->bit_min) s->bit_min = now - s->edge;
    s->edge = now;
    if (!level && !s->receiving) { s->receiving = true; s->rbit = 0; event_at(&s->rev, now + s->bit / 2, term_rx, p); }
}
int emu_term(const char *ref, int out, int in, double baud)        /* baud 0: pulled out again */
{
    part *p = socket_of(ref);
    if (!p) return 0;
    term_t *s = p->s;
    if (s) { event_off(&s->tev); event_off(&s->rev); pin_drive(p, s->out, 0, 0); free(s); p->s = NULL; }
    if (baud <= 0) return 1;
    s = p->s = calloc(1, sizeof *s);
    s->out = out; s->in = in; s->bit = (u64)(12e9 / baud + 0.5); s->bit_min = NEVER; s->tbit = 10;
    pin_drive(p, out, 3.3, 50);
    return 1;
}
void emu_term_send(const char *ref, const char *data, int n)
{
    part *p = socket_of(ref);
    term_t *s = p ? p->s : NULL;
    if (!s) return;
    for (int i = 0; i < n && s->nt < (int)sizeof s->tx; i++) s->tx[s->nt++] = (u8)data[i];
    if (!s->sending) term_tx(p);
}
int emu_term_take(const char *ref, u8 *buf, int most)
{
    part *p = socket_of(ref);
    term_t *s = p ? p->s : NULL;
    if (!s) return 0;
    int n = s->nr < most ? s->nr : most;
    memcpy(buf, s->rx, (size_t)n);
    memmove(s->rx, s->rx + n, (size_t)(s->nr - n));
    s->nr -= n;
    return n;
}
static void term_high(void *x) { part *p = x; term_t *s = p->s; if (s && !s->sending) pin_drive(p, s->out, 3.3, 50); }
void emu_term_low(const char *ref, double us)      /* its line low for so long, between two characters: a break, or a plug on its way in */
{
    static event ev;
    part *p = socket_of(ref);
    term_t *s = p ? p->s : NULL;
    if (!s) return;
    pin_drive(p, s->out, 0, 50);
    event_at(&ev, now + (u64)(us * 12000), term_high, p);
}
double emu_term_bit_ns(const char *ref) { part *p = socket_of(ref); term_t *s = p ? p->s : NULL; return s && s->bit_min != NEVER ? (double)s->bit_min / 12 : 0; }

/* ---- the supplies */
static double ramp(double from, double to, double *v) { return *v = to > *v ? fmin(to, *v + from) : to; }
typedef struct { double v, mid; u64 since; } supply_t;
static void hotswap_tick(part *p)   /* LM74800 (SNOSDB6): EN/UVLO 1.231 V, OV 1.233 V; the sense switch SW is closed while it is on. The second transistor's gate takes some 3 ms (est) */
{
    supply_t *s = p->s;
    double in = pin_volts(p, 2), en = pin_volts(p, 6), ov = pin_volts(p, 5);
    s->mid = in > 3 ? in - 0.01 : fmax(0, in - 0.7);
    if (p->net[10] >= 0) stiff_set(p->net[10], s->mid);
    bool run = en > (s->since ? 1.13 : 1.231) && in > 3;
    pin_drive(p, 4, in, run ? 100 : 0);
    if (!run || ov > 1.233) s->since = 0; else if (!s->since) s->since = now;
    ramp(s->mid * 100 / 3000, s->since ? s->mid : 0, &s->v);
    stiff_set(p->net[9], s->v);
}
/* a converter from 12 V: EN's threshold, its soft start (est), its voltage from its own divider at FB */
static void buck_tick(part *p, int en, int vin, int fb, int sw, double rise, double fall, double vref, double ms, int pg)
{
    supply_t *s = p->s;
    bool run = pin_volts(p, en) > (s->since ? fall : rise) && pin_volts(p, vin) > 4;
    if (!run) s->since = 0; else if (!s->since) s->since = now;
    double full = s->mid;
    if (s->v > 0.5) full = s->mid = vref * s->v / fmax(0.01, pin_volts(p, fb));
    if (full == 0) full = 1;
    ramp(run && s->since ? 5 * 0.1 / ms : 0, run ? full : 0, &s->v);
    stiff_set(p->net[sw], s->v);
    if (pg) pin_drive(p, pg, 0, s->v > 0.9 * full && now - s->since > MS(ms) ? 0 : 50);
}
static void limit_tick(part *p)     /* TPS2553 (SLVS841): EN high, 1 ms */
{
    supply_t *s = p->s;
    ramp(0.33, pin_level(p, 3) == 1 ? pin_volts(p, 1) : 0, &s->v);
    stiff_set(p->net[6], s->v);
}
static void iso_tick(part *p)       /* ADuM3165: PGOOD on side 2 */
{
    bool a = pin_volts(p, 1) > 4, b = pin_volts(p, 20) > 3 && pin_volts(p, 18) > 3;
    if (p->net[3] >= 0) stiff_set(p->net[3], a ? 3.3 : 0);
    pin_drive(p, 14, a && b ? pin_volts(p, 18) : 0, b ? 100 : 0);
}

/* ---- the USB from the PC to the controller: is the way there, wire by wire? */
static part *plug;                  /* the PC's receptacle: 1-4 VBUS (A4 A9 B4 B9), 5 6 CC (A5 B5), 7 8 D+ (A6 B6), 9 10 D- (A7 B7) */
static int cable;
static part *hub_at(int dp, int dm, int *port, bool *crossed)       /* the hub, and its port, that this pair comes to */
{
    static const u8 dn_m[4] = {1, 3, 6, 8}, dn_p[4] = {2, 4, 7, 9};     /* USB2514B, QFN-36 */
    for (int k = 0; k < 4; k++) {
        part *h = only(T_HUB, k);
        for (int i = 0; h && i < 4; i++) {
            if (net_joined(h->net[dn_p[i]], dp) && net_joined(h->net[dn_m[i]], dm)) { *port = i; return h; }
            if (net_joined(h->net[dn_p[i]], dm) && net_joined(h->net[dn_m[i]], dp)) *crossed = true;
        }
    }
    return NULL;
}
static const char *usb_way(void)    /* NULL: all well; otherwise what is wrong */
{
    static char say[120];
    part *iso = only(T_ISO, 0), *hub;
    int port = -1, first = -1;
    bool crossed = false;
    if (!plug || !iso) return "there is no receptacle or no isolator";
    if (!cable) return "no cable";
    hub = hub_at(chip->net[P_USB_DP], chip->net[P_USB_DM], &port, &crossed);
    if (crossed) return "D+ and D- are crossed between the controller and its hub";
    if (!hub) return "the controller's data wires come to no hub's port";
    first = port;
    static const u8 v33[] = {5, 10, 15, 23, 29, 36};
    for (int level = 0; ; level++) {                                    /* the controller: one hub; a probe: one more */
        for (unsigned i = 0; i < sizeof v33; i++) if (pin_volts(hub, v33[i]) < 3.0) return "the hub has no supply";
        if (goal_of(hub, 26) < 2.0) return "the hub is held in reset";
        if (goal_of(hub, 27) < 2.0) return "the hub sees no PC (VBUS_DET)";
        if (hub->net[31] == iso->net[12] && hub->net[30] == iso->net[13]) break;
        part *up = level ? NULL : hub_at(hub->net[31], hub->net[30], &port, &crossed);
        if (!up || crossed) return "the hub's upstream wires do not go to the isolator, or crossed";
        hub = up;
    }
    port = first;
    if (iso->net[8] != plug->net[7] || iso->net[8] != plug->net[8] || iso->net[9] != plug->net[9] || iso->net[9] != plug->net[10]) return "the isolator's wires do not go to the receptacle's D+ and D-, both rows";
    if (goal_of(iso, 14) < 2.0) return "the isolator has not both its supplies";
    snprintf(say, sizeof say, "%s port %d", hub->ref, port + 1);
    return NULL;
}
const char *emu_usb_way(void) { const char *w = usb_way(); return w ? w : ""; }
int board_usb_attach(bool pull_up)
{
    if (!chip) return 0;
    pin_drive(chip, P_USB_DP, 3.3, pull_up && chip->on ? 1500 : 0);
    if (!pull_up) return 0;
    const char *w = usb_way();
    if (w) { if (cable) finding("USB", "the controller is not seen by the PC: %s", w); return -1; }
    return 1;
}
static event vbus_ev;
static void host_vbus(void *x) { (void)x; for (int i = 1; i <= 4; i++) stiff_set(plug->net[i], cable ? 5.0 : 0); }
void emu_plug(int on, int flip)
{
    if (!plug) return;
    cable = on;
    pin_drive(plug, 5 + flip, 5, on ? 56e3 : 0);
    if (!on) pin_drive(plug, 5 + !flip, 5, 0);
    if (on) {                       /* a type C source gives VBUS only when it finds 5.1 k on the CC it is wired to */
        double v = goal_of(plug, 5 + flip);
        if (v < 0.25 || v > 0.61) { finding("USB", "%s: a USB-C source reads %.2f V on CC (it wants 0.25 to 0.61) and gives no VBUS", plug->ref, v); cable = 0; return; }
        event_at(&vbus_ev, now + MS(1), host_vbus, NULL);
    } else host_vbus(NULL);
}

/* ---- what is connected on the bench, and the fingers */
static int pushed[4];
void emu_push(int k, int down) { pushed[k & 3] = down; part *p = only(T_BUTTON, k); if (p) pin_drive(p, 1, pin_volts(p, 2), down ? 1 : 0); }
static void bench_tick(void)
{
    static int was = -1;
    if (was != model_button()) { was = model_button(); part *p = only(T_BUTTON, 2); if (p) pin_drive(p, 1, pin_volts(p, 2), was ? 1 : 0); }
    for (int i = 0; i < n_parts; i++) {
        part *p = parts[i];
        if (p->type == T_NTC) pin_drive(p, 1, 0, model_bench('T', (unsigned)p->index, 0));
        else if (p->type == T_USBA || (p->type == T_USBC && p != plug)) {
            unsigned port = (unsigned)p->tag;
            for (unsigned w = 0; w < 2; w++) {
                double v = model_bench('D', port, w);
                pin_drive(p, p->type == T_USBA ? (w ? 2 : 3) : (w ? 9 : 7), v, v > 0 ? 1e3 : 1e6);
                if (p->type == T_USBC) { double r = model_bench('C', port - 4, w); pin_drive(p, 5 + (int)w, 0, r > 0 ? r : 1e8); }
            }
        } else if (p->type == T_INPUTS) for (int k = 0; k < 8; k++) pin_drive(p, 1 + 2 * k, model_bench('V', (unsigned)(8 * p->index + k), 0), 10);
    }
}

/* ---- board_model.c's questions */
static bool w_apart(unsigned o) { part *p = tagged(T_DATA, (int)o); return !p || !p->on || pin_level(p, 8) == 1; }
static bool w_closed(unsigned n) { part *p = only(T_CONTACT, (int)n); return p && goal_of(p, 1) > 1.10 + 8 * 0.003; }       /* 3 mA through its light at the least */
static bool w_line(unsigned l) { part *p = expander(l / 16); return p && pin_level(p, exp_pins(p)[l % 16]) == 1; }
static bool w_held(unsigned c) { part *p = expander(c); return !p || pin_level(p, p->type == T_EXP ? 24 : 3) != 1; }
static part *w_who(unsigned f) { static part *at[24]; if (!at[f]) at[f] = f >= 16 && f < 20 ? tagged(T_CONV, (int)f - 16 ) : tagged(T_FUSE, (int)f); return at[f]; }
static bool w_on(unsigned f) { part *p = w_who(f); if (!p) return false; return p->type == T_CONV ? pin_volts(p, 19) > 3 : pin_level(p, 1) == 1; }
static double w_lockout(unsigned k) { part *p = w_who(20 + k); return p && pin_level(p, 2) == 0 ? 99 : 0; }
static double w_input(unsigned k) { part *p = only(T_ADC, (int)k / 8); return p ? pin_volts(p, ain_p[k % 8]) - pin_volts(p, ain_n[k % 8]) : 0; }

uint64_t model_us(void) { return now / 12000; }
void front_run(uint32_t us, bool firmware) { extern int emu_run(u64 ticks); (void)firmware; emu_run(US(us)); }
void front_restart(void) { chip_reset(1); }
void front_host(bool there) { (void)there; }       /* emuboard.py does it: the PC's side of USB is there */
int front_side(const char *line) { (void)line; return 0; }

void emu_in_command(int on) { in_command = on; }
/* a side command, and its answer */
char *emu_side(const char *line)
{
    static char *text;
    static size_t n;
    char in[300];
    free(text);
    text = NULL;
    model_says = open_memstream(&text, &n);
    snprintf(in, sizeof in, "%s", line);
    if (!model_side(in)) fprintf(model_says, "{\"error\": \"not understood\"}");
    fclose(model_says);
    model_says = NULL;
    model_physics();
    parts_tick();
    return text;
}

/* ---- every 100 us */
void parts_tick(void)
{
    static double was[24];
    model_physics();
    bench_tick();
    for (int i = 0; i < n_parts; i++) {
        part *p = parts[i];
        switch (p->type) {
        case T_HOTSWAP: hotswap_tick(p); break;
        case T_BUCK5: buck_tick(p, 1, 8, 2, 6, 1.18, 1.07, 0.6, 4, 0); break;
        case T_BUCK3: buck_tick(p, 2, 3, 8, 5, 1.21, 1.17, 0.8, 3, 7); break;
        case T_LIMIT: limit_tick(p); break;
        case T_ISO: iso_tick(p); break;
        case T_ADC: ads_tick(p); break;
        case T_MON: mon_alert(p); break;
        case T_CONV: conv_look(p); if (fabs(model_outlet(16u + (unsigned)(p->tag & 3)) - was[16 + (p->tag & 3)]) > 0.005) stiff_set(p->net[13], was[16 + (p->tag & 3)] = model_outlet(16u + (unsigned)(p->tag & 3))); break;
        case T_FUSE: if (p->tag < 16 && fabs(model_outlet((unsigned)p->tag) - was[p->tag]) > 0.005) stiff_set(p->net[6], was[p->tag] = model_outlet((unsigned)p->tag)); break;
        case T_EXP: case T_EXP9539: exp_drive(p); break;
        }
    }
    static double v_in = -1;
    if (v_in != model_bench('S', 0, 0)) { v_in = model_bench('S', 0, 0); part *h = only(T_HOTSWAP, 0); if (h) stiff_set(h->net[2], v_in); }
    static bool path = true;
    bool good = !usb_way();
    if (good != path) { path = good; extern void usb_path(bool good); usb_path(good); }
}
void parts_make(part *p)
{
    switch (p->type) {
    case T_BLANK: ctrl = p; p->vcc = 1; p->vmin = 2.5; p->power = blank_power; break;
    case T_CHIP:
        chip = ctrl = p; p->vcc = 1; p->vmin = 2.5; p->power = chip_power;
        for (int g = 0; g < 30; g++) { pin_gpio[gpio_pin[g]] = (u8)g; pin_listen(p, gpio_pin[g], 0.8 / 3.3, 2.0, chip_pin); }
        pin_listen(p, P_RUN, 0.8 / 3.3, 2.0, chip_run);
        break;
    case T_PROBE: p->vcc = 1; p->vmin = 2.5; p->power = blank_power; pin_listen(p, P_RUN, 0.8 / 3.3, 2.0, probe_pin); break;       /* its pads as after a reset: so they are with nothing in it, and so debugprobe leaves them until a debugger connects */
    case T_EXP: case T_EXP9539: {
        NEW(i2c);
        bool a = p->type == T_EXP;
        p->vcc = a ? 23 : 24; p->vmin = 1.65; p->power = exp_power;
        i2c_listen(p, s, a ? 20 : 23, a ? 19 : 22, 0.3, 0.7, exp_pin);
        pin_listen(p, a ? 24 : 3, 0.3, 0.7, exp_pin);
        for (int b = 0; b < 16; b++) pin_listen(p, exp_pins(p)[b], 0.3, 0.7, NULL);
        break; }
    case T_MON: { NEW(i2c); p->vcc = 6; p->vmin = 2.7; p->power = mon_power; i2c_listen(p, s, 4, 5, 0.3, 0.7, mon_pin); break; }
    case T_FUSE: p->vcc = 5; p->vmin = 2.7; pin_listen(p, 1, 1.09, 1.20, NULL); pin_listen(p, 2, 1.09, 1.20, NULL); break;
    case T_CONV: { NEW(i2c); p->vcc = 19; p->vmin = 2.7; p->power = conv_power; i2c_listen(p, s, 6, 5, 0.4 / 5.2, 1.2, conv_pin); pin_listen(p, 4, 0.4 / 5.2, 1.23, conv_pin); break; }
    case T_DATA: p->vcc = 5; p->vmin = 2.3; pin_listen(p, 1, 0.5 / 3.3, 1.4, NULL); pin_listen(p, 6, 0.5 / 3.3, 1.4, NULL); pin_listen(p, 8, 0.5 / 3.3, 1.4, NULL); break;   /* A1 SEL1, B2 SEL2, B4 OE as 1, 6, 8 */
    case T_ADC: {
        NEW(ads); (void)s; p->vcc = 26; p->vmin = 1.65; p->power = ads_power;
        static const u8 in[] = {16, 17, 19, 21};
        for (int k = 0; k < 4; k++) pin_listen(p, in[k], 0.2, 0.8, ads_pin);
        if (p->index == 0) event_at(&ready_ev, now + US(10), ads_ready, NULL);
        break; }
    case T_MUX: { NEW(mux); s->ch = -1; s->tau = 1; p->vcc = 24; p->vmin = 2.0; p->power = mux_power; static const u8 in[] = {10, 11, 14, 13, 15}; for (int k = 0; k < 5; k++) pin_listen(p, in[k], 0.3, 0.7, mux_pin); break; }
    case T_BUFFER: p->vcc = 5; p->vmin = 4.0; p->power = buf_power; pin_listen(p, 1, 0.8 / 5, 2.0, buf_pin); pin_listen(p, 2, 0.8 / 5, 2.0, buf_pin); break;
    case T_LED: { NEW(led_t); (void)s; p->vcc = 4; p->vmin = 3.7; p->power = led_power; pin_listen(p, 3, 0.7 / 5, 2.7, led_pin); break; }
    case T_HOTSWAP: case T_BUCK5: case T_BUCK3: case T_LIMIT: { NEW(supply_t); (void)s; if (p->type == T_LIMIT) { p->vcc = 1; p->vmin = 2.5; pin_listen(p, 3, 0.66 / 3.3, 1.1, NULL); } break; }
    case T_HUB: p->vcc = 5; p->vmin = 3.0; pin_listen(p, 26, 0.8 / 3.3, 2.0, NULL); pin_listen(p, 27, 0.8 / 3.3, 2.0, NULL); break;
    case T_USBC: if (p->index == 0) plug = p; break;
    case T_SOCKET3: for (int k = 1; k <= 3; k += 2) pin_listen(p, k, 0.8 / 3.3, 2.0, socket_pin); break;
    case T_LVBUF: p->vcc = 5; p->vmin = 1.6; p->power = lvbuf_power; p->s = calloc(1, sizeof(event)); pin_listen(p, 2, 0.8 / 3.3, 1.36, lvbuf_pin); break;
    case T_QWIIC: if (p->index == 0) { NEW(i2c); p->vcc = 2; p->vmin = 1.7; p->power = sensor_power; s->addr = 0x44; i2c_listen(p, s, 3, 4, 0.3, 0.7, sensor_pin); } break;
    }
}
/* after the wiring: addresses and buses, from what the pins are tied to */
void parts_ready(void)
{
    for (int i = 0; i < n_parts; i++) {
        part *p = parts[i];
        i2c *s = p->s;
        if (p->type == T_EXP) s->addr = 0x20 | (p->net[18] == p->net[21]);
        else if (p->type == T_EXP9539) s->addr = 0x74 | (p->net[21] == p->net[24]) | (p->net[2] == p->net[24]) << 1;
        else if (p->type == T_MON) {
            int a[2];
            for (int k = 0; k < 2; k++) {
                int n = p->net[k ? 1 : 2];                              /* A0 is pin 2, A1 pin 1: table 6-2, GND VS SDA SCL */
                a[k] = n == p->net[7] ? 0 : n == p->net[6] ? 1 : n == p->net[4] ? 2 : n == p->net[5] ? 3 : -1;
                if (a[k] < 0) finding("i2c", "%s: A%d is on none of GND, VS, SDA, SCL", p->ref, k);
            }
            s->addr = 0x40 | a[0] | a[1] << 2;
        } else if (p->type == T_CONV) { double r = pin_ohms(p, 15); s->addr = r > 6e3 && r < 6.4e3 ? 0x74 : r > 24e3 && r < 26e3 ? 0x75 : -1; if (s->addr < 0) finding("i2c", "%s: MODE has %.1f k, which is none of table 7-4's", p->ref, r / 1e3); }
        else if (p->type != T_QWIIC || !s) continue;
        int bus = bus_of(p, s);
        if (bus < 0) finding("i2c", "%s: its SDA and SCL are on no bus of the controller", p->ref);
        p->tag |= (bus < 0 ? 7 : bus) << 8;
    }
    wires = (wires_t){w_line, w_held, w_on, w_lockout, w_input, w_apart, w_closed};
    model_pressed = bench_tick;
    model_start();
}
void emu_tag(int k, int tag) { parts[k]->tag = tag; }
int emu_part_level(int type, int index, int pin) { part *p = only(type, index); return p ? pin_level(p, pin) : -1; }
double emu_part_volts(int type, int index, int pin) { part *p = only(type, index); return p ? pin_volts(p, pin) : 0; }
double emu_led_ns(int k) { u64 v = k == 0 ? led_low_min : k < 3 ? led_high_min[k - 1] : led_high_max[k - 3]; return (double)v / 12; }
