#!/usr/bin/env python3
"""Compares Mini Moop against hardware recordings of held notes.

    python tools/compare/compare.py [sidecar.json ...] [--samples DIR] [--out DIR] [--fresh]

Each reference is described by a JSON sidecar (default: every
tools/compare/refs/*.json). The audio stays outside the repository, in
--samples, $MINIMOOP_REF_DIR or build/refs. See tools/compare/README.md.

For each sample: measure the reference, estimate the settings listed in
`unknown` (calibration band only), match the pitch (by the note and TUNE, or by
CUTOFF when the sidecar says `"pitch_by": "cutoff"`), render, measure, judge,
then write <out>/<name>.html, <out>/index.html and
tools/compare/refs/<name>.measured.json. A sidecar with `level_ref` also has
its level judged against that other sample of the same recording chain; the
anchors run first. `"kind": "envelope"` judges notes on their level over time
(envelope.py), `"kind": "two-osc"` two oscillators' harmonics (twoosc.py). A run on named sidecars replaces their results in the report
and keeps the other sidecars' from the previous run (--fresh drops them).
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys
import traceback

import numpy as np
import soundfile as sf

import fit as fitting
import measure
import report
import verdict
import envelope
import twoosc
from render import ROOT, Renderer, match_cutoff, match_pitch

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


def note_clips(x: np.ndarray, sr: float, spec: dict, log) -> list[np.ndarray]:
    """The take's notes. `notes` in the sidecar gives them as [start, end] in
    seconds of the file, for notes that silence does not separate; otherwise
    they are found in the `window` (or the whole file)."""
    if "notes" in spec:
        log(f"  notes {spec['notes']} s")
        return [x[int(t0 * sr):int(t1 * sr)] for t0, t1 in spec["notes"]]
    if "window" in spec:  # a take that chains several patches: keep only this one
        t0, t1 = spec["window"]
        x = x[int(t0 * sr):int(t1 * sr)]
        log(f"  window {t0}-{t1} s")
    notes = measure.note_segments(x, sr)
    pre = int(0.05 * sr)
    clips = []
    for i, (a, b) in enumerate(notes):
        # the note with a little lead-in and its release, up to the next note
        end = notes[i + 1][0] - pre if i + 1 < len(notes) else len(x)
        start = max(0, a - pre)
        clips.append(x[start:min(end, start + int(MAX_SECONDS * sr))])
    return clips


def anchor_gains(anchor: str, anchors: dict) -> list[float] | None:
    """The gains (dB) that matched the VST to the reference on the anchor's
    notes: from this run, else from the anchor's .measured.json."""
    if anchor in anchors:
        return anchors[anchor]
    f = REFS / f"{anchor}.measured.json"
    if f.exists():
        gains = [n.get("gain_db") for n in json.loads(f.read_text()).get("notes", [])]
        if gains and all(g is not None for g in gains):
            return gains
    return None


