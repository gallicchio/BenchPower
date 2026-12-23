#include "supply.h"
#include "board_tables.h"
#include "hal.h"

enum { R_REF = 0, R_ILIMIT = 2, R_SLEW = 3, R_FEEDBACK = 4, R_CDC = 5, R_MODE = 6, R_STATUS = 7 };
#define REF_ZERO 0.045f                                 /* V at code 0 */
#define REF_LSB 1.129e-3f
#define SHUNT 0.010f
#define MODE_BASE 0x30                                  /* hiccup in a short circuit, discharge when off; the pin sets the address, and light-load mode, which cannot sink current */
#define OE 0x80
#define CDC_QUIET 0xa0                                  /* the over-current flag masked while the output or the limit is switched on (section 7.6.5) */

static const float ratio[4] = {0.2256f, 0.1128f, 0.0752f, 0.0564f};
static const float top[4] = {5.3f, 10.6f, 15.9f, 20.0f};

static bool put(int s, const uint8_t *w, size_t n)
{
    for (int k = 0; k < 3; k++)
        if (hal_i2c(supplies[s].bus, supplies[s].addr, w, n, 0, 0))
            return true;
    return false;
}

static bool put1(int s, uint8_t reg, uint8_t v) { return put(s, (const uint8_t[]){reg, v}, 2); }
static bool get(int s, uint8_t reg, uint8_t *v, size_t n) { return hal_i2c(supplies[s].bus, supplies[s].addr, &reg, 1, v, n); }

/* What each converter was told last, registers 0 to 6, and whether it holds just that. A write whose answer was lost may have arrived or not, and a write
 * that was answered may have arrived wrong: only what is read back is known. Reserved bits are not looked at. Asked three times, for a read can be wrong too. */
static uint8_t told[4][7];
static const uint8_t defined[7] = {0xff, 0x03, 0xff, 0x33, 0x83, 0xef, 0xff};
static bool same(int s, const uint8_t *r, int from, int to)
{
    for (int k = from; k <= to; k++)
        if ((r[k] ^ told[s][k]) & defined[k])
            return false;
    return true;
}
static bool holds(int s, int from, int to)
{
    uint8_t r[7];
    for (int k = 0; k < 3; k++)
        if (get(s, (uint8_t)from, r + from, (size_t)(to - from + 1)) && same(s, r, from, to))
            return true;
    return false;
}
static bool tell(int s, uint8_t reg, uint8_t v)
{
    told[s][reg] = v;
    put1(s, reg, v);
    return holds(s, reg, reg);
}

static int step(float range)
{
    for (int k = 0; k < 3; k++)
        if (range <= top[k] + 0.01f)
            return k;
    return 3;
}

float supply_range(float volts) { return top[step(volts)]; }

bool supply_volts(int s, float range, float volts)
{
    float code = (volts * ratio[step(range)] - REF_ZERO) / REF_LSB + 0.5f;
    if (code < 0)
        code = 0;
    if (code > 1023)
        return false;
    unsigned c = (unsigned)code;
    told[s][R_REF] = (uint8_t)c;
    told[s][R_REF + 1] = (uint8_t)(c >> 8);
    put(s, (const uint8_t[]){R_REF, (uint8_t)c, (uint8_t)(c >> 8)}, 3);             /* the high byte, written last, loads both */
    return holds(s, R_REF, R_REF + 1);
}

bool supply_amps(int s, float amps)
{
    float code = amps * SHUNT / 0.5e-3f + 0.5f;
    return code >= 1 && code < 128 && tell(s, R_ILIMIT, (uint8_t)(0x80 | (unsigned)code));
}

bool supply_begin(int s, float range, float volts, float amps)
{
    return tell(s, R_MODE, MODE_BASE) && tell(s, R_CDC, CDC_QUIET) && tell(s, R_SLEW, 0x00) && tell(s, R_FEEDBACK, (uint8_t)step(range)) &&
           supply_volts(s, range, volts) && supply_amps(s, amps) && holds(s, R_REF, R_MODE);
}

bool supply_output(int s, bool on) { return tell(s, R_MODE, on ? MODE_BASE | OE : MODE_BASE); }

bool supply_lost(int s) { return !holds(s, R_REF, R_MODE); }

/* Table 7-11: short circuit, over-current, over-voltage, each kept until it is read here, and set again while it lasts. */
bool supply_status(int s, bool *limiting, bool *over)
{
    uint8_t v;
    if (!get(s, R_STATUS, &v, 1))
        return false;
    *limiting = v & 0xc0;
    *over = v & 0x20;
    return true;
}

bool supply_adopt(int s, float *range, float *volts, float *amps)
{
    uint8_t r[7];
    if (!get(s, R_REF, r, 7))
        return false;
    for (int k = 0; k < 7; k++)
        told[s][k] = r[k];
    if (r[R_MODE] != (MODE_BASE | OE) || !(r[R_ILIMIT] & 0x80) || r[R_FEEDBACK] & 0x80 || !get(s, R_REF, r, 7) || !same(s, r, R_REF, R_MODE))
        return false;                                   /* twice the same, or it is not known */
    int k = r[R_FEEDBACK] & 3;
    *range = top[k];
    *volts = (REF_ZERO + REF_LSB * (float)(r[0] | (r[1] & 3) << 8)) / ratio[k];
    *amps = (r[R_ILIMIT] & 0x7f) * 0.5e-3f / SHUNT;
    return true;
}
