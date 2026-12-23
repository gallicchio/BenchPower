# The drawn schematic, checked

Written by `gen/draw.py`; do not edit.

## Against the model

KiCad's exported netlist (3530 pins) compared with the model's, pin by pin: **9 differences:**

* footprint BenchPower:BarrelJack_XKB_DC-005-5A-2.0_Horizontal is in no library
* footprint BenchPower:Fuse_2410_6125Metric is in no library
* footprint BenchPower:L_Abracon_AOTA-B201610 is in no library
* footprint BenchPower:RP2350A_QFN-60_7x7mm_P0.4mm_RPi is in no library
* footprint BenchPower:Texas_RPA0010A_VQFN-HR-10_3x3mm is in no library
* footprint BenchPower:Texas_RPM0026A_VQFN-HR-26_3.5x4mm_P0.5mm is in no library
* footprint BenchPower:Texas_RPW0010A_VQFN-HR-10_2x2mm_P0.45mm is in no library
* footprint BenchPower:Texas_YFP0012_DSBGA-12_1.2x1.6mm_P0.4mm is in no library
* footprint Package_SO:VSSOP-10_3x3mm_P0.5mm is in no library

## KiCad's ERC

| severity | rule | count |
|---|---|---|
| warning | footprint_link_issues | 74 |
