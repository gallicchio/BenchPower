#include "outlet.h"
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "analog.h"
#include "board_pins.h"
#include "errors.h"
#include "hal.h"
#include "lines.h"
#include "monitor.h"
#include "supply.h"
#include "util.h"

outlet outlets[N_OUTLET];
usb_port ports[8];
supply_state sup[4];
float budget_most;
const char *const why_words[] = {"NONE", "LIMIT", "FUSE", "BUTTON", "INPUT", "RAIL5", "LOST", "HOT", "HOST", "UNPLUGGED"};

#define V_RAIL 5.21f                    /* docs/DESIGN_NUMBERS.md */
#define EFF_RAIL 0.90f                  /* est. of both converters, on the careful side */
#define EFF_SUPPLY 0.92f
#define OWN_WATTS 7.0f
#define BUDGET_WATTS 228.0f             /* 20 A at the 11.4 V that a 12 V supply may sag to */
#define RAIL_AMPS 8.0f                  /* with these a USB-C port at 3 A still has 4.75 V, and the converter stays cool: docs/DESIGN_NUMBERS.md */
#define OUT12_AMPS 8.0f
#define SUPPLY_WATTS 60.0f
#define INPUT_TRIP 21.0f                /* A: above these everything goes off, in hardware */
#define RAIL_TRIP 10.0f                 /* under the converter's own limit, 10.9 A at the least, which hiccups and says nothing (gen/design.py) */
#define RISE_US 80000                   /* the fuses rise at 0.43 V/ms: 28 ms for 12 V; twice that for a big capacitor, and a margin */
#define DATA_AFTER_US 20000
#define LOCKED_VOLTS 5.25f              /* what a locked port may be told; its comparator opens at 5.52 to 5.89 V and closes again only under 5.02 to 5.37: 5.4 V, as it was until
                                         * the second review, was 10 mV under the lowest with the converter's 2 %, and a port that opened once stayed open */
#define LOCKED_READS 5.52f              /* and what may stand there when it is switched on: the converter's 2 % */
#define PORT_LEAST 2.8f                 /* its fuse needs 2.7 */
/* C at the thermistor of the 5 V converter, of the supplies and of the input: above it everything goes off. They watch the board: with all that the budget allows, in a room
   of 40 C, sim/thermal.py finds 84 at the 5 V converter's and 80 at the supplies', and no chip over 125. One supply alone that has gone wrong is not seen there in time: its chip
   stops itself at 175. To be set again from the first board (bringup/steps.py, "The supplies' heat") */
static const float hot_limit[] = {[T_5V] = 90.0f, [T_SUPPLIES] = 85.0f, [T_INPUT] = 95.0f};

static bool is_usb(unsigned o) { return o < OUT1; }
static bool is_12v(unsigned o) { return o >= OUT1 && o < SUP1; }
static bool is_c(unsigned o) { return o >= 4 && o < 8; }

__attribute__((noinline)) void outlet_name(unsigned o, char *out)     /* inlined, GCC 14 takes its two monitors for outlets */
{
    if (o == MON_5V)
        strcpy(out, "RAIL5");
    else if (o == MON_IN)
        strcpy(out, "INPUT");
    else
        sprintf(out, "%s%u", is_usb(o) ? "USB" : is_12v(o) ? "OUT" : "SUP", o % 8 + 1);
}

unsigned stops;
why stop_why;

bool stop_clear(unsigned which)
{
    if (stop_why == WHY_NONE)
        return true;
    if (which != stops)
        return err(E_CONFLICT, "the stop that holds is number %u", stops);
    if (held_off())
        return err(E_ALL_OFF, "the all-off line is held low");
    stop_why = WHY_NONE;
    return true;
}

/* What a supply gives now: what it was told, or what its monitor finds there if it has not come down yet. */
static float present(int s)
{
    const float told = fmaxf(sup[s].volts, sup[s].at), found = readings[SUP1 + s].v;
    return outlets[SUP1 + s].on && found > 1.03f * told + 0.2f ? found : told;
}

static bool bad_line(unsigned o)
{
    char n[8];
    outlet_name(o, n);
    return err(E_HARDWARE, "%s: the expander does not answer", n);
}

/* ---- what may be promised */

static float watts_of(unsigned o, float limit)
{
    if (is_usb(o))
        return ports[o].from == FROM_SUPPLY ? 0 : limit * V_RAIL / EFF_RAIL;        /* a supply's own promise covers it */
    if (is_12v(o))
        return limit * 12;
    return present((int)(o - SUP1)) * limit / EFF_SUPPLY;       /* on its way down it still gives what it had */
}

float budget_watts(void)
{
    float w = OWN_WATTS;
    for (unsigned o = 0; o < N_OUTLET; o++)
        if (outlets[o].on)
            w += watts_of(o, outlets[o].limit);
    return w;
}

/* May outlet o be on with this limit, beside what is on already? */
static bool fits(unsigned o, float limit)
{
    float rail = 0, out12 = 0, w = OWN_WATTS + watts_of(o, limit);
    for (unsigned k = 0; k < N_OUTLET; k++) {
        bool on = outlets[k].on || k == o;
        float a = k == o ? limit : outlets[k].limit;
        if (!on)
            continue;
        rail += is_usb(k) && ports[k].from == FROM_RAIL ? a : 0;
        out12 += is_12v(k) ? a : 0;
        w += k == o ? 0 : watts_of(k, a);
    }
    char n[8], x[24];
    outlet_name(o, n);
    if (rail > RAIL_AMPS + 1e-3f)
        return err(E_BUDGET, "%s: the 5 V limits would add up to %s A of 8; :LIMit on one that needs less", n, fmt_fixed(x, (double)rail, 2));
    if (out12 > OUT12_AMPS + 1e-3f)
        return err(E_BUDGET, "%s: the 12 V limits would add up to %s A of 8; :LIMit on one that needs less", n, fmt_fixed(x, (double)out12, 2));
    if (w > budget_most)
        return err(E_BUDGET, "%s: the input would have to promise %s W; lower a limit", n, fmt_fixed(x, (double)w, 0));
    return true;
}

