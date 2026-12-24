# The copper that carries amperes

Written by `sim/pi/dc.py` from the board as laid; do not edit. Copper at 70 C. The rise is the hottest place's by IPC-2152, as if there were no planes to spread it.

| Path | Drop | Warmest pour | Most in one via | |
|---|---|---|---|---|
| 12 V bus, 20 A: OUT 1 to 3 at 3, 3 and 2 A, the 5 V converter full, SUPPLY 4 at 60 W, SUPPLY 3 at 21 W | 49 mV of 120 | 26 C, F.Cu at (134, 45), 0.89 A/mm | 0.87 A | ok |
| 12 V bus: SUPPLY 1 to 3 at 60 W, OUT 8 at 3 A | 19 mV of 120 | 8 C, F.Cu at (134, 46), 0.88 A/mm | 1.04 A | ok |
| input, 20 A: 12V_XT | 4 mV of 30 | 1 C, F.Cu at (132, 11), 2.31 A/mm | 0.59 A | ok |
| input, 20 A: 12V_IN | 6 mV of 30 | 1 C, F.Cu at (132, 22), 2.96 A/mm | 0.99 A | ok |
| input, 20 A: 12V_MID | 5 mV of 30 | 1 C, F.Cu at (132, 31), 1.92 A/mm | 0.67 A | ok |
| input, 20 A: 12V_SW | 6 mV of 30 | 1 C, F.Cu at (133, 38), 4.23 A/mm | 0.99 A | ok |
| 5 V: USB 1 to 5 at 2 A | 47 mV of 100 | 10 C, In3.Cu at (166, 129), 0.32 A/mm | 0.57 A | ok |
| 5 V: USB 5 to 7 at 3.3 A | 26 mV of 100 | 9 C, In3.Cu at (138, 115), 0.29 A/mm | 0.75 A | ok |
| 5 V, the converter's side of its shunt | 4 mV of 20 | 0 C, F.Cu at (174, 118), 1.21 A/mm | - | ok |
| 5 V, the converter's switch node | 19 mV of 30 | 4 C, F.Cu at (185, 118), 4.89 A/mm | - | ok |
| SUPPLY 1 to USB 5, 3.3 A | 106 mV of 120 | 11 C, B.Cu at (102, 101), 1.60 A/mm | 0.60 A | ok |
| S1_SW1, 6 A | 3 mV of 40 | 0 C, F.Cu at (156, 22), 0.82 A/mm | - | ok |
| S1_SW2, 6 A | 18 mV of 40 | 10 C, F.Cu at (159, 18), 4.40 A/mm | - | ok |
| S1_VO, 6 A | 16 mV of 40 | 3 C, F.Cu at (165, 18), 2.81 A/mm | 0.12 A | ok |
| SUPPLY 1 to its jack, 5 A | 8 mV of 60 | 1 C, F.Cu at (181, 25), 0.90 A/mm | 0.22 A | ok |
| SUPPLY 2 to USB 6, 3.3 A | 87 mV of 120 | 14 C, B.Cu at (164, 47), 2.01 A/mm | 0.59 A | ok |
| S2_SW1, 6 A | 3 mV of 40 | 0 C, F.Cu at (156, 48), 0.82 A/mm | - | ok |
| S2_SW2, 6 A | 18 mV of 40 | 10 C, F.Cu at (159, 43), 4.40 A/mm | - | ok |
| S2_VO, 6 A | 19 mV of 40 | 3 C, F.Cu at (165, 43), 2.82 A/mm | 0.21 A | ok |
| SUPPLY 2 to its jack, 5 A | 8 mV of 60 | 1 C, F.Cu at (176, 44), 0.93 A/mm | 0.22 A | ok |
| SUPPLY 3 to USB 7, 3.3 A | 63 mV of 120 | 14 C, B.Cu at (133, 96), 1.99 A/mm | 0.58 A | ok |
| S3_SW1, 6 A | 3 mV of 40 | 0 C, F.Cu at (156, 73), 0.82 A/mm | - | ok |
| S3_SW2, 6 A | 18 mV of 40 | 10 C, F.Cu at (159, 68), 4.40 A/mm | - | ok |
| S3_VO, 6 A | 14 mV of 40 | 3 C, F.Cu at (165, 68), 2.96 A/mm | 0.13 A | ok |
| SUPPLY 3 to its jack, 5 A | 8 mV of 60 | 1 C, F.Cu at (176, 70), 0.94 A/mm | 0.21 A | ok |
| SUPPLY 4 to USB 8, 3.3 A | 33 mV of 120 | 11 C, B.Cu at (165, 97), 1.61 A/mm | 0.57 A | ok |
| S4_SW1, 6 A | 3 mV of 40 | 0 C, F.Cu at (156, 98), 0.82 A/mm | - | ok |
| S4_SW2, 6 A | 18 mV of 40 | 10 C, F.Cu at (159, 93), 4.40 A/mm | - | ok |
| S4_VO, 6 A | 14 mV of 40 | 3 C, F.Cu at (165, 93), 2.82 A/mm | 0.12 A | ok |
| SUPPLY 4 to its jack, 5 A | 8 mV of 60 | 1 C, F.Cu at (176, 97), 0.91 A/mm | 0.22 A | ok |
| VBSW1, 2.0 A | 4 mV of 40 | 0 C, F.Cu at (22, 118), 1.18 A/mm | - | ok |
| VBUS1, 2.0 A | 5 mV of 40 | 0 C, F.Cu at (18, 129), 0.60 A/mm | 0.00 A | ok |
| P1_SW, 3.0 A | 5 mV of 40 | 0 C, F.Cu at (15, 29), 1.39 A/mm | - | ok |
| OUT1, 3.0 A | 5 mV of 40 | 1 C, F.Cu at (15, 21), 1.26 A/mm | 0.00 A | ok |
| VBSW2, 2.0 A | 3 mV of 40 | 0 C, F.Cu at (40, 116), 0.89 A/mm | - | ok |
| VBUS2, 2.0 A | 5 mV of 40 | 0 C, F.Cu at (39, 130), 0.60 A/mm | 0.00 A | ok |
| P2_SW, 3.0 A | 5 mV of 40 | 0 C, F.Cu at (28, 29), 1.39 A/mm | - | ok |
| OUT2, 3.0 A | 5 mV of 40 | 1 C, F.Cu at (29, 20), 1.26 A/mm | 0.00 A | ok |
| VBSW3, 2.0 A | 3 mV of 40 | 0 C, F.Cu at (59, 116), 0.89 A/mm | - | ok |
| VBUS3, 2.0 A | 5 mV of 40 | 0 C, F.Cu at (57, 130), 0.60 A/mm | 0.00 A | ok |
| P3_SW, 3.0 A | 5 mV of 40 | 0 C, F.Cu at (42, 29), 1.39 A/mm | - | ok |
| OUT3, 3.0 A | 5 mV of 40 | 1 C, F.Cu at (42, 20), 1.26 A/mm | 0.00 A | ok |
| VBSW4, 2.0 A | 4 mV of 40 | 0 C, F.Cu at (77, 116), 0.89 A/mm | - | ok |
| VBUS4, 2.0 A | 5 mV of 40 | 0 C, F.Cu at (76, 130), 0.60 A/mm | 0.00 A | ok |
| P4_SW, 3.0 A | 5 mV of 40 | 0 C, F.Cu at (55, 29), 1.39 A/mm | - | ok |
| OUT4, 3.0 A | 5 mV of 40 | 1 C, F.Cu at (56, 20), 1.23 A/mm | 0.00 A | ok |
| VBSW5, 3.3 A | 7 mV of 40 | 1 C, F.Cu at (98, 117), 1.58 A/mm | - | ok |
| VBSW5 from its supply, 3.3 A | 7 mV of 40 | 1 C, F.Cu at (94, 117), 1.56 A/mm | - | ok |
| VBUS5, 3.3 A | 9 mV of 40 | 2 C, B.Cu at (100, 134), 1.00 A/mm | 0.31 A | ok |
| P5_SW, 3.0 A | 5 mV of 40 | 0 C, F.Cu at (69, 29), 1.39 A/mm | - | ok |
| OUT5, 3.0 A | 5 mV of 40 | 1 C, F.Cu at (70, 20), 1.23 A/mm | 0.00 A | ok |
| VBSW6, 3.3 A | 7 mV of 40 | 1 C, F.Cu at (116, 119), 1.29 A/mm | - | ok |
| VBSW6 from its supply, 3.3 A | 7 mV of 40 | 1 C, F.Cu at (113, 116), 1.77 A/mm | - | ok |
| VBUS6, 3.3 A | 10 mV of 40 | 5 C, B.Cu at (119, 135), 1.49 A/mm | 0.33 A | ok |
| P6_SW, 3.0 A | 5 mV of 40 | 0 C, F.Cu at (82, 29), 1.39 A/mm | - | ok |
| OUT6, 3.0 A | 5 mV of 40 | 1 C, F.Cu at (83, 21), 1.24 A/mm | 0.00 A | ok |
| VBSW7, 3.3 A | 6 mV of 40 | 1 C, F.Cu at (136, 116), 1.28 A/mm | - | ok |
| VBSW7 from its supply, 3.3 A | 6 mV of 40 | 1 C, F.Cu at (131, 115), 1.24 A/mm | - | ok |
| VBUS7, 3.3 A | 7 mV of 40 | 1 C, F.Cu at (132, 132), 0.72 A/mm | 0.31 A | ok |
| P7_SW, 3.0 A | 5 mV of 40 | 0 C, F.Cu at (96, 29), 1.39 A/mm | - | ok |
| OUT7, 3.0 A | 5 mV of 40 | 1 C, F.Cu at (96, 21), 1.24 A/mm | 0.00 A | ok |
| VBSW8, 3.3 A | 6 mV of 40 | 1 C, F.Cu at (154, 116), 1.28 A/mm | - | ok |
| VBSW8 from its supply, 3.3 A | 6 mV of 40 | 1 C, F.Cu at (150, 115), 1.28 A/mm | - | ok |
| VBUS8, 3.3 A | 9 mV of 40 | 3 C, B.Cu at (155, 134), 1.21 A/mm | 0.33 A | ok |
| P8_SW, 3.0 A | 5 mV of 40 | 0 C, F.Cu at (109, 29), 1.39 A/mm | - | ok |
| OUT8, 3.0 A | 5 mV of 40 | 1 C, F.Cu at (110, 20), 1.19 A/mm | 0.28 A | ok |
| 3.3 V: 2 A to the far left | 12 mV of 60 | 1 C, In3.Cu at (134, 84), 0.09 A/mm | 0.39 A | ok |
