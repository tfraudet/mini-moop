#!/usr/bin/env python3
"""Exports the Starsky Carr comparison to the presentation site.

Reads the `.measured.json` files written by compare.py for the Starsky Carr
takes (a real Model D) and writes site/src/data/hardware-compare.json: for the
three waveforms, the verdicts, the first harmonics, the octave bands and the
spectral figures of each note, and for the first note of each take a scope
view: a few raw periods from the middle of the held part, read from the notes
compare.py writes to build/compare; for the other tests (OTHERS), the
verdict of each note. Every note also gets a short clip of Mini Moop's render
(site/public/audio/compare, AAC through macOS's afconvert or ffmpeg). The
Model D's recordings are never exported.

    python tools/compare/compare.py refs/starsky-carr-*.json   # measure first
    python tools/compare/export_site.py

Standard library only, plus afconvert or ffmpeg for the clips.
"""

import json
import shutil
import struct
import subprocess
import tempfile
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OUT = ROOT / "site" / "src" / "data" / "hardware-compare.json"
# the patches shown in full: (section, [(sidecar, part label or None)], the note whose scope is shown)
TAKES = [
    ("sawtooth", [("saw", None)], 0),
    ("square", [("square", None)], 0),
    ("triangle", [("triangle", None)], 0),
    ("selfOsc", [("self-osc", None), ("self-osc-high", None)], 0),
    ("feedback", [("feedback-clean", "clean"), ("feedback", "overdriven")], 1),
]
# the other Starsky Carr tests, shown as one row each: (row, [(sidecar, part label or None)])
OTHERS = [
    ("highSaw", [("high-saw", None)]),
    ("decay", [("decay-saw", "sawtooth"), ("decay-square", "square"), ("decay-triangle", "triangle")]),
]
COMPARE = ROOT / "build" / "compare"
AUDIO = ROOT / "site" / "public" / "audio" / "compare"
CLIP_SECONDS = 3.0   # the held notes are cut to this; shorter notes are kept whole
CLIP_FADE = 0.015    # s, fade in and out, so the cut does not click
HARMONICS = 30  # the judged range (thresholds.json)
SCOPE_PERIODS = 3
SCOPE_POINTS = 300  # per trace
NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def note_name(midi: int) -> str:
    return f"{NOTE_NAMES[midi % 12]}{midi // 12 - 1}"  # MIDI 60 = C4


def r2(x: float) -> float:
    return round(float(x), 2)


def read_wav(path: Path, with_rate: bool = False):
    """A mono 32-bit float WAV, as compare.py writes them: its samples, and its
    sample rate if `with_rate`."""
    d = path.read_bytes()
    i, rate = 12, 0
    while i + 8 <= len(d):
        cid, size = d[i:i + 4], struct.unpack("<I", d[i + 4:i + 8])[0]
        if cid == b"fmt ":
            fmt, channels, rate = struct.unpack("<HHI", d[i + 8:i + 16])
            bits = struct.unpack("<H", d[i + 22:i + 24])[0]
            if fmt != 3 or channels != 1 or bits != 32:
                raise ValueError(f"{path.name}: expected mono 32-bit float")
        if cid == b"data":
            x = list(struct.unpack(f"<{size // 4}f", d[i + 8:i + 8 + size]))
            return (x, rate) if with_rate else x
        i += 8 + size + (size & 1)
    raise ValueError(f"{path.name}: no data chunk")


def encoder() -> list[str] | None:
    """The command that turns a WAV into AAC: [..., src, dst] once filled."""
    if shutil.which("afconvert"):
        return ["afconvert", "-f", "m4af", "-d", "aac", "-b", "96000"]
    if shutil.which("ffmpeg"):
        return ["ffmpeg", "-loglevel", "error", "-y", "-i"]
    return None


