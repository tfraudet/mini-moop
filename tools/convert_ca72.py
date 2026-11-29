#!/usr/bin/env python3
"""Convert the CA-72 plug-in's presets to a Mini Moop sound bank.

Usage:
    python3 tools/convert_ca72.py [source] [output]

source  presets.toml, a local file or a URL (default: the CA-72 repository's
        crates/ca72-plugin/sounds/presets.toml on GitHub)
output  the Mini Moop bank to write (default: ca-72-export.json)

CA-72 models the same instrument and saves the panel as its dials print, so
most controls carry over as they are. A control a preset does not name is at
CA-72's default, which is not always Mini Moop's: every converted preset names
the whole panel. CA-72's own additions (LFOs, arpeggiator, macros, DRIVE,
LEVEL, ENTROPY, continuous waveforms...) have no counterpart and are dropped.
The preset's first tag becomes its category.
"""

import argparse
import json
import re
import sys
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

DEFAULT_SOURCE = "https://raw.githubusercontent.com/idlefoundry/ca-72/main/crates/ca72-plugin/sounds/presets.toml"
DEFAULT_OUTPUT = Path("ca-72-export.json")

# CA-72's defaults (crates/ca72-plugin/src/params.rs), choices by index.
CA72_DEFAULTS = {
    "tune": 0.0, "glide": 0.0, "mod_mix": 0.0, "osc_mod": 0, "osc3_control": 1,
    "osc1_range": 3, "osc1_waveform": 2, "osc1_volume": 8.0, "osc1_on": 1,
    "osc2_range": 3, "osc2_waveform": 2, "osc2_frequency": 0.0, "osc2_volume": 8.0, "osc2_on": 0,
    "osc3_range": 3, "osc3_waveform": 2, "osc3_frequency": 0.0, "osc3_volume": 8.0, "osc3_on": 0,
    "ext_on": 0, "ext_volume": 5.0, "noise_on": 0, "noise_volume": 8.0, "noise_type": 0,
    "filter_mod": 0, "keyboard_control_1": 1, "keyboard_control_2": 0,
    "cutoff": 0.0, "emphasis": 0.0, "contour_amount": 5.0,
    "filter_attack": 0.0, "filter_decay": 4.0, "filter_sustain": 5.0,
    "loudness_attack": 0.0, "loudness_decay": 4.0, "loudness_sustain": 8.0,
    "volume": 10.0, "main_output": 1, "a440": 0, "glide_on": 0, "decay_on": 1,
    "mod_wheel": 0.0, "poly": 0, "voices": 4, "feedback": 0.0,
}

# CA-72 key -> Mini Moop parameter ID, for the controls in the same units.
SAME_UNITS = {
    "tune": "tune", "glide": "glide", "mod_mix": "modMix", "osc_mod": "oscMod",
    "osc3_control": "osc3Control", "ext_on": "extOn", "ext_volume": "extVol",
    "noise_on": "noiseOn", "noise_volume": "noiseVol", "noise_type": "noiseColor",
    "filter_mod": "filterMod", "keyboard_control_1": "kbd1", "keyboard_control_2": "kbd2",
    "emphasis": "emphasis", "contour_amount": "contourAmt",
    "filter_attack": "fAttack", "filter_decay": "fDecay", "filter_sustain": "fSustain",
    "loudness_attack": "lAttack", "loudness_decay": "lDecay", "loudness_sustain": "lSustain",
    "volume": "volume", "main_output": "mainOn", "a440": "a440",
    "glide_on": "glideOn", "decay_on": "decayOn", "poly": "voiceMode",
    **{f"osc{n}_{k}": f"osc{n}{m}" for n in (1, 2, 3)
       for k, m in (("range", "Range"), ("waveform", "Wave"), ("volume", "Vol"), ("on", "On"))},
}


def parse_toml(text: str) -> Dict[str, Any]:
    try:
        import tomllib  # Python 3.11+
        return tomllib.loads(text)
    except ImportError:
        pass
    try:
        import tomli
        return tomli.loads(text)
    except ImportError:
        return parse_simple_toml(text)


def parse_value(raw: str, line_no: int) -> Any:
    raw = raw.strip()
    if raw.startswith("["):
        if not raw.endswith("]"):
            raise ValueError(f"line {line_no}: multi-line arrays are not supported")
        items = re.findall(r'"[^"]*"|[^,\s][^,]*', raw[1:-1])
        return [parse_value(i, line_no) for i in items if i.strip()]
    if raw.startswith('"') and raw.endswith('"'):
        return raw[1:-1]
    if raw in ("true", "false"):
        return raw == "true"
    try:
        return int(raw) if re.fullmatch(r"[-+]?\d+", raw) else float(raw)
    except ValueError:
        raise ValueError(f"line {line_no}: unsupported value {raw!r}") from None


