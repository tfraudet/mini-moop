"""What 2ND VCA BAL leaves (board 4, circuit 7, Fig. 9-11): the output pair off balance.

Q21's tail is constant, so a mistrim of 2ND VCA BAL (R12 100) leaves no step when the
contour opens; it only moves the output pair's bases apart, and the output then clips
unevenly. Prints, with 1ST VCA BAL trimmed (vca_trim.py) and 2ND off its trimmed 0.5:
the offset on v3 (Q14's collector less Q13's) per ohm of the loads' difference, and the
H2 / H3 of a 220 Hz sine of 1.33 V from the filter at a 5.22 V contour, near the output's
clipping. Vca.h (balance2) takes the first; tests/test_vca.cpp checks the second.

Run from tools/spice: python3 vca_balance2.py (numpy, e.g. the venv of tools/compare).
"""
import os, re, subprocess, tempfile

import numpy as np

LIB = open("board4-vca.lib").read()
MODELS = open("models.lib").read()
T1 = 0.5432  # 1ST VCA BAL trimmed (vca_trim.py)


def ngspice(net):
    with tempfile.TemporaryDirectory(dir=".") as d:
        for name, text in (("models.lib", MODELS), ("board4-vca.lib", LIB), ("v.cir", net)):
            open(os.path.join(d, name), "w").write(text)
        out = subprocess.run(["ngspice", "-b", "v.cir"], capture_output=True, text=True, cwd=d).stdout
        dat = os.path.join(d, "o.dat")
        return out, (np.loadtxt(dat) if os.path.exists(dat) else None)


def bench(t2, source, control):
    return f"""vca balance
.include models.lib
.include board4-vca.lib
.options temp=25 tnom=25 reltol=1e-5
vp vp 0 10
vn vn 0 -10
vin in 0 {source}
vcont cont 0 5.22
vl lsrc 0 10
r56 lsrc loud 33k
va a440 0 0
x1 in cont loud a440 out vp vn vca params: r40=10k t1={T1} t2={t2}
.control
{control}
.endc
.end
"""


def v3(t2):
    out, _ = ngspice(bench(t2, "0", "op\nprint v(x1.c14)-v(x1.c13)"))
    return float(re.findall(r"=\s*([-0-9.eE+]+)", out)[-1])


def harmonics(t2, amplitude=1.33, f0=220.0):
    _, d = ngspice(bench(t2, f"dc 0 sin(0 {amplitude} {f0})",
                         "tran 2u 0.3 0.1\nlinearize v(out)\nwrdata o.dat v(out)"))
    t, y = d[:, 0], d[:, 1]
    sel = t >= t[-1] - 44 / f0
    t, y = t[sel], y[sel] - y[sel].mean()
    h = [abs(np.sum(y * np.exp(-2j * np.pi * k * f0 * t))) for k in (1, 2, 3)]
    return 20 * np.log10(h[1] / h[0]), 20 * np.log10(h[2] / h[0])


base = v3(0.5)
print("2ND VCA BAL   loads' difference   v3 offset      mV per ohm   H2 dB    H3 dB")
for t2 in (0.5, 0.47, 0.45, 0.42, 0.40, 0.55, 0.58, 0.60):
    diff = 200 * t2 - 100
    dv = (v3(t2) - base) * 1000
    h2, h3 = harmonics(t2)
    per = f"{dv / diff:+.4f}" if diff else "      "
    print(f"  {t2:.2f}        {diff:+5.0f} ohm          {dv:+7.3f} mV    {per}     {h2:6.1f}   {h3:6.1f}")