static bool supply_fits(int s, float volts, float amps)
{
    char x[24], y[24];
    const float high = outlets[SUP1 + s].on ? fmaxf(volts, present(s)) : volts;
    if (high * amps > SUPPLY_WATTS * 1.001f)
        return err(E_BUDGET, "SUP%d: %s W of 60 at %s V; lower its limit or its voltage first", s + 1, fmt_fixed(x, (double)(high * amps), 1), fmt_fixed(y, (double)high, 1));
    return true;
}

/* ---- CC: what a USB-C port says it can give */

static bool gone(unsigned o, why because, const char *what);

static bool cc_drive(int p, float amps, int side)
{
    int n = amps <= 0 ? 0 : amps < 1 ? 1 : amps < 2 ? 2 : 3;
    bool ok = true;
    for (int w = 0; w < 2; w++)
        for (int k = 0; k < 3; k++) {
            unsigned line = cc_line[p - 4][w][k];
            bool pull = k < n && side != 2 - w;                     /* side 1: A only, so not w = 1; side 2: B only */
            ok &= pull ? line_drive(line, true) : line_float(line);
        }
    return ok;
}

/* What the expander still drives, after a restart. False if that is none of the patterns above. */
static bool cc_adopt(int p)
{
    int n[2];
    for (int w = 0; w < 2; w++) {
        unsigned set = 0;
        for (unsigned k = 0; k < 3; k++) {
            int is = line_state(cc_line[p - 4][w][k]);
            if (is == 0)
                return false;
            set |= (unsigned)(is == 1) << k;
        }
        if (set & (set + 1))
            return false;
        n[w] = set == 0 ? 0 : set == 1 ? 1 : set == 3 ? 2 : 3;
    }
    if (n[0] && n[1] && n[0] != n[1])
        return false;
    ports[p].cc = (const float[]){0, 0.5f, 1.5f, 3}[n[0] | n[1]];
    ports[p].cc_side = n[0] == n[1] ? 0 : n[0] ? 1 : 2;
    return true;
}

/* A device's 5.1 k on a CC wire pulls our own pull-up down: which wire, so which way round the plug is. A cable's marker, 1 k on the other wire,
 * pulls lower than any device may, and is none. */
unsigned port_attached(int p)
{
    const float most = ports[p].cc < 2 ? 1.6f : 2.6f;                               /* USB Type-C: above it, nothing is attached */
    const float least = ports[p].cc < 1 ? 0.2f : ports[p].cc < 2 ? 0.4f : 0.8f;     /* and below it, a marker or a short circuit */
    unsigned found = 0;
    for (int w = 0; w < 2; w++)
        if (ports[p].cc > 0 && ports[p].cc_side != 2 - w) {
            const float v = analog_volts(level_at[p][2 + w]);
            found |= (unsigned)(v > least && v < most) << w;
        }
    return found;
}

bool port_cc(int p, float amps, int side)
{
    if (!is_c((unsigned)p))
        return err(E_CONFLICT, "USB%d is USB-A and has no CC", p + 1);
    if (outlets[p].on) {
        if (!cc_drive(p, amps, side))                               /* some of its six lines may have changed: whether a board is there cannot be told by them */
            return gone((unsigned)p, WHY_LOST, "its new offer on CC did not reach it");
        ports[p].seen = false;                                      /* to be found again under the new offer */
    }
    ports[p].cc = amps;
    ports[p].cc_side = side;
    return true;
}

/* ---- D+ and D- */

bool port_data(int p, bool connected)
{
    if (!line_drive(data_line[p], !(connected && outlets[p].on)))
        return bad_line((unsigned)p);
    ports[p].data = connected;
    return true;
}

/* A hub that comes out of its reset reads D+ and D- of each port as a strap: both high, and the port is disabled until the next reset (USB2514B, section 3.3
 * and table 5-1). A board that pulls both up would do that, so the four switches of a hub are open while it wakes, and closed again as they were. */
bool ports_data_held(int first, bool open)
{
    bool ok = true;
    for (int p = first; p < first + 4; p++)
        if (ports[p].data && outlets[p].on)
            ok &= line_drive(data_line[p], open) || bad_line((unsigned)p);
    return ok;
}

/* Exchanged while disconnected: a device must never see a half of each. */
bool port_swap(int p, bool swapped)
{
    bool was = line_state(data_line[p]) == 0;
    bool ok = !was || line_drive(data_line[p], true);
    ok = ok && line_drive(swap_line[p], swapped);
    if (ok)
        ports[p].swap = swapped;
    if (was) {
        hal_delay_us(20000);
        ok &= line_drive(data_line[p], false);
    }
    return ok || bad_line((unsigned)p);
}

bool port_source(int p, source from)
{
    if (from == FROM_SUPPLY && !is_c((unsigned)p))
        return err(E_CONFLICT, "USB%d is USB-A: only USB5 to USB8 can take a supply", p + 1);
    if (outlets[p].on && ports[p].from != from)
        return err(E_CONFLICT, "USB%d is on: switch it off first", p + 1);
    ports[p].from = from;
    return true;
}

bool port_unlock(int p, bool on)
{
    if (!is_c((unsigned)p))
        return err(E_CONFLICT, "USB%d is USB-A and always at 5 V", p + 1);
    if (outlets[p].on && !on && ports[p].from == FROM_SUPPLY && present(p - 4) > LOCKED_VOLTS + 1e-3f)
        return err(E_CONFLICT, "USB%d is on above 5.25 V", p + 1);
    if (on && !may_switch("the lock"))
        return false;
    if (!line_drive(unlock_line[p - 4], on))
        return bad_line((unsigned)p);
    ports[p].unlocked = on;
    return true;
}

