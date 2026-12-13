"""The triangle's shape for VcoCore (board 1, Fig. 9-3), and how uncertain its fold is.

1. Fits VcoCore's triangle to ngspice's transfer (triangle.dat, written by shapers.cir):
   triPeak (2 (sqrt(u^2 + e^2) - e) / peak - 1 + slopeAsym u) + centre, with u = r - foldAt
   and r the normalised ramp (-1 at the sawtooth's top, +1 at its end; VcoCore's x). With
   slopeAsym at 0, the fit leaves 11 mV rms; Q2's two slopes differ (saturated, then
   inverting) and with slopeAsym it leaves 4 mV.
2. The reset step (the triangle at the ramp's start minus at its end) against what the
   generic cards and the temperature leave open: Q5's card moves the sawtooth's middle
   (core.cir), Q2's moves its fold, the temperature both.

VcoCore takes triPeak, foldRound and slopeAsym from 1; it takes foldAt from a Model D's
recording, as 2 shows that ngspice cannot set it.

Run from tools/spice: python3 triangle_fit.py (numpy and scipy, e.g. the venv of
tools/compare).
"""
import os, re, subprocess, tempfile

import numpy as np
from scipy.optimize import least_squares

MODELS = open("models.lib").read()


def ngspice(files, net):
    with tempfile.TemporaryDirectory(dir=".") as d:
        for name, text in files.items():
            open(os.path.join(d, name), "w").write(text)
        open(os.path.join(d, "b.cir"), "w").write(net)
        out = subprocess.run(["ngspice", "-b", "b.cir"], capture_output=True, text=True, cwd=d).stdout
        dat = os.path.join(d, "t.dat")
        return out, (np.loadtxt(dat) if os.path.exists(dat) else None)


def card(name, extra):
    if not extra:
        return MODELS
    return re.sub(rf"(\.model {name} (?:NPN|PNP) \([^\n]*)", lambda m: m.group(1) + " " + extra, MODELS)


def saw_ends(q5="", temp=25):
    net = open("core.cir").read().replace("temp=25 tnom=25", f"temp={temp} tnom=25")
    out, _ = ngspice({"models.lib": card("Q2N4402", q5), "board1-core.lib": open("board1-core.lib").read()}, net)
    g = lambda k: float(re.search(rf"^{k}\s*=\s*([-0-9.eE+]+)", out, re.M).group(1))
    return g("shi"), g("slo")


def transfer(hi, lo, q2="", temp=25):
    net = f"""triangle
.include models.lib
.include s.lib
.options temp={temp} tnom=25
vp vp 0 10
vn vn 0 -10
vsaw saw 0 0
vwid width 0 0
x1 saw width sawo tri rect vp vn shapers
.control
dc vsaw {hi} {lo} -0.002
wrdata t.dat v(tri)
.endc
.end
"""
    _, d = ngspice({"models.lib": card("Q2N3392", q2), "s.lib": open("board1-shapers.lib").read()}, net)
    return d[:, 0], d[:, 1]


def model(q, r):
    a, e, fold, k, c = q
    peak = np.sqrt(1 + e * e) - e
    u = r - fold
    return a * (2 * (np.sqrt(u * u + e * e) - e) / peak - 1 + k * u) + c


def fit(saw, tri, hi, lo, asym=True):
    r = -(saw - (hi + lo) / 2) / ((hi - lo) / 2)
    f = lambda q: model([q[0], q[1], q[2], q[3] if asym else 0.0, q[4]], r) - tri
    q = least_squares(f, [1.78, 0.02, -0.03, 0.0, -0.18], bounds=([0, 1e-4, -0.2, -0.2, -1], [3, 0.2, 0.2, 0.2, 1])).x
    if not asym:
        q[3] = 0.0
    res = f(q)
    return q, np.sqrt(np.mean(res ** 2)), np.max(np.abs(res))


hi0, lo0 = saw_ends()
saw, tri = transfer(hi0, lo0)
print(f"sawtooth {hi0:+.3f} to {lo0:+.3f} V")
for asym in (False, True):
    q, rms, mx = fit(saw, tri, hi0, lo0, asym)
    print(f"triPeak {q[0]:.4f} foldRound {q[1]:.4f} foldAt {q[2]:+.4f} slopeAsym {q[3]:+.4f} centre {q[4]:+.4f}: "
          f"{rms * 1000:.1f} mV rms, {mx * 1000:.0f} mV at most")

print("reset step (the ramp's start minus its end):")
cases = [("nominal, 25 C", {}, {})] + [(f"{t} C", dict(temp=t), dict(temp=t)) for t in (35, 45)] + [
    ("Q5 IS x3", dict(q5="IS=3e-14"), {}), ("Q5 IS / 3", dict(q5="IS=3.3e-15"), {}),
    ("Q2 IS x3", {}, dict(q2="IS=3e-14")), ("Q2 IS / 3", {}, dict(q2="IS=3.3e-15")),
    ("Q2 BR 1", {}, dict(q2="BR=1")), ("Q2 BR 10", {}, dict(q2="BR=10"))]
for name, core_kw, shaper_kw in cases:
    hi, lo = saw_ends(**core_kw)
    s, v = transfer(hi, lo, **shaper_kw)
    q, _, _ = fit(s, v, hi, lo)
    print(f"  {name:14s} {(v[0] - v[-1]) * 1000:+5.0f} mV; sawtooth's middle {(hi + lo) / 2:+.3f} V, "
          f"foldAt {q[2]:+.4f}, slopeAsym {q[3]:+.4f}")
