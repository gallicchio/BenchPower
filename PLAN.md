# BenchPower: plan

**Rev A. Handed over 2026-12-22 as a brief. Nothing is designed.** The agent that picks this up owns this file from here: read [`HANDOFF.md`](HANDOFF.md) first, then replace every *listing* and *est.* below with a data-sheet reading or a costed figure before the block it belongs to is drawn.

How to read the numbers:

- *owner*: Jason's words, with the prompt in [`CLAUDE_CODE_CHAT.md`](CLAUDE_CODE_CHAT.md).
- *counted* or *checked*: read in the named file of another board's repository on 2026-12-22.
- *survey*: read from the other boards' repositories on 2026-12-22 by a sub-agent, and not re-checked line by line.
- *listing*: JLCPCB's parts listing or a seller's page on 2026-12-22. **Not a data sheet.** The part is a candidate that is still *to read*.
- *search summary*: a search engine's summary of a maker's page. Weaker than a listing.
- *est.*: an estimate by the planning agent.
- *from memory*: not checked at all.

Sources for each figure are in [`docs/EVIDENCE.md`](docs/EVIDENCE.md).

---

## 1. What it is

**An isolated USB hub and power unit for bringing up boards with nobody in the room.** One USB cable goes to the bench PC and one 12 V supply feeds everything else. Software then does what a hand does today: it plugs and unplugs each board's USB, switches and limits its power, ramps a supply gently, and reads voltage, current and power on every output.

