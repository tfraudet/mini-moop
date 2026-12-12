#!/usr/bin/env python3
"""Compares Mini Moop against hardware recordings of held notes.

    python tools/compare/compare.py [sidecar.json ...] [--samples DIR] [--out DIR]

Each reference is described by a JSON sidecar (default: every
tools/compare/refs/*.json). The audio stays outside the repository, in
--samples, $MINIMOOP_REF_DIR or build/refs. See tools/compare/README.md.

For each sample: measure the reference, estimate the settings listed in
`unknown` (calibration band only), match the pitch, render, measure, judge,
then write <out>/<name>.html, <out>/index.html and
tools/compare/refs/<name>.measured.json.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys
import traceback

import numpy as np
import soundfile as sf

import fit as fitting
import measure
import report
import verdict
from render import ROOT, Renderer, match_pitch

HERE = pathlib.Path(__file__).resolve().parent
REFS = HERE / "refs"
MAX_SECONDS = 6.0


def find_audio(side: pathlib.Path, spec: dict, samples: pathlib.Path | None) -> pathlib.Path:
    rel = spec.get("audio")
    if not rel:
        raise ValueError("no `audio` in the sidecar")
    for base in ([samples] if samples else []) + [side.parent]:
        p = (base / rel).expanduser()
        if p.exists():
            return p
    where = f"{samples}" if samples else "no --samples / MINIMOOP_REF_DIR given"
    raise FileNotFoundError(f"{rel} not found ({where})")


def initial_note(f0: float, values: dict) -> int:
    """The note that plays f0 on oscillator 1 at its RANGE (8' = concert pitch)."""
    octave = int(values.get("osc1Range", 3)) - 3
    return int(round(69 + 12 * np.log2(f0 / 440.0))) - 12 * octave


def run_one(side: pathlib.Path, samples, out: pathlib.Path, th: dict, write_measured: bool, log) -> list[dict]:
    """Compares every note of one sidecar's take; returns one result per note."""
    spec = json.loads(side.read_text())
    name = spec.get("name", side.stem)
    audio = find_audio(side, spec, samples)
    log(f"{name}: {audio}")
    x, sr = measure.load(audio)
    if "window" in spec:  # a take that chains several patches: keep only this one
        t0, t1 = spec["window"]
        x = x[int(t0 * sr):int(t1 * sr)]
        log(f"  window {t0}-{t1} s")
    notes = measure.note_segments(x, sr)
    if not notes:
        raise ValueError("no note found")
    values = dict(spec.get("values", {}))
    unknown = list(spec.get("unknown", []))
    rend = Renderer(sr)
    results, measured = [], []
    pre = int(0.05 * sr)
    for i, (a, b) in enumerate(notes):
        # the note with a little lead-in and its release, up to the next note
        end = notes[i + 1][0] - pre if i + 1 < len(notes) else len(x)
        start = max(0, a - pre)
        clip = x[start:min(end, start + int(MAX_SECONDS * sr))]
        label = name if len(notes) == 1 else f"{name}-n{i + 1}"
        r, m, values = run_note(label, clip, sr, spec, values, unknown if i == 0 else [], rend, out, th, log)
        results.append(r)
        measured.append(m)
    if write_measured:
        (side.parent / f"{side.stem}.measured.json").write_text(json.dumps(
            {"name": name, "file_sha256": spec.get("file_sha256"), "notes": measured}, indent=1))
    return results


def reference_of(spec: dict) -> str:
    """The reference a sidecar belongs to (who recorded it): the index groups by it."""
    return spec.get("reference") or "Other"


def run_note(name: str, x: np.ndarray, sr: float, spec: dict, values: dict, unknown: list[str],
             rend: Renderer, out: pathlib.Path, th: dict, log) -> tuple[dict, dict, dict]:
    """One note: fit `unknown` (first note only), match the pitch, render, judge, report.
    Returns (result, measurements, values for the next notes)."""
    ref = measure.measure(x, sr)
    log(f"  {name}: f0 {ref.f0:.3f} Hz, {sum(ref.significant)} harmonics above the noise")
    note = int(spec.get("note", initial_note(ref.f0, values)))
    ks = fitting.calibration_set(ref, th["min_level_db"]) if unknown else []
    fit_distance = None
    if unknown:
        log(f"  fitting {', '.join(unknown)} on {len(ks)} harmonics (H{', H'.join(map(str, ks[:8]))}…)")
        values, note, fit_distance = fitting.fit(rend, ref, values, note, unknown, ks, log=log)
    values, note, err = match_pitch(rend, values, note, ref.f0)
    log(f"    pitch: note {note}, tune {values['tune']:+.3f} st ({err:+.2f} cents)")

    # same timing as the reference: silence, note held to the end of its active part
    a, b = measure.active_region(x, sr)
    seconds = len(x) / sr
    hold = (b - a) / sr if b < len(x) - int(0.05 * sr) else None
    y = rend.render(values, note, seconds - a / sr, hold=hold)
    y = np.concatenate([np.zeros(a), y])[: len(x)]
    vst = measure.measure(y, sr, f0_hint=ref.f0)
    gain_db = ref.rms_db - vst.rms_db
    cmp = verdict.compare(ref, vst, th, set(ks))

    sf.write(out / f"{name}.ref.wav", x.astype(np.float32), int(sr), subtype="FLOAT")
    y = y * 10 ** (gain_db / 20)
    sf.write(out / f"{name}.vst.wav", y.astype(np.float32), int(sr), subtype="FLOAT")
    fitted = {k: values[k] for k in unknown}
    info = {"reference": reference_of(spec), "description": spec.get("description", ""),
            "source": spec.get("source", "?"),
            "license": spec.get("license", "?"), "values": values, "note": note, "gain_db": gain_db,
            "fitted": fitted, "ref_audio": f"{name}.ref.wav", "vst_audio": f"{name}.vst.wav"}
    if unknown:
        info |= {"fit_harmonics": ks, "fit_distance": fit_distance}
    report.sample_page(out, name, info, ref, vst, cmp, th, x, y, sr)
    log(f"    → {cmp['summary']['overall']}  ({out / (name + '.html')})")

    result = {"name": name, "reference": reference_of(spec), "summary": cmp["summary"], "fitted": fitted, "note": note, "values": values,
              "f0": ref.f0}
    measured = {"name": name, "note": note, "values": values, "fitted": fitted,
                "reference": ref.to_json(light=True), "vst": vst.to_json(light=True),
                "summary": cmp["summary"], "octave_bands": cmp["octave_bands"]}
    return result, measured, values


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sidecars", nargs="*", type=pathlib.Path)
    ap.add_argument("--samples", type=pathlib.Path,
                    default=os.environ.get("MINIMOOP_REF_DIR") or ROOT / "build/refs")
    ap.add_argument("--out", type=pathlib.Path, default=ROOT / "build/compare")
    ap.add_argument("--thresholds", type=pathlib.Path, default=HERE / "thresholds.json")
    ap.add_argument("--no-measured", action="store_true", help="do not write refs/*.measured.json")
    args = ap.parse_args(argv)

    sidecars = args.sidecars or sorted(p for p in REFS.glob("*.json") if not p.name.endswith(".measured.json"))
    if not sidecars:
        print("no sidecars (tools/compare/refs/*.json)", file=sys.stderr)
        return 2
    th = json.loads(args.thresholds.read_text())
    samples = pathlib.Path(args.samples).expanduser() if args.samples else None
    args.out.mkdir(parents=True, exist_ok=True)
    # the report reflects this run only: drop the pages and audio of earlier ones
    for f in args.out.iterdir():
        if f.is_file() and (f.suffix == ".html" or f.name.endswith((".ref.wav", ".vst.wav"))
                            or f.name == "summary.json"):
            f.unlink()

    results = []
    for side in sidecars:
        try:
            results += run_one(side, samples, args.out, th, not args.no_measured, print)
        except Exception as e:  # keep going: one bad sample should not stop the batch
            traceback.print_exc()
            results.append({"name": side.stem, "error": f"{type(e).__name__}: {e}"})
    report.index_page(args.out, results)
    print(f"\n{args.out / 'index.html'}")
    return 1 if any("error" in r for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
