#include "lines.h"
#include "hal.h"

enum { R_IN = 0, R_OUT = 2, R_CONFIG = 6 };     /* TCA6416A and TCA9539 alike; each a pair of bytes, line 0 in bit 0 of the first */

static uint16_t out[N_EXPANDER], in[N_EXPANDER];    /* the output registers, and which lines are inputs */

static bool put16(unsigned x, uint8_t reg, uint16_t v)
{
    const uint8_t w[3] = {reg, (uint8_t)v, (uint8_t)(v >> 8)};
    for (int k = 0; k < 3; k++)
        if (hal_i2c(expanders[x].bus, expanders[x].addr, w, 3, 0, 0))
            return true;
    return false;
}

static bool get16(unsigned x, uint8_t reg, uint16_t *v)
{
    uint8_t r[2];
    for (int k = 0; k < 3; k++)
        if (hal_i2c(expanders[x].bus, expanders[x].addr, &reg, 1, r, 2)) {
            *v = (uint16_t)(r[0] | r[1] << 8);
            return true;
        }
    return false;
}

bool lines_start(void)
{
    bool driven = false;
    for (unsigned x = 0; x < N_EXPANDER; x++) {
        out[x] = in[x] = 0xffff;
        if (!get16(x, R_CONFIG, &in[x]) || !get16(x, R_OUT, &out[x]))
            out[x] = in[x] = 0xffff;
        driven |= in[x] != 0xffff;
    }
    return driven;
}

/* A chip that was reset meanwhile (the button, for less time than one round of the loop) must not get its old outputs back with the next change. */
static bool as_left(unsigned x)
{
    uint16_t i, o;
    for (int k = 0; k < 2; k++)                         /* a wrong bit on the bus is not a reset: "no" switches everything off */
        if (get16(x, R_CONFIG, &i) && get16(x, R_OUT, &o) && i == in[x] && o == out[x])
            return true;
    return false;
}

static const uint16_t rests_low[N_EXPANDER] = RESTS_LOW;
static bool rests(unsigned line) { return rests_low[line / 16] >> line % 16 & 1; }

/* The level goes out before the line is an output, so that a line never shows a level nobody asked for. A line that switches something on is never driven
 * low: a chip that is reset between two writes holds "high" for every line, and the second write would make an output of it. Let go of, it stays off. */
bool line_drive(unsigned line, bool level)
{
    if (!level && rests(line))
        return line_float(line);
    unsigned x = line / 16;
    uint16_t bit = (uint16_t)(1u << line % 16), o = level ? out[x] | bit : out[x] & (uint16_t)~bit;
    if (o == out[x] && !(in[x] & bit))
        return true;
    if (!as_left(x))
        return false;
    if (o != out[x]) {
        if (!put16(x, R_OUT, o))
            return false;
        out[x] = o;
    }
    if (in[x] & bit) {
        if (!put16(x, R_CONFIG, in[x] & (uint16_t)~bit))
            return false;
        in[x] &= (uint16_t)~bit;
    }
    return true;
}

bool line_float(unsigned line)
{
    unsigned x = line / 16;
    uint16_t bit = (uint16_t)(1u << line % 16);
    if (in[x] & bit)
        return true;
    if (!as_left(x) || !put16(x, R_CONFIG, in[x] | bit))
        return false;
    in[x] |= bit;
    return true;
}

int line_state(unsigned line)
{
    unsigned x = line / 16, bit = 1u << line % 16;
    return in[x] & bit ? rests(line) ? 0 : -1 : (out[x] & bit) != 0;
}

bool lines_any_on(void)
{
    bool any = false;
    for (unsigned x = 0; x < N_EXPANDER; x++)
        any |= (rests_low[x] & (uint16_t)~in[x] & out[x]) != 0;
    return any;
}

unsigned lines_let_go(unsigned *missed)
{
    unsigned bad = 0;
    *missed = 0;
    for (unsigned x = 0; x < N_EXPANDER; x++) {
        uint16_t i, o;
        bool ok = get16(x, R_CONFIG, &i);
        *missed |= (unsigned)(ok && i != 0xffff) << x;
        if (ok && i != 0xffff)                          /* the wire did not reach it: inputs first, and only then the outputs' levels */
            ok = put16(x, R_CONFIG, 0xffff) && get16(x, R_CONFIG, &i) && i == 0xffff;
        if (ok && get16(x, R_OUT, &o) && o != 0xffff)
            put16(x, R_OUT, 0xffff);
        bad |= (unsigned)!ok << x;
        out[x] = in[x] = 0xffff;
    }
    return bad;
}

int lines_check(unsigned x)
{
    uint16_t i, o;
    int is = LINES_GOOD;
    for (int k = 0; k < 2; k++) {
        is = !get16(x, R_CONFIG, &i) || !get16(x, R_OUT, &o) ? LINES_SILENT : i != in[x] || o != out[x] ? LINES_CHANGED : LINES_GOOD;
        if (is == LINES_GOOD)
            break;
    }
    return is;
}

/* does it answer? */
bool lines_answer(unsigned chip)
{
    uint16_t v;
    return get16(chip, R_IN, &v);
}
