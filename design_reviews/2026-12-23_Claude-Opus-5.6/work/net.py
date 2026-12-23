"""The netlist as KiCad exported it (hardware/checks/netlist.net), read without any of the project's code.
    python3 net.py NETLIST types            one of each kind of part: pin, pin name, net
    python3 net.py NETLIST part U300 ...    those parts
    python3 net.py NETLIST net 3V3 ...      who is on a net
"""
import collections, re, sys


def sexp(s):
    out, stack = [], []
    cur = out
    for t in re.finditer(r'\(|\)|"((?:[^"\\]|\\.)*)"|[^\s()"]+', s):
        a = t.group(0)
        if a == "(":
            n = []; cur.append(n); stack.append(cur); cur = n
        elif a == ")":
            cur = stack.pop()
        else:
            cur.append(t.group(1) if t.group(1) is not None else a)
    return out[0]


def load(path):
    d = sexp(open(path, encoding="utf-8").read())
    get = lambda e, k: next((x for x in e if isinstance(x, list) and x[0] == k), None)
    parts, nets = {}, {}
    for c in get(d, "components")[1:]:
        f = {x[1][1]: (x[2] if len(x) > 2 else "") for x in (get(c, "fields") or [0])[1:] if isinstance(x, list)}
        parts[get(c, "ref")[1]] = {"value": get(c, "value")[1], "foot": (get(c, "footprint") or [0, ""])[1], "pins": {}, "fields": f}
    for n in get(d, "nets")[1:]:
        name = get(n, "name")[1].lstrip("/")
        for x in n:
            if isinstance(x, list) and x[0] == "node":
                r, p = get(x, "ref")[1], get(x, "pin")[1]
                parts[r]["pins"][p] = (name, (get(x, "pinfunction") or [0, ""])[1]); nets.setdefault(name, []).append((r, p))
    return parts, nets


def key(p):
    return [int(x) if x.isdigit() else x for x in re.findall(r"\d+|\D+", p)] and (0, int(p), "") if p.isdigit() else (1, 0, p)


if __name__ == "__main__":
    P, N = load(sys.argv[1])
    if sys.argv[2] == "types":
        k = collections.OrderedDict()
        for r in sorted(P, key=lambda r: (re.sub(r"\d", "", r), int(re.sub(r"\D", "", r) or 0))):
            k.setdefault((P[r]["value"], P[r]["foot"]), []).append(r)
        for (v, f), rs in k.items():
            print("%3d %-22s %-58s %s" % (len(rs), v, f.split(":")[-1][:58], " ".join(rs[:6]) + (" ..." if len(rs) > 6 else "")))
    elif sys.argv[2] == "part":
        for r in sys.argv[3:]:
            print("%s %s %s" % (r, P[r]["value"], P[r]["foot"]))
            for p in sorted(P[r]["pins"], key=key):
                n, f = P[r]["pins"][p]
                o = [q + "." + s for q, s in N[n] if q != r]
                print("   %-4s %-14s %-22s %s" % (p, f, n, (" ".join(sorted(o)[:7]) + (" ... %d" % len(o) if len(o) > 7 else ""))))
    else:
        for n in sys.argv[3:]:
            print("%s (%d): %s" % (n, len(N[n]), " ".join("%s.%s[%s]" % (r, p, P[r]["value"]) for r, p in N[n])))