/* ---- on and off */

static unsigned power_line(unsigned o)
{
    return is_c(o) && ports[o].from == FROM_SUPPLY ? psv_line[o - 4] : enable_line[o];
}

/* Data first, as an unplugged cable does it, and then the enable, whatever the data said; then the CC. The monitor's alarm is
 * cleared last, now that clearing it can switch nothing on. Returns whether the alarm was up. */
static bool release(unsigned o, bool *ok)
{
    bool data = !is_usb(o) || line_drive(data_line[o], true);
    *ok = line_drive(enable_line[o], false);
    if (is_c(o))
        *ok &= line_drive(psv_line[o - 4], false);
    if (is_usb(o)) {
        if (is_c(o)) {
            *ok &= cc_drive((int)o, 0, 0) && line_drive(unlock_line[o - 4], false);
            ports[o].unlocked = false;
        }
    }
    outlets[o].on = false;
    outlets[o].low = 0;
    if (!*ok && held_off())                             /* the stop: its expander is in reset, and everything is off by that. outlets_task() finds out who it was */
        return false;
    if (!*ok) {                                         /* an enable that may still be high: off is to mean off, so the wire that needs no bus */
        everything_off(WHY_LOST);
        return false;
    }
    *ok = data;
    return monitor_alarm(o);
}

static void dependents_off(unsigned o);

/* A supply's 250 uF. Its converter empties them, but only with its enable high and its output off: 125 ms from 20 V at the most, after which nothing
 * is left for the next board on that jack. With the enable low a resistor does it, in 3.8 s. What another source holds up stays: false then. */
#define EMPTY_VOLTS 0.8f
#define EMPTY_US 200000
#define FALL_US 2000000                 /* and with its output on, from 20 V to 5.5 V by the resistor alone: 1.4 s */
static bool falls_to(unsigned o, float volts, uint64_t within)
{
    const uint64_t start = hal_us();
    while (monitor_read(o)) {
        if (readings[o].v < volts)
            return true;
        if (hal_us() - start > within)
            return false;
        hal_poll();
    }
    return false;
}

static void empty(unsigned o)
{
    if (o >= SUP1 && outlets[o].on && supply_output((int)(o - SUP1), false))
        falls_to(o, EMPTY_VOLTS, EMPTY_US);
}

/* Off is not yet safe: a USB-C jack has 22 uF and 4.7 k of its own behind the fuses, 0.13 s from 20 V, and a board may hold either kind of jack up. */
#define JACK_US 400000
static bool still_live(unsigned o)
{
    const float safe = o >= SUP1 ? EMPTY_VOLTS + 0.2f : LOCKED_READS;
    char n[8], v[24];
    if (o < SUP1 && !is_c(o))
        return false;
    if (falls_to(o, safe, JACK_US))
        return false;
    outlet_name(o, n);
    if (readings[o].good)
        err(E_CONFLICT, "%s is off, and %s V stand on it: from a board?", n, fmt_fixed(v, (double)readings[o].v, 2));
    else
        err(E_HARDWARE, "%s is off, and its monitor does not say what stands on it", n);
    return true;
}

/* After the wire has switched everything off: the same, all four at once. An enabled converter does nothing until it is told to. */
static void empty_supplies(void)
{
    bool full[4];
    for (int s = 0; s < 4; s++) {
        unsigned o = SUP1 + (unsigned)s;
        full[s] = monitor_read(o) && readings[o].v > EMPTY_VOLTS && line_drive(enable_line[o], true);
    }
    hal_delay_us(2000);
    for (int s = 0; s < 4; s++)
        full[s] = full[s] && supply_output(s, false);
    for (int s = 0; s < 4; s++)
        if (full[s])
            falls_to(SUP1 + (unsigned)s, EMPTY_VOLTS, EMPTY_US);
    for (int s = 0; s < 4; s++)
        line_drive(enable_line[SUP1 + s], false);
}

bool outlet_off(unsigned o)
{
    bool ok;
    dependents_off(o);
    empty(o);
    release(o, &ok);
    outlets[o].tripped = WHY_NONE;
    if (o >= SUP1)
        sup[o - SUP1].at = 0;
    if (!ok)
        return bad_line(o);
    return !still_live(o);
}

/* A port fed by a supply goes off before the supply does. */
static void dependents_off(unsigned o)
{
    if (o >= SUP1) {
        unsigned p = o - SUP1 + 4;
        if (outlets[p].on && ports[p].from == FROM_SUPPLY)
            outlet_off(p);
    }
}

/* ALLOFF_N has 3.4 k and 100 nF (10 k until the second review): it falls at once and rises in a third of a millisecond. This controller may read "high" from
 * 0.8 V on, 0.1 ms after it was let go, and the expanders leave their reset at up to 2.3 V, 0.4 ms after: until then it counts as low, or chips that are only being held look like chips that are broken.
 * The time runs from the first look that finds it high: at the last one that found it low the button may have had some milliseconds to go. */
#define WIRE_RISES_US 3000
static uint64_t wire_up_at;
static bool wire_was_low, wire_up, wire_fell;           /* fell: since outlets_task() last looked, however short */
static void wire_look(void)
{
    const bool edge = hal_fell(PIN_ALLOFF_N);
    const bool high = hal_get(PIN_ALLOFF_N);
    if (high && (edge || !wire_up))
        wire_up_at = hal_us();
    wire_was_low |= edge || !high;
    wire_up = high;
    wire_fell |= edge;
}
bool held_off(void)
{
    wire_look();
    wire_was_low = wire_was_low && !(wire_up && hal_us() - wire_up_at >= WIRE_RISES_US);
    return wire_was_low;
}

