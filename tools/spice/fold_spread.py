"""How the sawtooth's middle and the triangle's reset step spread from unit to unit
(board 1, Fig. 9-3). No trimmer sets either.

The sawtooth's two ends come from the core (core.cir): its top is where Q10 leaves the
ramp, near 0 V, through the x2 amplifier's R24 / R4 / R25 (1 %); its end is where the
Schmitt trigger fires, set by R30 / R16 (1 %) and R17 (5 %). The comparator and Q2 act
at fixed voltages on the sawtooth, so its middle moves the rectangles' thresholds and the
triangle's fold together. Q2's own fold point also moves with R3 / R29 (1 %) and R14 (5 %)
(board1-shapers.lib).

Prints, for each part at its tolerance, the middle's shift and the step's, and the
coefficients VcoParams::drawShaperOffsets uses (VcoCore.h): the shift of the normalised
ramp position per unit of relative deviation.

Run from tools/spice: python3 fold_spread.py
"""
import math, os, re, subprocess, tempfile

SHAPERS = open("board1-shapers.lib").read()
CORE = open("core.cir").read()


def ngspice(files, net):
    with tempfile.TemporaryDirectory(dir=".") as d:
        for name, text in files.items():
            open(os.path.join(d, name), "w").write(text)
        open(os.path.join(d, "b.cir"), "w").write(net)
        return subprocess.run(["ngspice", "-b", "b.cir"], capture_output=True, text=True, cwd=d).stdout


def saw_ends(**parts):
    net = CORE
    for k, v in parts.items():
        net = re.sub(rf"(\.param iexpo=.*?\b{k}=)\S+", rf"\g<1>{v}", net)
    out = ngspice({"models.lib": open("models.lib").read(), "board1-core.lib": open("board1-core.lib").read()}, net)
    g = lambda k: float(re.search(rf"^{k}\s*=\s*([-0-9.eE+]+)", out, re.M).group(1))
    return g("shi"), g("slo")


def step(hi, lo, **parts):
    """Triangle at the ramp's start minus at its end (V)."""
    lib = SHAPERS
    for k, v in parts.items():
        lib = re.sub(rf"^({k} \S+ \S+ )\S+", rf"\g<1>{v}", lib, flags=re.M)
    net = f"""fold spread
.include models.lib
.include s.lib
.options temp=25 tnom=25
vp vp 0 10
vn vn 0 -10
vsaw saw 0 0
vwid width 0 0
x1 saw width sawo tri rect vp vn shapers
.control
alter vsaw dc = {hi}
op
print v(tri)
alter vsaw dc = {lo}
op
print v(tri)
.endc
.end
"""
    out = ngspice({"models.lib": open("models.lib").read(), "s.lib": lib}, net)
    a, b = [float(x) for x in re.findall(r"^v\(tri\) = ([-0-9.eE+]+)", out, re.M)]
    return a - b


hi0, lo0 = saw_ends()
half = (hi0 - lo0) / 2
s0 = step(hi0, lo0)
print(f"sawtooth {hi0:+.4f} to {lo0:+.4f} V, middle {(hi0 + lo0) / 2:+.4f} V; step {s0 * 1000:+.1f} mV")
var_mid = var_step = 0.0
core = [("R24 10.7K", "r24", 10.7e3, 0.01), ("R4 33.2K", "r4", 33.2e3, 0.01), ("R25 15K", "r25", 15e3, 0.01),
        ("R30 10.7K", "r30", 10.7e3, 0.01), ("R16 33.2K", "r16", 33.2e3, 0.01), ("R17 10K", "r17", 10e3, 0.05)]
for name, key, value, tol in core:
    (hp, lp), (hm, lm) = saw_ends(**{key: value * (1 + tol)}), saw_ends(**{key: value * (1 - tol)})
    mid = ((hp + lp) - (hm + lm)) / 4                  # V for +tol
    st = (step(hp, lp) - step(hm, lm)) / 2
    var_mid += (mid / 2) ** 2                         # the model's draws: sigma = tol / 2
    var_step += (st / 2) ** 2
    print(f"{name:10s} {tol * 100:.0f} %: middle {mid * 1000:+6.1f} mV, step {st * 1000:+6.1f} mV; "
          f"shift {mid / tol / half:+.3f} per unit")
shaper = [("R3 10.7K", "r3", 10.7e3, 0.01), ("R29 10K", "r29", 10e3, 0.01), ("R14 150K", "r14", 150e3, 0.05)]
per_fold = None
for name, key, value, tol in shaper:
    st = (step(hi0, lo0, **{key: value * (1 + tol)}) - step(hi0, lo0, **{key: value * (1 - tol)})) / 2
    var_step += (st / 2) ** 2
    # the step moves 1.8 V a volt of the fold's place on the sawtooth (the middle's shifts above)
    print(f"{name:10s} {tol * 100:.0f} %: step {st * 1000:+6.1f} mV; fold {st / 1.8 / tol / half:+.3f} per unit")
print(f"sigma: middle {math.sqrt(var_mid) * 1000:.1f} mV, step {math.sqrt(var_step) * 1000:.1f} mV")
