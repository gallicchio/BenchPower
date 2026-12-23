# BenchPower rev A: a review from top to bottom

Claude Opus 5.6, 2026-12-23, for the brief [`../DESIGN_REVIEW_PROMPT.md`](../DESIGN_REVIEW_PROMPT.md). Who and what: [`RUN.md`](RUN.md).

## 1. Verdict

VERDICT

## 2. Findings

### Found on the way and already fixed in the reviewed commit

FIXEDTABLE

### On the reviewed commit

FINDINGS

## 3. The findings in full

**N1. Two hubs' upstream pairs side by side.** HA_UP and HC_UP leave the first hub together and stay 0.15 to 0.3 mm apart for 21 mm. Both carry 480 Mbit/s the same way. With 0.21 mm to the plane, what one leg gives its
neighbour is some percent (estimate), and most of it cancels between the legs of a pair: about 1 % of the signal, 6 mV of 400 where a receiver wants 150. Moving one pair means routing everything round it again, which risks
more than it gains. The bench test that copies files through all eight ports at once is the proof. *Confidence: the distance is measured, the effect estimated.*

**N2. More than one supply at 60 W wants a fan.** The board's own limits do not say so: the sensor stands apart from the chips, so the firmware's limit for it is set low until the first board has been measured.
The bench step "The supplies' heat" measures both. A fan can run from OUT 8, and nothing said so to the user: the README and the command page do now. *Confidence: high that it gets hot, low on the figure.*

## 4. The brief's section 7, by number

**A. Would it be dead, or do harm?**

- **A1, the 12 V input: no fault found.** Turns on at 9.8 V, off at 9.0; cut off at 14.9 to 15.8 V, so 15 V may or may not pass and 24 V never does. The divider hangs on SW, so a cut-off
  board does not load it. Reversed: the first MOSFET blocks, the clamp is two-way (SMBJ24CA). Inrush 0.13 A for 0.2 s against 0.42 A allowed for ever at 13.2 V. C203 and R204
  do not slow the cut-off: the discharge asks 120 mA of a gate driver that sinks 168 at least. A supply that folds back below 1.5 A starts over and over; the bring-up's first step says so.
- **A2, the rails: no fault found.** 5 V: 4.94 to 5.27 V, 3.3 V: 3.21 to 3.45 V, all parts inside their ranges (table 1). The hubs wait for 3.3 V's power-good.
- **A3, the controller: no fault left.** Three times Raspberry Pi's minimal circuit. The coils' direction was wrong until the layout review; `gen/build_model.py` now checks it. A blank
  chip starts in its boot loader by itself and shows on USB through hub and isolator; the probes' BOOT and RUN are the controller's.
- **A4, hubs and isolator: no fault found.** Straps, RBIAS, reset and open pins read against the data sheet: OCS pins have their own pull-ups. Crystals of 10 pF with 15 pF each side and
  the pins' own few pF. The longest leg, hub C's, is 16 mm with three vias, about 3 pF: some 15 ppm (estimate) of USB's 500 ([`work/xtal_table.md`](work/xtal_table.md)).
- **A5, off with no firmware: holds.** Every enable, unlock and exchange line rests within 0.11 V of ground through 100 to 110 k with 1 uA of leakage (table 4). With 3.3 V up and 5 V
  missing the expanders are still inputs.
- **A6, the interlock: holds.** The lowest cut-off is 5.52 V, the highest 5.89. A stuck expander can raise UNLOCK, but the unlock and the enable are two lines, and since P1 an expander
  that does not take an "off" loses everything it held. The firmware refuses a supply above 5.5 V on a locked port in both orders (port first, voltage first).

**B. Does it do what it is for?**

- **B1, a cell:** the monitor compares each 332 us reading, so 0.5 to 1 ms from overload to off; the fuse itself takes over at twice its limit in 0.5 us. The addresses, shunts and enables
  of all twenty match the firmware's tables (table 2). **P2 was here.** A board's inrush: DVDT gives 0.43 A into 1000 uF, under the 0.5 A default.