/* A supply's converter holds its limit; the monitor stands 20 % above it and switches it off if the converter does not. */
static float guard_amps(unsigned o, float amps) { return o >= SUP1 ? fminf(amps * 1.2f + 0.05f, monitor_limit_most(o)) : amps; }
static bool guard(unsigned o, float amps) { return monitor_limit(o, guard_amps(o, amps)); }

/* The input's and the 5 V rail's: above these limits everything goes off, by their two chips alone. */
static float shared_trip(unsigned m) { return m == MON_IN ? INPUT_TRIP : RAIL_TRIP; }
static bool shared_holds(unsigned m) { return monitor_holds(m, shared_trip(m)); }
static bool shared_set(unsigned m) { return monitor_start(m) && monitor_limit(m, shared_trip(m)); }

/* The thermistors: hot until it is 10 C cooler; one that is broken counts as hot, or it would protect nothing. */
#define COOLER 10.0f
static bool hot[N_TEMP];
static const char *const hot_at[N_TEMP] = {[T_5V] = "5 V converter", [T_SUPPLIES] = "supplies", [T_INPUT] = "input"};
static bool warms(unsigned t, unsigned o) { return t == T_INPUT || (t == T_5V && is_usb(o) && ports[o].from == FROM_RAIL) || (t == T_SUPPLIES && o >= SUP1); }
static bool cool(unsigned o, const char *n)
{
    char x[24];
    for (unsigned t = T_5V; t <= T_INPUT; t++) {
        const float c = analog_celsius(t);
        if (warms(t, o) && (hot[t] || !(c < hot_limit[t])))
            return err(E_HARDWARE, "%s: the thermistor at the %s says %s C: not switched on", n, hot_at[t], fmt_fixed(x, (double)c, 1));
    }
    return true;
}

bool may_switch(const char *what)
{
    char x[24];
    if (held_off())
        return err(E_ALL_OFF, "%s: the all-off line is held low", what);
    if (stop_why != WHY_NONE)
        return err(E_ALL_OFF, "%s: everything went off (%s), and that holds until :STOP:CLEar %u", what, why_words[stop_why], stops);
    for (unsigned t = T_5V; t <= T_INPUT; t++) {                                /* real heat stops everything; a sensor that is broken, what it watches */
        const float c = analog_celsius(t);
        if (!isnan(c) && c > hot_limit[t] - (hot[t] ? COOLER : 0))
            return err(E_HARDWARE, "%s: %s C at the %s: not switched on", what, fmt_fixed(x, (double)c, 1), hot_at[t]);
    }
    return true;
}

static bool begin(unsigned o)
{
    char n[8];
    outlet_name(o, n);
    if (!may_switch(n))
        return false;
    if (lines_check(enable_line[o] / 16) != LINES_GOOD)
        return bad_line(o);
    if (!cool(o, n))
        return false;
    if (!shared_holds(MON_IN) && !shared_set(MON_IN))
        return err(E_HARDWARE, "%s: the input's monitor does not answer: nothing is switched on without its limit", n);
    if (is_usb(o) && ports[o].from == FROM_RAIL && !shared_holds(MON_5V) && !shared_set(MON_5V))
        return err(E_HARDWARE, "%s: the 5 V rail's monitor does not answer: not switched on without its limit", n);
    if (!monitor_start(o) || !guard(o, outlets[o].limit))
        return err(E_HARDWARE, "%s: its monitor does not answer: not switched on without a limit", n);
    if (!monitor_armed(o))                              /* off now: an old alarm goes */
        return err(E_HARDWARE, "%s: its monitor does not take its limit: not switched on", n);
    readings[o].peak = 0;
    outlets[o].tripped = WHY_NONE;
    outlets[o].low = 0;
    return true;
}

static bool supply_on(int s)
{
    unsigned o = SUP1 + (unsigned)s;
    float start = sup[s].ramp > 0 ? fminf(0.8f, sup[s].volts) : sup[s].volts;
    if (!line_drive(enable_line[o], true))
        return bad_line(o);
    hal_delay_us(2000);                                 /* its supply VCC rises and its registers answer */
    const bool set = supply_begin(s, sup[s].range, start, outlets[o].limit);
    if (set && !falls_to(o, start + 0.5f, EMPTY_US)) {          /* it can give current and take none: not onto a live wire, and not where nobody can say */
        char v[24];
        bool ok;
        release(o, &ok);
        if (!readings[o].good)
            return err(E_HARDWARE, "SUP%d: its monitor does not say what stands on it: not switched on", s + 1);
        return err(E_CONFLICT, "SUP%d: %s V stand on it from outside: not switched on", s + 1, fmt_fixed(v, (double)readings[o].v, 2));
    }
    if (!set || !supply_output(s, true)) {
        bool ok;
        release(o, &ok);
        return err(E_HARDWARE, "SUP%d does not take its settings: off", s + 1);
    }
    sup[s].at = start;
    return true;
}

