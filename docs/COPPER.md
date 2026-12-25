# The copper that carries amperes

Written by `sim/pi/dc.py` from the board as laid; do not edit. Copper at 70 C. The rise is the hottest place's by IPC-2152, as if there were no planes to spread it; 30 C are allowed, and where that is passed the copper's own loss is spread by two of the inner planes. A via of 0.25 mm may carry 1.8 A, one of 0.2 mm 1.4. Every path is solved on two grids (0.1 and 0.15 mm, the distributions 0.2 and 0.3), which must agree.

| Path | Drop | Warmest pour | Most in one via | |
|---|---|---|---|---|
| 12 V bus, 20 A: OUT 1 to 3 at 3, 3 and 2 A, the 5 V converter full, SUPPLY 4 at 60 W, SUPPLY 3 at 21 W | 56 mV of 120 | 34 C, F.Cu at (134, 46), 1.14 A/mm (**6 C** with its loss spread by two inner planes) | 0.89 A | ok |
| 12 V bus: SUPPLY 1 to 3 at 60 W, OUT 8 at 3 A | 22 mV of 120 | 13 C, F.Cu at (135, 46), 1.16 A/mm | 0.85 A | ok |
| input, 20 A: 12V_XT | 4 mV of 30 | 1 C, F.Cu at (132, 11), 2.55 A/mm | 0.58 A | ok |
| input, 20 A: 12V_IN | 6 mV of 30 | 1 C, F.Cu at (132, 22), 3.03 A/mm | 1.02 A | ok |
| input, 20 A: 12V_MID | 5 mV of 30 | 1 C, F.Cu at (133, 30), 1.97 A/mm | 0.69 A | ok |
| input, 20 A: 12V_SW | 6 mV of 30 | 1 C, F.Cu at (133, 38), 4.34 A/mm | 1.05 A | ok |
| 5 V: USB 1 to 5 at 2 A | 60 mV of 100 | 17 C, In3.Cu at (114, 116), 0.51 A/mm | 0.63 A | ok |
| 5 V: USB 5 to 7 at 3.3 A | 34 mV of 100 | 13 C, In3.Cu at (148, 145), 0.40 A/mm | 0.93 A | ok |
| 5 V, the converter's side of its shunt | 4 mV of 20 | 0 C, F.Cu at (174, 118), 1.24 A/mm | - | ok |
| 5 V, the converter's switch node | 24 mV of 30 | 1 C, F.Cu at (184, 121), 2.70 A/mm | - | ok |
| SUPPLY 1 to USB 5, 3.3 A | 128 mV of 160 | 16 C, B.Cu at (165, 22), 2.23 A/mm | 0.56 A | ok |
| S1_SW1, 6 A | 3 mV of 40 | 0 C, F.Cu at (156, 22), 0.84 A/mm | - | ok |
| S1_SW2, 6 A | 20 mV of 40 | 12 C, F.Cu at (160, 19), 4.72 A/mm | - | ok |
| S1_VO, 6 A | 21 mV of 40 | 9 C, F.Cu at (165, 18), 5.31 A/mm | 0.00 A | ok |
| SUPPLY 1 to its jack, 5 A | 8 mV of 60 | 1 C, F.Cu at (177, 20), 0.91 A/mm | 0.20 A | ok |
| SUPPLY 2 to USB 6, 3.3 A | 109 mV of 160 | 21 C, B.Cu at (164, 47), 2.86 A/mm | 0.56 A | ok |
| S2_SW1, 6 A | 3 mV of 40 | 0 C, F.Cu at (158, 52), 0.84 A/mm | - | ok |
| S2_SW2, 6 A | 20 mV of 40 | 12 C, F.Cu at (160, 44), 4.72 A/mm | - | ok |
| S2_VO, 6 A | 25 mV of 40 | 9 C, F.Cu at (165, 43), 5.24 A/mm | 0.00 A | ok |
| SUPPLY 2 to its jack, 5 A | 9 mV of 60 | 1 C, F.Cu at (176, 45), 1.06 A/mm | 0.20 A | ok |
| SUPPLY 3 to USB 7, 3.3 A | 75 mV of 160 | 19 C, B.Cu at (165, 72), 2.58 A/mm | 0.56 A | ok |
| S3_SW1, 6 A | 3 mV of 40 | 0 C, F.Cu at (156, 72), 0.84 A/mm | - | ok |
| S3_SW2, 6 A | 20 mV of 40 | 12 C, F.Cu at (160, 69), 4.72 A/mm | - | ok |
| S3_VO, 6 A | 19 mV of 40 | 8 C, F.Cu at (165, 69), 5.00 A/mm | 0.00 A | ok |
| SUPPLY 3 to its jack, 5 A | 9 mV of 60 | 1 C, F.Cu at (176, 70), 0.93 A/mm | 0.20 A | ok |
| SUPPLY 4 to USB 8, 3.3 A | 41 mV of 160 | 19 C, B.Cu at (163, 97), 2.58 A/mm | 0.56 A | ok |
| S4_SW1, 6 A | 3 mV of 40 | 0 C, F.Cu at (156, 97), 0.84 A/mm | - | ok |
| S4_SW2, 6 A | 20 mV of 40 | 12 C, F.Cu at (160, 94), 4.72 A/mm | - | ok |
| S4_VO, 6 A | 19 mV of 40 | 9 C, F.Cu at (165, 93), 5.25 A/mm | 0.00 A | ok |
| SUPPLY 4 to its jack, 5 A | 8 mV of 60 | 1 C, F.Cu at (177, 95), 0.95 A/mm | 0.20 A | ok |
| VBSW1, 2.0 A | 4 mV of 40 | 0 C, F.Cu at (22, 118), 1.21 A/mm | - | ok |
| VBUS1, 2.0 A | 5 mV of 40 | 0 C, F.Cu at (18, 129), 0.61 A/mm | 0.00 A | ok |
| P1_SW, 3.0 A | 5 mV of 40 | 0 C, F.Cu at (15, 29), 1.44 A/mm | - | ok |
| OUT1, 3.0 A | 5 mV of 40 | 1 C, F.Cu at (15, 20), 1.27 A/mm | 0.00 A | ok |
| VBSW2, 2.0 A | 4 mV of 40 | 0 C, F.Cu at (40, 116), 0.93 A/mm | - | ok |
| VBUS2, 2.0 A | 5 mV of 40 | 0 C, F.Cu at (37, 129), 0.61 A/mm | 0.00 A | ok |
| P2_SW, 3.0 A | 5 mV of 40 | 0 C, F.Cu at (29, 29), 1.44 A/mm | - | ok |
| OUT2, 3.0 A | 5 mV of 40 | 1 C, F.Cu at (29, 20), 1.32 A/mm | 0.00 A | ok |
| VBSW3, 2.0 A | 4 mV of 40 | 0 C, F.Cu at (59, 116), 0.93 A/mm | - | ok |
| VBUS3, 2.0 A | 5 mV of 40 | 0 C, F.Cu at (57, 130), 0.63 A/mm | 0.00 A | ok |
| P3_SW, 3.0 A | 5 mV of 40 | 0 C, F.Cu at (42, 29), 1.44 A/mm | - | ok |
| OUT3, 3.0 A | 5 mV of 40 | 1 C, F.Cu at (42, 20), 1.32 A/mm | 0.00 A | ok |
| VBSW4, 2.0 A | 4 mV of 40 | 0 C, F.Cu at (77, 116), 0.93 A/mm | - | ok |
| VBUS4, 2.0 A | 5 mV of 40 | 0 C, F.Cu at (76, 132), 0.61 A/mm | 0.00 A | ok |
| P4_SW, 3.0 A | 5 mV of 40 | 0 C, F.Cu at (56, 29), 1.44 A/mm | - | ok |
| OUT4, 3.0 A | 5 mV of 40 | 1 C, F.Cu at (56, 20), 1.27 A/mm | 0.00 A | ok |
| VBSW5, 3.3 A | 8 mV of 40 | 1 C, F.Cu at (97, 116), 1.72 A/mm | - | ok |
| VBSW5 from its supply, 3.3 A | 8 mV of 40 | 1 C, F.Cu at (93, 117), 1.62 A/mm | - | ok |
| VBUS5, 3.3 A | 11 mV of 40 | 3 C, B.Cu at (100, 135), 1.29 A/mm | 0.34 A | ok |
| P5_SW, 3.0 A | 5 mV of 40 | 0 C, F.Cu at (69, 29), 1.44 A/mm | - | ok |
| OUT5, 3.0 A | 5 mV of 40 | 1 C, F.Cu at (69, 20), 1.27 A/mm | 0.00 A | ok |
| VBSW6, 3.3 A | 7 mV of 40 | 1 C, F.Cu at (117, 116), 1.35 A/mm | - | ok |
| VBSW6 from its supply, 3.3 A | 8 mV of 40 | 1 C, F.Cu at (113, 115), 1.78 A/mm | - | ok |
| VBUS6, 3.3 A | 11 mV of 40 | 7 C, B.Cu at (117, 134), 1.91 A/mm | 0.33 A | ok |
| P6_SW, 3.0 A | 5 mV of 40 | 0 C, F.Cu at (83, 29), 1.44 A/mm | - | ok |
| OUT6, 3.0 A | 5 mV of 40 | 1 C, F.Cu at (83, 20), 1.28 A/mm | 0.00 A | ok |
| VBSW7, 3.3 A | 6 mV of 40 | 1 C, F.Cu at (136, 116), 1.30 A/mm | - | ok |
| VBSW7 from its supply, 3.3 A | 7 mV of 40 | 1 C, F.Cu at (131, 115), 1.31 A/mm | - | ok |
| VBUS7, 3.3 A | 7 mV of 40 | 1 C, F.Cu at (132, 130), 0.73 A/mm | 0.31 A | ok |
| P7_SW, 3.0 A | 5 mV of 40 | 0 C, F.Cu at (96, 29), 1.44 A/mm | - | ok |
| OUT7, 3.0 A | 5 mV of 40 | 1 C, F.Cu at (96, 20), 1.27 A/mm | 0.00 A | ok |
| VBSW8, 3.3 A | 6 mV of 40 | 1 C, F.Cu at (154, 116), 1.30 A/mm | - | ok |
| VBSW8 from its supply, 3.3 A | 7 mV of 40 | 1 C, F.Cu at (150, 115), 1.32 A/mm | - | ok |
| VBUS8, 3.3 A | 10 mV of 40 | 3 C, B.Cu at (155, 135), 1.27 A/mm | 0.33 A | ok |
| P8_SW, 3.0 A | 5 mV of 40 | 0 C, F.Cu at (110, 29), 1.44 A/mm | - | ok |
| OUT8, 3.0 A | 5 mV of 40 | 1 C, F.Cu at (110, 21), 1.21 A/mm | 0.30 A | ok |
| 3.3 V: 2 A to the far left | 14 mV of 60 | 1 C, In3.Cu at (128, 78), 0.10 A/mm | 0.50 A | ok |
