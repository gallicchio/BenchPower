# Design numbers

Written by `gen/design.py`; do not edit. Values are as fitted, not as computed. Sources: `docs/DATASHEETS.md`.

## Power budget

| Load | How much | Delivered, W | From the 12 V input, W |
|---|---|---|---|
| eight USB ports | 4 x 1.5 A + 4 x 3.0 A = 18 A asked, the rail gives 8 A | 41 | 44 |
| four programmable supplies | 60 W each | 240 | 258 |
| eight 12 V outputs | 3 A each, 8 A in all | 96 | 96 |
| the unit itself | 3.3 V rail at its most, LEDs | 6 | 7 |
| **All at once** | | | **406** (the input gives 240) |

## Electronic fuses

| Name | Value | Source |
|---|---|---|
| `MOST_A` | the highest limits that a command may set: 2 A at USB-A, 3.3 at USB-C (a cable without a marker is made for 3), 3.5 at a 12 V output, 5 at a supply | decided |
| `R_ILM_12V` | a 12 V output: R(ILM) 825R limits at 4.04 A | equation for ILIM: 3334 / R |
| `R_ILM_USBA` | a USB-A port: R(ILM) 1k43 limits at 2.33 A | equation for ILIM: 3334 / R |
| `R_ILM_USBC` | a USB-C port from the 5 V rail: R(ILM) 866R limits at 3.85 A | equation for ILIM: 3334 / R |
| `R_ILM_SUP` | a USB-C port from its programmable supply: R(ILM) 604R limits at 5.52 A | equation for ILIM: 3334 / R |
| `R_OV_TOP` | over-voltage lock-out divider 37k4 over 10k: trips at 5.69 V (5.52 to 5.89 V) | OVLO rising 1.20 V, 0.1 uA into the pin |
| `C_DVDT` | slew 4.7 nF: 0.43 V/ms, so 12 V in 28 ms and 0.43 A into 1000 uF | 2000 / C(pF) |

## 5 V rail

| Name | Value | Source |
|---|---|---|
| `R_FB_5V` | feedback 75k over 10k: 5.10 V | 0.6 V at FB |
| `L_5V` | 3.3 uH: ripple 1.78 A, peak 8.9 A at 8 A | equations 8, 9 |
| `P_5V` | loss in the chip 1.8 W at 8 A (53 C rise at 30 C/W) | 19.4 and 8.5 mohm x1.4 hot; 20 ns of edges, est; 30 C/W on TI's board |
| `RAIL5_CONT` | the firmware shares out 8 A: with more, a USB-C port at 3 A would have less than 4.75 V |  |

## 3.3 V rail

| Name | Value | Source |
|---|---|---|
| `R_FB_3V3` | feedback 31k6 over 10k: 3.328 V | 0.8 V at FB |
| `I_3V3` | load 1.46 A at most, of 3 A | four USB2514B, 80 + 3 x 25 mA each with every port at high speed 620 mA; three RP2354A (est 50 mA each) 150 mA; the isolator's bench side, 69 mA at most 69 mA; two ADS131M08, est 12 mA; monitors, switches, expanders, est 30 mA; eight photo-relay LEDs at 9.5 mA 76 mA; two Qwiic sockets at 250 mA 500 mA |
| `R_PG` | PG's pull-up 6k8: 0.49 mA for an output good to 0.5 | TPS62933P 6.3 |
| `R_HUBRST` | each of hubs A's and C's resets hangs on PG_3V3 by 47k; the expander pulls it down |  |
| `R_RELAY` | a photo-relay's LED: 5.4 mA at least (an expander's 2.6 V, an LED's 1.5 V), about 9.5 | TCA6416A 6.5 at 8 mA and 3 V; GAQY212GS: 5 to 30 mA |

## Programmable supplies

| Name | Value | Source |
|---|---|---|
| `R_ILIM_SUP` | inductor limit R(ILIM) 31k6: 10.4 A average | 330000 / R above 1.67 V |
| `I_SUP_LOW` | at 0.8 V the inductor limit allows 5.0 A (4.0 A at least, est), at 1.0 V 6.3 A: the full 5 A are there from 1.1 V up | 330000 x 0.6 V(OUT) / R below 1.67 V |
| `V_SUP_SHUNT` | the converter regulates before its 10 mohm shunt: the jack is 50 mV lower at 5 A | the shunt between VOUT and the jack |
| `R_BLEED` | bleeder 4k7 and the port's 47k4: 276 uF fall from 20 to 0.8 V in 3.8 s when the enable is simply gone | the capacitors as printed; at 20 V they have less |
| `T_EMPTY` | the converter's own sink does it in 53 ms (132 at most), but only with its enable high and its output off | I(DISCHG) 40, 100, 170 mA |
| `IL_SUP` | 60 W at 20 V from 11.4 V: inductor 5.7 A average, 2.6 A ripple, 7.0 A peak | est 93 % efficient |
| `IL_SUP_LIMIT` | in an overload the chip limits the coil at 10.4 A average, 11.7 A peak: over the 10.4 A at which the worst piece has lost 30 % of its inductance, under the typical 15; a pressed-powder coil loses it gently | FXL1040, notes 4 to 6 |
| `R_COMP` | compensation: 20 k, 47 nF and 100 pF: a zero at 169 Hz, a pole at 80 kHz, and up to 11 kHz of bandwidth into the ceramics alone | SLVSF01B equations 19 to 26; margins with a user's capacitors: sim/spice/loops.py |
| `R_GATE_SUP` | 4.7 ohm in the upper gate: up to 29.8 V across the lower transistor as it takes the current from its diode, 33.8 without (30 V, 36 for 100 ns); some 5 ns slower, 0.15 W more at 5 A | SLVUBO4B has 1 ohm; AON7544; sim/spice/ring.py |
| `C_SNUB` | snubber at the output's switching node, 2.2 ohm and 1 nF: 0.17 W at 20 V; without it the node reaches 24.0 to 28.4 V of the 25 the chip bears, by the transistor's guessed speed | SLVUBO4B has the places; sim/spice/ring.py |
| `V_SUP_MOST` | a supply that is told 20 V gives 19.7 to 20.3 V | SLVSF01B 6.5, VOUT_FULL |
| `P_SUP` | loss 4.5 W a channel at 60 W, spread over the chip, two FETs and the inductor | est |

