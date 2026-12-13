"""Sweeps the oscillator core (board1-core.lib) over pitch and the 2N4402's card: where the
sawtooth's middle falls, which sets the rectangles' widths and the triangle's reset step.
Run from tools/spice: python3 core_sweep.py"""
import os, re, subprocess, tempfile

BASE = open("core.cir").read()
MODELS = open("models.lib").read()


def run(iexpo=8.8e-6, card=None, stop=30e-3, start=10e-3):
    net = BASE.replace(".param iexpo=8.8u", f".param iexpo={iexpo}")
    net = net.replace("tran 20n 30m 10m", f"tran {min(20e-9, stop / 1e6)} {stop} {start}")
    mdl = MODELS
    if card:
        mdl = re.sub(r"(\.model Q2N4402 PNP \([^\n]*)", lambda m: m.group(1) + " " + card, mdl)
    with tempfile.TemporaryDirectory(dir=".") as d:
        open(os.path.join(d, "models.lib"), "w").write(mdl)
        open(os.path.join(d, "board1-core.lib"), "w").write(open("board1-core.lib").read())
        open(os.path.join(d, "c.cir"), "w").write(net)
        out = subprocess.run(["ngspice", "-b", "c.cir"], capture_output=True, text=True, cwd=d).stdout
    g = lambda k: float(re.search(rf"^{k}\s*=\s*([-0-9.eE+]+)", out, re.M).group(1))
    hi, lo = g("shi"), g("slo")
    return g("rhi"), g("rlo"), hi, lo, (hi + lo) / 2


print("                    ramp top  ramp end  saw top   saw end   middle")
for name, kw in [("220 Hz", {}), ("22 Hz", dict(iexpo=0.88e-6, stop=200e-3, start=100e-3)),
                 ("2.2 kHz", dict(iexpo=88e-6, stop=3e-3, start=1e-3)),
                 ("IS x3", dict(card="IS=3e-14")), ("IS / 3", dict(card="IS=3.3e-15")),
                 ("BF 50", dict(card="BF=50")), ("BF 150", dict(card="BF=150"))]:
    r = run(**kw)
    print(f"{name:18s}" + "".join(f"{x:+9.3f} " for x in r))
