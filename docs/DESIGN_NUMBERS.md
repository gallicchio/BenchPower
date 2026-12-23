# Design numbers

Written by `gen/design.py`; do not edit. Values are as fitted, not as computed. Sources: `docs/DATASHEETS.md`.

## Power budget

| Load | How much | Delivered, W | From the 12 V input, W |
|---|---|---|---|
| eight USB ports | 4 x 1.5 A + 4 x 3.0 A = 18 A asked, the rail gives 10 A | 51 | 55 |
| four programmable supplies | 60 W each | 240 | 258 |
| eight 12 V outputs | 3 A each, 8 A in all | 96 | 96 |
| the unit itself | 3.3 V rail at its most, LEDs | 6 | 7 |
| **All at once** | | | **417** (the input gives 240) |

## Electronic fuses

| Name | Value | Source |
|---|---|---|
| `R_ILM_12V` | a 12 V output: R(ILM) 845R limits at 3.95 A | equation for ILIM: 3334 / R |
| `R_ILM_USBA` | a USB-A port: R(ILM) 1k5 limits at 2.22 A | equation for ILIM: 3334 / R |
| `R_ILM_USBC` | a USB-C port from the 5 V rail: R(ILM) 931R limits at 3.58 A | equation for ILIM: 3334 / R |
| `R_ILM_SUP` | a USB-C port from its programmable supply: R(ILM) 604R limits at 5.52 A | equation for ILIM: 3334 / R |
| `R_OV_TOP` | over-voltage lock-out divider 37k4 over 10k: trips at 5.69 V (5.52 to 5.89 V) | OVLO rising 1.20 V, 0.1 uA into the pin |
| `C_DVDT` | slew 4.7 nF: 0.43 V/ms, so 12 V in 28 ms and 0.43 A into 1000 uF | 2000 / C(pF) |

## 5 V rail

| Name | Value | Source |
|---|---|---|
| `R_FB_5V` | feedback 75k over 10k: 5.10 V | 0.6 V at FB |
| `L_5V` | 3.3 uH: ripple 1.78 A, peak 10.9 A at 10 A | equations 8, 9 |
| `P_5V` | loss in the chip 2.5 W at 10 A (76 C rise at 30 C/W), 1.8 W at 8 A (53 C) | 19.4 and 8.5 mohm x1.4 hot; 20 ns of edges, est; 30 C/W on TI's board |
| `RAIL5_CONT` | the firmware shares out 8 A continuously; 10 A for minutes, watched by a thermistor beside the chip |  |

## 3.3 V rail

| Name | Value | Source |
|---|---|---|
| `R_FB_3V3` | feedback 31k6 over 10k: 3.328 V | 0.8 V at FB |
| `I_3V3` | load 1.42 A at most, of 3 A | four USB2514B, 80 + 3 x 25 mA each with every port at high speed 620 mA; three RP2354A (est 50 mA each) 150 mA; the isolator's bench side, 69 mA at most 69 mA; two ADS131M08, est 12 mA; monitors, switches, expanders, est 30 mA; eight photo-relay LEDs at 5 mA 40 mA; two Qwiic sockets at 250 mA 500 mA |
| `R_PG` | PG's pull-up 10k: 0.33 mA for an output good to 0.5 | TPS62933P 6.3 |
| `R_HUBRST` | each of hubs A's and C's resets hangs on PG_3V3 by 47k; the expander pulls it down |  |

## Programmable supplies

| Name | Value | Source |
|---|---|---|
| `R_ILIM_SUP` | inductor limit R(ILIM) 31k6: 10.4 A average | 330000 / R above 1.67 V |
| `I_SUP_LOW` | at 0.8 V the inductor limit allows 5.0 A (4.3 A at least, est), at 1.0 V 6.3 A: the full 5 A are there from 1.0 V up | 330000 x 0.6 V(OUT) / R below 1.67 V |
| `V_SUP_SHUNT` | the converter regulates before its 10 mohm shunt: the jack is 50 mV lower at 5 A | the shunt between VOUT and the jack |
| `R_BLEED` | bleeder 4k7 and the port's 47k4: 254 uF fall from 20 to 0.8 V in 3.5 s when the enable is simply gone | the capacitors as printed; at 20 V they have less |
| `T_EMPTY` | the converter's own sink does it in 49 ms (122 at most), but only with its enable high and its output off | I(DISCHG) 40, 100, 170 mA |
| `IL_SUP` | 60 W at 20 V from 11.4 V: inductor 5.7 A average, 2.6 A ripple, 7.0 A peak | est 93 % efficient |
| `P_SUP` | loss 4.5 W a channel at 60 W, spread over the chip, two FETs and the inductor | est |

## 12 V input

