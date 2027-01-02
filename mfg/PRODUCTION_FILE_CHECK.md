# JLCPCB's production file for BenchPower rev A: checked 2027-01-01, to be REJECTED

The file is `BenchPower_revA_gerbers_Y33.zip`, put into `mfg/release/` by Jason, with a copy in `mfg/production_2027-01-01/`; neither is in git. Compared with the upload by
`python3 tools/production_file.py <the zip>` (49 s), and each kind of difference looked at by eye. Nothing here is measured on a board.

**One thing is wrong, and it is enough: the rails.** Everything else can be made as it is.

## To be corrected

| What | In JLCPCB's file | Asked for with the order |
|---|---|---|
| Rails | 5 mm on both **200 mm** edges (top and bottom), joined by V-cuts along them; panel 200 x 160 mm | "Connectors overhang to 7.8 mm: no rail or tab there" (Assembly remark); the same with names and millimetres in the zip's `ASSEMBLY_NOTES.txt` |

17 connectors stand out over those two edges: on top the XT60 J200 by 7.8 mm, past the whole rail, and the DC jacks J2100 to J2800 by 0.6 mm; at the bottom the USB sockets J1100 to J1800 by 0.4 to
0.5 mm. By judgement, not by a test: what reaches below the board's top there cannot sit flat on a rail, and a rail cannot be broken or cut off along a V-cut with soldered connectors over the cut.

The same happened to BenchRF in the same batch. Its order record held the PCB remark and nothing of the Assembly remark. Our zip has no such record (`4te.json`), so for this board that is a guess.

## What goes back to JLCPCB

`python3 mfg/correction.py` makes `mfg/production_2027-01-01/BenchPower_correction.zip`: the 18 uploaded files, byte for byte, [`CORRECTION.txt`](production_2027-01-01/CORRECTION.txt) (English and Chinese)
and [`CORRECTION.png`](production_2027-01-01/CORRECTION.png). The note for their box, 434 characters:

> Do NOT produce this file. Rails and V-cuts are on the two 200 mm edges (top and bottom): wrong, connectors overhang there (XT60 by 7.8 mm, 8 DC jacks, 8 USB sockets). Remove them. Put rails on the two 150 mm edges (left and right) only, with a 2 mm routed gap and tabs, no V-cut. Change nothing else on the board. Tab positions: CORRECTION.txt and CORRECTION.png in the zip; its Gerbers are unchanged. Then send a new file to confirm.

The 150 mm edges have connectors too, but none reaches farther than 1.3 mm, less than the gap. The places for tabs are held against every connector's courtyard by the script.

## What is right

- **The upload arrived whole:** all 18 files, byte for byte.
- **Holes:** every one is there, at its place; none is new on the board. All 3,953 of 0.20 and 0.25 mm are on the list to be filled, the 63 under U120, U140, U160, U180, U300, U350 and U400 among them.
- **Nets:** all 633 hang together in their copper, and no two are joined. The least gap between two nets is 0.081 mm in the artwork, and 0.09 to 0.11 mm after etching, by the allowance we assume (JLCPCB makes 0.09).
- **Mask:** no pad is newly covered. The balls' openings of the eight USB switches grew by the usual 0.013 mm a side.
- **Printing:** the same, but for slivers beside openings.

## What JLCPCB changed as usual

- The outer copper is drawn 0.006 mm larger a side on average: pads 0.008, the smallest vias' rings 0.037. For etching, as we read it.
- Inside, rings and pads are gone at holes that nothing on that layer hangs on. The planes end 0.53 mm from the edge where 0.50 was drawn.
- Some short necks of tracks moved by about 0.05 mm, and a few narrow slots between a track and a pad of its own net are filled. The seven "missing" spots on F_Cu in the tool's output are of this kind.
- The USB-C sockets' peg holes have 0.02 mm more room in the copper; connectors' holes are drilled 0.13 to 0.15 mm larger than the finished size, before plating.

## Not to be seen in this file

Thickness, copper weight, finish, colour and stack-up: this zip has no order record. They stand on the order's page.

The next file goes through the same check. If JLCPCB refuses rails on the 150 mm edges, decide anew before confirming.
