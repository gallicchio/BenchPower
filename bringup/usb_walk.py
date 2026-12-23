#!/usr/bin/env python3
"""Which of BenchPower's USB ports a device appears at, and how fast, as Linux sees it:  python3 bringup/usb_walk.py [seconds]

Move a flash drive from port to port (every port on: `:PORT 1 ON; ...`); each port is ticked off when a device comes up there at 480 Mbit/s. If
the drive is mounted, its largest file is read, up to 64 MB, past the PC's own cache. Reads /sys only, switches nothing, needs no root.
The unit is found by its controller, which hangs on port 4 of the first hub; the second hub on port 2 has USB1 to USB4, the one on port 3 USB5 to USB8.
"""
import glob, mmap, os, re, sys, time
WHERE = dict([("2.%d" % n, "USB%d" % n) for n in range(1, 5)] + [("3.%d" % n, "USB%d" % (n + 4)) for n in range(1, 5)] + [("1.1", "probe 1"), ("1.2", "probe 2")])
read = lambda *p: open(os.path.join(*p)).read().strip() if os.path.exists(os.path.join(*p)) else ""          # noqa: E731


def base(devices="/sys/bus/usb/devices"):
    for d in glob.glob(devices + "/*"):
        if read(d, "manufacturer") == "Gallicchio" and read(d, "product").startswith("BenchPower") and d.endswith(".4"):
            return d[:-2]
    sys.exit("no BenchPower controller on USB")


def there(b):
    """port -> (device's directory, Mbit/s, name)."""
    return {name: (b + "." + p, read(b + "." + p, "speed"), (read(b + "." + p, "manufacturer") + " " + read(b + "." + p, "product")).strip()) for p, name in WHERE.items() if os.path.isdir(b + "." + p)}


def speed_of_reading(d):
    """MB/s from the largest file of the drive at this port, or None if it is not mounted."""
    for block in glob.glob(d + "/**/block/sd*", recursive=True):
        for line in open("/proc/mounts"):
            dev, at = line.split()[:2]
            if re.match("/dev/%s\\d*$" % os.path.basename(block), dev):
                files = [os.path.join(p, f) for p, _, fs in os.walk(at.replace("\\040", " ")) for f in fs]
                big = max((f for f in files if os.path.isfile(f)), key=os.path.getsize, default=None)
                if big and os.path.getsize(big) > 1 << 20:
                    fd, buf, n, t = os.open(big, os.O_RDONLY | os.O_DIRECT), mmap.mmap(-1, 1 << 20), 0, time.monotonic()
                    while n < 64 << 20 and (k := os.readv(fd, [buf])):
                        n += k
                    os.close(fd)
                    return n / 1e6 / (time.monotonic() - t)
    return None


def main():
    b, seen, had = base(), {}, {}
    end = time.monotonic() + float(sys.argv[1] if len(sys.argv) > 1 else 900)
    want = {"USB%d" % n for n in range(1, 9)}
    print("the unit is at %s; put the drive into USB1" % os.path.basename(b))
    while time.monotonic() < end and want - set(k for k, v in seen.items() if v == "480"):
        now = there(b)
        for name in now.keys() - had.keys():
            time.sleep(2)                                                      # for the drive to be mounted
            d, mbit, what = now[name]
            seen[name] = max(mbit, seen.get(name, "0"), key=float)
            mb = speed_of_reading(d)
            print("%-8s %4s Mbit/s  %s%s%s" % (name, mbit, what, "" if mb is None else ", %.0f MB/s read" % mb, "" if mbit == "480" else "   <- NOT 480"))
        had = now
        time.sleep(0.2)
    left = sorted(want - {k for k, v in seen.items() if v == "480"})
    print("at 480 Mbit/s: all eight" if not left else "not yet seen at 480 Mbit/s: " + " ".join(left))
    return bool(left)


if __name__ == "__main__":
    sys.exit(main())
