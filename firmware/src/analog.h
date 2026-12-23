/* analog.h: what reaches the controller's own ADC through the two multiplexers: the levels on D+, D- and CC, temperatures, rails. */
#pragma once
#include "board_tables.h"
enum { T_5V, T_SUPPLIES, T_INPUT, T_AIR, N_TEMP };
float analog_volts(unsigned which);         /* A_...: at the multiplexer's input, 0 to 3.3 V. A level above that reads 3.3 */
float analog_celsius(unsigned temp);        /* NAN if the thermistor is open or shorted */
float analog_rail5(void);
float analog_rail3(void);
