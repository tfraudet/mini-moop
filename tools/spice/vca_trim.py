"""Trims 1ST and 2ND VCA BAL on the drawn VCA (board4-vca.lib) as Folkman's manual does it
(VII, "VCA Balance"): 2ND for no output with the contour at rest, then 1ST for no step
when the contour opens. Prints the trimmer positions (0..1) and the operating points.

Run from tools/spice: python3 vca_trim.py
"""
import os, re, subprocess, tempfile

def op(t1, t2, cont):
    net = f"""trim
.include models.lib
.include board4-vca.lib
.options temp=25 tnom=25 reltol=1e-6 abstol=1e-14 vntol=1e-9
vp vp 0 10
vn vn 0 -10
vin in 0 0
vcont cont 0 {cont}
vl lsrc 0 10
r56 lsrc loud 33k
va a440 0 0
x1 in cont loud a440 out vp vn vca params: r40=10k t1={t1} t2={t2}
c2 out o2 10u
r75 o2 jack 1k
r20 jack 0 5k
.control
op
print v(x1.c16)-v(x1.c15) v(x1.c14)-v(x1.c13) @q.x1.q12[ic] @q.x1.q17[ic] v(out)
.endc
.end
"""
    with tempfile.NamedTemporaryFile("w", suffix=".cir", dir=".", delete=False) as f:
        f.write(net)
    try:
        out = subprocess.run(["ngspice", "-b", f.name], capture_output=True, text=True).stdout
    finally:
        os.unlink(f.name)
    return [float(x) for x in re.findall(r"=\s*([-0-9.eE+]+)", out)[-5:]]

def null(f, a=0.0, b=1.0):
    fa, fb = f(a), f(b)
    if (fa > 0) == (fb > 0):
        return None  # no sign change: already balanced at either end, or out of reach
    for _ in range(40):
        m = 0.5 * (a + b)
        fm = f(m)
        if (fm > 0) == (fa > 0):
            a, fa = m, fm
        else:
            b = m
    return 0.5 * (a + b)

# 2ND: with the first VCA closed (contour at rest), the output pair's bases equal
t2 = null(lambda t: op(0.5, t, -0.5)[1]) or 0.5
# 1ST: no step between rest and a 5 V contour, the first pair's collectors equal
t1 = null(lambda t: op(t, t2, 5.0)[0])
print(f"1ST VCA BAL t1 = {t1:.4f}, 2ND VCA BAL t2 = {t2:.4f}")
for name, cont in (("rest", -0.5), ("5 V", 5.0)):
    v2, v3, i12, i17, vout = op(t1, t2, cont)
    print(f"  contour {name}: v2 {v2:+.2e} V, v3 {v3:+.2e} V, Q12 {-i12*1e3:.3f} mA, Q17 {-i17*1e3:.3f} mA, out {vout:.4f} V")
