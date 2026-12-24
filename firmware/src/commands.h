/* commands.h: the text commands. docs/COMMANDS.md lists them, and every example in it is run by a test. */
#pragma once
enum { FROM_PC, FROM_DEBUG };       /* USB, and the debug UART: whoever sent a line gets its answer. The errors' queue is one */
void commands_char(unsigned from, char c);
void commands_spoilt(unsigned from);        /* characters of the line that is coming were lost or damaged: it will not be done */
void commands_task(void);                   /* board_task()'s: a spoilt line that nobody ends is dropped, and said so, after a second */
void commands_run(char *line);