def run_one(side: pathlib.Path, samples, out: pathlib.Path, th: dict, write_measured: bool, log,
            anchors: dict | None = None) -> list[dict]:
    """Compares every note of one sidecar's take; returns one result per note.
    `anchors` (name -> gains per note) receives this sample's gains, and gives
    those of its `level_ref`."""
    anchors = {} if anchors is None else anchors
    spec = json.loads(side.read_text())
    name = spec.get("name", side.stem)
    audio = find_audio(side, spec, samples)
    log(f"{name}: {audio}")
    x, sr = measure.load(audio)
    clips = note_clips(x, sr, spec, log)
    if not clips:
        raise ValueError("no note found")
    ref_gains = None
    if spec.get("level_ref"):
        ref_gains = anchor_gains(spec["level_ref"], anchors)
        if ref_gains is None:
            log(f"  level_ref {spec['level_ref']}: not measured, the level is not judged")
    values = dict(spec.get("values", {}))
    unknown = list(spec.get("unknown", []))
    rend = Renderer(sr)
    results, measured = [], []
    for i, clip in enumerate(clips):
        label = name if len(clips) == 1 else f"{name}-n{i + 1}"
        # the anchor's note of the same rank when both have as many notes, else their mean
        anchor = None
        if ref_gains:
            anchor = ref_gains[i] if len(ref_gains) == len(clips) else float(np.mean(ref_gains))
        # `fit_each`: the unknown settings changed from note to note (fitted on each)
        fit_now = unknown if i == 0 or spec.get("fit_each") else []
        if spec.get("kind") == "envelope":  # the level over time, not the spectrum (envelope.py)
            r, m, values = envelope.run_note(label, clip, sr, spec | {"reference": reference_of(spec)}, values,
                                             fit_now, rend, out, th, log, initial_note, anchor_gain=anchor)
        elif spec.get("kind") == "two-osc":  # two oscillators, each one's harmonics (twoosc.py)
            r, m, values = twoosc.run_note(label, clip, sr, spec | {"reference": reference_of(spec)}, values,
                                           fit_now, rend, out, th, log, initial_note, anchor_gain=anchor)
        else:
            r, m, values = run_note(label, clip, sr, spec, values, fit_now, rend, out, th, log, anchor_gain=anchor)
        results.append(r)
        measured.append(m)
    anchors[name] = [r["gain_db"] for r in results]
    if write_measured:
        (side.parent / f"{side.stem}.measured.json").write_text(json.dumps(
            {"name": name, "file_sha256": spec.get("file_sha256"), "notes": measured}, indent=1))
    return results


def reference_of(spec: dict) -> str:
    """The reference a sidecar belongs to (who recorded it): the index groups by it."""
    return spec.get("reference") or "Other"


def run_note(name: str, x: np.ndarray, sr: float, spec: dict, values: dict, unknown: list[str],
             rend: Renderer, out: pathlib.Path, th: dict, log,
             anchor_gain: float | None = None) -> tuple[dict, dict, dict]:
    """One note: fit `unknown` (the caller passes it for the first note only, unless
    `fit_each`), match the pitch, render, judge, report.
    `anchor_gain`: the gain of the `level_ref` sample's matching note, to judge
    this note's level against. Returns (result, measurements, values for the next notes)."""
    by_cutoff = spec.get("pitch_by") == "cutoff"
    if by_cutoff and unknown:
        raise ValueError("`pitch_by: cutoff` cannot be combined with `unknown` (the fit matches the pitch by the note)")
    ref = measure.measure(x, sr)
    log(f"  {name}: f0 {ref.f0:.3f} Hz, {sum(ref.significant)} harmonics above the noise")
    note = int(spec.get("note", initial_note(ref.f0, values)))
    ks = fitting.calibration_set(ref, th["min_level_db"]) if unknown else []
    fit_distance = None
    if unknown:
        log(f"  fitting {', '.join(unknown)} on {len(ks)} harmonics (H{', H'.join(map(str, ks[:8]))}…)")
        values, note, fit_distance = fitting.fit(rend, ref, values, note, unknown, ks, log=log,
                                                 ranges=spec.get("fit_range"))
    if by_cutoff:  # the self-oscillating filter's pitch: the note does not set it
        values, note, err = match_cutoff(rend, values, note, ref.f0)
        log(f"    pitch: cutoff {values['cutoff']:.3f} ({err:+.2f} cents)")
    else:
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
    if anchor_gain is not None:
        verdict.add_relative_level(cmp, anchor_gain - gain_db, spec["level_ref"], th)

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
              "f0": ref.f0, "gain_db": gain_db}
    measured = {"name": name, "note": note, "values": values, "fitted": fitted, "gain_db": round(gain_db, 3),
                "reference": ref.to_json(light=True), "vst": vst.to_json(light=True),
                "summary": cmp["summary"], "octave_bands": cmp["octave_bands"]}
    return result, measured, values