bool outlet_on(unsigned o)
{
    if (outlets[o].on)
        return true;
    if (o >= SUP1) {
        if (sup[o - SUP1].volts <= 0)
            return err(E_CONFLICT, "SUP%d: set its voltage first", o - SUP1 + 1);
        if (!supply_fits((int)(o - SUP1), sup[o - SUP1].volts, outlets[o].limit))
            return false;
    }
    if (is_c(o) && ports[o].from == FROM_SUPPLY) {
        const supply_state *s = &sup[o - 4];
        if (!outlets[SUP1 + o - 4].on)
            return err(E_CONFLICT, "USB%d takes SUP%d, which is off", o + 1, o - 3);
        if (fmaxf(s->volts, s->at) > LOCKED_VOLTS + 1e-3f && !ports[o].unlocked)
            return err(E_LOCKED, "USB%d: SUP%d is above 5.25 V; :PORT:UNLock first if the board wants that", o + 1, o - 3);
        if (!ports[o].unlocked && !falls_to(SUP1 + o - 4, LOCKED_READS, FALL_US))
            return err(E_LOCKED, "USB%d: more than 5.5 V still stand on SUP%d", o + 1, o - 3);
        if (s->at < PORT_LEAST)
            return err(E_CONFLICT, "USB%d: its fuse needs 2.8 V or more from SUP%d", o + 1, o - 3);
    }
    if (is_c(o) && !ports[o].unlocked && !falls_to(o, LOCKED_READS, JACK_US))      /* its jack, and not only what feeds it */
        return err(E_LOCKED, "USB%d: more than 5.5 V stand on its jack, or its monitor does not say", o + 1);
    if (!fits(o, outlets[o].limit) || !begin(o))
        return false;
    if (o >= SUP1) {
        if (!supply_on((int)(o - SUP1)))
            return false;
    } else {
        bool ok;
        if ((is_c(o) && ports[o].cc > 0 && !cc_drive((int)o, ports[o].cc, ports[o].cc_side)) || !line_drive(power_line(o), true)) {
            release(o, &ok);
            return bad_line(o);
        }
    }
    outlets[o].on = true;
    outlets[o].since = hal_us();
    if (is_usb(o)) {
        ports[o].seen = false;
        ports[o].missing = 0;
    }
    if (is_usb(o) && ports[o].data) {                   /* power, then data, as a plug's longer pins do it */
        while (hal_us() - outlets[o].since < DATA_AFTER_US)
            hal_poll();
        if (outlets[o].on && !line_drive(data_line[o], false)) {      /* it may have tripped meanwhile; and an error leaves nothing half on */
            bool ok;
            release(o, &ok);
            return bad_line(o);
        }
    }
    return true;
}

/* A running supply told to hold less: the converter first. Its monitor follows when the current has come down (the capacitors, the board's
 * too, give more for a while), for it switches off what is over its limit. After LOWER_US it follows in any case. */
#define LOWER_US 300000
static bool lower(unsigned o, float amps)
{
    const uint64_t start = hal_us();
    if (!supply_amps((int)(o - SUP1), amps))
        return false;
    while (outlets[o].on && hal_us() - start < LOWER_US) {
        if (!monitor_read(o))
            return false;
        if (readings[o].i < amps * 1.1f + 0.02f)
            break;
        hal_poll();
    }
    return true;
}

/* A: a USB-C port 3.3 from either source (a cable without a marker is made for 3, and the copper from the supplies is checked at 3.3: sim/pi/dc.py) */
float outlet_limit_most(unsigned o) { return is_c(o) ? MOST_USBC : is_usb(o) ? MOST_USBA : is_12v(o) ? MOST_OUT12 : MOST_SUP; }

bool outlet_limit(unsigned o, float amps)
{
    char n[8];
    outlet_name(o, n);
    if (o >= SUP1)                                      /* its converter counts in steps of 50 mA: never more than was asked for */
        amps = floorf(amps * 20 + 1e-4f) / 20;              /* the 1e-4 only for what a float makes of 0.15 */
    if (outlets[o].on && !fits(o, amps))
        return false;
    if (o >= SUP1 && !supply_fits((int)(o - SUP1), sup[o - SUP1].volts, amps))
        return false;
    if (outlets[o].on) {
        const bool sup_lower = o >= SUP1 && amps < outlets[o].limit;
        if ((sup_lower && !lower(o, amps)) || !guard(o, amps) || (o >= SUP1 && !sup_lower && !supply_amps((int)(o - SUP1), amps)))
            return gone(o, WHY_LOST, "its new limit cannot be read back");      /* the old one may hold, or the new one, or none */
    }
    outlets[o].limit = amps;
    return true;
}

/* ---- the supplies' voltage */

bool supply_set_ceiling(int s, float volts)
{
    if (outlets[SUP1 + s].on)
        return err(E_CONFLICT, "SUP%d is on: switch it off first", s + 1);
    if (sup[s].volts > volts)
        return err(E_CONFLICT, "SUP%d is set above that", s + 1);
    sup[s].ceiling = volts;
    sup[s].range = supply_range(volts);
    return true;
}

bool supply_set_volts(int s, float volts)
{
    unsigned o = SUP1 + (unsigned)s, p = (unsigned)s + 4;
    char x[24];
    if (volts > sup[s].ceiling + 1e-3f)
        return err(E_RANGE, "SUP%d may go up to %s V: :SUPPly:CEILing, while it is off", s + 1, fmt_fixed(x, (double)sup[s].ceiling, 2));
    if (!supply_fits(s, volts, outlets[o].limit))
        return false;
    if (outlets[p].on && ports[p].from == FROM_SUPPLY && volts > LOCKED_VOLTS + 1e-3f && !ports[p].unlocked)
        return err(E_LOCKED, "USB%u takes this supply and is locked to 5.25 V", p + 1);
    if (outlets[p].on && ports[p].from == FROM_SUPPLY && volts < PORT_LEAST)
        return err(E_CONFLICT, "USB%u takes this supply, and its fuse needs 2.8 V: switch the port off first", p + 1);
    float was = sup[s].volts;
    sup[s].volts = volts;
    if (!outlets[o].on)
        return true;
    if (!fits(o, outlets[o].limit)) {
        sup[s].volts = was;
        return false;
    }
    outlets[o].since = hal_us();
    if (sup[s].ramp > 0)
        return true;                                    /* the task takes it there */
    if (!supply_volts(s, sup[s].range, volts))
        return gone(o, WHY_LOST, "its new voltage cannot be read back");        /* it may stand at either */
    sup[s].at = volts;
    return true;
}