def clip(name: str, enc: list[str] | None) -> str | None:
    """Mini Moop's render of a note (level-matched to the Model D by
    compare.py), cut to CLIP_SECONDS with short fades, as AAC. Returns its path
    under site/public/audio, or None without an encoder."""
    if enc is None:
        return None
    y, sr = read_wav(COMPARE / f"{name}.vst.wav", with_rate=True)
    y = y[:int(CLIP_SECONDS * sr)]
    fade = int(CLIP_FADE * sr)
    for i in range(min(fade, len(y) // 2)):
        g = i / fade
        y[i] *= g
        y[-1 - i] *= g
    dst = AUDIO / f"{name}.m4a"
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "clip.wav"
        with wave.open(str(src), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes(struct.pack(f"<{len(y)}h", *(int(max(-1.0, min(1.0, v)) * 32767) for v in y)))
        args = enc + [str(src)] + (["-c:a", "aac", "-b:a", "96k"] if enc[0] == "ffmpeg" else []) + [str(dst)]
        subprocess.run(args, check=True)
    return f"audio/compare/{dst.name}"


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


def note_label(side: str, n: dict) -> str:
    """The note's name; its frequency for the self-oscillating filter, whose
    pitch no key sets (CUTOFF does)."""
    return f"{round(n['reference']['f0'])} Hz" if side.startswith("self-osc") else note_name(n["note"])


def export_note(n: dict, th: dict, label: str, part: str | None) -> dict:
    ref, vst = n["reference"], n["vst"]
    harmonics = []
    for i in range(min(HARMONICS, len(ref["harmonics_db"]))):
        k = i + 1
        judged = k > 1 and ref["significant"][i] and ref["harmonics_db"][i] >= th["min_level_db"]
        harmonics.append({"k": k, "ref": r2(ref["harmonics_db"][i]), "vst": r2(vst["harmonics_db"][i]),
                          "judged": bool(judged)})
    return {
        "note": label,
        "part": part,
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


def export_others(enc: list[str] | None) -> list:
    """One row per test: the verdict of each note, labelled by its note (or its
    frequency, for the self-oscillating filter, which no key sets)."""
    rows = []
    for key, parts in OTHERS:
        out = []
        for side, label in parts:
            notes = json.loads((HERE / "refs" / f"starsky-carr-{side}.measured.json").read_text())["notes"]
            out.append({"label": label, "results": [
                {"note": note_label(side, n), "verdict": n["summary"]["overall"],
                 "audio": clip(n["name"], enc)} for n in notes]})
        rows.append({"key": key, "parts": out})
    return rows


def main() -> None:
    th = json.loads((HERE / "thresholds.json").read_text())
    enc = encoder()
    if enc is None:
        print("no afconvert or ffmpeg: the Mini Moop clips are not written")
    else:
        AUDIO.mkdir(parents=True, exist_ok=True)
        for old in AUDIO.glob("*.m4a"):
            old.unlink()
    waves = []
    for wave, parts, at in TAKES:
        notes = [(side, part, n) for side, part in parts
                 for n in json.loads((HERE / "refs" / f"starsky-carr-{side}.measured.json").read_text())["notes"]]
        side, part, first = notes[at]
        waves.append({"wave": wave,
                      "scope": {"note": note_label(side, first), "part": part, **scope(first["name"], first["reference"])},
                      "notes": [export_note(n, th, note_label(side, n), part) | {"audio": clip(n["name"], enc)}
                                for side, part, n in notes]})
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                            capture_output=True, text=True).stdout.strip()
    data = {
        "_comment": "Written by tools/compare/export_site.py: do not edit by hand.",
        "commit": commit,
        "thresholds": {"harmonics": th["harmonics"], "minLevelDb": th["min_level_db"],
                       "octaveBands": th["octave_bands"]},
        "waves": waves,
        "others": export_others(enc),
    }
    OUT.write_text(json.dumps(data, indent=1) + "\n")
    print(f"wrote {OUT.relative_to(ROOT)} ({sum(len(w['notes']) for w in waves)} notes, model {commit})")


if __name__ == "__main__":
    main()