def owns(name: str, label: str) -> bool:
    """Whether a report file's label (`name` or `name-n2`) belongs to the sidecar `name`."""
    return re.fullmatch(re.escape(name) + r"(-n\d+)?", label) is not None


def earlier_results(out: pathlib.Path, rerun: set[str]) -> list[dict]:
    """The results of the previous run's other sidecars, from its summary.json, for
    a run on a few sidecars to add to. Each result names its sidecar (older
    summaries: its name less the note's `-nN`)."""
    try:
        results = json.loads((out / "summary.json").read_text())
    except (OSError, ValueError):
        return []
    kept = []
    for r in results:
        r.setdefault("sidecar", re.sub(r"-n\d+$", "", r["name"]))
        if r["sidecar"] not in rerun and ("error" in r or (out / f"{r['name']}.html").exists()):
            kept.append(r)
    return kept


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sidecars", nargs="*", type=pathlib.Path)
    ap.add_argument("--samples", type=pathlib.Path,
                    default=os.environ.get("MINIMOOP_REF_DIR") or ROOT / "build/refs")
    ap.add_argument("--out", type=pathlib.Path, default=ROOT / "build/compare")
    ap.add_argument("--thresholds", type=pathlib.Path, default=HERE / "thresholds.json")
    ap.add_argument("--no-measured", action="store_true", help="do not write refs/*.measured.json")
    ap.add_argument("--fresh", action="store_true",
                    help="with named sidecars: drop the other sidecars' results from the report")
    args = ap.parse_args(argv)

    sidecars = [p for p in args.sidecars or sorted(REFS.glob("*.json"))
                if not p.name.endswith(".measured.json")]  # a shell glob such as refs/x-*.json takes them too
    if not sidecars:
        print("no sidecars (tools/compare/refs/*.json)", file=sys.stderr)
        return 2
    th = json.loads(args.thresholds.read_text())
    samples = pathlib.Path(args.samples).expanduser() if args.samples else None
    args.out.mkdir(parents=True, exist_ok=True)
    specs = {side: json.loads(side.read_text()) for side in sidecars}
    names = {specs[side].get("name", side.stem) for side in sidecars}
    # a full run (no sidecar named) or --fresh starts the report over; a partial run replaces
    # the results of its own sidecars and keeps the others'
    kept = [] if args.fresh or not args.sidecars else earlier_results(args.out, names)
    for f in args.out.iterdir():
        if not f.is_file() or not (f.suffix == ".html" or f.name.endswith((".ref.wav", ".vst.wav"))
                                   or f.name == "summary.json"):
            continue
        label = f.name.split(".")[0]
        if not kept or f.name in ("index.html", "summary.json") or any(owns(n, label) for n in names):
            f.unlink()

    # the samples others take as their level reference run first; the report keeps the given order
    wanted = {s.get("level_ref") for s in specs.values()}
    order = sorted(sidecars, key=lambda side: specs[side].get("name", side.stem) not in wanted)
    anchors: dict[str, list[float]] = {}
    per_side = {}
    for side in order:
        try:
            per_side[side] = run_one(side, samples, args.out, th, not args.no_measured, print, anchors)
        except Exception as e:  # keep going: one bad sample should not stop the batch
            traceback.print_exc()
            per_side[side] = [{"name": side.stem, "error": f"{type(e).__name__}: {e}"}]
        for r in per_side[side]:
            r["sidecar"] = specs[side].get("name", side.stem)
    results = [r for side in sidecars for r in per_side[side]]
    errors = any("error" in r for r in results)
    if kept:
        results = sorted(kept + results, key=lambda r: r["sidecar"])  # stable: notes keep their order
        print(f"kept the earlier results of {len({r['sidecar'] for r in kept})} other sidecars (--fresh to drop them)")
    report.index_page(args.out, results)
    print(f"\n{args.out / 'index.html'}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
