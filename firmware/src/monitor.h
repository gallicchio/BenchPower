/* monitor.h: the 22 current and voltage monitors (INA226).
 * Each one's alarm pulls its own outlet's enable low in hardware and stays until its mask register is read. THAT READ LETS THE
 * OUTLET ON AGAIN if the expander still enables it: monitor_alarm() may only be called when the outlet's line is off. */
#pragma once
#include <stdbool.h>
#include "board_tables.h"

typedef struct { float v, i, peak; bool good; uint32_t reads; } reading;     /* peak: the largest current since monitor_clear_peak() */
extern reading readings[N_MONITOR];

bool monitor_start(unsigned m);             /* identify and set up; leaves one alone that already runs, so that an alarm in it stays */
bool monitor_limit(unsigned m, float amps); /* above it, off within 1 ms; ports and 12 V outputs 4.4 ms, 2.8 when it is four times that */
bool monitor_holds(unsigned m, float amps); /* does it still run, with this limit? (its mask cannot be looked at: reading it clears an alarm) */
float monitor_limit_now(unsigned m);        /* as the chip holds it, 0 if none is set */
float monitor_limit_most(unsigned m);
bool monitor_read(unsigned m);
bool monitor_alarm(unsigned m);             /* was it this one? Lets go of the enable: see above */
bool monitor_armed(unsigned m);             /* would it raise its alarm? Clears one as well, so the same holds: only when the outlet's line is off */
bool monitor_answers(unsigned m);
