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
enum { R_ID = 0, R_CLOCK = 3 };
#define RREG(a) (uint16_t)(0xa000 | (a) << 7)
#define WREG(a) (uint16_t)(0x6000 | (a) << 7)
#define CLOCK 0xff96                /* all channels, no crystal, oversampling 4096 (976 readings a second at 8 MHz), high resolution */

unsigned inputs_over;
static bool started[2];

static uint16_t frame(unsigned chip, uint16_t command, uint16_t data, int32_t v[8])
{
    uint8_t out[FRAME] = {(uint8_t)(command >> 8), (uint8_t)command, 0, (uint8_t)(data >> 8), (uint8_t)data}, in[FRAME];
    hal_adc_spi(chip, out, in, FRAME);
    for (int k = 0; v && k < 8; k++) {
        const uint8_t *p = in + 3 + 3 * k;
        v[k] = (int32_t)((uint32_t)p[0] << 24 | (uint32_t)p[1] << 16 | (uint32_t)p[2] << 8) >> 8;
    }
    return (uint16_t)(in[0] << 8 | in[1]);
}

static uint16_t reg(unsigned chip, unsigned a)
{
    frame(chip, RREG(a), 0, 0);
    return frame(chip, 0, 0, 0);
}

bool inputs_answer(unsigned chip) { return reg(chip, R_ID) >> 8 == 0x28; }

bool inputs_start(void)
{
    hal_adc_sync(300);                                  /* 2048 clocks of 8 MHz or more: a reset */
    hal_delay_us(1000);
    for (unsigned c = 0; c < 2; c++) {
        frame(c, WREG(R_CLOCK), CLOCK, 0);
        started[c] = inputs_answer(c) && reg(c, R_CLOCK) == CLOCK;
    }
    return started[0] && started[1];
}

bool inputs_read(float volts[16], unsigned average)
{
    double sum[16] = {0};
    if ((!started[0] || !started[1]) && !inputs_start())
        return false;
    hal_adc_sync(2);                                    /* start both together, with nothing old in them */
    uint64_t due = hal_us() + 4100;                     /* the filter's settling: 3 readings and a little */
    inputs_over = 0;
    for (unsigned k = 0; k < average; k++) {
        while (hal_us() < due)
            hal_poll();
        while (hal_get(PIN_ADC_DRDY_N))
            if (hal_us() > due + 5000)
                return started[0] = false;
        due = hal_us() + 900;
        for (unsigned c = 0; c < 2; c++) {
            int32_t v[8];
            frame(c, 0, 0, v);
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