## 12 V input

| Name | Value | Source |
|---|---|---|
| `R_OVIN_TOP` | cut-off divider 115k over 10k: 15.4 V | V(OVR) 1.195, 1.231, 1.267 V |
| `R_UVIN_TOP` | turn-on divider 69k8 over 10k: 9.8 V | V(UVLOR) 1.231 V, falling 1.132 V |
| `P_INFET` | 0.78 W in each input FET at 20 A, hot | BSC014N04LS 1.4 mohm, x1.4 hot, est |
| `P_INSH` | 0.40 W in the 1 mohm input shunt; 20 mV of 81.92 |  |
| `I_INRUSH` | inrush 0.15 A (0.22 A at the most) for 218 ms into 2.6 mF; 1.7 W in the cut-off MOSFET at the start, 0.19 J in all | I(HGATE) 39, 55, 75 uA, SNOSD95C 6.5; its equation 2 |

## USB-C CC

| Name | Value | Source |
|---|---|---|
| `R_CC1` | line 1: 34k; lines 1 to 1 high give 36.20 k (0.5 A wants 36.0 k +-20 %) | USB Type-C, pull-ups to 3.3 V |
| `R_CC2` | line 2: 13k7; lines 1 to 2 high give 11.97 k (1.5 A wants 12.0 k +-5 %) | USB Type-C, pull-ups to 3.3 V |
| `R_CC3` | line 3: 3k4; lines 1 to 3 high give 4.72 k (3 A wants 4.7 k +-5 %) | USB Type-C, pull-ups to 3.3 V |
| `R_CC_DOWN` | 100k to ground behind the 2.2 k: a line with nothing on it is at 0 V when the port offers nothing |  |
| `R_CC_SER` | 20 V on a CC wire: 7.3 mA into the clamp, 116 mW in the 2.2 k (0805, a 250 mW part) |  |

## I2C buses

| Name | Value | Source |
|---|---|---|
| `R_I2C` | 1k: 2.93 mA for chips that are specified to 3 mA at 0.4 V; with 200 pF (est) edges of 169 ns | 30 to 70 %: 0.847 RC |

## Voltage inputs

