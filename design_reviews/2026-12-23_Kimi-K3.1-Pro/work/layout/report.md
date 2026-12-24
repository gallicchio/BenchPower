# BenchPower rev A independent layout audit — cc9fa95

Scope: `hardware/BenchPower.kicad_pcb`, `gen/copper.py`, `gen/place/`, project/DRU rules, copper/thermal evidence, and manufacturer land-pattern drawings in `project/datasheets/` (read-only). Coordinates below are PCB page coordinates in mm unless explicitly identified as board coordinates; the generator's board origin is page (50,30), x right and y down. This audit is static only: no network, instruments, serial, mains, or full build.

Status: in progress. Evidence extraction scripts and logs are in this directory; large renders/intermediates are in `work/big/`.

## Findings

### LAY-1 — Assembly data explicitly leaves 1,810 in-pad vias unfilled and uncapped

- **Severity / confidence:** High / high. **Question:** can the placed fine-pitch ICs, QFN thermal lands, connectors and decoupling parts be assembled without open via barrels wicking solder or compromising the joint?
- **Evidence:** `hardware/BenchPower.kicad_pcb:77-88` sets front/back tenting but `(covering ... no)`, `(plugging ... no)`, `(capping no)`, and `(filling no)`. Independent KiCad 10 extraction (`extract_pcb.py`, `pcb_inventory.json`, `via_in_pad.tsv`) found **1,810 vias whose centres lie inside 1,334 copper pads on 856 references**. This is not limited to thermal pads: examples include U210.8 (12 V) at page **(234.775,151.725)**, 0.45/0.25 mm; U3100.3 (12 V) at **(212.100,50.837)**; U160.29 (3V3) at **(103.062,123.250)**, 0.35/0.20 mm; and USB-C J1500.A1 (GND) at **(144.000,172.805)**. `gen/copper.py:95-142` deliberately puts vias in surface pads and its docstring says “filled and capped,” but no generator setting found under `gen/` implements filling/capping.
- **Impact:** open in-pad holes on 0.4/0.5 mm-pitch IC and power lands can starve joints and create unreliable thermal/electrical connections; the manufacturing file contradicts the intended process.
- **Smallest fix:** for every in-pad via, either move it outside the solderable land and use a short neck, or explicitly specify and generate the fabricator’s filled/capped (normally resin-filled and copper-plated) via-in-pad process; re-export and inspect mask/drill outputs. Add a release assertion that no ordinary unfilled via intersects an SMD land.

## Section 4.3 — placed-pad orientation

Viewpoint convention: all rotations and coordinates are parsed directly from the placed PCB footprints. Manufacturer top-view drawings are compared after transforming PCB pad coordinates into each footprint's local, unrotated frame. Bottom-view manufacturer drawings will be mirrored explicitly and identified as such. A result of PASS requires electrical pin-number mapping as well as outline/polarity agreement; silkscreen alone is not accepted.

(Pending exhaustive part table.)

## Checks found right

(Pending.)

## Unresolved / limitations

- Audit in progress.
