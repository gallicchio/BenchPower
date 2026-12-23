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
# expander -> (bus, address, kind, lines 0..15). Each stands by what it switches: X1 between the USB-A ports, X2 and X5 between the
# USB-C ports, X3 by the 12 V outputs and the contacts, X4 by the supplies. The order within one is ORDER's below: the
# one whose straight wires are shortest, and so do not cross, and it changes with the placement. tools/assign_pins.py finds that
# order (python3 tools/assign_pins.py --write), so nothing may count on two lines being neighbours.
EXPANDER = {
    "X1": ("A", 0x20, "TCA6416A", ["%s%d" % (s, n) for n in range(1, 5) for s in ("EN_USB", "DATA_OFF", "SWAP")] + ["EN_QW1", "EN_QW2", "HUBA_RST_N", "HUBC_RST_N"]),
    "X2": ("A", 0x21, "TCA6416A", ["CC%d%s_%d" % (n, w, k) for n in (5, 6) for w in "AB" for k in (1, 2, 3)] + ["DATA_OFF5", "SWAP5", "DATA_OFF6", "SWAP6"]),
    "X3": ("B", 0x20, "TCA6416A", ["EN_12V%d" % n for n in range(1, 9)] + ["CONT%d" % n for n in range(1, 9)]),
    "X4": ("B", 0x21, "TCA6416A", ["%s%d" % (s, n) for n in USBC for s in ("EN_USB", "EN_PSV", "UNLOCK")] + ["EN_SUP%d" % n for n in range(1, 5)]),
    "X5": ("A", 0x76, "TCA9539", ["CC%d%s_%d" % (n, w, k) for n in (7, 8) for w in "AB" for k in (1, 2, 3)] + ["DATA_OFF7", "SWAP7", "DATA_OFF8", "SWAP8"]),
}
# monitor -> (bus, address, shunt in ohms). Bus A serves the board's front (the USB row and supplies 3 and 4), bus B its back.
MONITOR = {}
for _n in range(1, 9):
    MONITOR["USB%d" % _n] = ("A", 0x40 + _n - 1, 0.010 if _n in USBC else 0.020)
    MONITOR["12V%d" % _n] = ("B", 0x40 + _n - 1, 0.020)
for _n in range(1, 5):
    MONITOR["SUP%d" % _n] = ("BBAA"[_n - 1], 0x48 + (_n - 1) % 2, 0.010)
MONITOR["5V"] = ("A", 0x4A, 0.005)
MONITOR["IN"] = ("B", 0x4A, 0.001)
# supply -> (bus, address)
SUPPLY = {1: ("B", 0x74), 2: ("B", 0x75), 3: ("A", 0x74), 4: ("A", 0x75)}
# multiplexer channels: one by the USB-A ports, with the temperatures and the rails, and one by the USB-C ports
MUX1 = ["%s%d_LVL" % (s, n) for n in range(1, 5) for s in ("DP", "DM")] + ["TEMP_5V", "TEMP_SUP", "TEMP_IN", "TEMP_AIR", "LVL_5V", "LVL_3V3", None, None]
MUX2 = [s % n for n in USBC for s in ("CC%dA_LVL", "CC%dB_LVL", "DP%d_LVL", "DM%d_LVL")]
# the LED chain, in the order the data runs: once round the board's edge
LEDS = ["STATUS"] + ["12V%d" % n for n in range(1, 9)] + ["SUP%d" % n for n in range(1, 5)] + ["USB%d" % n for n in range(8, 0, -1)]

# ---- written by tools/assign_pins.py: which of a chip's sixteen lines or channels each net takes
ORDER = {
    "X1": ["EN_QW1", "EN_USB1", "EN_QW2", "EN_USB2", "DATA_OFF1", "SWAP1", "DATA_OFF2", "SWAP2", "EN_USB3", "SWAP3", "DATA_OFF3", "EN_USB4", "SWAP4", "DATA_OFF4", "HUBA_RST_N", "HUBC_RST_N"],
    "X2": ["CC5A_3", "CC5A_2", "CC5B_3", "CC5B_1", "CC5A_1", "CC5B_2", "SWAP5", "DATA_OFF5", "CC6A_1", "CC6B_3", "CC6A_3", "CC6B_1", "CC6B_2", "CC6A_2", "SWAP6", "DATA_OFF6"],
    "X3": ["EN_12V6", "EN_12V5", "EN_12V4", "EN_12V3", "EN_12V2", "EN_12V1", "EN_12V7", "CONT8", "CONT6", "CONT7", "CONT5", "CONT3", "CONT1", "CONT4", "CONT2", "EN_12V8"],
    "X4": ["EN_PSV5", "EN_USB5", "UNLOCK6", "EN_PSV6", "EN_USB6", "UNLOCK7", "EN_PSV7", "EN_USB7", "UNLOCK8", "EN_USB8", "EN_PSV8", "EN_SUP4", "EN_SUP3", "EN_SUP2", "EN_SUP1", "UNLOCK5"],
    "X5": ["CC7A_1", "CC7B_2", "DATA_OFF7", "CC7B_1", "SWAP7", "CC7B_3", "CC8A_1", "CC7A_2", "CC8A_3", "CC8A_2", "CC8B_3", "CC8B_1", "SWAP8", "DATA_OFF8", "CC8B_2", "CC7A_3"],
    "MUX1": ["DM4_LVL", "DP3_LVL", "DM3_LVL", "DP2_LVL", "DM2_LVL", "DP1_LVL", "DM1_LVL", "TEMP_AIR", "TEMP_IN", "TEMP_SUP", "LVL_5V", "LVL_3V3", "TEMP_5V", "DP4_LVL", None, None],
    "MUX2": ["DM5_LVL", "DP5_LVL", "CC5B_LVL", "CC5A_LVL", "CC6A_LVL", "DM6_LVL", "CC6B_LVL", "DP6_LVL", "CC8B_LVL", "CC8A_LVL", "DP8_LVL", "DM8_LVL", "CC7B_LVL", "DP7_LVL", "CC7A_LVL", "DM7_LVL"],
}
# ---- end
for _x, _o in ORDER.items():
    _have = EXPANDER[_x][3] if _x in EXPANDER else {"MUX1": MUX1, "MUX2": MUX2}[_x]
    assert sorted(map(str, _o)) == sorted(map(str, _have)), _x
    _have[:] = _o
