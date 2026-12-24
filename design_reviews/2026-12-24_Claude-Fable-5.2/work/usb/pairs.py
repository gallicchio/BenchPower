"""pairs.py : length, layers, widths and vias of every USB data net in the routed board (pcbnew; reads only)."""
import os, re, collections
import pcbnew
B = pcbnew.LoadBoard(os.path.expanduser("~/pcbs/BenchPower/hardware/BenchPower.kicad_pcb"))
want = re.compile(r"^(PC_D[PM]|H0_UP_D[PM]|H[SAC]_UP_D[PM]|HD\d_D[PM]|J\d_D[PM]|MCU_D[PM]|M_UD[PM]|PRB\d_D[PM]|P\d_UD[PM])$")
L = collections.defaultdict(lambda: collections.defaultdict(float)); V = collections.Counter(); W = collections.defaultdict(set)
for t in B.GetTracks():
    n = t.GetNetname()
    if not want.match(n): continue
    if t.GetClass() == "PCB_VIA": V[n] += 1
    else:
        L[n][B.GetLayerName(t.GetLayer())] += t.GetLength() / 1e6; W[n].add(round(t.GetWidth() / 1e6, 3))
names = sorted(set(L) | set(V))
pairs = sorted({re.sub(r"D?[PM]$", "", n) for n in names})
for p in pairs:
    a = [n for n in names if re.sub(r"D?[PM]$", "", n) == p]
    tot = {n: sum(L[n].values()) for n in a}
    print("%-8s" % p, "  ".join("%s %.2f mm (%s) vias %d w %s" % (n, tot[n], ", ".join("%s %.1f" % (k, v) for k, v in sorted(L[n].items())), V[n], sorted(W[n])) for n in a), "  diff %.2f mm" % (max(tot.values()) - min(tot.values())))
