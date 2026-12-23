#!/usr/bin/env python3
"""Fetch every data sheet the design rests on into datasheets/ (git ignores it: they are copyrighted), with a
pdftotext copy of each in datasheets/txt/ for searching.

    python3 tools/fetch_datasheets.py          fetch what is missing
    python3 tools/fetch_datasheets.py --list   print the table, fetch nothing

A source is a URL, or an LCSC code (fetched through JLCPCB's file endpoint, because LCSC's own links refuse scripts).
docs/DATASHEETS.md says what was read in each.  The method is GPiBridge's.
"""
import os, re, subprocess, sys, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "datasheets")
sys.path.insert(0, HERE)
UA = "kicad-release-tooling/1.0"
TI = "https://www.ti.com/lit/ds/symlink/%s.pdf"

SHEETS = [(n + ".pdf", TI % n, w) for n, w in [
    ("tps25947", "electronic fuse, 23 V, 0.5 to 6 A, reverse blocking"),
    ("tps55288", "I2C buck-boost, two external FETs"),
    ("tps55289", "I2C buck-boost, all FETs inside"),
    ("tps56a37", "10 A buck, 28 V"), ("tps56837", "8 A buck, 28 V"), ("tps548a28", "15 A buck, 16 V"),
    ("tps62933", "3 A buck, 30 V"), ("tps54202", "2 A buck, 28 V"),
    ("lm7480-q1", "ideal diode controller with load disconnect"),
    ("tps25982", "15 A electronic fuse"), ("tps2595", "4 A electronic fuse, no reverse blocking"),
    ("ina226", "current and voltage monitor, 36 V"), ("ina237", "current and voltage monitor, 85 V"),
    ("tca9539", "16-bit I2C expander with reset"), ("tca6416a", "16-bit I2C expander, two supplies, reset"),
    ("tca9535", "16-bit I2C expander"),
    ("ts5usbc402", "USB 2.0 cross switch, 20 V on the connector's side"),
    ("ts5usbc400", "USB 2.0 cross switch, 18 V on the connector's side"),
    ("tpd2s701-q1", "USB data-line protector, 7 V: turned down"),
    ("tpd2s703-q1", "USB data-line protector, 18 V: not enough stock"),
    ("ts3usb221", "USB 2.0 2:1 switch"), ("ts3usb221a", "USB 2.0 2:1 switch"),
    ("tpd4s480", "USB-C port protector, 48 V"), ("tpd6s300a", "USB-C port protector, 20 V"),
    ("ads131m08", "8-channel simultaneous 24-bit ADC"),
    ("tps2553", "limited switch for the Qwiic sockets"), ("sn74ahct1g125", "3.3 V to 5 V buffer"),
    ("sn74lv1t34", "buffer that reads 1.8 V levels"),
]] + [
    ("74hc4067.pdf", "C179326", "16-way analog switch"), ("ws2812b-2020.pdf", "C52917434", "RGB LED"),
    ("gaqy212gs.pdf", "C7435107", "photo-relay"), ("bsc014n04ls.pdf", "C2760081", "input MOSFET"),
    ("aon7544.pdf", "C315567", "supplies' MOSFET"), ("fxl1040.pdf", "C167230", "4.7 uH inductor"),
    ("mwsa1004s.pdf", "C408483", "3.3 uH inductor"), ("ds1095.pdf", "C19944603", "USB-A socket"),
    ("dc-005-5a.pdf", "C381116", "barrel jack"), ("kf2edgr.pdf", "C441204", "pluggable terminal"),
    ("xt60pw-m.pdf", "C98732", "input connector"), ("fuse-2410.pdf", "C49305069", "25 A fuse"),
    ("pesd24vf1bl.pdf", "C2443373", "ESD diode, 24 V"), ("srv05-4.pdf", "C7420376", "clamp array"),
    ("smf20a.pdf", "C353298", "20 V clamp"), ("ss34.pdf", "C8678", "3 A Schottky"), ("smbj24ca.pdf", "C908853", "input clamp"), ("smbj15a.pdf", "C188412", "12 V clamp"),
    ("usblc6-2.pdf", "C2827654", "ESD array at the PC's port"), ("bat54c.pdf", "C37704", "two Schottky diodes"), ("2n7002.pdf", "C8545", "small MOSFET"),
    ("fnr4020.pdf", "C167828", "4.7 uH inductor, 3.3 V"), ("aota-b201610.pdf", "C42411119", "RP2354A's 3.3 uH inductor"),
    ("abm8-272-t3.pdf", "C20625731", "12 MHz crystal"), ("x322524mmb4si.pdf", "C70583", "24 MHz crystal"),
    ("type-c-31-m-12.pdf", "C165948", "USB-C socket"), ("sh-3.pdf", "C160403", "JST SH, 3 pins"), ("ts-1088.pdf", "C720477", "button"),
    ("rvt-220u.pdf", "C72497", "220 uF"), ("rve-100u.pdf", "C2836437", "100 uF"), ("ncp15xh103.pdf", "C77131", "thermistor"),
    ("rlm12-10m.pdf", "C188070", "10 mohm shunt"), ("rlp25-5m.pdf", "C393074", "5 mohm shunt"), ("hojlr2512-1m.pdf", "C2903470", "1 mohm shunt"), ("hoylr1206-20m.pdf", "C5375397", "20 mohm shunt"),
    ("adum3165.pdf", "https://www.analog.com/media/en/technical-documentation/data-sheets/adum3165-adum3166.pdf",
     "480 Mbit/s USB isolator"),
    ("usb2517.pdf", "https://ww1.microchip.com/downloads/en/DeviceDoc/2517.pdf", "7-port USB 2.0 hub: turned down"),
    ("usb2514b.pdf", "https://ww1.microchip.com/downloads/aemDocuments/documents/OTH/ProductDocuments/DataSheets/00001692C.pdf",
     "4-port USB 2.0 hub"),
    ("rp2350-datasheet.pdf", "https://datasheets.raspberrypi.com/rp2350/rp2350-datasheet.pdf", "RP2354A"),
    ("hardware-design-with-rp2350.pdf", "https://datasheets.raspberrypi.com/rp2350/hardware-design-with-rp2350.pdf", "RP2350 minimal design"),
    ("pico-2-datasheet.pdf", "https://datasheets.raspberrypi.com/pico/pico-2-datasheet.pdf", "Pico 2"),
    ("debug-connector-specification.pdf", "https://datasheets.raspberrypi.com/debug/debug-connector-specification.pdf",
     "Raspberry Pi 3-pin debug connector, RP-003139-SP"),
]


