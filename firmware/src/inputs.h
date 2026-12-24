/* inputs.h: the sixteen voltage inputs: two ADS131M08, 1 M over 37.4 k, +-36 V full scale, 35 at the least. */
#pragma once
#include <stdbool.h>
bool inputs_start(void);
bool inputs_read(float volts[16], unsigned average);        /* calibrated; about 1 ms for each reading in the average */
bool inputs_answer(unsigned chip);
bool input_calibrate(int input, float volts);               /* what is on it now is this: near 0 the offset is set, else the gain */
extern unsigned inputs_over;                                /* a bit for each input that was at the end of its range */
