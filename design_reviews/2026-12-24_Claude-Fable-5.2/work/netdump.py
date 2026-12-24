#!/usr/bin/env python3
"""netdump.py - KiCad's netlist (hardware/checks/netlist.net) as plain tables, read with no project code.

    python3 -B netdump.py parts              one line per kind of part: value, footprint, how many, the references
    python3 -B netdump.py part U3100         every pin of one part: number, the symbol's pin name, the net, and what else is on that net
    python3 -B netdump.py net  S1_VO         every pin on one net
    python3 -B netdump.py all  > file        every part, every pin (long)
"""
import collections, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
NET = os.path.join(HERE, "..", "..", "..", "hardware", "checks", "netlist.net")


def sexp(t):
    out, stack, i, n = [], [], 0, len(t)
    cur = out
    while i < n:
        c = t[i]
        if c == "(":
            new = []; cur.append(new); stack.append(cur); cur = new; i += 1
        elif c == ")":
            cur = stack.pop(); i += 1
        elif c == '"':
            j = i + 1; s = []
            while t[j] != '"':
                if t[j] == "\\": j += 1
                s.append(t[j]); j += 1
            cur.append("".join(s)); i = j + 1
        elif c.isspace():
            i += 1
        else:
            j = i
            while j < n and not t[j].isspace() and t[j] not in "()": j += 1
            cur.append(t[i:j]); i = j
    return out[0]


def load():
    d = sexp(open(NET, encoding="utf-8").read())
    get = lambda node, key: [x for x in node if isinstance(x, list) and x and x[0] == key]
    parts, nets, of = {}, collections.defaultdict(list), {}
    for c in get(get(d, "components")[0], "comp"):
        f = {x[0]: x[1] for x in c[1:] if isinstance(x, list) and len(x) > 1 and isinstance(x[1], str)}
        props = {x[1][1]: x[2][1] for x in get(c, "property") if len(x) > 2}
        parts[f["ref"]] = dict(value=f.get("value", ""), footprint=f.get("footprint", ""), lcsc=props.get("LCSC", ""), mpn=props.get("MPN", ""), dnp="dnp" in props, pins={})
    for nn in get(get(d, "nets")[0], "net"):
        name = [x[1] for x in nn if isinstance(x, list) and x[0] == "name"][0]
        for node in get(nn, "node"):
            f = {x[0]: x[1] for x in node[1:] if isinstance(x, list) and len(x) > 1}
            parts[f["ref"]]["pins"][f["pin"]] = (f.get("pinfunction", ""), name)
            nets[name].append((f["ref"], f["pin"], f.get("pinfunction", "")))
    return parts, nets


KEY = lambda r: (re.sub(r"\d", "", r), int(re.sub(r"\D", "", r) or 0))
PK = lambda p: (0, int(p)) if p.isdigit() else (1, p)


def show(parts, nets, ref, most=7):
    p = parts[ref]
    print("%s  %s  %s  %s %s" % (ref, p["value"], p["footprint"], p["lcsc"], p["mpn"]))
    for pin in sorted(p["pins"], key=PK):
        fn, net = p["pins"][pin]
        others = [("%s.%s" % (r, q)) + ("(%s)" % parts[r]["value"] if r[0] in "RCLDF" else "") for r, q, _ in sorted(nets[net], key=lambda x: KEY(x[0])) if (r, q) != (ref, pin)]
        print("  %-4s %-18s %-16s %s%s" % (pin, fn, net, " ".join(others[:most]), " ... %d more" % (len(others) - most) if len(others) > most else ""))


if __name__ == "__main__":
    parts, nets = load()
    a = sys.argv[1:] or ["parts"]
    if a[0] == "parts":
        kinds = collections.defaultdict(list)
        for r, p in parts.items(): kinds[(p["value"], p["footprint"], p["lcsc"], p["mpn"])].append(r)
        for (v, f, l, m), rs in sorted(kinds.items(), key=lambda k: KEY(k[1][0])):
            rs.sort(key=KEY); print("%-14s %-58s %-10s %-24s %3d  %s" % (v, f.split(":")[-1][:58], l, m[:24], len(rs), " ".join(rs[:6]) + (" ..." if len(rs) > 6 else "")))
        print(len(parts), "parts,", len(nets), "nets")
    elif a[0] == "part":
        for r in a[1:]: show(parts, nets, r, 12)
    elif a[0] == "net":
        for n in a[1:]: print(n, len(nets[n]), " ".join("%s.%s%s" % (r, q, "(%s)" % parts[r]["value"] if r[0] in "RCLDF" else "") for r, q, _ in sorted(nets[n], key=lambda x: KEY(x[0]))))
    elif a[0] == "all":
        for r in sorted(parts, key=KEY): show(parts, nets, r)