- **B2, a supply:** inductor limit 10.4 A average against 5.7 A at 60 W; ceramics 22 V of 25 V at the outputs, 88 %, right for a part rated at that voltage and poor for its capacitance, which the
  100 uF beside them makes up for. Off, each output is bled by 10 k. Two supplies in parallel: the higher one carries all, neither can sink. A battery on an output that is
  off is blocked by the output transistor's diode and sees 10 k; up to 22 V is inside every rating there.
- **B3, USB data: not proved.** Nothing here measures an eye. For it: every pair runs on the front over whole ground but for
  short crossings (one leg, 1.4 to 2.5 mm on the back), and the pair from the first hub to the second 16 mm on the back, over the ground of In4. The longest is 129 mm; legs differ by 2.4 mm at most
  (16 ps). Against it: isolator, two hubs and a
  switch in series, each a new transmitter except the switch.
- **B4, what a USB-C board sees:** CC offers 36.2, 12.0 or 4.72 k to 3.3 V. CC goes on first, then the power, then 20 ms later the data, as a plug's longer pins
  do it. VBUS falls to 0.8 V in about 0.2 s after an "off" (4.7 k, 22 uF): a board switched on again sooner has not seen a power cycle. A port never sinks a board's own supply: the fuse blocks backwards.
- **B5, inputs and contacts: no fault found.** 1 M and 39.2 k: 35 V full scale, 0.1 mA from 100 V. An open input reads 0 V through its own resistors, which cannot be told from a grounded one.
- **B6, probes and Qwiic: P4 was here.** With that fixed, the 4.7 k pull-ups of a Qwiic socket go to its own pin 2, not to the unit's rail. The probes drive 3.3 V through 100 ohm: a 1.8 V
  board's pins get up to (3.3 - 1.8 - 0.5) / 100 = 10 mA through their clamps. P10: now said on the board and in the drawing.

**C. The circuit against the data sheets**

- **C1:** open pins of every chip read against its sheet: right (LM74800 RTN, TPS62933 RT = 500 kHz, TPS55288 CDC and FB/INT, ADS131M08 27, USB2514B OCS).
- **C2:** 31 addresses on two buses, all as strapped, none twice. P3 was here.
- **C3:** P6.
- **C4:** no capacitor above 88 % of its rated voltage ([`work/caps_table.md`](work/caps_table.md)), no resistor above 82 % of its power ([`work/stress_table.md`](work/stress_table.md)).
  The 24 V clamp's 38.9 V at its full pulse meets 40 V parts (LM74800 stands 65 V) and 50 V capacitors.

**D. The layout** (measured: [`work/ground_table.md`](work/ground_table.md))

- **D1, the converters:** P17 was here. Of the four supplies' switching loops, each closes on the front over the ground of In1, 0.2 mm down; the sense pins meet their shunts by lines of their own. The 5 V rail's feedback
  comes no nearer to its switching copper than 1.1 mm, the 3.3 V rail's 1.2 mm.
- **D2, the current paths:** P12, P15 and P16 were here. Now all 67 paths are solved on the board as laid, every outlet and supply of its own. The longest lane, supply 1 to USB 5, loses 101 mV of 120 at 3.3 A and
  8 at 5 A to its own jack. The most in one via is 62 % of what it may carry; the warmest pour rises by 26 C, on the 12 V bus at full load. The ground's way back is In1 and In4, one piece each.
- **D3, USB: one minor finding, N1.** No leg has more than 1.0 mm in one piece without ground under its middle, and the sockets' own pins make the longest. Next to the pairs run lines that hardly ever move
  (exchange, data off, CC), 20 mm at most.
- **D4, ground:** In1 and In4 are one piece each, all over; the PC's side has its own on four layers. Under the paddles: 9 vias in each RP2354A, 13 to 21 in each hub, 4 in each expander. The 12 V fields' vias are
  1 mm apart and the ground runs between them.
- **D5, heat: N2.** The input's two MOSFETs lose 0.8 W each at 20 A. The 5 V converter: +62 K at 8 A, +86 K at 10 A (the second reviewer's model of the board, good to a third). The hottest is supply 2's
  converter, between two others: +76 K alone at 60 W, +113 K with its neighbours at 60 W too, which is too much without a fan.