| Name | Value | Source |
|---|---|---|
| `R_OVIN_TOP` | cut-off divider 115k over 10k: 15.4 V | V(OVR) 1.195, 1.231, 1.267 V |
| `R_UVIN_TOP` | turn-on divider 69k8 over 10k: 9.8 V | V(UVLOR) 1.231 V, falling 1.132 V |
| `P_INFET` | 0.78 W in each input FET at 20 A, hot | BSC014N04LS 1.4 mohm, x1.4 hot, est |
| `P_INSH` | 0.40 W in the 1 mohm input shunt; 20 mV of 81.92 |  |
| `I_INRUSH` | inrush 0.13 A (0.20 A at the most) for 218 ms into 2.4 mF; 1.6 W in the cut-off MOSFET at the start, 0.17 J in all | I(HGATE) 39, 55, 75 uA, SNOSD95C 6.5; its equation 2 |

## USB-C CC

| Name | Value | Source |
|---|---|---|
| `R_CC1` | line 1: 34k; lines 1 to 1 high give 36.20 k (0.5 A wants 36.0 k +-20 %) | USB Type-C, pull-ups to 3.3 V |
| `R_CC2` | line 2: 13k7; lines 1 to 2 high give 11.97 k (1.5 A wants 12.0 k +-5 %) | USB Type-C, pull-ups to 3.3 V |
| `R_CC3` | line 3: 3k4; lines 1 to 3 high give 4.72 k (3 A wants 4.7 k +-5 %) | USB Type-C, pull-ups to 3.3 V |
| `R_CC_SER` | 20 V on a CC wire: 7.3 mA into the clamp, 116 mW in the 2.2 k (0805, a 250 mW part) |  |

## Voltage inputs

| Name | Value | Source |
|---|---|---|
| `R_VIN_BOT` | 1M over 39k2 (and the ADC's 330 k): full scale +-35.4 V; the 330 k is part of the divider, so each channel is calibrated | +-1.2 V, 330 k at gain 1 |
| `C_VIN` | 1 nF: 4.7 kHz |  |

## Checks

| | |
|---|---|
| ok | R(ILM) R_ILM_12V in range: 845R, 549 to 6650 ohm |
| ok | R(ILM) R_ILM_USBA in range: 1k5, 549 to 6650 ohm |
| ok | R(ILM) R_ILM_USBC in range: 931R, 549 to 6650 ohm |
| ok | R(ILM) R_ILM_SUP in range: 604R, 549 to 6650 ohm |
| ok | a locked port never passes 5.9 V: 5.893 V at worst |
| ok | a port at 5.5 V is not cut off: lowest trip 5.52 V |
| ok | the OVLO pin with 22 V on a locked supply: 4.64 V; 6.5 V is the pin's absolute maximum, and the 1.5 V recommended is for setting the threshold: the bench tries it at 20 V |
| ok | limit under the monitor's full scale: 78.9, 44.5 and 55.2 mV of 81.92 mV |
| ok | 5 V inductor saturation: 10.9 A peak, MWSA1004S-3R3MT 16 A |
| ok | 5 V inductor heating: 10 A, rated 11 A |
| ok | 5 V at a USB-C port at 3 A, the rail at 8 A: 4.762 V at worst (USB-C asks 4.75 V): 5.015 V at the converter, less 165 mV in the fuse and the port's shunt, 40 in the rail's, 47 in copper |
| ok | the LEDs stand the 5 V rail: 5.19 V at most; WS2812B-2020-V6 5.3 V |
| ok | 5 V converter at 8 A in a 40 C room: junction about 93 C |
| ok | 3.3 V stays under the isolator's 3.5 V: 3.43 V at most |
| ok | the other two hubs run while hubs A and C are held in reset: PG_3V3 falls to 2.12 V, a USB2514B wants 2.0 V (with 10k it was 1.01 V) |
| ok | a hub's reset goes high through it: 2.36 V with 10 uA into each of four pins |
| ok | 3.3 V inductor: 1.93 A peak, FNR4020S4R7MT 2 A |
| ok | 5 A from 1.0 V up: 5.33 A at least |
| ok | the firmware waits long enough for it: 122 ms of 200 (EMPTY_US in outlet.c) |
| ok | supply inductor: FXL1040-4R7-M: 15 A saturation, 9 A heating |
| ok | supply inductor limit clears full power: 10.4 A over 5.7 A |
| ok | 5 A at low voltage: 5.8 A peak in buck |
| ok | a 12 V supply 10 % high is not cut off: lowest cut-off 14.7 V |
| ok | the 12 V outputs never pass 16.5 V: highest cut-off 16.1 V |
| ok | switch-on stays inside half the MOSFET's continuous operating area at 13.2 V: 0.20 A of 0.42 A |
| ok | and with the converters' 1.5 A from 7.9 V on, 5.3 V across it: 1.7 A of 2.6 A |
| ok | CC pull-up for 0.5 A: 0.56 % off |
| ok | CC pull-up for 1.5 A: -0.29 % off |
| ok | CC pull-up for 3 A: 0.47 % off |
| ok | 2.2 k with 20 V on CC: 116 mW, 169 with the unit off, of 250 (C317266, by JLCPCB's description) |
| ok | voltage input range: +-34.0 V within 0.96 of full scale |
| ok | 100 V on an input: 0.1 mA into a pin good for 10 mA |
| ok | three of the four groups' typical use fits: 158 W with the supplies idle, leaving 82 W for them |
