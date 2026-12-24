#!/usr/bin/env python3
"""Index existing datasheet text by PDF page; never modifies datasheet files."""
import os, re
D = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../project/datasheets"))
names = """xt60pw-m dc-005-5a kf2edgr type-c-31-m-12 ds1095 sh-3 debug-connector-specification gaqy212gs aon7544 bsc014n04ls 2n7002 rve-100u rvt-220u ss34 smbj15a smbj24ca smf20a pesd24vf1bl bat54c srv05-4 usblc6-2 ws2812b-2020 adum3165 ina226 lm7480-q1 tps56a37 tps62933 tps2553 tps25947 tps55288 ts5usbc402 usb2514b sn74ahct1g125 sn74lv1t34 tca6416a tca9539 74hc4067 ads131m08 rp2350-datasheet hardware-design-with-rp2350 hojlr2512-1m hoylr1206-20m rlp25-5m rlm12-10m""".split()
rx = re.compile(r"pin\s*(?:1|one|config|assign|description)|recommended.{0,30}(?:land|layout|pcb|pattern)|package outline|land pattern|solder|footprint|mechanical|dimension|polarity|marking|terminal|layout|thermal|exposed|top view|bottom view", re.I)
out = []
for name in names:
    path = os.path.join(D, "txt", name + ".txt")
    if not os.path.exists(path):
        out.append(f"===== {name}: TEXT MISSING =====")
        continue
    pages = open(path, errors="replace").read().split("\f")
    out.append(f"===== {name}.pdf: {len(pages)} text page(s) =====")
    for n, page in enumerate(pages, 1):
        lines = page.splitlines()
        hits = [(i, line.strip()) for i, line in enumerate(lines) if rx.search(line)]
        if hits:
            out.append(f"--- PDF page {n} ---")
            for i, line in hits[:18]:
                out.append(f"{i+1}: {line}")
            if len(hits) > 18: out.append(f"... {len(hits)-18} more matching lines")
open(os.path.join(os.path.dirname(__file__), "datasheet_index.log"), "w").write("\n".join(out) + "\n")
print(f"Wrote {len(out)} index lines for {len(names)} documents")
