/* board.h: the start, what goes on all the time, and the few things that belong to no outlet. */
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
void board_start(void);
void board_task(void);
void board_reset(void);                             /* *RST */
void board_wait_ms(uint32_t ms);                    /* everything goes on meanwhile */
void board_heard(bool begins);                      /* a line has come, or has been done: :HOST:WATCH counts from the end of the last one */

bool contact_set(int n, bool closed);               /* n: 0 to 7 */
int contact_state(int n);
bool qwiic_power(int n, bool on);
int qwiic_powered(int n);
bool probe_restart(int n, bool to_bootloader);      /* n: 0, 1 */
bool hub_restart(char which);                       /* 'A': ports 1 to 4, 'C': ports 5 to 8 */

/* what *TST? looks at: every chip answers, the rails and the thermistors are plausible. out: the names of what is wrong */
int board_test(char *out, size_t size);
