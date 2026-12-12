#!/usr/bin/env python3
"""Checks the comparison tool itself (not the synth):

1. measurements on ideal band-limited waves (known slopes, odd-only spectra),
   a pitch that wanders by a tenth of a cent leaves the top harmonics alone, and
   a pulse's duty cycle a little off is not taken for a tilt by the octave bands;
2. the VST against its own render: every verdict OK (end-to-end, HTML included);
3. the fit recovers known settings (cutoff 5, emphasis 2) from a render;
4. a render darkened by a one-pole low-pass is reported (watch or KO).

    python tools/compare/selftest.py [--out DIR]
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
import tempfile

import numpy as np
import soundfile as sf
from scipy.signal import lfilter

import compare
from report import index_page
import measure
import verdict
from render import ROOT, Renderer

SR = 48000.0
FAILS = []


def check(cond: bool, what: str) -> None:
    print(("  ok    " if cond else "  FAIL  ") + what)
    if not cond:
        FAILS.append(what)


def ideal(kind: str, f0: float = 110.0, seconds: float = 2.0, wander_cents: float = 0.0) -> np.ndarray:
    t = np.arange(int(seconds * SR)) / SR
    # a slow random pitch wander of `wander_cents` rms (as a hardware unit's)
    walk = np.cumsum(np.random.default_rng(2).standard_normal(len(t))) if wander_cents else np.zeros_like(t)
    walk = np.convolve(walk - walk.mean(), np.ones(4800) / 4800, mode="same")
    walk *= wander_cents / max(walk.std(), 1e-30)
    phase = np.cumsum(f0 * 2.0 ** (walk / 1200.0)) / SR   # cycles of the fundamental
    x = np.zeros_like(t)
    for k in range(1, int(0.45 * SR / f0)):
        if kind == "saw":
            a = 1 / k
        elif kind.startswith("pulse"):  # "pulse48.57": the duty cycle in percent
            a = np.sin(np.pi * k * float(kind[5:]) / 100) / k
        elif kind == "square":
            a = 1 / k if k % 2 else 0
        else:  # triangle
            a = (1 / k ** 2) * (1 if k % 4 == 1 else -1) if k % 2 else 0
        x += a * np.sin(2 * np.pi * k * phase)
    x *= 0.3 / np.max(np.abs(x))
    return x + 1e-5 * np.random.default_rng(1).standard_normal(len(x))  # -100 dBFS noise floor


def test_ideal() -> None:
    print("1. ideal waves")
    for kind, slope in (("saw", -6.02), ("square", -6.02), ("triangle", -12.04)):
        m = measure.measure(ideal(kind), SR)
        check(abs(m.f0 - 110.0) < 0.01, f"{kind}: f0 {m.f0:.4f} Hz")
        check(abs(m.slope_db_per_oct - slope) < 0.3, f"{kind}: slope {m.slope_db_per_oct:.2f} dB/oct (expected {slope})")
        if kind == "saw":
            check(abs(m.harmonics_db[2] + 9.54) < 0.05, f"saw: H3 {m.harmonics_db[2]:.2f} dB (expected -9.54)")
        else:
            even = [m.harmonics_db[i] for i in range(1, 20, 2) if m.significant[i]]
            check(not even, f"{kind}: no even harmonic above the noise ({len(even)} found)")
    # over a long note, a pitch wander smears the top harmonics off a whole-segment DFT
    still = measure.measure(ideal("saw", 65.0, 6.0), SR)
    moving = measure.measure(ideal("saw", 65.0, 6.0, wander_cents=0.1), SR)
    top = [b - a for a, b, f in zip(still.harmonics_db, moving.harmonics_db, range(1, 400)) if 15000 < f * 65.0 < 20000]
    check(abs(np.mean(top)) < 0.3, f"saw at 65 Hz, pitch wander 0.1 cent: 15-20 kHz {np.mean(top):+.2f} dB (expected 0)")
    # a duty cycle a little off moves a pulse's comb, not its brightness: the octave bands
    # must not take it for a tilt (a Model D's square at 48.75 %, the model's at 48.57 %)
    th = json.loads((compare.HERE / "thresholds.json").read_text())
    ref = measure.measure(ideal("pulse48.75", 130.0, 4.0), SR)
    vst = measure.measure(ideal("pulse48.57", 130.0, 4.0), SR)
    bands = verdict.compare(ref, vst, th, None)["octave_bands"]
    worst = max(bands, key=lambda b: abs(b["gap"]))
    check(all(b["state"] == "OK" for b in bands),
          f"pulses 48.75 / 48.57 % at 130 Hz: octave bands within {abs(worst['gap']):.2f} dB (H{worst['from']}-{worst['to']})")


def sidecar(tmp: pathlib.Path, name: str, x: np.ndarray, values: dict, unknown=()) -> pathlib.Path:
    sf.write(tmp / f"{name}.wav", x.astype(np.float32), int(SR), subtype="FLOAT")
    side = tmp / f"{name}.json"
    side.write_text(json.dumps({"name": name, "audio": f"{name}.wav", "source": "selftest", "license": "n/a",
                                "values": values, "unknown": list(unknown)}))
    return side


SAW = {"osc1Wave": 2, "osc1Range": 3, "osc1Vol": 8, "cutoff": 5, "emphasis": 2, "contourAmt": 0,
       "kbd1": 0, "kbd2": 0, "lSustain": 10, "volume": 8}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=pathlib.Path, default=ROOT / "build/compare-selftest")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="minimoop-selftest-"))
    th = json.loads((compare.HERE / "thresholds.json").read_text())

    test_ideal()
    results = []

    print("2. VST against itself")
    rend = Renderer(SR)
    x = np.concatenate([np.zeros(int(0.05 * SR)), rend.render(SAW, 45, 2.5, hold=2.0)])
    r = compare.run_one(sidecar(tmp, "self", x, SAW), None, args.out, th, False, lambda s: None)[0]
    results.append(r)
    check(r["summary"]["overall"] == "OK", f"overall {r['summary']['overall']} {r['summary']['harmonics_counts']}")

    print("3. fit recovers cutoff 5, emphasis 2")
    start = SAW | {"cutoff": 7, "emphasis": 4}
    r = compare.run_one(sidecar(tmp, "fit", x, start, ["cutoff", "emphasis"]), None, args.out, th, False,
                        lambda s: None)[0]
    results.append(r)
    got = r["fitted"]
    check(abs(got["cutoff"] - 5) <= 0.2 and abs(got["emphasis"] - 2) <= 0.3, f"fitted {got}")
    check(r["summary"]["overall"] == "OK", f"overall {r['summary']['overall']}")

    print("4. a darker reference is caught")
    fc = 3000.0
    a = np.exp(-2 * np.pi * fc / SR)
    dark = lfilter([1 - a], [1, -a], x)
    r = compare.run_one(sidecar(tmp, "dark", dark, SAW), None, args.out, th, False, lambda s: None)[0]
    results.append(r)
    check(r["summary"]["overall"] in ("watch", "KO"), f"overall {r['summary']['overall']} "
          f"(bands {r['summary']['octave_bands']}, slope {r['summary']['slope']})")

    index_page(args.out, results)
    print(f"\nreports: {args.out}")
    print("FAILED: " + "; ".join(FAILS) if FAILS else "all checks passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
