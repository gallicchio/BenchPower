/* model.h: put before board_model.c, whose side channel prints into files: here it prints to the PC. */
#pragma once
#include <stdio.h>
void owl_says(const char *fmt, ...) __attribute__((format(printf, 1, 2)));
#define fprintf(file, ...) owl_says(__VA_ARGS__)
