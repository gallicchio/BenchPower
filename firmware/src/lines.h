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
unsigned lines_let_go(void);            /* after the "all off" line was low: every line an input, and made one where a chip says otherwise. A bit for each chip that does not say so */
/* does expander x still hold what it was told? It is read twice before it is called lost */
enum { LINES_GOOD, LINES_SILENT, LINES_CHANGED };
int lines_check(unsigned x);
bool lines_answer(unsigned chip);
