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

- **Order:** the USB pairs first, then the supply rails' stragglers, then everything else. With the rails last, 20 mm ways to a 3.3 V pin
  that stands over another supply's plane were already closed.
- **`--max-iterations 3000000`.** At the default of 200,000 it gives up on a 20 mm way on a 0.05 mm grid: 21 rail connections failed that
  all succeed with the larger limit, in 85 s for the stage.
- **`KICAD_PYTHON`** must name a Python that has `pcbnew`: the router then refills the zones exactly and does not cut a pour in two.
  Without it, it guesses.
- **Its own clearance flags win over the board's rules file** only where they are stricter: a `.kicad_dru` beside the board is read, and a
  rule meant for one area can apply everywhere. `route.py` gives it a board without that file and draws keep-outs instead.
- **Keep-outs, not net exclusions,** hold it away from the isolation gap.
- **Everything planned is locked;** what it adds is what is not locked in its answer.