static void ramps(void)
{
    static uint64_t last[4];
    uint64_t now = hal_us();
    for (int s = 0; s < 4; s++) {
        supply_state *u = &sup[s];
        float dt = (float)(now - last[s]) * 1e-6f;
        if (!outlets[SUP1 + s].on || u->at == u->volts) {
            last[s] = now;
            continue;
        }
        float move = u->ramp > 0 ? u->ramp * dt : 100;              /* RAMP 0 in the middle of one: the rest at once */
        if (move < 0.005f && fabsf(u->volts - u->at) > 0.005f)      /* smaller than a step of the finest range */
            continue;
        last[s] = now;
        float to = u->volts > u->at ? fminf(u->volts, u->at + move) : fmaxf(u->volts, u->at - move);
        if (supply_volts(s, u->range, to)) {
            u->at = to;
            outlets[SUP1 + s].since = now;
        } else {
            gone(SUP1 + (unsigned)s, WHY_LOST, "its ramp cannot be read back");
        }
    }
}

/* ---- what goes off by itself */

static bool gone(unsigned o, why because, const char *what)
{
    char n[8], a[24], v[24];
    bool ok;
    if (held_off())                                     /* the stop came down between two looks at it: that switched it off, and no part is to blame */
        return false;
    outlet_name(o, n);
    const float last = readings[o].v;
    dependents_off(o);
    empty(o);
    bool alarm = release(o, &ok);
    if (because == WHY_FUSE)                            /* off without having been told: by its monitor's alarm, or else by its fuse; and a supply has no fuse */
        because = alarm ? WHY_LIMIT : o >= SUP1 ? WHY_LOST : WHY_FUSE;
    outlets[o].tripped = because;
    if (o >= SUP1)
        sup[o - SUP1].at = 0;
    if (because == WHY_LIMIT)
        return err(E_TRIPPED, "%s went over its limit of %s A", n, fmt_fixed(a, (double)outlets[o].limit, 3));
    return err(E_TRIPPED, "%s: %s; its last reading was %s V", n, what, fmt_fixed(v, (double)last, 3));
}

static float floor_of(unsigned o)
{
    if (is_12v(o))
        return 8.0f;
    if (is_c(o) && ports[o].from == FROM_SUPPLY)
        return 0.5f * readings[SUP1 + o - 4].v;
    return 3.5f;
}

static void watch(unsigned o)
{
    outlet *u = &outlets[o];
    if (!u->on)
        return;
    if (o >= SUP1) {                                    /* holding its current is what a supply is for: only a lost chip is a trip */
        int s = (int)(o - SUP1);
        if (hal_us() - u->since > 5000 && supply_lost(s))
            gone(o, WHY_FUSE, "its converter was switched off, or lost its settings");
        else {
            bool over = false;
            supply_status(s, &sup[s].limiting, &over);
            if (held_off())                             /* the stop came down while it answered: its enable went, and what was read is the bus's ones, not its flags */
                return;
            if (over && !sup[s].over)                   /* the converter has stopped by itself, at 23 V: only a board does that */
                err(E_HARDWARE, "SUP%d: more than 22 V stood on its output", s + 1);
            sup[s].over = over;
        }
        return;
    }
    if (hal_us() - u->since < RISE_US)
        return;
    u->low = readings[o].v < floor_of(o) ? u->low + 1 : 0;
    if (u->low >= 2) {
        gone(o, WHY_FUSE, "its electronic fuse opened");
        return;
    }
    /* Unlocked, for the board that is there: when it is pulled out the port goes off, before another one can be plugged into 20 V. A plug lets go of CC first. */
    if (is_c(o) && ports[o].unlocked) {
        const bool there = port_attached((int)o) != 0;
        ports[o].seen |= there;
        ports[o].missing = there || !ports[o].seen ? 0 : ports[o].missing + 1;
        if (ports[o].missing >= 5)
            gone(o, WHY_UNPLUGGED, "its board was pulled out while the port was unlocked");
    }
}

static unsigned all_are_off(why because)
{
    const bool held = held_off();                       /* then the chips are in reset and do not answer */
    unsigned missed;
    const unsigned bad = lines_let_go(&missed);
    for (unsigned x = 0; x < N_EXPANDER; x++)
        if (missed >> x & 1)                            /* the wire is there for when no firmware runs: a break in it must not stay hidden behind the firmware */
            err(E_HARDWARE, "the all-off wire did not switch expander X%u off: the firmware did", x + 1);
    if (because != WHY_NONE) {
        stops++;
        stop_why = because;
    }
    for (unsigned o = 0; o < N_OUTLET; o++) {
        if (outlets[o].on)
            outlets[o].tripped = because;
        outlets[o].on = false;
        outlets[o].low = 0;
        if (held || !((bad >> enable_line[o] / 16 | (is_c(o) ? bad >> psv_line[o - 4] / 16 : 0)) & 1))
            monitor_alarm(o);                           /* not where an enable may still be high: there an alarm is what keeps it off */
    }
    for (int p = 0; p < 8; p++)
        ports[p].swap = ports[p].unlocked = false;
    for (int s = 0; s < 4; s++)
        sup[s].at = 0;
    return bad;
}

/* The line that the button, the input's monitor and the rail's monitor share has been low: the expanders are inputs again and
 * everything is off. Find out who it was; a monitor's alarm holds the line until it is read. */
static void line_was_low(void)
{
    static uint64_t last;
    const bool again = stop_why != WHY_NONE && hal_us() - last < 100000;        /* a button bounces: one stop */
    last = hal_us();
    if (again) {
        all_are_off(WHY_NONE);
        return;
    }
    why because = monitor_alarm(MON_IN) ? WHY_INPUT : monitor_alarm(MON_5V) ? WHY_RAIL5 : WHY_BUTTON;
    all_are_off(because);
    err(E_ALL_OFF, because == WHY_INPUT ? "the input went over 21 A" : because == WHY_RAIL5 ? "the 5 V rail went over 10 A" : "the button");
}

