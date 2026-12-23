/* Written by gen/firmware_tables.py from gen/pins.py. Do not edit. */
#pragma once
#include <stdint.h>

/* the expanders' lines: chip * 16 + line */
enum {
    L_EN_USB1 = 0,
    L_EN_USB2 = 1,
    L_EN_USB3 = 2,
    L_EN_USB4 = 3,
    L_EN_USB5 = 4,
    L_EN_USB6 = 5,
    L_EN_USB7 = 6,
    L_EN_USB8 = 7,
    L_EN_PSV5 = 8,
    L_EN_PSV6 = 9,
    L_EN_PSV7 = 10,
    L_EN_PSV8 = 11,
    L_UNLOCK5 = 12,
    L_UNLOCK6 = 13,
    L_UNLOCK7 = 14,
    L_UNLOCK8 = 15,
    L_DATA_OFF1 = 16,
    L_DATA_OFF2 = 17,
    L_DATA_OFF3 = 18,
    L_DATA_OFF4 = 19,
    L_DATA_OFF5 = 20,
    L_DATA_OFF6 = 21,
    L_DATA_OFF7 = 22,
    L_DATA_OFF8 = 23,
    L_SWAP1 = 24,
    L_SWAP2 = 25,
    L_SWAP3 = 26,
    L_SWAP4 = 27,
    L_SWAP5 = 28,
    L_SWAP6 = 29,
    L_SWAP7 = 30,
    L_SWAP8 = 31,
    L_EN_12V1 = 32,
    L_EN_12V2 = 33,
    L_EN_12V3 = 34,
    L_EN_12V4 = 35,
    L_EN_12V5 = 36,
    L_EN_12V6 = 37,
    L_EN_12V7 = 38,
    L_EN_12V8 = 39,
    L_EN_SUP1 = 40,
    L_EN_SUP2 = 41,
    L_EN_SUP3 = 42,
    L_EN_SUP4 = 43,
    L_EN_QW1 = 44,
    L_EN_QW2 = 45,
    L_HUBA_RST_N = 46,
    L_HUBC_RST_N = 47,
    L_CC5A_1 = 48,
    L_CC5A_2 = 49,
    L_CC5A_3 = 50,
    L_CC5B_1 = 51,
    L_CC5B_2 = 52,
    L_CC5B_3 = 53,
    L_CC6A_1 = 54,
    L_CC6A_2 = 55,
    L_CC6A_3 = 56,
    L_CC6B_1 = 57,
    L_CC6B_2 = 58,
    L_CC6B_3 = 59,
    L_CONT1 = 60,
    L_CONT2 = 61,
    L_CONT3 = 62,
    L_CONT4 = 63,
    L_CC7A_1 = 64,
    L_CC7A_2 = 65,
    L_CC7A_3 = 66,
    L_CC7B_1 = 67,
    L_CC7B_2 = 68,
    L_CC7B_3 = 69,
    L_CC8A_1 = 70,
    L_CC8A_2 = 71,
    L_CC8A_3 = 72,
    L_CC8B_1 = 73,
    L_CC8B_2 = 74,
    L_CC8B_3 = 75,
    L_CONT5 = 76,
    L_CONT6 = 77,
    L_CONT7 = 78,
    L_CONT8 = 79,
};
#define N_EXPANDER 5
typedef struct { uint8_t bus, addr; } i2c_at;
extern const i2c_at expanders[N_EXPANDER];

/* the outlets, and after them the two monitors that watch the whole unit */
enum { USB1 = 0, OUT1 = 8, SUP1 = 16, N_OUTLET = 20, MON_5V = 20, MON_IN = 21, N_MONITOR = 22 };
typedef struct { uint8_t bus, addr; uint16_t shunt_10uohm; } monitor_at;
extern const monitor_at monitors[N_MONITOR];
extern const uint8_t enable_line[N_OUTLET];
extern const i2c_at supplies[4];

/* what the two multiplexers bring to the controller's ADC: mux * 16 + channel */
enum {
    A_DP1_LVL = 0,
    A_DP2_LVL = 1,
    A_DP3_LVL = 2,
    A_DP4_LVL = 3,
    A_DP5_LVL = 4,
    A_DP6_LVL = 5,
    A_DP7_LVL = 6,
    A_DP8_LVL = 7,
    A_DM1_LVL = 8,
    A_DM2_LVL = 9,
    A_DM3_LVL = 10,
    A_DM4_LVL = 11,
    A_DM5_LVL = 12,
    A_DM6_LVL = 13,
    A_DM7_LVL = 14,
    A_DM8_LVL = 15,
    A_CC5A_LVL = 16,
    A_CC5B_LVL = 17,
    A_CC6A_LVL = 18,
    A_CC6B_LVL = 19,
    A_CC7A_LVL = 20,
    A_CC7B_LVL = 21,
    A_CC8A_LVL = 22,
    A_CC8B_LVL = 23,
    A_TEMP_5V = 24,
    A_TEMP_SUP = 25,
    A_TEMP_IN = 26,
    A_TEMP_AIR = 27,
    A_LVL_5V = 28,
    A_LVL_3V3 = 29,
};

/* the LED chain: where each outlet's light is */
extern const uint8_t led_of[N_OUTLET];
#define LED_STATUS 20
#define N_LED 21

/* a voltage input: 1 M over 39k2 and the ADC's 330 k */
#define INPUT_GAIN 29.54051
#define INPUT_FULL 35.4
/* the electronic fuses' own limits, A: 3334 / R(ILM) */
#define FUSE_USBA 2.22f
#define FUSE_USBC 3.58f
#define FUSE_12V 3.95f
#define FUSE_SUP 5.52f