- **D6, the rules:** smallest via 0.35 mm on a 0.20 mm hole, track 0.12 mm, gap 0.10 mm at the 0.4 mm parts only and 0.127 mm elsewhere; copper 0.3 mm from the edge. JLCPCB makes six layers down to 0.09 mm
  tracks and gaps and this via; vias in pads are filled and capped, which six layers include.

**E. Building and using it**

EPART

**F. The firmware and the bench tests**

- **F1:** `hal_rp2350.c` and `main.c` read whole. P3, else as the SDK asks. The watchdog restarts the controller and changes no output.
- **F2:** P1, P2 and P11 were here. Then: a silent expander, a silent or forgetful monitor, a silent converter, a lost bus and a restart each end with the output off and an error that says why.
- **F3:** every example of `docs/COMMANDS.md` runs as a test. What may trip a reader: a refused command is silent until `:SYSTem:ERRor?` is asked; the page says so at its top.
- **F4:** the order is right: resistance, power without firmware, identity, all off, one at a time, load, short. The list of what to have ready lacked a 20 A supply for the last steps
  (fixed), and nothing tested a live board on a dead unit (a step now).

**G. The whole**

- **G1, is it the right board?** Yes, for a bench without a person. What it cannot do is look at a wave: a slow rise, a ripple or a glitch on a rail stays unseen, and an agent will miss that first. That is a
  scope's work, not this board's. What the owner may wish for after a week: somewhere to plug a fan (two supplies at 60 W are 9 W in a hand's breadth, an estimate that the bench step "The supplies' heat" will settle);
  a fan can run from OUT8.
- **G2, the documents:** P5, P8, P13 and P14 were here, with three stale numbers in the plan (418 W, 81 W, 5.23 V). LASTDOC
- **G3, blind checks:** four faults planted in copies of the circuit: OUT1's and OUT2's enables exchanged, a clamp diode turned on OUT3, a 10 mohm shunt in OUT4, the wrong limit resistor on OUT5. The first three stop
  `gen/draw.py`, because the drawing is written apart from the model and has to give the same netlist; the last stops the firmware's tests. So a fault has to be made twice, alike, to pass. **The gap was in the
  copper** (P12): one outlet of each kind stood for all. And the pairs' planted fault depended on one long track that this routing no longer has: it now takes the longest there is.

## 5. The four tables

1. Power pins: [`work/power_table.md`](work/power_table.md), TABLE1.
2. Pairs and ordered sets: [`work/trace.txt`](work/trace.txt), TABLE2.
3. Pad 1 and polarity: in words below.
4. States: [`work/rest_table.md`](work/rest_table.md), TABLE4.

**Pad 1, from the placed pads and the makers' drawings:** XT60PW-M: + is the square end of the cavity, at the left for someone looking into it from outside the board, pin 2 at
(132.1, 8.5), on 12V_XT. Barrel jack: pin 1 is the centre pin, +. Screw terminal: pin 1 +. MOSFETs: source 1 to 3, gate 4. BAT54C, the Zener diode, SMF20A, SS34 and the
electrolytics (pad 1 +): right. WS2812B: turned by 180 degrees on the board, not mirrored. USB-A and USB-C: D+ and D- as the standard's front view. JST-SH: from KiCad's footprint and JLCPCB's
land pattern of the ordered part, which agree; the drawing's viewpoint is not stated.

## 6. Checked and found right

RIGHT

## 7. Not checked

- The eye of any USB pair; loop gain of the four supplies and the 5 V rail; any temperature. A scope, a load step and a thermal camera on the first board: the bench steps are written.
- The RP2350's hardware layer runs for the first time on the board.
- Whether JLCPCB's drawing of a part is itself right where rotations are compared with it: their preview shows it, and the order notes list what to look at.

## 8. Publishing

PUBLISH

## 9. To repeat it

    python3 work/power.py NETLIST; python3 work/trace.py NETLIST firmware/src; python3 work/rest.py NETLIST
    python3 work/caps.py NETLIST PROJECT; python3 work/stress.py NETLIST PROJECT
    <KiCad's python> work/plugs.py BOARD; <KiCad's python> work/xtal.py BOARD

NETLIST is `hardware/checks/netlist.net`, BOARD `hardware/BenchPower.kicad_pcb`.
