"""Which RP2354A pin and which expander line does what: the one source for the model, the firmware's header and the
documents. No imports, so every Python can read it."""

# the controller
GPIO = {0: "I2CA_SDA", 1: "I2CA_SCL", 2: "I2CB_SDA", 3: "I2CB_SCL", 4: "QW1_SDA_M", 5: "QW1_SCL_M", 6: "QW2_SDA_M", 7: "QW2_SCL_M",
        8: "ADC_MISO", 9: "ADC_CS1_N", 10: "ADC_SCK", 11: "ADC_MOSI", 12: "ADC_CS2_N", 13: "ADC_DRDY_N",
        14: "MUX_S0", 15: "MUX_S1", 16: "MUX_S2", 17: "MUX_S3", 18: "LED_DATA", 19: "ALLOFF_N", 20: "HOST_PRESENT",
        21: "ADC_MCLK", 22: "PRB1_RUN", 23: "PRB2_RUN", 24: "PRB_BOOT_N", 25: "ADC_SYNC_N", 26: "MUX1_OUT", 27: "MUX2_OUT",
        28: "DBG_TX", 29: "DBG_RX"}
# a probe: Raspberry Pi's own debug_probe configuration (include/board_debug_probe_config.h, read 2026-12-23)
PROBE = {12: "SWCLK", 13: "SWDI", 14: "SWDIO", 4: "TX", 5: "RX"}

USBC = (5, 6, 7, 8)
# expander -> (bus, address, kind, lines 0..15)
EXPANDER = {
    "X1": ("A", 0x20, "TCA6416A", ["EN_USB%d" % n for n in range(1, 9)] + ["EN_PSV%d" % n for n in USBC] + ["UNLOCK%d" % n for n in USBC]),
    "X2": ("A", 0x21, "TCA6416A", ["DATA_OFF%d" % n for n in range(1, 9)] + ["SWAP%d" % n for n in range(1, 9)]),
    "X3": ("B", 0x20, "TCA6416A", ["EN_12V%d" % n for n in range(1, 9)] + ["EN_SUP%d" % n for n in range(1, 5)] + ["EN_QW1", "EN_QW2", "HUBA_RST_N", "HUBC_RST_N"]),
    "X4": ("B", 0x21, "TCA6416A", ["CC%d%s_%d" % (n, w, k) for n in (5, 6) for w in "AB" for k in (1, 2, 3)] + ["CONT%d" % n for n in (1, 2, 3, 4)]),
    "X5": ("A", 0x76, "TCA9539", ["CC%d%s_%d" % (n, w, k) for n in (7, 8) for w in "AB" for k in (1, 2, 3)] + ["CONT%d" % n for n in (5, 6, 7, 8)]),
}
# monitor -> (bus, address, shunt in ohms)
MONITOR = {}
for _n in range(1, 9):
    MONITOR["USB%d" % _n] = ("A", 0x40 + _n - 1, 0.010 if _n in USBC else 0.020)
    MONITOR["12V%d" % _n] = ("B", 0x40 + _n - 1, 0.020)
for _n in range(1, 5):
    MONITOR["SUP%d" % _n] = ("AABB"[_n - 1], 0x48 + (_n - 1) % 2, 0.010)
MONITOR["5V"] = ("A", 0x4A, 0.005)
MONITOR["IN"] = ("B", 0x4A, 0.001)
# supply -> (bus, address)
SUPPLY = {1: ("A", 0x74), 2: ("A", 0x75), 3: ("B", 0x74), 4: ("B", 0x75)}
# multiplexer channels
MUX1 = ["DP%d_LVL" % n for n in range(1, 9)] + ["DM%d_LVL" % n for n in range(1, 9)]
MUX2 = ["CC%d%s_LVL" % (n, w) for n in USBC for w in "AB"] + ["TEMP_5V", "TEMP_SUP", "TEMP_IN", "TEMP_AIR", "LVL_5V", "LVL_3V3", None, None]
# the LED chain, in the order the data runs
LEDS = ["USB%d" % n for n in range(1, 9)] + ["SUP%d" % n for n in range(1, 5)] + ["12V%d" % n for n in range(1, 9)] + ["STATUS"]
