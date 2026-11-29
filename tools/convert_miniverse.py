#!/usr/bin/env python3
"""Convert Cherry Audio Miniverse's presets to a Mini Moop sound bank.

Usage:
    python3 tools/convert_miniverse.py [library] [output]

library  the folder of .minimodepreset files, one sub-folder per category
         (default: ~/Library/Application Support/CherryAudio/Minimode/
         Factory Presets/Miniverse Presets)
output   the Mini Moop bank to write (default: miniverse-export.json)

A .minimodepreset is a JUCE ValueTree in its binary form: a "main" node with
the preset's name, and a "pd" child holding the panel (MIDI learn and MPE
settings sit in other children and are dropped, as is the LIMITER). Miniverse
stores most knobs 0..1, CUTOFF as its -5..+5 dial, TUNE and FREQUENCY in
semitones, the contour times 0..16 and GLIDE in milliseconds; they are
converted to Mini Moop's pot positions. The sub-folder becomes the category.
"""

import argparse
import json
import struct
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

DEFAULT_LIBRARY = Path("~/Library/Application Support/CherryAudio/Minimode/Factory Presets/Miniverse Presets")
DEFAULT_OUTPUT = Path("miniverse-export.json")
EXTENSION = ".minimodepreset"

Node = Tuple[str, Dict[str, Any], List[Any]]


# --- JUCE ValueTree binary format (ValueTree::writeToStream) ----------------

def _compressed_int(data: bytes, i: int) -> Tuple[int, int]:
    size = data[i]
    if size > 4:
        raise ValueError(f"bad integer at offset {i}")
    return int.from_bytes(data[i + 1:i + 1 + size], "little", signed=True), i + 1 + size


def _cstring(data: bytes, i: int) -> Tuple[str, int]:
    end = data.index(0, i)
    return data[i:end].decode("utf-8", "replace"), end + 1


def _var(blob: bytes) -> Any:
    kind, body = blob[:1], blob[1:]
    if kind == b"\x01":
        return struct.unpack("<i", body[:4])[0]
    if kind == b"\x02":
        return True
    if kind == b"\x03":
        return False
    if kind == b"\x04":
        return struct.unpack("<d", body[:8])[0]
    if kind == b"\x05":
        return body.rstrip(b"\0").decode("utf-8", "replace")
    if kind == b"\x06":
        return struct.unpack("<q", body[:8])[0]
    return None  # arrays, binary blobs...: nothing the panel uses


def _node(data: bytes, i: int) -> Tuple[Node, int]:
    name, i = _cstring(data, i)
    count, i = _compressed_int(data, i)
    props: Dict[str, Any] = {}
    for _ in range(count):
        key, i = _cstring(data, i)
        size, i = _compressed_int(data, i)
        props[key] = _var(data[i:i + size])
        i += size
    count, i = _compressed_int(data, i)
    children = []
    for _ in range(count):
        child, i = _node(data, i)
        children.append(child)
    return (name, props, children), i


def read_preset(path: Path) -> Tuple[str, Dict[str, Any]]:
    """The preset's name and its "pd" (panel) properties."""
    data = path.read_bytes()
    try:
        (name, props, children), end = _node(data, 0)
    except (IndexError, ValueError, struct.error) as exc:
        raise ValueError(f"{path.name}: not a Miniverse preset ({exc})") from None
    if name != "main" or end != len(data):
        raise ValueError(f"{path.name}: not a Miniverse preset")
    panel = next((c[1] for c in children if c[0] == "pd"), None)
    if panel is None:
        raise ValueError(f"{path.name}: no panel settings")
    return str(props.get("presetName") or path.stem).strip(), panel


# --- Mini Moop's panel laws (src/circuit) ---------------------------------

def _audio_taper(pos: float) -> float:
    return (81.0 ** pos - 1.0) / 80.0  # Passives.h taper::audio, 10 % at half rotation


