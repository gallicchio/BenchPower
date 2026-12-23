# The router, and what a trial of it showed

[`route.py`](route.py) runs [KiCadRoutingTools](https://github.com/drandyhaas/KiCadRoutingTools) at commit
`f7229e75937d1766efbed9c953fa14646d5a836f` (2026-12-23), cloned into `build/kct` with its own virtual environment. Its result is kept in
`gen/routes.json`, so a build needs no router.

**To set it up again:**

```
git clone https://github.com/drandyhaas/KiCadRoutingTools build/kct && cd build/kct && git checkout f7229e7
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && python3 build_router.py     # needs Rust
```

## What this board needed (2026-12-23)

- **Order, in stages** (`STAGES` in `route.py`): the USB pairs; every net whose pads lie within 8 mm (a crystal, a strap, a regulator's coil: they have
  no room for a detour); the I2C buses; the supply rails' stragglers; everything else. Each reversal was tried and cost something: rails last, and
  20 mm ways to a 3.3 V pin over another supply's plane were closed; rails before the buses, and they wrapped round a monitor's two bus pins.
- **It never moves a net that owns a zone,** so a rail once laid stays. Signals it does move, with `--rip-existing-nets "*"`, if they are not locked:
  `route.py` hands it the earlier signal stages unlocked, and the stage's answer then holds their copper too (`"replaces"` in `routes.json`).
- **It takes a pour for ground it may cross,** since the fill flows round a track. It cut four switching nodes from their coils and a 5 A lane in two.
  `guards()` in `gen/copper.py` gives it one-layer keep-outs (no tracks, vias allowed) over necks, loops and lanes; `check_board.py` looks afterwards.
  Where a pour narrows into a pin, one via is as wide as the neck: there vias are barred too (`NECKS`). A cut pour does not show as an open net: the
  router patches it with a track of its own, 0.15 mm wide, so look for its tracks in nets that own pours.
- **Repair instead of routing again.** The last stage took 20 minutes and left one net open and two pours cut. `route.py mend NET ...` lifts the nets
  that cross a guard and the ones named, and lays only those, everything else free to move: 5 minutes.
- **Which nets to name:** `python3 tools/lane_cuts.py` gives each place where a pour is cut and the nets whose vias and tracks stand there. A lane is most often
  closed by a row of vias, each of which was allowed: bar vias at that place (`PINCH` in `gen/copper.py`) and mend.
- **The router may lead a sense line all round a converter** and part the ground of its input loop: `check_board.py` (loops) says so. Bar the way between the chip's ground pad and its
  input capacitors.
- **Sense pins are nets of their own to the router** (`SUP1_SENSE`, only on its board): it once started a supply's track at the current monitor's pin, and the load's current passed the sense line.
- **Two vias side by side at a fine-pitch part close the pin between them** (0.4 mm pitch): plan that pin's way out (`debug_ways_out`).
- **`--escalation board`.** By default it goes below the size asked for, down to the fab's limit (0.089 mm tracks), and past the board's own rules.
- **`--max-iterations 3000000`.** At the default of 200,000 it gives up on a 20 mm way on a 0.05 mm grid: 21 rail connections failed that
  all succeed with the larger limit, in 85 s for the stage.
- **`KICAD_PYTHON`** must name a Python that has `pcbnew`: the router then refills the zones exactly and does not cut a pour in two.
  Without it, it guesses.
- **Its own clearance flags win over the board's rules file** only where they are stricter: a `.kicad_dru` beside the board is read, and a
  rule meant for one area can apply everywhere. `route.py` gives it a board without that file and draws keep-outs instead.
- **Keep-outs, not net exclusions,** hold it away from the isolation gap.
- **Everything planned is locked;** what it adds is what is not locked in its answer.