def fetch_wget(url, path):
    """Analog Devices' server drops urllib's and curl's connections and answers plain wget (2026-12-23)."""
    r = subprocess.run(["wget", "-q", "-T", "90", "-t", "2", "-O", path + ".part", url], capture_output=True)
    ok = r.returncode == 0 and open(path + ".part", "rb").read(4) == b"%PDF"
    if ok:
        os.replace(path + ".part", path)
    elif os.path.exists(path + ".part"):
        os.remove(path + ".part")
    return None if ok else "wget gave no PDF: %s" % url[:70]


def fetch_urls(urls, path):
    err = "no URL"
    for u in urls:
        if "analog.com/" in u:
            err = fetch_wget(u, path)
            if err is None:
                return None
            continue
        try:
            req = urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=90) as r:
                data = r.read()
            if data[:4] == b"%PDF":
                open(path, "wb").write(data)
                return None
            err = "not a PDF: %s" % u[:70]
        except Exception as e:
            err = "%s: %s" % (u[:70], e)
    return err


def fetch_lcsc(code, path):
    import jlc_api
    part, _ = jlc_api.by_code(code, refresh=True)
    if part is None:
        return "not found at JLCPCB"
    urls = []
    if part.get("dataManualFileAccessIdUrl"):                                  # since December 2026: a link good for 30 minutes, so ask afresh
        urls.append(part["dataManualFileAccessIdUrl"])
    if part.get("dataManualFileAccessId"):
        urls.append("https://jlcpcb.com/api/file/downloadByFileSystemAccessId/%s" % part["dataManualFileAccessId"])
    if part.get("dataManualUrl"):
        urls.append(part["dataManualUrl"])
    return fetch_urls(urls, path)


def main():
    if "--list" in sys.argv:
        for name, src, what in SHEETS:
            print("%-38s %-12s %s" % (name, src if not src.startswith("http") else "url", what))
        return 0
    os.makedirs(os.path.join(OUT, "txt"), exist_ok=True)
    bad = 0
    for name, src, what in SHEETS:
        path = os.path.join(OUT, name)
        if not (os.path.exists(path) and os.path.getsize(path) > 5000):
            err = fetch_urls([src], path) if src.startswith("http") else fetch_lcsc(src, path)
            print("%-38s %s" % (name, "fetched" if err is None else "FAILED: " + err))
            bad += err is not None
        txt = os.path.join(OUT, "txt", re.sub(r"\.pdf$", ".txt", name))
        if os.path.exists(path) and not os.path.exists(txt):
            subprocess.run(["pdftotext", "-layout", path, txt], capture_output=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