def _osc3_semitones(pos: float, wide: bool) -> float:
    """Oscillator 3's FREQUENCY offset (semitones) at a knob position 0..1,
    through IC8 (Voice::osc3Ic8): not linear, +/-10.4 with OSC. 3 CONTROL on;
    off (`wide`), R180 joins R181 and the knob spans about 7 octaves."""
    pot, foot = 5.0e3, 3.3e3
    r150, r155, r162, r170 = 1.0e3, 3.01e3, 3.01e3, 15.0e3
    r_freq = 51.0e3 * 15.0e3 / (51.0e3 + 15.0e3) if wide else 51.0e3

    def ic8(x: float) -> float:
        top, bottom = x * pot, (1.0 - x) * pot + foot
        v_wiper, r_wiper = 10.0 * bottom / (top + bottom), top * bottom / (top + bottom)
        v_plus = 10.0 * r155 / (r150 + r155)
        return v_plus - r170 * ((v_wiper - v_plus) / (r_wiper + r_freq) + (10.0 - v_plus) / r162)

    return 12.0 * (ic8(pos) - ic8(0.5))  # R143 51.1K into the 51.1K keyboard input: 1 V an octave


def _invert(f, target: float) -> float:
    lo, hi = 0.0, 1.0  # f increasing on 0..1
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        if f(mid) < target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


# Oscillator 2's FREQUENCY (FrontPanel::frequencyOctaves): linear, 8.4 semitones each side.
OSC2_SEMITONES_PER_MARK = 12.0 * 10.0 * 5.0e3 / (5.0e3 + 3.3e3) * 51.1e3 / 220.0e3 * 0.5 / 7.0
# GLIDE (Glide.h): C6 1 uF through the 5M audio-taper pot, about 0.164 RC an octave.
GLIDE_SECONDS_FULL = 0.164 * 5.0e6 * 1.0e-6

VOICES = (1, 2, 4, 8, 16)  # Miniverse's NUMBER OF VOICES positions


def clamp(v: float, lo: float, hi: float) -> float:
    return min(max(v, lo), hi)


def number(v: float) -> float:
    v = round(float(v), 4)
    return int(v) if v.is_integer() else v


