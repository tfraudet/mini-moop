#!/usr/bin/env python3
"""Exports the Starsky Carr comparison to the presentation site.

Reads the `.measured.json` files written by compare.py for the Starsky Carr
takes (a real Model D) and writes site/src/data/hardware-compare.json: the
verdicts, the first harmonics, the octave bands and the spectral figures of
each note, and for the first note of each take a scope view: a few raw
periods from the middle of the held part, read from the notes compare.py
writes to build/compare (no audio is exported).

    python tools/compare/compare.py refs/starsky-carr-*.json   # measure first
    python tools/compare/export_site.py

Standard library only.
"""

import json
import struct
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OUT = ROOT / "site" / "src" / "data" / "hardware-compare.json"
TAKES = [("saw", "sawtooth"), ("square", "square"), ("triangle", "triangle")]
COMPARE = ROOT / "build" / "compare"
HARMONICS = 30  # the judged range (thresholds.json)
SCOPE_PERIODS = 3
SCOPE_POINTS = 300  # per trace
NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def note_name(midi: int) -> str:
    return f"{NOTE_NAMES[midi % 12]}{midi // 12 - 1}"  # MIDI 60 = C4


def r2(x: float) -> float:
    return round(float(x), 2)


def read_wav(path: Path) -> list[float]:
    """A mono 32-bit float WAV, as compare.py writes them."""
    d = path.read_bytes()
    i, bits = 12, 32
    while i + 8 <= len(d):
        cid, size = d[i:i + 4], struct.unpack("<I", d[i + 4:i + 8])[0]
        if cid == b"fmt ":
            fmt, channels = struct.unpack("<HH", d[i + 8:i + 12])
            bits = struct.unpack("<H", d[i + 22:i + 24])[0]
            if fmt != 3 or channels != 1 or bits != 32:
                raise ValueError(f"{path.name}: expected mono 32-bit float")
        if cid == b"data":
            return list(struct.unpack(f"<{size // 4}f", d[i + 8:i + 8 + size]))
        i += 8 + size + (size & 1)
    raise ValueError(f"{path.name}: no data chunk")


def scope(name: str, ref: dict) -> dict:
    """SCOPE_PERIODS raw periods from the middle of the held part, as in the
    report's zoom (report.fig_samples): Mini Moop (level-matched) shifted, and
    inverted if that fits better, to line up with the Model D. Scaled so that
    the Model D's peak is 1."""
    x = read_wav(COMPARE / f"{name}.ref.wav")
    y = read_wav(COMPARE / f"{name}.vst.wav")
    sr, f0 = ref["sr"], ref["f0"]
    period = sr / f0
    n = int(round(SCOPE_PERIODS * period))
    mid = int((ref["steady"][0] + ref["steady"][1]) / 2 * sr)
    a = max(0, mid - n // 2)
    r = x[a:a + n]
    best, shift, sign = float("-inf"), 0, 1.0
    span = int(period) + 1
    for d in range(-span, span + 1):
        b = a + d
        if b < 0 or b + n > len(y):
            continue
        c = sum(p * q for p, q in zip(r, y[b:b + n]))
        for sg in (1.0, -1.0):
            if sg * c > best:
                best, shift, sign = sg * c, d, sg
    v = [sign * q for q in y[a + shift:a + shift + n]]
    peak = max(abs(p) for p in r) or 1.0
    step = max(1, n // SCOPE_POINTS)
    pick = lambda sig: [round(sig[i] / peak, 3) for i in range(0, n, step)]
    return {"ms": round(n / sr * 1000, 2), "periods": SCOPE_PERIODS, "inverted": sign < 0,
            "ref": pick(r), "vst": pick(v)}


def export_note(n: dict, th: dict) -> dict:
    ref, vst = n["reference"], n["vst"]
    harmonics = []
    for i in range(min(HARMONICS, len(ref["harmonics_db"]))):
        k = i + 1
        judged = k > 1 and ref["significant"][i] and ref["harmonics_db"][i] >= th["min_level_db"]
        harmonics.append({"k": k, "ref": r2(ref["harmonics_db"][i]), "vst": r2(vst["harmonics_db"][i]),
                          "judged": bool(judged)})
    return {
        "note": note_name(n["note"]),
        "f0": round(ref["f0"], 1),
        "verdict": n["summary"]["overall"],
        "counts": n["summary"]["harmonics_counts"],
        "harmonics": harmonics,
        "bands": [{"from": b["from"], "to": b["to"], "fLo": b["f_lo"], "fHi": b["f_hi"],
                   "gap": r2(b["gap"]), "state": b["state"]} for b in n["octave_bands"]],
        "slope": {"ref": r2(ref["slope_db_per_oct"]), "vst": r2(vst["slope_db_per_oct"])},
        "centroid": {"ref": round(ref["centroid_hz"]), "vst": round(vst["centroid_hz"])},
        "evenOdd": {"ref": r2(ref["even_odd_db"]), "vst": r2(vst["even_odd_db"])},
    }


def main() -> None:
    th = json.loads((HERE / "thresholds.json").read_text())
    waves = []
    for key, wave in TAKES:
        measured = json.loads((HERE / "refs" / f"starsky-carr-{key}.measured.json").read_text())
        notes = measured["notes"]
        waves.append({"wave": wave, "scope": {"note": note_name(notes[0]["note"]), **scope(notes[0]["name"], notes[0]["reference"])},
                      "notes": [export_note(n, th) for n in notes]})
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                            capture_output=True, text=True).stdout.strip()
    data = {
        "_comment": "Written by tools/compare/export_site.py: do not edit by hand.",
        "commit": commit,
        "thresholds": {"harmonics": th["harmonics"], "minLevelDb": th["min_level_db"],
                       "octaveBands": th["octave_bands"]},
        "waves": waves,
    }
    OUT.write_text(json.dumps(data, indent=1) + "\n")
    print(f"wrote {OUT.relative_to(ROOT)} ({sum(len(w['notes']) for w in waves)} notes, model {commit})")


if __name__ == "__main__":
    main()
