/* settings.h: what the unit keeps without power: the voltage inputs' calibration, and what to do when the PC goes away. */
#pragma once
#include <stdbool.h>
#include <stdint.h>
typedef struct {
    uint32_t mark;
    float gain[16], offset[16];
    uint8_t drop_with_host;             /* 1: everything off when the PC goes away. 0, as delivered: outputs hold */
    uint8_t spare[3];
    uint32_t crc;
} settings;
extern settings kept;
bool settings_load(void);               /* false: none were kept, or they are damaged; the defaults are in place */
bool settings_save(void);
void settings_defaults(void);
