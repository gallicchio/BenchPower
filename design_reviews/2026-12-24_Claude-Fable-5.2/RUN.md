# The run

- **Model:** Claude Fable 5.2 (`claude-fable-5-2`), as the program that runs me says. Jason switched this session to it for the review (his words, 2026-12-24: "I'm switching you to Fable to do a high level review of the whole concept and parts selection and a second top to bottom design review").
- **Program:** Claude Code, in the author's own session, on `bell`.
- **Started:** 2026-12-24 04:19 PST. **Finished:** 2026-12-24 04:59 PST.
- **Commit reviewed:** `c70f50c 2026-12-24 03:41:41 -0800` (the board as released for the order: `mfg/release/` made from it at 03:35).

## How independent this is

**Not as an outside reviewer is.** This session designed the board under another model (Claude Opus 5.6), and a summary of that work, with what the earlier reviews found and what was
done about it, was in my context when I began. I cannot unsee it. What I did about that:

- Everything in the report is taken again from the primary sources: KiCad's netlist (`hardware/checks/netlist.net`, read by `work/netdump.py`, which uses no project code), the board file, and the makers' PDFs,
  with pin tables and drawings looked at as pictures.
- **Eight helpers, fresh agents of the same model with none of that context,** each took one part of the board (`work/BRIEF_COMMON.md` and `work/<name>/`). They were told to read nothing in `design_reviews/`
  but their brief, and nothing of the chat log. I checked each of their findings against its source before it went into the report.
- I did not open the earlier reviewers' reports during the run. `design_reviews/README.md` I had written parts of myself the evening before.

## Rules kept

Written only inside this directory. No board or circuit file was changed while the review ran. Nothing was switched on. Scripts of the project were run with `python3 -B`; anything that writes (the build, for the planted faults) ran in a clone outside the repository.

## The helpers

| Helper | Its part | Result |
|---|---|---|
| `input-rails` | LM74800, MOSFETs, fuse, both converters, their monitors | no blocker, no major; 3 minor, 1 note |
| `supply` | four TPS55288 and the way to the USB-C ports | no blocker, no major; 1 minor, notes |
| `power-cell` | twenty fuses, 22 monitors, "off with no firmware" | no blocker, no major; 3 minor, 2 notes |
| `controller` | three RP2354A, the probes, the debug sockets | no blocker, no major; 1 minor, notes |
| `io` | expanders, I2C, ADCs, multiplexers, contacts, LEDs, Qwiic | no blocker, no major; 2 minor (firmware), notes |
| `usb` | isolator, four hubs, eight data switches, the sockets, CC | no blocker, no major; 1 minor (firmware), 5 notes |
| `placed` | connectors and polarity from the placed pads, footprints, the order's files | no blocker, no major; 1 minor, notes |
| `layout` | loops, current paths, sense lines, USB pairs, barrier, planes | no blocker, no major; 1 minor, notes |

Each ran about 20 to 30 minutes and used about 310,000 tokens. One more helper was asked to fetch Analog Devices' evaluation board guide; the site did not answer.