bool everything_off(why because)
{
    hal_pull_low(PIN_ALLOFF_N, true);
    hal_delay_us(1000);
    hal_pull_low(PIN_ALLOFF_N, false);
    for (int k = 0; k < 50 && held_off(); k++)          /* the button may be down as well */
        hal_delay_us(1000);
    monitor_alarm(MON_IN);
    monitor_alarm(MON_5V);
    const unsigned bad = all_are_off(because);          /* an expander whose reset has failed was told in words, and looked at */
    wire_look();
    wire_fell = false;                                  /* that was us */
    for (unsigned o = 0; o < N_OUTLET; o++)
        if (!held_off() && bad >> enable_line[o] / 16 & 1)
            return bad_line(o);
    if (!held_off())
        empty_supplies();
    return true;
}

static void temperatures(void)
{
    static uint64_t last;
    static unsigned blind[N_TEMP];                      /* readings in a row that were none */
    if (hal_us() - last < 1000000)
        return;
    last = hal_us();
    for (unsigned t = T_5V; t <= T_INPUT; t++) {
        const float c = analog_celsius(t);
        bool any = false;
        blind[t] = isnan(c) ? blind[t] + 1 : 0;
        if (blind[t] < 2 && !(c > hot_limit[t])) {
            hot[t] = hot[t] && !(c < hot_limit[t] - COOLER);
            continue;
        }
        hot[t] = true;
        any = !blind[t] && lines_any_on();                  /* contacts and Qwiic too */
        for (unsigned o = 0; o < N_OUTLET; o++)
            any |= outlets[o].on && (!blind[t] || warms(t, o));
        if (any) {
            char x[24];
            everything_off(WHY_HOT);
            if (blind[t])
                err(E_ALL_OFF, "the thermistor at the %s does not read", hot_at[t]);
            else
                err(E_ALL_OFF, "%s C at the %s", fmt_fixed(x, (double)c, 1), hot_at[t]);
        }
    }
}

/* Do the monitors still hold their limits? One that lost its registers reads on and stops nothing. */
static void limits(void)
{
    static unsigned next;
    static bool said[2];
    unsigned m = next++ % N_MONITOR;
    if (m < N_OUTLET) {
        float a = guard_amps(m, outlets[m].limit);
        if (outlets[m].on && !monitor_holds(m, a) && !monitor_holds(m, a))
            gone(m, WHY_LOST, "its monitor lost its limit");
        return;
    }
    bool *once = &said[m == MON_IN];
    const char *what = m == MON_IN ? "input" : "5 V rail";
    if (shared_holds(m) || shared_holds(m)) {
        *once = false;
    } else if (shared_set(m)) {
        err(E_HARDWARE, "the %s's monitor had lost its limit; it is set again", what);
    } else {
        if (!*once)
            err(E_HARDWARE, "the %s's monitor does not answer: its limit may be gone", what);
        *once = true;
        for (unsigned o = 0; o < N_OUTLET; o++)         /* what hangs on it goes off, as an outlet does whose own is silent */
            if (outlets[o].on && (m == MON_IN || (is_usb(o) && ports[o].from == FROM_RAIL)))
                gone(o, WHY_LOST, "a shared limit is gone");
    }
}

void outlets_task(void)
{
    static unsigned next, turn;
    static bool was_low;
    const bool held = held_off(), fell = wire_fell;     /* the edge also when it was too short to be seen low: the expanders saw it */
    wire_fell = false;
    if (held || fell) {
        if (!was_low || fell)
            line_was_low();
        was_low = true;
    } else {
        if (was_low)
            empty_supplies();
        was_low = false;
    }
    ramps();
    unsigned m = next;
    next = (next + 1) % N_MONITOR;
    bool good = monitor_read(m);
    if (m < N_OUTLET) {
        if (good)
            watch(m);
        else if (outlets[m].on)
            gone(m, WHY_LOST, "its monitor stopped answering");
    }
    if (turn % 4 == 2)
        limits();
    if (turn++ % 4 == 0 && !held_off()) {
        static unsigned chip, silent;                       /* silent: a bit for each expander that has been reported so */
        unsigned x = chip++ % N_EXPANDER;
        int is = lines_check(x);
        if (is == LINES_GOOD) {
            silent &= ~(1u << x);
        } else if (!held_off() && (is == LINES_CHANGED || !(silent >> x & 1))) {      /* one that lost its registers has let go of all its lines */
            err(E_HARDWARE, "expander X%u %s", x + 1, is == LINES_CHANGED ? "lost its settings" : "does not answer");
            silent |= (unsigned)(is == LINES_SILENT) << x;
            everything_off(WHY_LOST);
        }
    }
    temperatures();
}

/* ---- the start */

static void defaults(void)
{
    budget_most = BUDGET_WATTS;
    for (unsigned o = 0; o < N_OUTLET; o++)
        outlets[o] = (outlet){.limit = is_12v(o) ? 1.0f : 0.5f};
    for (int p = 0; p < 8; p++)
        ports[p] = (usb_port){.data = true, .cc = p >= 4 ? 0.5f : 0};
    for (int s = 0; s < 4; s++)
        sup[s] = (supply_state){.ceiling = 5.3f, .range = 5.3f, .ramp = 0};
}

void outlets_reset(void)
{
    everything_off(WHY_NONE);
    defaults();
}

/* The controller started again and the board did not: what is on stays on, but only what can be read back whole. A default in place of a limit that was
 * lost, or a converter that does not answer taken for one that is off, would be a guess about a board that is powered. */