**The hand work it removes** (each recorded in a board's bring-up files):

- **ECP5-2ADC-2DAC:** ten power cycles by pulling the USB plug. The board "cannot be power-cycled from the PC while USB PROG is plugged in" (*checked*: `~/pcbs/ECP5-2ADC-2DAC/bringup/REVB.md` row 2).
- **ECP5-2ADC-2DAC, board A:** USB never enumerated, because D+ and D- were swapped and the bridge's rails were wrong (*survey*). 0.47 V was lost in the supply leads.
- **CostasLink-PYNQ-Z2:** a hung host cycled by hand; 192 milliohm found in the 5 V path by probing part by part (*survey*).
- **AMOD-and-RFMOD:** 5 V from a bench supply through a hand-made USB-C lead (*survey*).
- **Every first plug-in:** someone watches the supply's current and the kernel log.

**It is one of two boards of a "self-driving bench".** The other is BenchRF, an RF switch matrix (`../BenchRF` when it is cloned beside this repository). They share a controller block and a command style (section 9).

---

## 2. What Jason asked for

His words are in Prompts 1 to 5 and the two prologues of the chat log.

| In rev A | Source |
|---|---|
| 8 USB ports on a hub: 4 USB-A and 4 USB-C, "each port can be turned on or off individually" | *owner* |
| "a current limit can be set on each port to, for example, bring up boards gently" | *owner* |
| "Current and power consumed on each can be read out through the single USB connection to the computer" | *owner* |
| "an external 12V supply of sufficient current" | *owner* |
| "This must absolutely protect the computer that's it's plugged into no matter what crazy thing (within reason) the devices that we're bringing up do to their USB ports" | *owner* |
| Isolation between the PC and everything else | *owner*, choosing the planning agent's proposal |
| 4 programmable supplies: "some range of barrel jack voltage inputs", not linear, less accurate than a bench supply | *owner* |
| **8 outputs at 12 V "with on, off and a limit"** | *owner*, Prompt 1 |
| "the Pi 3-pin debug connector for UART and SWD, and a Qwiic sockets" | *owner*, Prompt 1 |

| Not in rev A | Why, and what does the job instead |
|---|---|
| The earlier plan's 16 voltage inputs and 8 contact closures | "If I want more general IO, I can use a ADALM-2000 or one of my many syscomp_circuit_gear instruments" (*owner*, Prompt 1). **This is the planning agent's reading of that sentence.** Jason has not said "drop them" in so many words: confirm it in the first questions (section 12) |
| The earlier plan's two relay channels that passed an outside supply through | Not asked for. The bench supplies switch and measure their own outputs through `~/mudd/lab-instrument-control` |
| 16 USB ports | He chose 8. The generator should make a port from one call, so 16 stays a longer edge away |
| USB 3, USB Power Delivery negotiation, flipping a USB-C plug | Not needed to bring a board up. A board that asks a charger for 20 V gets it from a programmable supply instead (section 3, block 6) |
| Quiet analog rails, negative rails | The bench's E3646A supplies |

---

## 3. Blocks

A baseline to argue with, not a schematic. Every part named is a candidate (section 7).

```
  PC ── USB-C ──[ESD]──[ 480 Mbit/s isolator ]══ isolation barrier ══╗
        (the PC powers only its own side of the isolator)            ║
                                                                     ▼
  12 V in ──[protection, input monitor]──┬── 5 V rail (buck) ──┐   root hub ── controller (RP2354A)
                                         │                     │      │   └── debug probe(s): SWD + UART sockets
                                         │                     │      ▼
                                         │                     │   hub tree ── 8 downstream data pairs
                                         │                     │      │
                                         │                     ▼      ▼
                                         │        8 x USB port: [limit switch][monitor][data switch]── 4 x USB-A
                                         │              USB-C ports add CC control and sensing      └─ 4 x USB-C
                                         │                                ▲
                                         ├── 4 x programmable supply ─────┘ (each can feed one USB-C port's VBUS)
                                         │        0.8 to 20 V, set current limit, monitor ── barrel jack
                                         │
                                         └── 8 x switched 12 V output: [limit switch][monitor] ── connector

  controller I2C ── 2 x Qwiic socket (3.3 V pin open unless commanded)
```

1. **Upstream.** One USB-C receptacle to the PC. ESD parts, then a high-speed USB isolator (candidate ADuM3165). The PC's 5 V powers the isolator's PC side and nothing else.
2. **12 V input.** Reverse-polarity and over-voltage protection, a fuse or an electronic fuse, and a voltage and current monitor on the input. The connector and the supply's size come out of the power budget (section 6).
3. **5 V rail.** A buck converter from 12 V, shared by the eight USB ports. About 10 A (*est.*); the budget decides.
4. **Hub tree.** Eight downstream ports, the controller and the debug probes make 10 to 12 devices, so two hub chips. Candidates: the 7-port CH338F, USB2517 and FE2.1, and the 4-port CH334R.
5. **Each USB port, eight times.**
   - **Power:** a switch with a hardware current limit and reverse blocking; a slow turn-on; a bleed so that "off" reaches 0 V.
   - **Measurement:** voltage, current and power (candidate INA226).
   - **A trip level set in software.** The monitor's alarm output should turn the port off through hardware, so the trip time does not depend on the firmware's loop. About a millisecond (*est.*, to design).
   - **Data:** cut independently of power, and **D+ and D- swapped on command** (candidate FSUSB42). ECP5 board A's fault becomes a five-second test. Check the cost to the 480 Mbit/s eye first; if it is real, fit the swap on two ports only.
   - **The DC level of D+ and D-** read by an ADC, so a missing pull-up is a reading.
   - **An LED** beside the connector showing the port's state.
   - **USB-C ports also get:** the CC pull-up switched to advertise 0.5, 1.5 or 3 A, and both CC wires read. A missing 5.1 k resistor on a board is the classic USB-C fault; here it is a reading before power is applied.
6. **Four programmable supplies.** Candidate TPS55288, a buck-boost set over I2C: by TI's summary 0.8 to 22 V out in 20 mV steps and an output current limit of 0 to 6.35 A in 50 mA steps (*search summary*).
   - Each has an output disconnect, a bleed and its own monitor.
   - Each comes out on a barrel jack.
   - **Each can also feed one USB-C port's VBUS.** That gives four USB ports a true set current limit and a set voltage: a slow ramp, or 4.4 to 5.5 V for margin tests.
   - **More than 5.5 V on a USB port needs an explicit unlock, and the interlock is hardware** (section 5).
7. **Eight switched 12 V outputs.** Each is the USB port's power cell with higher-rated parts: a switch with a current limit, a monitor, a software trip, an LED. Straight from the input, so they carry whatever the input is.
8. **Controller.** An RP2354A on the root hub, so the one cable carries control, readings and every board's USB. The block, its firmware skeleton and its simulated board come from `~/pcbs/GPiBridge`.
9. **Debug sockets.** Raspberry Pi 3-pin debug connectors: one for SWD and one for UART, as on a Raspberry Pi Debug Probe (and as GPiBridge's J3 and J4). Baseline: a second small microcontroller on a hub port running Raspberry Pi's open `debugprobe` firmware unchanged, so the PC sees the tool that OpenOCD and probe-rs already know. Two such pairs if the hub has ports to spare.
10. **Two Qwiic sockets** on the controller's I2C, each on its own bus or mux channel so that two boards with equal addresses do not collide. **Pin 2 (3.3 V) is open unless commanded,** so two powered boards do not fight.
11. **A hardware "all off" button** that drops every output without firmware.

---

## 4. Protecting the PC

Jason's requirement is absolute "within reason". The means:

- **Galvanic isolation of the one USB link.** The PC shares no copper with the bench side. Nothing else crosses the barrier: no second connector, no ground stitch, no mounting hole tied to both.
- **The PC powers only its side of the isolator.** Nothing a board does can draw from, or push into, the PC's port.
- **Every port switch blocks reverse current** (to confirm for each candidate), so a self-powered board cannot lift the 5 V rail.
- **Data lines are clamped at each port.** If a board puts 12 or 20 V on D+, a cheap part on this unit may die. The PC does not see it.
- **What to claim:** 60 V between the two sides, continuously, by design (*est.*). More only after a test. The isolator's own rating is far higher (3.75 kV rms by Analog Devices' page, *search summary*); the board's creepage and that test set the real figure.
- **A side effect:** the PC's ground no longer joins the bench's, which removes one ground loop.

**Prove it before the order,** as a table in the repository: each thing a board can do to a port (VBUS shorted, 20 V on VBUS, 20 V on D+ or CC, reverse current, a short to an outside supply), which part takes it, and that part's rating from its data sheet.

---

## 5. Protecting the board under test

The unit can put 20 V on a connector that normally carries 5 V. A firmware mistake must not be able to.

- **USB-C VBUS above 5.5 V:** blocked by hardware unless an unlock line is asserted. The unlock is a separate command, per port, and clears at power-up.
- **At power-up and with no firmware:** every output off, every data switch open, every CC pull-up off. The state comes from resistors.
- **The firmware keeps the sum of the limits inside the input's and the 5 V rail's ratings.** Total power is shared: the 5 V rail gives about 10 A across all ports, not 3 A on each.
- **Every setting is read back** and logged with each measurement.
- **What happens when the PC goes away** (a reboot, a pulled cable): the outputs hold their state by default, so a PC restart does not power-cycle a board. A command sets "drop everything" instead. Confirm with Jason.

---

## 6. The power budget: the first table to make

Nothing here is decided. The table sets the input connector, the supply to buy, the 5 V converter and the copper.

| Load | Per output | All (worst case) | Note |
|---|---|---|---|
| 4 USB-A | 5 V, up to 1.5 A? | | |
| 4 USB-C | 5 V, up to 3 A | | |
| 4 programmable supplies | up to 20 V; how many amperes? | | The part's limit is not the board's: choose a figure and its inductor |
| 8 switched 12 V outputs | how many amperes each? | | |
| The unit itself | | | |

- Ask Jason what the 12 V outputs feed and at what current (section 12). A heater or a PYNQ needs 2 to 3 A; most boards need far less.
- A common barrel connector is good for about 5 A (*from memory*). Above that the input needs another connector.
- Stop and ask if the budget passes about 150 W: that changes the supply, the connector and the price.

---

## 7. Candidate parts

All *listing*, read from JLCPCB's parts search on 2026-12-22 between 18:20 and 20:30 PST. "Free" is the count JLCPCB will actually sell (`canPresaleNumber`); the guide's rule "in stock is not free to order" applies. **No data sheet in this table has been read.** Re-run the survey as a script before choosing: these counts will be days old.

| Use | Part | Code | Stock | Free | $ at 10 | Listed as |
|---|---|---|---|---|---|---|
| USB isolator, 480 Mbit/s | ADUM3165BRSZ-RL | C7457605 | 1,430 | 1,424 | 16.01 | ISOUSB211, ADuM3166, ADuM4165: no stocked row |
| 7-port hub | CH338F | C42387425 | 12,610 | 11,909 | 1.38 | |
| 7-port hub | USB2517-JZX | C1521556 | 1,741 | 1,727 | 3.51 | |
| 7-port hub | FE2.1-CQFP48A | C39693 | 6,089 | 5,752 | 1.60 | |
| 4-port hub | CH334R | C4154405 | 14,181 | 13,675 | 0.40 | |
| 4-port hub | USB2514B-AEZC-TR | C16251 | 7,938 | not read | 1.52 | |
| USB power switch | TPS2553DBVR | C55266 | 29,681 | 28,002 | 0.44 | to 1.5 A |
| Dual USB power switch | TPS2561DRCR | C140303 | 3,215 | 3,173 | 1.14 | |
| Electronic fuse | TPS259470ARPWR | C3662799 | 6,683 | 6,685 | 1.22 | 2.7 to 23 V, 0.5 to 6 A |
| Electronic fuse | TPS259472ARPWR | C3662789 | 6,096 | 5,827 | 0.85 | 2.7 to 23 V |
| Electronic fuse | TPS26600PWPR | C544399 | 6,091 | not read | 1.26 | 4.2 to 60 V, 0.1 to 2.23 A |
| High-side switch | TPS1H000AQDGNRQ1 | C2653764 | 10,711 | 10,609 | 1.53 | 3.4 to 40 V, 1.8 A |
| Current and voltage monitor | INA226AIDGSR | C49851 | 3,763 | **1,363** | 0.55 | to 36 V. The free count is a third of the stock |
| 3-channel monitor | INA3221AIRGVR | C181255 | 2,579 | 2,394 | 1.51 | |
| USB 2.0 data switch | FSUSB42MUX | C11355 | 25,015 | not read | 0.28 | |
| USB 2.0 data switch | TS3USB221RSER | C130085 | 9,257 | not read | 0.35 | |
| D+ and D- protector | TPD2S701QDSKRQ1 | C2865204 | 198 | 198 | 0.90 | few. TPD2S703: 12 |
| I2C buck-boost | TPS55288RPMR | C2864583 | 3,165 | 3,039 | 1.99 | 2.7 to 36 V in, 0.8 to 22 V out |
| I2C buck-boost | TPS552882 / TPS55289RYQR | | 1,717 / 3,014 | | 5.91 / 5.51 | |
| 4-channel DAC | MCP4728-E/UN | C108207 | 3,625 | 3,422 | 2.05 | to steer a switch's limit pin, if its data sheet allows |
| Controller | RP2354A | C41378174 | 3,920 | not read | 1.22 | as on GPiBridge |
| I2C expander | PCA9555PW | C128392 | 62,044 | not read | 0.96 | |

**Questions the data sheets must answer first** (the planning agent could not):

- **ADuM3165:** what its high-speed mode needs (a clock or crystal, by Analog Devices' page), its supply current on each side, and whether it passes a hub's enumeration at 480 Mbit/s without help.
- **TPS55288:** how many I2C addresses one bus can hold (*from memory*: two, so four converters need a mux or separate buses); whether it has an output disconnect; its ripple; what it does at 0.8 V into a short.
- **Each limit switch:** reverse-current blocking; how the limit is set and whether a DAC can steer it; the response time; what it does into a large capacitor.
- **INA226:** an I2C bus holds 16 addresses (*from memory*) and the board has about 21 monitored outputs, so two buses or some 3-channel parts.
- **Each hub:** how many tiers it adds, its per-port power pins (not used: the controller switches power), and its strap options.
- **The Raspberry Pi debug connector specification** (RP-003139-SP): the logic levels a probe must tolerate and drive.

---

## 8. What it will not do

- **Flip a USB-C plug over,** carry USB 3, or negotiate USB Power Delivery.
- **Be a quiet supply.** Expect tens of millivolts of ripple (*est.*, to measure) and a limit in 50 mA steps. The E3646A stays for analog and negative rails.
- **General analog and digital I/O.** An ADALM-2000 or a CircuitGear does that (*owner*).

---

## 9. Commands, firmware and the simulated board

- **It speaks like an instrument:** text commands with `*IDN?` over a USB serial port, so `scpi_link.Link(serial=...)` in `~/mudd/lab-instrument-control` opens it like any other. Use LibreCAL's command shapes where they fit (`:PORT 3 ON`, `:PORT? 3`); BenchRF uses the same style.
- **The firmware is written and building before the order** (the guide's firmware topic).
- **A simulated board on a pseudo-terminal,** as `~/pcbs/GPiBridge/firmware/test/sim_board`, with planted faults: a port that will not switch, a monitor that reads wrong, an over-current. Every bring-up tool is rehearsed against it before hardware exists.
- **The driver** for `~/mudd/lab-instrument-control` is described in [`HANDOFF.md`](HANDOFF.md).

---

## 10. Risks, largest first

1. **480 Mbit/s through an isolator, two hubs and a data switch on a first board.** Guard: impedance-controlled pairs with a solved stack-up, the shortest path, the swap on only two ports if the eye needs it, and a port whose data path has nothing in it for comparison.
2. **Four switching converters beside USB.** Guard: the layouts from the data sheets, each with its own return, placed away from the data pairs.
3. **About twelve data sheets, none read yet.** The guide's rule: expect each one to change the choice.
4. **Heat.** Ten amperes at 5 V and several at 12 V through small switches: work out each part's rise as soon as the budget exists.
5. **The isolation barrier is easy to draw and easy to spoil** with one pour, one LED or one mounting hole. Make it a check script that fails the build.

It is no longer a small board. It is still the right first order of the two, because BenchRF reuses its controller and BenchRF's bring-up wants it.

---

## 11. Cost

All *est.*, from the prices above and assumed fees; replace it with a costed parts list.

| | Parts a board | Two assembled |
|---|---|---|
| The plan of 2026-12-22 evening: 8 USB, 4 supplies, isolation, 2 switched 12 V outputs, voltage inputs and contacts | $140 | $650 |
| **This scope:** 8 switched 12 V outputs (about $4 each), debug probes; without the voltage inputs, contacts and relays | about $150 | about $700 |

Plus a 12 V supply sized by the budget (about $40 for 10 A, *est.*).

**Why build and not buy.** Acroname's programmable hubs cost $425 to $1,200 and none has supplies, a swap, CC sensing or isolation of this kind (*search summary*). The labgrid project's LXA TAC switches and measures board power; no price was found.

---

## 12. Questions for Jason

Ask these with the first version of the plan, each with a recommendation. The planning agent's are given.

1. **Are the 16 voltage inputs and 8 contact closures really out?** *Recommend: out, as read.* They return if he says so; they cost about $25 a board and some edge.
2. **What do the eight 12 V outputs feed, and at what current each?** *Recommend: 2 A each, 8 A in all at once, until he says otherwise.*
3. **Which connector for the 12 V outputs and the programmable supplies?** *Recommend: 5.5 x 2.1 mm barrel jacks, centre positive, with a pluggable terminal beside each programmable supply.* He wrote "barrel jack".
4. **Should the input take more than 12 V,** so the "12 V" outputs can be 19 or 24 V outputs? *Recommend: rate the parts for 24 V if it costs nothing, and call the input 12 V.*
5. **Outputs when the PC goes away: hold or drop?** *Recommend: hold.*
6. **One debug probe pair or two?** *Recommend: two if the hub has the ports.*
7. **USB identity.** GPiBridge's IDs are its own; this board needs its own. Ask what he wants before the firmware names any.
8. **The name.** BenchPower is a working name. Check trademarks before a product name is used.