def parse_simple_toml(text: str) -> Dict[str, Any]:
    """The TOML presets.toml uses: comments, key = value, [[preset]] and [preset.values]."""
    root: Dict[str, Any] = {}
    table = root
    for line_no, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line == "[[preset]]":
            table = {}
            root.setdefault("preset", []).append(table)
        elif line == "[preset.values]":
            if not root.get("preset"):
                raise ValueError(f"line {line_no}: [preset.values] outside a preset")
            table = root["preset"][-1].setdefault("values", {})
        elif line.startswith("["):
            raise ValueError(f"line {line_no}: unsupported table {line}")
        else:
            key, sep, value = line.partition("=")
            if not sep:
                raise ValueError(f"line {line_no}: expected key = value")
            table[key.strip()] = parse_value(value, line_no)
    return root


def read_source(source: str) -> str:
    if re.match(r"https?://", source):
        # A github.com "blob" page is the HTML viewer: fetch the raw file instead.
        source = re.sub(r"^https://github\.com/([^/]+/[^/]+)/blob/", r"https://raw.githubusercontent.com/\1/", source)
        with urllib.request.urlopen(source, timeout=30) as response:
            return response.read().decode("utf-8")
    return Path(source).expanduser().read_text(encoding="utf-8")


def number(v: float) -> float:
    v = round(float(v), 4)
    return int(v) if v.is_integer() else v


def convert(values: Dict[str, Any]) -> Dict[str, float]:
    p = dict(CA72_DEFAULTS)
    p.update({k: float(v) for k, v in values.items() if isinstance(v, (int, float))})

    out: Dict[str, float] = {mm: number(p[ca]) for ca, mm in SAME_UNITS.items()}
    out["cutoff"] = number(min(max(p["cutoff"] + 5.0, 0.0), 10.0))  # dial -5..+5 -> pot 0..10
    for n in (2, 3):
        # Both store the FREQUENCY pot's position: CA-72 over -7.5..+7.5, Mini Moop -7..+7.
        out[f"osc{n}Freq"] = number(min(max(p[f"osc{n}_frequency"], -7.5), 7.5) * 14.0 / 15.0)
    out["modAmount"] = number(min(max(p["mod_wheel"], 0.0), 1.0) * 10.0)
    out["voices"] = int(min(max(round(p["voices"]), 2), 8))
    # CA-72's FEEDBACK knob sends the output into the mixer's external input;
    # Mini Moop's feedback patch does the same, the input's VOLUME setting the level.
    if p["feedback"] > 0.0:
        out.update(feedback=1, extOn=1, extVol=number(min(p["feedback"], 10.0)))
    else:
        out["feedback"] = 0
    return out


def category_of(tags: List[str]) -> str:
    tag = tags[0].strip() if tags else ""
    if not tag:
        return "Uncategorized"
    return "FX" if tag.lower() == "fx" else tag[:1].upper() + tag[1:]


def build_bank(data: Dict[str, Any]) -> Dict[str, Any]:
    presets = data.get("preset")
    if not isinstance(presets, list) or not presets:
        raise ValueError("no [[preset]] in the source")

    categories: Dict[str, List[Dict[str, Any]]] = {}
    for i, preset in enumerate(presets, 1):
        name = str(preset.get("name", "")).strip()
        if not name:
            print(f"warning: preset {i} has no name, skipped", file=sys.stderr)
            continue
        values = preset.get("values")
        if not isinstance(values, dict):
            print(f"warning: preset {name!r} has no values, skipped", file=sys.stderr)
            continue
        categories.setdefault(category_of(preset.get("tags") or []), []).append(
            {"name": name, "values": convert(values)})

    version = data.get("version")
    return {
        "format": "MiniMoopBank",
        "version": 1,
        "name": "CA-72",
        "author": "Idle Foundry",
        "description": "CA-72 presets" + (f" ({version})" if version else "")
                       + ", converted for Mini Moop (LFOs, arpeggiator, macros, drive and entropy not converted).",
        "categories": [{"name": c, "presets": categories[c]} for c in categories],
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Convert the CA-72 presets to a Mini Moop sound bank.")
    parser.add_argument("source", nargs="?", default=DEFAULT_SOURCE,
                        help="presets.toml file or URL (default: the CA-72 repository on GitHub)")
    parser.add_argument("output", nargs="?", type=Path, default=DEFAULT_OUTPUT,
                        help=f"bank file to write (default: {DEFAULT_OUTPUT})")
    args = parser.parse_args(argv)

    try:
        bank = build_bank(parse_toml(read_source(args.source)))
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
