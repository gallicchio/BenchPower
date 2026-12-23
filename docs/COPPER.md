# The copper that carries amperes

Written by `sim/pi/dc.py` from the board as laid; do not edit. Copper at 70 C. The rise is the hottest place's by IPC-2152, as if there were no planes to spread it.

| Path | Drop | Warmest pour | Most in one via | |
|---|---|---|---|---|
| 12 V bus: OUT 1 to 3 at 3, 3 and 2 A, the 5 V converter full, SUPPLY 4 and 3 at 60 W | 49 mV of 120 | 26 C, F.Cu at (134, 46), 0.90 A/mm | 0.86 A | ok |
| 12 V bus: SUPPLY 1 to 3 at 60 W, OUT 8 at 3 A | 19 mV of 120 | 8 C, F.Cu at (134, 46), 0.89 A/mm | 1.07 A | ok |
| input, 20 A: 12V_XT | 4 mV of 30 | 1 C, F.Cu at (132, 11), 2.27 A/mm | 0.57 A | ok |
| input, 20 A: 12V_IN | 6 mV of 30 | 1 C, F.Cu at (131, 22), 3.09 A/mm | 1.01 A | ok |
| input, 20 A: 12V_MID | 5 mV of 30 | 1 C, F.Cu at (130, 29), 1.93 A/mm | 0.47 A | ok |
| input, 20 A: 12V_SW | 5 mV of 30 | 1 C, F.Cu at (133, 38), 3.64 A/mm | 1.07 A | ok |
| 5 V: USB 1 to 5 at 2 A | 46 mV of 100 | 10 C, In3.Cu at (96, 129), 0.33 A/mm | 0.57 A | ok |
| 5 V: USB 5 to 7 at 3.3 A | 26 mV of 100 | 9 C, In3.Cu at (150, 115), 0.29 A/mm | 0.75 A | ok |
| 5 V, the converter's side of its shunt | 4 mV of 20 | 0 C, F.Cu at (174, 118), 1.11 A/mm | - | ok |
| 5 V, the converter's switch node | 23 mV of 30 | 1 C, F.Cu at (184, 121), 2.56 A/mm | - | ok |
| SUPPLY 1 to USB 5, 3.3 A | 112 mV of 120 | 13 C, B.Cu at (102, 99), 1.86 A/mm | 0.59 A | ok |
| S1_SW1, 6 A | 3 mV of 40 | 0 C, F.Cu at (156, 23), 0.83 A/mm | - | ok |
| S1_SW2, 6 A | 20 mV of 40 | 20 C, F.Cu at (160, 19), 6.16 A/mm | - | ok |
| S1_VO, 6 A | 22 mV of 40 | 5 C, F.Cu at (168, 20), 3.83 A/mm | 0.28 A | ok |
| SUPPLY 1 to its jack, 5 A | 9 mV of 60 | 1 C, F.Cu at (181, 25), 0.92 A/mm | 0.22 A | ok |
| SUPPLY 2 to USB 6, 3.3 A | 82 mV of 120 | 10 C, B.Cu at (167, 47), 1.53 A/mm | 0.60 A | ok |
| S2_SW1, 6 A | 3 mV of 40 | 0 C, F.Cu at (157, 52), 0.83 A/mm | - | ok |
| S2_SW2, 6 A | 22 mV of 40 | 21 C, F.Cu at (160, 44), 6.34 A/mm | - | ok |
| S2_VO, 6 A | 20 mV of 40 | 3 C, F.Cu at (168, 45), 2.97 A/mm | 0.24 A | ok |
| SUPPLY 2 to its jack, 5 A | 9 mV of 60 | 1 C, F.Cu at (176, 44), 0.94 A/mm | 0.22 A | ok |
| SUPPLY 3 to USB 7, 3.3 A | 64 mV of 120 | 15 C, B.Cu at (136, 80), 2.07 A/mm | 0.59 A | ok |
| S3_SW1, 6 A | 3 mV of 40 | 0 C, F.Cu at (157, 77), 0.83 A/mm | - | ok |
| S3_SW2, 6 A | 20 mV of 40 | 20 C, F.Cu at (160, 69), 6.20 A/mm | - | ok |
| S3_VO, 6 A | 21 mV of 40 | 4 C, F.Cu at (168, 70), 3.30 A/mm | 0.28 A | ok |
| SUPPLY 3 to its jack, 5 A | 9 mV of 60 | 1 C, F.Cu at (181, 75), 0.93 A/mm | 0.22 A | ok |
| SUPPLY 4 to USB 8, 3.3 A | 31 mV of 120 | 10 C, B.Cu at (165, 97), 1.52 A/mm | 0.59 A | ok |
| S4_SW1, 6 A | 3 mV of 40 | 0 C, F.Cu at (157, 102), 0.83 A/mm | - | ok |
| S4_SW2, 6 A | 22 mV of 40 | 21 C, F.Cu at (160, 94), 6.30 A/mm | - | ok |
| S4_VO, 6 A | 14 mV of 40 | 3 C, F.Cu at (165, 93), 2.95 A/mm | 0.13 A | ok |
| SUPPLY 4 to its jack, 5 A | 9 mV of 60 | 1 C, F.Cu at (176, 97), 0.94 A/mm | 0.22 A | ok |
| VBSW5, 3.3 A | 6 mV of 40 | 1 C, F.Cu at (99, 116), 1.29 A/mm | - | ok |
| VBUS5, 3.3 A | 11 mV of 40 | 4 C, F.Cu at (95, 131), 1.36 A/mm | 0.32 A | ok |
| VBUS1, 2.0 A | 5 mV of 40 | 0 C, F.Cu at (20, 130), 0.62 A/mm | 0.00 A | ok |
| OUT1, 3.0 A | 6 mV of 40 | 1 C, F.Cu at (16, 21), 1.30 A/mm | 0.00 A | ok |
| P1_SW, 3.0 A | 5 mV of 40 | 0 C, F.Cu at (15, 29), 1.42 A/mm | - | ok |
| 3.3 V: 2 A to the far left | 12 mV of 60 | 1 C, In3.Cu at (127, 81), 0.10 A/mm | 0.48 A | ok |
