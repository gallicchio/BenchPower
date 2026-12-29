/* Written by gen/firmware_tables.py from gen/pins.py. Do not edit. */
#pragma once
#include <stdint.h>

/* the expanders' lines: chip * 16 + line */
enum {
    L_EN_QW1 = 0,
    L_EN_USB1 = 1,
    L_EN_QW2 = 2,
    L_EN_USB2 = 3,
    L_DATA_OFF1 = 4,
    L_SWAP1 = 5,
    L_DATA_OFF2 = 6,
    L_SWAP2 = 7,
    L_EN_USB3 = 8,
    L_SWAP3 = 9,
    L_DATA_OFF3 = 10,
    L_EN_USB4 = 11,
    L_SWAP4 = 12,
    L_DATA_OFF4 = 13,
    L_HUBA_RST_N = 14,
    L_HUBC_RST_N = 15,
    L_CC5A_3 = 16,
    L_CC5A_2 = 17,
    L_CC5B_3 = 18,
    L_CC5B_1 = 19,
    L_CC5A_1 = 20,
    L_CC5B_2 = 21,
    L_SWAP5 = 22,
    L_DATA_OFF5 = 23,
    L_CC6A_1 = 24,
    L_CC6B_3 = 25,
    L_CC6A_3 = 26,
    L_CC6B_1 = 27,
    L_CC6B_2 = 28,
    L_CC6A_2 = 29,
    L_SWAP6 = 30,
    L_DATA_OFF6 = 31,
    L_EN_12V6 = 32,
    L_EN_12V5 = 33,
    L_EN_12V4 = 34,
    L_EN_12V3 = 35,
    L_EN_12V2 = 36,
    L_EN_12V1 = 37,
    L_EN_12V7 = 38,
    L_CONT8 = 39,
    L_CONT6 = 40,
    L_CONT7 = 41,
    L_CONT5 = 42,
    L_CONT3 = 43,
    L_CONT1 = 44,
    L_CONT4 = 45,
    L_CONT2 = 46,
    L_EN_12V8 = 47,
    L_EN_PSV5 = 48,
    L_EN_USB5 = 49,
    L_UNLOCK6 = 50,
    L_EN_PSV6 = 51,
    L_EN_USB6 = 52,
    L_UNLOCK7 = 53,
    L_EN_PSV7 = 54,
    L_EN_USB7 = 55,
    L_UNLOCK8 = 56,
    L_EN_USB8 = 57,
    L_EN_PSV8 = 58,
    L_EN_SUP4 = 59,
    L_EN_SUP3 = 60,
    L_EN_SUP2 = 61,
    L_EN_SUP1 = 62,
    L_UNLOCK5 = 63,
    L_CC7A_1 = 64,
    L_CC7B_2 = 65,
    L_DATA_OFF7 = 66,
    L_CC7B_1 = 67,
    L_SWAP7 = 68,
    L_CC7B_3 = 69,
    L_CC8A_1 = 70,
    L_CC7A_2 = 71,
    L_CC8A_3 = 72,
    L_CC8A_2 = 73,
    L_CC8B_3 = 74,
    L_CC8B_1 = 75,
    L_SWAP8 = 76,
    L_DATA_OFF8 = 77,
    L_CC8B_2 = 78,
    L_CC7A_3 = 79,
};
/* the lines that switch something on, a bit each: a resistor holds them low, so letting go of one is its off */
#define RESTS_LOW {0x090f, 0x0000, 0xffff, 0xffff, 0x0000}
#define N_EXPANDER 5
typedef struct { uint8_t bus, addr; } i2c_at;
extern const i2c_at expanders[N_EXPANDER];

/* the outlets, and after them the two monitors that watch the whole unit */
enum { USB1 = 0, OUT1 = 8, SUP1 = 16, N_OUTLET = 20, MON_5V = 20, MON_IN = 21, N_MONITOR = 22 };
typedef struct { uint8_t bus, addr; uint16_t shunt_10uohm; } monitor_at;
extern const monitor_at monitors[N_MONITOR];
extern const uint8_t enable_line[N_OUTLET];
extern const i2c_at supplies[4];

/* the lines of each port, from USB1 (data, swap) or USB5; of each contact and Qwiic socket */
extern const uint8_t data_line[8], swap_line[8], psv_line[4], unlock_line[4], cc_line[4][2][3], contact_line[8], qwiic_line[2];
/* D+, D-, CC A and CC B of each port, and the four temperatures, as the enum below counts */
extern const uint8_t level_at[8][4], temp_at[4];

/* what the two multiplexers bring to the controller's ADC: mux * 16 + channel */
enum {
    A_DM4_LVL = 0,
    A_DP3_LVL = 1,
    A_DM3_LVL = 2,
    A_DP2_LVL = 3,
    A_DM2_LVL = 4,
    A_DP1_LVL = 5,
    A_DM1_LVL = 6,
    A_TEMP_AIR = 7,
    A_TEMP_IN = 8,
    A_TEMP_SUP = 9,
    A_LVL_5V = 10,
    A_LVL_3V3 = 11,
    A_TEMP_5V = 12,
    A_DP4_LVL = 13,
    A_DM5_LVL = 16,
    A_DP5_LVL = 17,
    A_CC5B_LVL = 18,
    A_CC5A_LVL = 19,
    A_CC6A_LVL = 20,
    A_DM6_LVL = 21,
    A_CC6B_LVL = 22,
    A_DP6_LVL = 23,
    A_CC8B_LVL = 24,
    A_CC8A_LVL = 25,
    A_DP8_LVL = 26,
    A_DM8_LVL = 27,
    A_CC7B_LVL = 28,
    A_DP7_LVL = 29,
    A_CC7A_LVL = 30,
    A_DM7_LVL = 31,
};

/* the LED chain: where each outlet's light is */
extern const uint8_t led_of[N_OUTLET];
#define LED_STATUS 0
#define N_LED 21

/* the ADCs' clock, and a voltage input: 1 M over 37k4 and the ADC's own resistance at that clock */
#define ADC_CLOCK_HZ 8000000
#define INPUT_GAIN 30.69725
#define INPUT_FULL 36.8
/* the electronic fuses' own limits, A: 3334 / R(ILM) */
#define FUSE_USBA 2.33f
#define FUSE_USBC 3.85f
#define FUSE_12V 4.04f
#define FUSE_SUP 5.52f
/* the highest limits that a command may set, A (gen/design.py holds the fuses to them) */
#define MOST_USBA 2.00f
#define MOST_USBC 3.30f
#define MOST_OUT12 3.50f
#define MOST_SUP 5.00f
/* the 5 V rail, V: the converter's 0.6 V and its feedback divider */
#define RAIL_VOLTS 5.10f
