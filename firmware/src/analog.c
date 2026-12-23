#include "analog.h"
#include <math.h>
#include "hal.h"

float analog_volts(unsigned which)
{
    unsigned sum = 0;
    for (int k = 0; k < 8; k++)
        sum += hal_analog(which / 16, which % 16);
    return (float)sum * (3.3f / 4096 / 8);
}

/* Murata NCP15XH103: 10 k at 25 C, B(25/50) 3380 K, under 10 k from 3.3 V. The ADC's reference is the same 3.3 V. */
float analog_celsius(unsigned temp)
{
    static const unsigned at[N_TEMP] = {A_TEMP_5V, A_TEMP_SUP, A_TEMP_IN, A_TEMP_AIR};
    float x = analog_volts(at[temp]) / 3.3f;
    if (x < 0.02f || x > 0.98f)
        return NAN;
    return 1 / (1 / 298.15f + logf(x / (1 - x)) / 3380) - 273.15f;
}

float analog_rail5(void) { return 2 * analog_volts(A_LVL_5V); }
float analog_rail3(void) { return 2 * analog_volts(A_LVL_3V3); }        /* against itself: it tells only that the divider is whole */
