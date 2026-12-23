// Places the small parts of one tile round the big ones that a person (or an agent) fixed, by simulated annealing.
//   g++ -O3 -march=native -o build/anneal gen/place/anneal.cpp ;  build/anneal < job > result
// Job (written by gen/place/solve.py): see read(). Millimetres, y down, a rotation turns counter-clockwise as KiCad's.
// Cost: nets as spanning trees of pad-to-pad gaps, springs (this pad beside that one), targets, overlap of courtyards.
#include <cstdio>
#include <cmath>
#include <vector>
#include <random>
#include <algorithm>
using namespace std;
struct Rect { double x0, y0, x1, y1; };
struct Pad { double x, y, w, h; int net; };
struct Part { bool fixed; Rect court; vector<Pad> pads; double x, y; int rot; bool keep; };      // keep: a keep-out, may overlap fixed parts
struct Spring { int a, pa, b, pb; double w; };
struct Target { int a, pa; double x, y, w; };
struct Net { double w; vector<pair<int,int>> pins; };
static vector<Part> P; static vector<Spring> S; static vector<Target> T; static vector<Net> N;
static vector<vector<int>> partS, partT, partN; static Rect R; static double overW;
static vector<Rect> CR; static vector<vector<Rect>> PR;
static Rect turn(const Rect& r, int k) {
    switch (k & 3) { case 0: return r; case 1: return {r.y0, -r.x1, r.y1, -r.x0}; case 2: return {-r.x1, -r.y1, -r.x0, -r.y0}; default: return {-r.y1, r.x0, -r.y0, r.x1}; }
}
static void place(int i) {
    Part& p = P[i]; Rect c = turn(p.court, p.rot);
    CR[i] = {c.x0 + p.x, c.y0 + p.y, c.x1 + p.x, c.y1 + p.y};
    for (size_t k = 0; k < p.pads.size(); k++) {
        const Pad& q = p.pads[k]; Rect r = turn({q.x - q.w / 2, q.y - q.h / 2, q.x + q.w / 2, q.y + q.h / 2}, p.rot);
        PR[i][k] = {r.x0 + p.x, r.y0 + p.y, r.x1 + p.x, r.y1 + p.y};
    }
}
static double gap(const Rect& a, const Rect& b) {
    double dx = max(0.0, max(a.x0 - b.x1, b.x0 - a.x1)), dy = max(0.0, max(a.y0 - b.y1, b.y0 - a.y1));
    double cx = fabs((a.x0 + a.x1 - b.x0 - b.x1) / 2), cy = fabs((a.y0 + a.y1 - b.y0 - b.y1) / 2);
    return sqrt(dx * dx + dy * dy) + 0.15 * (cx + cy);
}
static double over(const Rect& a, const Rect& b) {
    double w = min(a.x1, b.x1) - max(a.x0, b.x0), h = min(a.y1, b.y1) - max(a.y0, b.y0);
    if (w <= 1e-6 || h <= 1e-6) return 0;
    return w * h + 0.5 * min(w, h);
}
static double netCost(const Net& n) {
    int m = n.pins.size(); if (m < 2) return 0;
    static double d[256]; static bool in[256];
    for (int i = 0; i < m; i++) { d[i] = 1e9; in[i] = false; }
    int cur = 0; in[0] = true; double tot = 0;
    for (int k = 1; k < m; k++) {
        int best = -1;
        for (int i = 0; i < m; i++) if (!in[i]) {
            double g = gap(PR[n.pins[cur].first][n.pins[cur].second], PR[n.pins[i].first][n.pins[i].second]);
            if (g < d[i]) d[i] = g;
            if (best < 0 || d[i] < d[best]) best = i;
        }
        in[best] = true; tot += d[best]; cur = best;
    }
    return tot * n.w;
}
static double partCost(int i, int other = -1) {              // everything part i takes part in; nets shared with `other` are counted once
    double c = 0;
    const Rect& a = CR[i];
    c += overW * 3 * (max(0.0, R.x0 - a.x0) + max(0.0, R.y0 - a.y0) + max(0.0, a.x1 - R.x1) + max(0.0, a.y1 - R.y1));
    for (size_t j = 0; j < P.size(); j++) if ((int)j != i && (int)j != other) c += overW * over(a, CR[j]);
    for (int s : partS[i]) { const Spring& q = S[s]; if (other >= 0 && (q.a == other || q.b == other)) continue; c += q.w * gap(PR[q.a][q.pa], PR[q.b][q.pb]); }
    for (int t : partT[i]) { const Target& q = T[t]; const Rect& r = PR[i][q.pa]; c += q.w * hypot((r.x0 + r.x1) / 2 - q.x, (r.y0 + r.y1) / 2 - q.y); }
    for (int n : partN[i]) { if (other >= 0) { bool sh = false; for (auto& pp : N[n].pins) if (pp.first == other) { sh = true; break; } if (sh) continue; } c += netCost(N[n]); }
    return c;
}
static double pairCost(int i, int j) { return partCost(i) + partCost(j, i); }
int main() {
    int np, ns, nt, nn; unsigned seed; double iters;
    if (scanf("%lf %lf %lf %lf %u %lf", &R.x0, &R.y0, &R.x1, &R.y1, &seed, &iters) != 6) return 1;
    if (scanf("%d", &np) != 1) return 1;
    P.resize(np); CR.resize(np); PR.resize(np); partS.resize(np); partT.resize(np); partN.resize(np);
    for (auto& p : P) { int f, k; if (scanf("%d %lf %lf %lf %lf %lf %lf %d %d", &f, &p.court.x0, &p.court.y0, &p.court.x1, &p.court.y1, &p.x, &p.y, &p.rot, &k) != 9) return 1;
        p.fixed = f; p.pads.resize(k); for (auto& q : p.pads) if (scanf("%lf %lf %lf %lf %d", &q.x, &q.y, &q.w, &q.h, &q.net) != 5) return 1; }
    if (scanf("%d", &nn) != 1) return 1;
    N.resize(nn); for (auto& n : N) if (scanf("%lf", &n.w) != 1) return 1;
    if (scanf("%d", &ns) != 1) return 1;
    S.resize(ns); for (auto& s : S) if (scanf("%d %d %d %d %lf", &s.a, &s.pa, &s.b, &s.pb, &s.w) != 5) return 1;
    if (scanf("%d", &nt) != 1) return 1;
    T.resize(nt); for (auto& t : T) if (scanf("%d %d %lf %lf %lf", &t.a, &t.pa, &t.x, &t.y, &t.w) != 5) return 1;
    vector<int> mv;
    for (int i = 0; i < np; i++) { PR[i].resize(P[i].pads.size()); if (!P[i].fixed) mv.push_back(i);
        for (size_t k = 0; k < P[i].pads.size(); k++) if (P[i].pads[k].net >= 0) N[P[i].pads[k].net].pins.push_back({i, (int)k}); }
    for (int n = 0; n < nn; n++) { for (auto& q : N[n].pins) if (partN[q.first].empty() || partN[q.first].back() != n) partN[q.first].push_back(n); }
    for (int s = 0; s < ns; s++) { partS[S[s].a].push_back(s); if (S[s].b != S[s].a) partS[S[s].b].push_back(s); }
    for (int t = 0; t < nt; t++) partT[T[t].a].push_back(t);
    mt19937 g(seed); uniform_real_distribution<double> U(0, 1); normal_distribution<double> G(0, 1);
    for (int i : mv) if (P[i].x < -900) { P[i].x = R.x0 + U(g) * (R.x1 - R.x0); P[i].y = R.y0 + U(g) * (R.y1 - R.y0); P[i].rot = int(U(g) * 4); }
    for (int i = 0; i < np; i++) place(i);
    const double T0 = 12, T1 = 0.004, grid = 0.05; long M = (long)(iters * max<size_t>(1, mv.size()));
    auto snap = [&](double v) { return round(v / grid) * grid; };
    for (long it = 0; it < M && !mv.empty(); it++) {
        double f = (double)it / M, temp = T0 * pow(T1 / T0, f), range = max(0.1, 14 * pow(0.012, f)); overW = 0.6 * pow(100.0, min(1.0, f * 1.25));
        int i = mv[int(U(g) * mv.size())]; double u = U(g);
        if (u < 0.12 && mv.size() > 1) {                                      // two parts change places
            int j = mv[int(U(g) * mv.size())]; if (j == i) continue;
            double c0 = pairCost(i, j), xi = P[i].x, yi = P[i].y, xj = P[j].x, yj = P[j].y;
            P[i].x = xj; P[i].y = yj; P[j].x = xi; P[j].y = yi; place(i); place(j);
            double d = pairCost(i, j) - c0;
            if (d > 0 && U(g) >= exp(-d / temp)) { P[i].x = xi; P[i].y = yi; P[j].x = xj; P[j].y = yj; place(i); place(j); }
            continue;
        }
        double c0 = partCost(i), x = P[i].x, y = P[i].y; int r = P[i].rot;
        if (u < 0.30) P[i].rot = (r + 1 + int(U(g) * 3)) & 3;
        else if (u < 0.36 && !partS[i].empty()) {                             // jump beside what a spring holds it to
            const Spring& q = S[partS[i][int(U(g) * partS[i].size())]]; int o = q.a == i ? q.b : q.a, po = q.a == i ? q.pb : q.pa;
            const Rect& t = PR[o][po]; P[i].x = snap((t.x0 + t.x1) / 2 + G(g) * 2.5); P[i].y = snap((t.y0 + t.y1) / 2 + G(g) * 2.5); P[i].rot = int(U(g) * 4);
        } else { P[i].x = snap(x + G(g) * range); P[i].y = snap(y + G(g) * range); if (U(g) < 0.1) P[i].rot = int(U(g) * 4); }
        place(i);
        double d = partCost(i) - c0;
        if (d > 0 && U(g) >= exp(-d / temp)) { P[i].x = x; P[i].y = y; P[i].rot = r; place(i); }
    }
    double tot = 0, ov = 0, out = 0;
    for (auto& n : N) tot += netCost(n);
    for (auto& q : S) tot += q.w * gap(PR[q.a][q.pa], PR[q.b][q.pb]);
    for (auto& q : T) { const Rect& r = PR[q.a][q.pa]; tot += q.w * hypot((r.x0 + r.x1) / 2 - q.x, (r.y0 + r.y1) / 2 - q.y); }
    for (int i = 0; i < np; i++) for (int j = i + 1; j < np; j++) if (!(P[i].fixed && P[j].fixed)) ov += over(CR[i], CR[j]);
    for (int i : mv) { const Rect& a = CR[i]; out += max(0.0, R.x0 - a.x0) + max(0.0, R.y0 - a.y0) + max(0.0, a.x1 - R.x1) + max(0.0, a.y1 - R.y1); }
    printf("%.4f %.4f %.4f\n", tot, ov, out);
    for (auto& p : P) printf("%.3f %.3f %d\n", p.x, p.y, p.rot);
}