def convert(pd: Dict[str, Any]) -> Dict[str, float]:
    def get(key: str, default: float = 0.0) -> float:
        v = pd.get(key, default)
        return float(v) if isinstance(v, (int, float)) else default

    def pot(key: str, scale: float = 10.0) -> float:  # 0..1 knob -> 0..10 pot
        return number(clamp(get(key) * scale, 0.0, 10.0))

    def switch(key: str) -> int:
        return 1 if get(key) >= 0.5 else 0

    out: Dict[str, float] = {
        "tune": number(clamp(get("tuneKnob"), -2.5, 2.5)),  # semitones both
        "modMix": pot("modMix"),
        "oscMod": switch("oscMod"),
        "osc3Control": switch("osc3cont"),
        "noiseOn": switch("mixerNoiseEnable"),
        "noiseVol": pot("mixerVolNoise"),
        "noiseColor": switch("NoiseType"),
        "filterMod": switch("filtModEnable"),
        "kbd1": switch("filtKeybCont1"),
        "kbd2": switch("filtKeybCont2"),
        "cutoff": number(clamp(get("filterCutoff") + 5.0, 0.0, 10.0)),  # dial -5..+5 -> pot 0..10
        "emphasis": pot("filterEmph"),
        "contourAmt": pot("filterContour"),
        "fSustain": pot("filterSus"),
        "lSustain": pot("AmpSus"),
        "volume": pot("mastVolume"),
        "mainOn": 1,
        "a440": switch("a440enable"),
        "glideOn": switch("GlideSwitch"),
        "decayOn": switch("DecaySwitch"),
        "modAmount": pot("modWhl"),
    }
    for n in (1, 2, 3):
        out[f"osc{n}Range"] = int(clamp(round(get(f"oscRange{n}", 3)), 0, 5))
        out[f"osc{n}Wave"] = int(clamp(round(get(f"oscWaveform{n}", 2)), 0, 5))
        out[f"osc{n}Vol"] = pot(f"mixerVolOsc{n}")
        out[f"osc{n}On"] = switch(f"mixerOscEnable{n}")

    # FREQUENCY in semitones (a smidge over a fifth each way) -> the dial's marks.
    out["osc2Freq"] = number(clamp(get("oscFreq2") / OSC2_SEMITONES_PER_MARK, -7.0, 7.0))
    curve = lambda x: _osc3_semitones(x, wide=not out["osc3Control"])
    pos3 = _invert(curve, clamp(get("oscFreq3"), curve(0.0), curve(1.0)))
    out["osc3Freq"] = number(clamp((pos3 - 0.5) * 14.0, -7.0, 7.0))

    # Contour times 0..16 over the knob's travel -> Mini Moop's 0..10.
    for mv, mm in (("filterAttack", "fAttack"), ("filterDecay", "fDecay"),
                   ("AmpAttack", "lAttack"), ("AmpDecay", "lDecay")):
        out[mm] = pot(mv, 10.0 / 16.0)

    # GLIDE in milliseconds -> the pot giving about that time an octave.
    seconds = max(get("glideKnob"), 0.0) / 1000.0
    out["glide"] = number(10.0 * _invert(_audio_taper, clamp(seconds / GLIDE_SECONDS_FULL, 0.0, 1.0)))

    # The mixer's input: FEEDBACK (1) loops the output back, SIDECHAIN (0) is the host's audio.
    out["extOn"] = switch("mixerExtEnable")
    out["extVol"] = pot("inputVol")
    out["feedback"] = 1 if out["extOn"] and get("inputFeedbackSidechain", 1.0) >= 0.5 else 0

    voices = VOICES[int(clamp(round(get("numbOfVoices")), 0, len(VOICES) - 1))]
    out["voiceMode"] = 1 if voices > 1 else 0
    if voices > 1:
        out["voices"] = int(clamp(voices, 2, 8))
    return out


def build_bank(library: Path) -> Dict[str, Any]:
    if not library.is_dir():
        raise ValueError(f"{library} is not a folder")
    files = sorted(library.rglob("*" + EXTENSION))
    if not files:
        raise ValueError(f"no {EXTENSION} file in {library}")

    categories: Dict[str, List[Dict[str, Any]]] = {}
    for path in files:
        try:
            name, panel = read_preset(path)
        except (OSError, ValueError) as exc:
            print(f"warning: {exc}, skipped", file=sys.stderr)
            continue
        folder = path.parent.relative_to(library).as_posix()
        category = "Uncategorized" if folder == "." else folder.replace("/", " / ")
        categories.setdefault(category, []).append({"name": name, "values": convert(panel)})

    return {
        "format": "MiniMoopBank",
        "version": 1,
        "name": "Miniverse",
        "author": "Cherry Audio",
        "description": "Cherry Audio Miniverse presets, converted for Mini Moop "
                       "(MIDI learn, MPE settings and limiter not converted).",
        "categories": [{"name": c, "presets": sorted(categories[c], key=lambda p: p["name"].lower())}
                       for c in sorted(categories, key=str.lower)],
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Convert Cherry Audio Miniverse's presets to a Mini Moop sound bank.")
    parser.add_argument("library", nargs="?", type=Path, default=DEFAULT_LIBRARY,
                        help=f"folder of {EXTENSION} files (default: {DEFAULT_LIBRARY})")
    parser.add_argument("output", nargs="?", type=Path, default=DEFAULT_OUTPUT,
                        help=f"bank file to write (default: {DEFAULT_OUTPUT})")
    args = parser.parse_args(argv)

    try:
        bank = build_bank(args.library.expanduser())
        output = args.output.expanduser()
        output.write_text(json.dumps(bank, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    count = sum(len(c["presets"]) for c in bank["categories"])
    print(f"Converted {count} presets in {len(bank['categories'])} categories to {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
