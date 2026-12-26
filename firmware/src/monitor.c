#include "monitor.h"
#include "hal.h"

/* INA226 data sheet, SBOS547C, tables 7-2 to 7-15 */
enum { R_CONFIG = 0, R_SHUNT = 1, R_BUS = 2, R_MASK = 6, R_LIMIT = 7, R_MAKER = 0xfe };
/* No averaging: the limit is compared after every single shunt conversion all the same (figure 6-1), so only the conversion's own time decides how long a current may last.
 * QUICK, for the input, the 5 V rail and the supplies: shunt 332 us, bus 140 us. PATIENT, for ports and 12 V outputs: shunt 2.116 ms. A board that charges its capacitors
 * behind a switch of its own takes amperes for under a millisecond (3.9 A for 0.7 ms: ECP5-white-rabbit); 332 us of that were over any limit. An overload is off within 2.8 ms
 * at four times the limit, within 4.4 ms just over it (10 % more with the slowest chip its sheet allows; a real one was 1.8 % slow); until then, and in a short, the electronic fuse holds the current. */
#define QUICK 0x4017
#define PATIENT 0x402f
#define MASK 0x8001                 /* alarm on shunt over-voltage, latched */
#define MASK_ALARM 0x0010
#define SHUNT_LSB 2.5e-6f
#define BUS_LSB 1.25e-3f

reading readings[N_MONITOR];

static bool put(unsigned m, uint8_t reg, uint16_t v)
{
    const uint8_t w[3] = {reg, (uint8_t)(v >> 8), (uint8_t)v};
    for (int k = 0; k < 3; k++)
        if (hal_i2c(monitors[m].bus, monitors[m].addr, w, 3, 0, 0))
            return true;
    return false;
}

static bool get(unsigned m, uint8_t reg, uint16_t *v)
{
    uint8_t r[2];
    for (int k = 0; k < 3; k++)
        if (hal_i2c(monitors[m].bus, monitors[m].addr, &reg, 1, r, 2)) {
            *v = (uint16_t)(r[0] << 8 | r[1]);
            return true;
        }
    return false;
}

static float ohms(unsigned m) { return monitors[m].shunt_10uohm * 1e-5f; }

static uint16_t config_of(unsigned m) { return m < SUP1 ? PATIENT : QUICK; }

/* The INA237 has the same pins and other registers. It is told by its maker's number, which is somewhere else (3Eh); it is not
 * supported yet, and an unknown chip counts as missing, so that nothing is switched on without a limit. */
bool monitor_answers(unsigned m)
{
    uint16_t id;
    return get(m, R_MAKER, &id) && id == 0x5449;
}

bool monitor_start(unsigned m)
{
    uint16_t c;
    if (!monitor_answers(m) || !get(m, R_CONFIG, &c))
        return false;
    return c == config_of(m) || put(m, R_CONFIG, config_of(m));         /* not written without need: by the sheet's text that clears an alarm. A real one kept it (test/real_ina226): only monitor_alarm() and monitor_armed() are sure to */
}

float monitor_limit_most(unsigned m) { return 0x7fff * SHUNT_LSB / ohms(m); }

bool monitor_limit(unsigned m, float amps)
{
    float code = amps * ohms(m) / SHUNT_LSB + 0.5f;
    if (!(code >= 1) || code > 0x7fff)
        return false;
    uint16_t back;
    /* the limit, then the alarm: the mask register is written and never read here */
    return put(m, R_LIMIT, (uint16_t)code) && get(m, R_LIMIT, &back) && back == (uint16_t)code && put(m, R_MASK, MASK);
}

bool monitor_holds(unsigned m, float amps)
{
    uint16_t c, v;
    return get(m, R_CONFIG, &c) && c == config_of(m) && get(m, R_LIMIT, &v) && v == (uint16_t)(amps * ohms(m) / SHUNT_LSB + 0.5f);
}

float monitor_limit_now(unsigned m)
{
    uint16_t v, again;
    return get(m, R_LIMIT, &v) && get(m, R_LIMIT, &again) && v == again && v ? v * SHUNT_LSB / ohms(m) : 0;
}

bool monitor_read(unsigned m)
{
    uint16_t s, b;
    reading *r = &readings[m];
    r->good = get(m, R_SHUNT, &s) && get(m, R_BUS, &b);
    if (!r->good)
        return false;
    r->i = (int16_t)s * SHUNT_LSB / ohms(m);
    r->v = b * BUS_LSB;
    if (r->i > r->peak)
        r->peak = r->i;
    r->reads++;
    return true;
}

bool monitor_armed(unsigned m)
{
    uint16_t v;
    return get(m, R_MASK, &v) && (v & 0xfc03) == MASK;
}

bool monitor_alarm(unsigned m)
{
    uint16_t v;
    return get(m, R_MASK, &v) && (v & MASK_ALARM);
}
