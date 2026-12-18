#!/usr/bin/env python3
"""Checks the comparison tool itself (not the synth):

1. measurements on ideal band-limited waves (known slopes, odd-only spectra),
   a pitch that wanders by a tenth of a cent leaves the top harmonics alone, and
   a pulse's duty cycle a little off is not taken for a tilt by the octave bands;
2. the VST against its own render: every verdict OK (end-to-end, HTML included);
3. the fit recovers known settings (cutoff 5, emphasis 2) from a render;
4. a render darkened by a one-pole low-pass is reported (watch or KO);
5. a self-oscillating filter's pitch is matched by CUTOFF (`pitch_by`);
6. a level against another sample (`level_ref`): the same take is OK, the
   take 2 dB louder is KO and signed (VST quieter: negative).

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


def sidecar(tmp: pathlib.Path, name: str, x: np.ndarray, values: dict, unknown=(), **extra) -> pathlib.Path:
    sf.write(tmp / f"{name}.wav", x.astype(np.float32), int(SR), subtype="FLOAT")
    side = tmp / f"{name}.json"
    side.write_text(json.dumps({"name": name, "audio": f"{name}.wav", "source": "selftest", "license": "n/a",
                                "values": values, "unknown": list(unknown)} | extra))
    return side


SAW = {"osc1Wave": 2, "osc1Range": 3, "osc1Vol": 8, "cutoff": 5, "emphasis": 2, "contourAmt": 0,
       "kbd1": 0, "kbd2": 0, "lSustain": 10, "volume": 8}
SELF_OSC = {"osc1On": 0, "osc2On": 0, "osc3On": 0, "noiseOn": 0, "extOn": 0, "cutoff": 5.3, "emphasis": 10,
            "contourAmt": 0, "kbd1": 0, "kbd2": 0, "lSustain": 10, "volume": 8}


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
    anchors = {}
    x = np.concatenate([np.zeros(int(0.05 * SR)), rend.render(SAW, 45, 2.5, hold=2.0)])
    r = compare.run_one(sidecar(tmp, "self", x, SAW), None, args.out, th, False, lambda s: None, anchors)[0]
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

    print("5. pitch matched by CUTOFF on a self-oscillating filter")
    y = np.concatenate([np.zeros(int(0.05 * SR)), rend.render(SELF_OSC, 60, 2.0, hold=1.6)])
    r = compare.run_one(sidecar(tmp, "selfosc", y, SELF_OSC | {"cutoff": 4.6}, pitch_by="cutoff"), None,
                        args.out, th, False, lambda s: None)[0]
    results.append(r)
    check(abs(r["values"]["cutoff"] - 5.3) <= 0.02, f"cutoff {r['values']['cutoff']} (expected 5.3)")
    check(r["summary"]["overall"] == "OK", f"overall {r['summary']['overall']}")

    print("6. level against another sample")
    r = compare.run_one(sidecar(tmp, "same", x, SAW, level_ref="self"), None, args.out, th, False,
                        lambda s: None, anchors)[0]
    results.append(r)
    gap = r["summary"].get("level")
    check(gap == "OK", f"the same take: level {gap}")
    r = compare.run_one(sidecar(tmp, "louder", x * 10 ** (2 / 20), SAW, level_ref="self"), None, args.out, th,
                        False, lambda s: None, anchors)[0]
    results.append(r)
    lvl = r["summary"].get("level")
    page = (args.out / "louder.html").read_text()
    check(lvl == "KO" and "−2.00" not in page and "-2.00" in page,
          f"the take 2 dB louder: level {lvl}, gap shown as -2.00 dB")

    print("7. fit_each: a setting fitted on every note")
    lead = np.zeros(int(0.05 * SR))
    y = np.concatenate([lead, rend.render(SAW | {"cutoff": 5}, 45, 1.3, hold=1.0),
                        lead, rend.render(SAW | {"cutoff": 6.5}, 45, 1.3, hold=1.0)])
    rs = compare.run_one(sidecar(tmp, "each", y, SAW | {"cutoff": 7.5}, ["cutoff"], notes=[[0.15, 1.0], [1.5, 2.35]],
                                 fit_each=True), None, args.out, th, False, lambda s: None)
    results += rs
    got = [r["fitted"].get("cutoff") for r in rs]
    check(len(got) == 2 and None not in got and abs(got[0] - 5) <= 0.2 and abs(got[1] - 6.5) <= 0.2,
          f"cutoffs fitted per note {got} (expected 5, 6.5)")

    print("8. envelope test: DECAY recovered on a note dying away")
    decay = SAW | {"lSustain": 0, "decayOn": 1, "lDecay": 3.0}
    y = np.concatenate([lead, rend.render(decay, 48, 1.4, hold=1.3), np.zeros(int(0.2 * SR))])
    r = compare.run_one(sidecar(tmp, "decay", y, decay | {"lDecay": 4.5}, ["lDecay"], kind="envelope",
                                notes=[[0.0, len(y) / SR]], fit_range={"lDecay": [2, 6]}),
                        None, args.out, th, False, lambda s: None)[0]
    results.append(r)
    check(abs(r["fitted"]["lDecay"] - 3.0) <= 0.03, f"lDecay {r['fitted']['lDecay']} (expected 3)")
    check(r["summary"]["overall"] == "OK", f"overall {r['summary']['overall']}")

    print("9. two-oscillator test: cutoff recovered on the knee, a darker top caught")
    two = SAW | {"osc2On": 1, "osc2Wave": 2, "osc2Vol": 8, "osc2Freq": 3.2, "emphasis": 0}
    y = rend.render(two, 48, 3.5)
    r = compare.run_one(sidecar(tmp, "two", y, two | {"cutoff": 6.5}, ["cutoff"], kind="two-osc",
                                notes=[[1.0, 3.5]], pitches=[130.8, 163.0], fit_below_hz=1300),
                        None, args.out, th, False, lambda s: None)[0]
    results.append(r)
    check(abs(r["fitted"]["cutoff"] - 5) <= 0.05, f"cutoff {r['fitted']['cutoff']} (expected 5)")
    check(r["summary"]["overall"] == "OK", f"overall {r['summary']['overall']}")
    a = np.exp(-2 * np.pi * 3000.0 / SR)
    r = compare.run_one(sidecar(tmp, "two-dark", lfilter([1 - a], [1, -a], y), two, kind="two-osc",
                                notes=[[1.0, 3.5]], pitches=[130.8, 163.0]),
                        None, args.out, th, False, lambda s: None)[0]
    results.append(r)
    check(r["summary"]["octave_bands"] in ("watch", "KO"), f"darker top: octave bands {r['summary']['octave_bands']}")

    index_page(args.out, results)
    print(f"\nreports: {args.out}")
    print("FAILED: " + "; ".join(FAILS) if FAILS else "all checks passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
