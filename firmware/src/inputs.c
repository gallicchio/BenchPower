#include "inputs.h"
#include <math.h>
#include <string.h>
#include "board_pins.h"
#include "board_tables.h"
#include "hal.h"
#include "settings.h"

/* ADS131M08 data sheet, SBAS950B, section 8.5.1.7: a frame is ten words of 24 bits, each command and register in the first 16 of its
 * word. The answer to a command comes with the next frame, before the eight channels. */
enum { WORDS = 10, FRAME = 3 * WORDS };
enum { R_ID = 0, R_MODE = 2, R_CLOCK = 3 };
#define RREG(a) (uint16_t)(0xa000 | (a) << 7)
#define WREG(a) (uint16_t)(0x6000 | (a) << 7)
#define CLOCK 0xff96                /* all channels, no crystal, oversampling 4096 (976 readings a second at 8 MHz), high resolution */

#define READING_US 1024             /* 4096 of half the clock */
#define MODE 0x0110                 /* as it wakes up, but its RESET bit cleared: then the status word says it if the chip starts again by itself */
#define STATUS_MASK 0x0700          /* in the status word: RESET, and the words' length */
#define STATUS_GOOD 0x0100
#define STATUS_NEW 0x00ff           /* a bit for each channel that has a new reading */

unsigned inputs_over;
static bool started[2];

/* CCITT, seed FFFFh, over the answer and the eight channels (8.3.12): the chip always sends it. */
static uint16_t crc(const uint8_t *p, size_t n)
{
    uint16_t c = 0xffff;
    while (n--) {
        c ^= (uint16_t)(*p++ << 8);
        for (int k = 0; k < 8; k++)
            c = (uint16_t)(c & 0x8000 ? c << 1 ^ 0x1021 : c << 1);
    }
    return c;
}

/* False: what came back is not what a chip sent. A wire that is off reads as -1 count, which would pass for a good 0.0000 V. */
static bool frame(unsigned chip, uint16_t command, uint16_t data, int32_t v[8], uint16_t *answer)
{
    uint8_t out[FRAME] = {(uint8_t)(command >> 8), (uint8_t)command, 0, (uint8_t)(data >> 8), (uint8_t)data}, in[FRAME];
    hal_adc_spi(chip, out, in, FRAME);
    for (int k = 0; v && k < 8; k++) {
        const uint8_t *p = in + 3 + 3 * k;
        v[k] = (int32_t)((uint32_t)p[0] << 24 | (uint32_t)p[1] << 16 | (uint32_t)p[2] << 8) >> 8;
    }
    if (answer)
        *answer = (uint16_t)(in[0] << 8 | in[1]);
    return crc(in, FRAME - 3) == (uint16_t)(in[FRAME - 3] << 8 | in[FRAME - 2]);
}

static uint16_t reg(unsigned chip, unsigned a)
{
    uint16_t v = 0;
    frame(chip, RREG(a), 0, 0, 0);
    return frame(chip, 0, 0, 0, &v) ? v : 0;
}

bool inputs_answer(unsigned chip) { return reg(chip, R_ID) >> 8 == 0x28; }

bool inputs_start(void)
{
    hal_adc_sync(300);                                  /* 2048 clocks of 8 MHz or more: a reset */
    hal_delay_us(1000);
    for (unsigned c = 0; c < 2; c++) {
        frame(c, WREG(R_CLOCK), CLOCK, 0, 0);
        frame(c, WREG(R_MODE), MODE, 0, 0);
        started[c] = inputs_answer(c) && reg(c, R_CLOCK) == CLOCK;
    }
    return started[0] && started[1];
}

static bool acquire(float volts[16], unsigned average)
{
    double sum[16] = {0};
    if ((!started[0] || !started[1]) && !inputs_start())
        return false;
    /* Start both together. Each keeps two readings until they are fetched (8.5.1.9.1), so what is read after a wait is old: the first two, of which one is not
     * settled (table 8-3: 8792 clocks), are fetched and forgotten, and from then on every reading is fetched as it comes. */
    hal_adc_sync(2);
    uint64_t due = hal_us() + 2 * READING_US + 100;
    while (hal_us() < due)
        hal_poll();
    for (unsigned c = 0; c < 2; c++)
        for (int k = 0; k < 2; k++)
            frame(c, 0, 0, 0, 0);
    inputs_over = 0;
    for (unsigned k = 0; k < average; k++) {
        due = hal_us() + 5 * READING_US;
        while (hal_get(PIN_ADC_DRDY_N)) {
            hal_poll();
            if (hal_us() > due)
                return started[0] = false;
        }
        uint16_t new_in_first = 0;
        for (unsigned c = 0; c < 2; c++) {
            int32_t v[8];
            uint16_t status;
            if (!frame(c, 0, 0, v, &status) || (status & STATUS_MASK) != STATUS_GOOD)
                return started[c] = false;
            /* Only the first one's ready pin comes here. The second runs in step with it and must say the same of its readings, or it stands still and gives
             * old ones. The same, and not "all new": the data sheet does not say at which moment these bits are taken. */
            if (c == 0)
                new_in_first = status & STATUS_NEW;
            else if ((status & STATUS_NEW) != new_in_first)
                return started[c] = false;
            for (unsigned i = 0; i < 8; i++) {
                sum[8 * c + i] += v[i];
                if (v[i] > 0x7ffff0 || v[i] < -0x7ffff0)
                    inputs_over |= 1u << (8 * c + i);
            }
        }
    }
    for (int i = 0; i < 16; i++)
        volts[i] = ((float)(sum[i] / average / 8388608.0 * 1.2) * (float)INPUT_GAIN - kept.offset[i]) * kept.gain[i];
    return true;
}

/* A frame that is not whole spoils them all; once more from the start, and then it is said. */
bool inputs_read(float volts[16], unsigned average) { return acquire(volts, average) || acquire(volts, average); }

bool input_calibrate(int input, float volts)
{
    float v[16], raw;
    if (!inputs_read(v, 100) || inputs_over >> input & 1)
        return false;
    raw = v[input] / kept.gain[input];                  /* the offset is already taken off */
    if (fabsf(volts) < 0.05f) {
        if (fabsf(raw + kept.offset[input]) > 0.5f)
            return false;
        kept.offset[input] += raw - volts;
        return true;
    }
    float g = volts / raw;
    if (fabsf(volts) < 1 || !(g > 0.93f && g < 1.07f))  /* the parts' own tolerances come to 4 %: more is a wrong wire */
        return false;
    kept.gain[input] = g;
    return true;
}
