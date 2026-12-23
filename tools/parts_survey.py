#!/usr/bin/env python3
"""Stock, free-to-order count and price of every candidate part, from JLCPCB's parts search.

    python3 tools/parts_survey.py [--refresh] [WORD ...]     (WORD: only the groups whose name contains it)

"free" is canPresaleNumber: the stock less what other orders hold (the guide's rule "in stock is not free to order").
Rows with no stock and the C99 catalogue placeholders are left out.  Read every row before believing it: a
part-number search also returns other makers' parts under the same name.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jlc_api

QTY = 10
CANDIDATES = {
    "usb isolator": ["ADUM3165", "ADUM3166", "ADUM4165", "ISOUSB211", "CH318"],
    "hub": ["USB2517", "USB2514B", "CH338F", "CH334", "FE2.1", "USB2513B", "TUSB4041"],
    "usb data switch with OVP": ["TS5USBC400", "TS5USBC402", "TS5USBC410", "TS5USBC412", "TS3USB221", "FSUSB42",
                                 "TPD2S701", "TPD2S703", "TPD3S714", "TPD3S716", "TPD4S480", "TPD4S311", "TPD6S300", "NCP362"],
    "efuse": ["TPS259470", "TPS259472", "TPS259474", "TPS25940", "TPS25982", "TPS26600", "TPS26630", "TPS16630", "TPS25947", "TPS2595"],
    "monitor": ["INA226", "INA228", "INA238", "INA237", "INA3221", "INA219", "INA740"],
    "buck-boost": ["TPS55288", "TPS55289", "TPS552882", "SC8701", "SC8721", "SW3518", "IP6557", "LM5176", "LM51770"],
    "5 V converter": ["TPS56C215", "TPS56A37", "TPS568230", "TPS56837", "TPS548A28", "TPS56121", "TPS54A24", "LM61495", "LMQ61460", "SY8368", "MP8759", "TPS51386"],
    "3.3 V converter": ["TPS62933", "TPS563201", "TPS54202", "AP63203", "LMR51430", "TPS54308"],
    "ideal diode": ["LM74800", "LM74810", "LM74700", "LTC4365", "LM5050"],
    "expander": ["TCA9539", "PCA9539", "TCA6416", "PCA9555", "TCA9535", "TCA9548A", "PCAL6416"],
    "adc": ["ADS131M08", "ADS7128", "ADS7138", "TLA2528", "MCP3564", "ADS131M04"],
    "photorelay": ["CPC1017N", "AQY212", "TLP172", "G3VM-61", "TLP175", "ASSR-1218"],
    "mcu": ["RP2354A", "RP2354B", "RP2350A", "RP2040"],
}

def main():
    refresh = "--refresh" in sys.argv
    words = [a.lower() for a in sys.argv[1:] if not a.startswith("-")]
    for grp, keys in CANDIDATES.items():
        if words and not any(w in grp for w in words):
            continue
        print("\n## %s" % grp)
        for k in keys:
            rows, ts = jlc_api.search(k, page_size=30, refresh=refresh)
            rows = [r for r in rows if (r.get("stockCount") or 0) > 0 and not (len(r["componentCode"]) >= 11)]
            rows.sort(key=lambda r: -(r.get("stockCount") or 0))
            if not rows:
                print("  %-12s no stocked row (%s)" % (k, ts[:16]))
            for r in rows[:5]:
                print("  %-12s %-10s %-22s %-18s st %-6d free %-6s $%-7.3f %s" % (
                    k, r["componentCode"], (r.get("componentModelEn") or "")[:22], (r.get("componentSpecificationEn") or "")[:18],
                    r.get("stockCount") or 0, r.get("canPresaleNumber"), jlc_api.unit_price(r, QTY), (r.get("describe") or "")[:90]))

if __name__ == "__main__":
    main()