| Name | Value | Source |
|---|---|---|
| `MCLK_HZ` | the ADCs' clock: the controller's 48 MHz over 6 |  |
| `Z_ADC` | the ADC's own input resistance at that clock: 337.9 k | equation 4: 330 k x 4.096 MHz / f(MOD) |
| `R_VIN_BOT` | 1M over 37k4 (and the ADC's own 338 k): full scale +-36.8 V; that is part of the divider, so each channel is calibrated | +-1.2 V at gain 1 |
| `V_IN_NEG` | down to -44 V: there its pin is 1.6 V under ground, the ADC's absolute maximum, were its own resistance not there | SBAS950B 6.1: AGND - 1.6 V to AVDD + 0.3 |
| `C_VIN` | 1 nF: 4.9 kHz |  |

## Checks

| | |
|---|---|
| ok | R(ILM) R_ILM_12V in range: 825R, 549 to 6650 ohm |
| ok | R(ILM) R_ILM_USBA in range: 1k43, 549 to 6650 ohm |
| ok | R(ILM) R_ILM_USBC in range: 866R, 549 to 6650 ohm |
| ok | R(ILM) R_ILM_SUP in range: 604R, 549 to 6650 ohm |
| ok | a locked port never passes 5.9 V: 5.893 V at worst |
| ok | a port at 5.5 V is not cut off: lowest trip 5.52 V |
| ok | the OVLO pin with 22 V on a locked supply: 4.64 V; 6.5 V is the pin's absolute maximum, and the 1.5 V recommended is for setting the threshold: the bench tries it at 20 V |
| ok | every fuse carries the highest limit that its outlet can be set to: OUT12 3.56 A at least for 3.5, USBA 2.05 A at least for 2.0, USBC 3.39 A at least for 3.3, USBC from its supply 4.86 A at least for 3.3 |
| ok | the highest limits lie within the monitors' range: 70 mV at a 12 V output's 3.5 A, of 81.92; what is over 4.1 A there reads as 4.1 |
| ok | 5 V inductor saturation: 10.9 A peak where the rail's monitor trips, MWSA1004S-3R3MT 12.8 A at least (16 typical). In a short the converter's own limit acts, up to 13.8 A in the valley: 15.6 A at the peak, past what every piece holds and under the typical one, for the 256 us before it hiccups |
| ok | the 5 V rail's monitor trips before the converter limits: 10.0 A, and the converter from 10.9 A (valley limit 10 A at the least, half the ripple) |
| ok | 5 V inductor heating: 8.0 A rms, 9.5 A for a rise of 20 C at the most |
| ok | 5 V at a USB-C port at 3 A, the rail at 8 A: 4.762 V at worst (USB-C asks 4.75 V): 5.015 V at the converter, less 165 mV in the fuse and the port's shunt, 40 in the rail's, 47 in copper |
| ok | the LEDs stand the 5 V rail: 5.19 V at most; WS2812B-2020-V6 5.3 V |
| ok | 5 V converter at 8 A in a 40 C room: junction about 93 C |
| ok | 3.3 V stays under the isolator's 3.5 V: 3.43 V at most |
| ok | PG pulls low: 0.51 mA, 0.3 V at 0.5 mA |
| ok | the other two hubs run while hubs A and C are held in reset: PG_3V3 falls to 2.39 V, a USB2514B wants 2.0 V |
| ok | and hub C runs while A is held in reset, and A while C is: 2.15 V at its pin (with 10k it was 1.91) |
| ok | a hub's reset goes high through it: 2.49 V with 10 uA into each of four pins |
| ok | 3.3 V inductor saturation, in an overload too: 2.18 A peak at worst; the converter's own limit is 5.8 A at the most, FXL0630-4R7-M has 7.5 A at least (until Kimi's review: a coil of 2.35 A, enough for the load and not for a short) |
| ok | 3.3 V inductor heating: 1.52 A rms at the very most; 20 C at 5.5 A |
| ok | a photo-relay's LED gets its maker's 5 mA: 5.45 mA |
| ok | 5 A from 1.1 V up: 5.54 A at least |
| ok | the firmware waits long enough for it: 132 ms of 200 (EMPTY_US in outlet.c) |
| ok | supply inductor: 7.0 A peak and 5.7 A rms; FXL1040-4R7-M: 10.4 A saturation and 7.5 A for 20 C at the least (15 and 9 typical) |
| ok | supply inductor limit clears full power: 10.4 A over 5.7 A |
| ok | compensation zero with 2200 uF on the jack: 169 Hz; as a buck the loop crosses at 264 Hz and more |
| ok | the snubber's resistor bears it: 0.17 W of 0.25 in a 1206 |
| ok | 5 A at low voltage: 5.8 A peak in buck |
| ok | a 12 V supply 10 % high is not cut off: lowest cut-off 14.7 V |
| ok | the 12 V outputs never pass 16.5 V: highest cut-off 16.13 V |
| ok | switch-on stays inside 0.6 of the MOSFET's continuous operating area at 13.2 V: 0.22 A of 0.42 A, for a quarter of a second |
| ok | and with the converters' 1.5 A from 7.9 V on, 5.3 V across it: 1.7 A of 2.6 A |
| ok | CC pull-up for 0.5 A: 0.56 % off |
| ok | CC pull-up for 1.5 A: -0.29 % off |
| ok | CC pull-up for 3 A: 0.47 % off |
| ok | CC with 100k to ground, 0.5 A: open 2.39 V (over 1.6), with 5.1 k 0.34 to 0.43 V (0.25 to 1.50) |
| ok | CC with 100k to ground, 1.5 A: open 2.92 V (over 1.6), with 5.1 k 0.85 to 1.04 V (0.45 to 1.50) |
| ok | CC with 100k to ground, 3 A: open 3.12 V (over 2.6), with 5.1 k 1.55 to 1.81 V (0.85 to 2.45) |
| ok | 2.2 k with 20 V on CC: 116 mW, 169 with the unit off, of 250 (C317266, by JLCPCB's description) |
| ok | I2C edges: 169 ns of the 300 that 400 kHz allows. The TPS55288's table wants 120 at up to 1 MHz, and its text says that it speaks standard mode, 1000 ns: the bench looks at the edges |
| ok | voltage input range: +-35.4 V at the least, the ADC's own resistance (330 k typical, no worst given) taken 30 % high (est) and the resistors 1 % off |
| ok | what an input survives: -44 V and +60 V (2.16 V at the pin). Beyond -44 V no more than 0.06 mA flows into the pin, of the 10 it may; but its voltage is then outside the table |
| ok | 60 V on an input: 58 V across an 0603 resistor made for 75 (it is the limit, not the 0.06 mA into a pin good for 10) |
| ok | three of the four groups' typical use fits: 148 W with the supplies idle, leaving 92 W for them |
