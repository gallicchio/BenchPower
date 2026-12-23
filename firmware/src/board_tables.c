/* Written by gen/firmware_tables.py from gen/pins.py. Do not edit. */
#include "board_tables.h"

const i2c_at expanders[N_EXPANDER] = {{0, 0x20}, {0, 0x21}, {1, 0x20}, {1, 0x21}, {0, 0x76}};
const monitor_at monitors[N_MONITOR] = {
    {0, 0x40, 2000},    /* USB1 */
    {0, 0x41, 2000},    /* USB2 */
    {0, 0x42, 2000},    /* USB3 */
    {0, 0x43, 2000},    /* USB4 */
    {0, 0x44, 1000},    /* USB5 */
    {0, 0x45, 1000},    /* USB6 */
    {0, 0x46, 1000},    /* USB7 */
    {0, 0x47, 1000},    /* USB8 */
    {1, 0x40, 2000},    /* 12V1 */
    {1, 0x41, 2000},    /* 12V2 */
    {1, 0x42, 2000},    /* 12V3 */
    {1, 0x43, 2000},    /* 12V4 */
    {1, 0x44, 2000},    /* 12V5 */
    {1, 0x45, 2000},    /* 12V6 */
    {1, 0x46, 2000},    /* 12V7 */
    {1, 0x47, 2000},    /* 12V8 */
    {0, 0x48, 1000},    /* SUP1 */
    {0, 0x49, 1000},    /* SUP2 */
    {1, 0x48, 1000},    /* SUP3 */
    {1, 0x49, 1000},    /* SUP4 */
    {0, 0x4a, 500},    /* 5V */
    {1, 0x4a, 100},    /* IN */
};
const uint8_t enable_line[N_OUTLET] = {L_EN_USB1, L_EN_USB2, L_EN_USB3, L_EN_USB4, L_EN_USB5, L_EN_USB6, L_EN_USB7, L_EN_USB8, L_EN_12V1, L_EN_12V2, L_EN_12V3, L_EN_12V4, L_EN_12V5, L_EN_12V6, L_EN_12V7, L_EN_12V8, L_EN_SUP1, L_EN_SUP2, L_EN_SUP3, L_EN_SUP4};
const i2c_at supplies[4] = {{0, 0x74}, {0, 0x75}, {1, 0x74}, {1, 0x75}};
const uint8_t led_of[N_OUTLET] = {0, 1, 2, 3, 4, 5, 6, 7, 12, 13, 14, 15, 16, 17, 18, 19, 8, 9, 10, 11};
