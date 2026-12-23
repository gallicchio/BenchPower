/* lines.h: the 80 lines of the five I2C expanders, which hold every switch on this board.
 * After power-up, and after the "all off" line has been low, every one is an input, and the board's resistors decide: off. */
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include "board_tables.h"

bool lines_start(void);                 /* read what the expanders hold: true if any line is driven (the firmware restarted, the board did not) */
bool line_drive(unsigned line, bool level);
bool line_float(unsigned line);         /* an input again: for the CC pull-ups, which must never pull down */
int line_state(unsigned line);          /* 1, 0, or -1 for an input: what was last written */
void lines_forget(void);                /* the "all off" line was low: every line is an input now */
int lines_check(void);                  /* compare one expander with what was written, a different one at each call: its number if it differs, or -1 */
bool lines_answer(unsigned chip);