static void adopt(void)
{
    const char *doubt[N_OUTLET] = {0};
    bool ok = true;
    for (int s = 0; s < 4; s++) {
        unsigned o = SUP1 + (unsigned)s;
        if (line_state(enable_line[o]) != 1)
            continue;
        outlets[o].on = true;
        if (!supply_adopt(s, &sup[s].range, &sup[s].volts, &outlets[o].limit))
            doubt[o] = "its converter did not answer after a restart, or not twice the same";
        sup[s].ceiling = sup[s].at = sup[s].volts;                          /* the ceiling it had is not known: no higher than now, until it is told to while off */
        if (!monitor_read(o) || readings[o].v > 1.03f * sup[s].volts + 0.2f)
            doubt[o] = "after a restart its voltage is not what its converter says";
    }
    for (unsigned o = 0; o < SUP1; o++) {
        bool other = is_c(o) && line_state(psv_line[o - 4]) == 1;
        outlets[o].on = other || line_state(enable_line[o]) == 1;
        if (is_c(o)) {
            ports[o].unlocked = outlets[o].on && line_state(unlock_line[o - 4]) == 1;
            if (!outlets[o].on && line_state(unlock_line[o - 4]) == 1)      /* unlocked for a board that is not on: that was for before */
                ok &= line_drive(unlock_line[o - 4], false);
        }
        if (is_usb(o) && outlets[o].on) {
            ports[o].from = other ? FROM_SUPPLY : FROM_RAIL;
            ports[o].data = line_state(data_line[o]) == 0;
            ports[o].swap = line_state(swap_line[o]) == 1;
            if (is_c(o) && !cc_adopt((int)o))
                doubt[o] = "what it offers on CC could not be read after a restart";
        }
    }
    for (unsigned o = 0; o < N_OUTLET; o++) {
        outlets[o].since = hal_us();
        if (!outlets[o].on)
            continue;
        float limit = monitor_limit_now(o);
        if (limit <= 0)
            doubt[o] = "its limit was lost before a restart";
        else if (o < SUP1)
            outlets[o].limit = fminf(limit, outlet_limit_most(o));
        if (!doubt[o] && !guard(o, outlets[o].limit))                       /* a supply's limit comes back in the converter's steps */
            doubt[o] = "its monitor did not answer after a restart";
    }
    for (unsigned o = 0; o < N_OUTLET; o++)
        if (doubt[o] && outlets[o].on) {
            monitor_read(o);
            gone(o, WHY_LOST, doubt[o]);
        }
    if (!ok)
        everything_off(WHY_LOST);
    err(E_RESTARTED, "what could be read back is on; the ceiling of a supply that is on is its voltage now; the budget, and all that is off, are at their defaults");
}

bool outlets_start(void)
{
    defaults();
    stops = 0;
    stop_why = WHY_NONE;
    bool running = lines_start();
    for (unsigned m = 0; m < N_MONITOR; m++)
        monitor_start(m);
    if (running)
        adopt();
    shared_set(MON_IN);
    shared_set(MON_5V);
    if (!running)
        for (unsigned o = 0; o < N_OUTLET; o++)
            monitor_alarm(o);
    hal_fell(PIN_ALLOFF_N);
    wire_was_low = wire_fell = false;
    return running;
}

/* ---- the lock itself */

/* What cuts a locked port off above 5.5 V is a comparator in its fuse. Nothing here ever lets it be asked, so it is asked here: with nothing plugged in,
 * the port's own supply rises in steps of 20 mV from 5.25 V until the jack no longer follows. The task that would switch a port off does not run meanwhile. */
#define LOCK_FROM LOCKED_VOLTS             /* the most that a locked port may be switched on at */
#define LOCK_TO 6.4f
bool port_lock_test(int p, float *volts)
{
    const int s = p - 4;
    const unsigned o = (unsigned)p, u = SUP1 + (unsigned)s;
    bool ok;
    if (!is_c(o))
        return err(E_CONFLICT, "USB%d is USB-A and has no lock", p + 1);
    if (outlets[o].on || outlets[u].on || ports[p].unlocked)
        return err(E_CONFLICT, "switch USB%d and SUP%d off first, and lock the port", p + 1, s + 1);
    const usb_port port_was = ports[p];
    const supply_state sup_was = sup[s];
    const float limit_was = outlets[u].limit;
    ports[p] = (usb_port){.from = FROM_SUPPLY, .cc = 0.5f};
    sup[s] = (supply_state){.volts = LOCK_FROM, .ceiling = LOCK_TO, .range = supply_range(LOCK_TO)};
    outlets[u].limit = 0.1f;
    *volts = 0;
    ok = cc_drive(p, 0.5f, 0);
    hal_delay_us(5000);
    if (!ok || port_attached(p)) {
        ok = ok ? err(E_CONFLICT, "something is plugged into USB%d", p + 1) : bad_line(o);
    } else if ((ok = outlet_on(u) && outlet_on(o))) {
        hal_delay_us(60000);
        for (float v = LOCK_FROM; ok && v < LOCK_TO && *volts <= 0; v += 0.02f) {
            ok = supply_volts(s, sup[s].range, v) && !held_off();
            sup[s].at = v;
            hal_delay_us(6000);                         /* a jack that is cut off falls by 0.3 V in this time */
            ok = ok && monitor_read(u) && monitor_read(o);
            if (ok && readings[o].v < readings[u].v - 0.15f)
                *volts = readings[u].v;
        }
        if (!ok)
            err(E_HARDWARE, "the test of USB%d's lock was broken off", p + 1);
        else if (*volts <= 0)
            ok = err(E_HARDWARE, "USB%d still follows SUP%d at 6.4 V: its lock does not work", p + 1, s + 1);
        else if (*volts < LOCK_FROM + 0.1f)
            ok = err(E_HARDWARE, "USB%d does not follow SUP%d at 5.25 V", p + 1, s + 1);
    }
    if (!outlet_off(u) || !outlet_off(o))
        ok = false;
    cc_drive(p, 0, 0);
    ports[p] = port_was;
    sup[s] = sup_was;
    outlets[u].limit = limit_was;
    return ok;
}
