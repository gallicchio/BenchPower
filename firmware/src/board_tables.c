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
    {1, 0x48, 1000},    /* SUP1 */
    {1, 0x49, 1000},    /* SUP2 */
    {0, 0x48, 1000},    /* SUP3 */
    {0, 0x49, 1000},    /* SUP4 */
    {0, 0x4a, 500},    /* 5V */
    {1, 0x4a, 100},    /* IN */
};
const uint8_t enable_line[N_OUTLET] = {L_EN_USB1, L_EN_USB2, L_EN_USB3, L_EN_USB4, L_EN_USB5, L_EN_USB6, L_EN_USB7, L_EN_USB8, L_EN_12V1, L_EN_12V2, L_EN_12V3, L_EN_12V4, L_EN_12V5, L_EN_12V6, L_EN_12V7, L_EN_12V8, L_EN_SUP1, L_EN_SUP2, L_EN_SUP3, L_EN_SUP4};
const uint8_t data_line[8] = {L_DATA_OFF1, L_DATA_OFF2, L_DATA_OFF3, L_DATA_OFF4, L_DATA_OFF5, L_DATA_OFF6, L_DATA_OFF7, L_DATA_OFF8};
const uint8_t swap_line[8] = {L_SWAP1, L_SWAP2, L_SWAP3, L_SWAP4, L_SWAP5, L_SWAP6, L_SWAP7, L_SWAP8};
const uint8_t psv_line[4] = {L_EN_PSV5, L_EN_PSV6, L_EN_PSV7, L_EN_PSV8};
const uint8_t unlock_line[4] = {L_UNLOCK5, L_UNLOCK6, L_UNLOCK7, L_UNLOCK8};
const uint8_t contact_line[8] = {L_CONT1, L_CONT2, L_CONT3, L_CONT4, L_CONT5, L_CONT6, L_CONT7, L_CONT8};
const uint8_t qwiic_line[2] = {L_EN_QW1, L_EN_QW2};
const uint8_t cc_line[4][2][3] = {{{L_CC5A_1, L_CC5A_2, L_CC5A_3}, {L_CC5B_1, L_CC5B_2, L_CC5B_3}}, {{L_CC6A_1, L_CC6A_2, L_CC6A_3}, {L_CC6B_1, L_CC6B_2, L_CC6B_3}}, {{L_CC7A_1, L_CC7A_2, L_CC7A_3}, {L_CC7B_1, L_CC7B_2, L_CC7B_3}}, {{L_CC8A_1, L_CC8A_2, L_CC8A_3}, {L_CC8B_1, L_CC8B_2, L_CC8B_3}}};
const uint8_t level_at[8][4] = {{A_DP1_LVL, A_DM1_LVL}, {A_DP2_LVL, A_DM2_LVL}, {A_DP3_LVL, A_DM3_LVL}, {A_DP4_LVL, A_DM4_LVL}, {A_DP5_LVL, A_DM5_LVL, A_CC5A_LVL, A_CC5B_LVL}, {A_DP6_LVL, A_DM6_LVL, A_CC6A_LVL, A_CC6B_LVL}, {A_DP7_LVL, A_DM7_LVL, A_CC7A_LVL, A_CC7B_LVL}, {A_DP8_LVL, A_DM8_LVL, A_CC8A_LVL, A_CC8B_LVL}};
const uint8_t temp_at[4] = {A_TEMP_5V, A_TEMP_SUP, A_TEMP_IN, A_TEMP_AIR};
const i2c_at supplies[4] = {{1, 0x74}, {1, 0x75}, {0, 0x74}, {0, 0x75}};
const uint8_t led_of[N_OUTLET] = {20, 19, 18, 17, 16, 15, 14, 13, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12};
