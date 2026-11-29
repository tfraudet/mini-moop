#!/usr/bin/env python3
"""Convert the Arturia Mini V4 preset library to a Mini Moop sound bank.

Usage:
    python3 tools/convert_arturia_mini_v4.py [library] [output]

library  the Mini V4 preset folder (default: /Library/Arturia/Presets/Mini V4)
output   the Mini Moop bank to write (default: arturia-mini-v4-export.json)

presets.featured.xml lists preset paths such as "/Mini V4/Factory/Factory/Base Bass",
relative to the folder holding the library. Every preset of the library's
preset folder is converted, the featured ones first.

Each preset is a Boost text archive: metadata, then the parameters as
"<length> <name> <value>" with values normalised to 0..1. Only the controls
Mini Moop has are converted; effects, arpeggiator, LFO and modulation matrix
are dropped. The preset's Arturia "Type" becomes its category.
"""

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

DEFAULT_LIBRARY = Path("/Library/Arturia/Presets/Mini V4")
DEFAULT_OUTPUT = Path("arturia-mini-v4-export.json")
INDEX_FILE = "presets.featured.xml"
ARCHIVE_TAG = b"serialization::archive"


def read_preset(path: Path) -> Tuple[Dict[str, str], Dict[str, float]]:
    """Returns (metadata, parameters) of an Arturia preset archive."""
    data = path.read_bytes()
    if ARCHIVE_TAG not in data[:64]:
        raise ValueError(f"not an Arturia preset archive: {path}")

    # Boost writes strings as "<byte length> <bytes>", so a name is matched
    # with its own length: "5 Glide" never matches inside "11 LegatoGlide".
    params: Dict[str, float] = {}
    for m in re.finditer(rb"(?<![^ ])(\d+) ", data):
        start = m.end()
        name = data[start:start + int(m.group(1))]
        value = re.match(rb" (-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)(?= |$)", data[start + len(name):])
        if value and re.fullmatch(rb"[A-Za-z_][A-Za-z0-9_ ]*", name or b"-"):
            params.setdefault(name.decode("ascii"), float(value.group(1)))

    meta: Dict[str, str] = {}
    for key in ("OriginalPresetName", "Type", "Subtype"):
        tag = f" {len(key)} {key} ".encode()
        at = data.find(tag)
        if at < 0:
            continue
        m = re.match(rb"(\d+) ", data[at + len(tag):])
        if m:
            start = at + len(tag) + m.end()
            meta[key] = data[start:start + int(m.group(1))].decode("utf-8", "replace").strip()
    return meta, params


def featured_presets(library: Path) -> List[Path]:
    index = library / INDEX_FILE
    if not index.is_file():
        return []
    try:
        root = ET.parse(index).getroot()
    except ET.ParseError as exc:
        raise ValueError(f"cannot read {index}: {exc}") from exc

    paths = []
    for item in root.iter("item"):
        reference = item.get("path", "").strip().lstrip("/")
        if not reference:
            continue
        # "/Mini V4/Factory/..." starts with the library's own folder name.
        parts = Path(reference).parts
        candidate = library.joinpath(*parts[1:]) if parts and parts[0] == library.name else library / reference
        if candidate.is_file():
            paths.append(candidate)
        else:
            print(f"warning: {index.name} lists a missing preset: {item.get('path')}", file=sys.stderr)
    return paths


def pot(v: float) -> float:
    return round(min(max(v, 0.0), 1.0) * 10.0, 3)


def choice(v: float, last: int) -> int:
    return int(round(min(max(v, 0.0), 1.0) * last))


def switch(v: float) -> int:
    return int(v >= 0.5)


def convert(p: Dict[str, float]) -> Dict[str, float]:
    """Maps Arturia's normalised parameters onto Mini Moop parameter IDs and units."""
    out: Dict[str, float] = {}

    def put(key: str, source: str, f) -> None:
        if source in p:
            out[key] = f(p[source])

    put("glide", "Glide", pot)
    # Arturia's GlideOn is never set in the presets: glide is on whenever
    # the GLIDE knob is up.
    if "Glide" in p:
        out["glideOn"] = int(p.get("GlideOn", 0.0) >= 0.5 or p["Glide"] > 0.001)
    put("modMix", "VCO_FMModMix", pot)
    put("oscMod", "VCO_FMOn", switch)
    put("filterMod", "FMCompute", switch)
    put("osc3Control", "VCO_Osc3Control", switch)
    depth = max(p.get("VCO_FMAmount", 0.0), p.get("VST3_CtrlModWheel", 0.0))
    if "VCO_FMAmount" in p or "VST3_CtrlModWheel" in p:
        out["modAmount"] = pot(depth)

    for n in (1, 2, 3):
        put(f"osc{n}Range", f"VCO_RangeOsc{n}", lambda v: choice(v, 5))
        put(f"osc{n}Wave", f"VCO_WaveOsc{n}", lambda v: choice(v, 5))
        if n > 1:
            put(f"osc{n}Freq", f"VCO_CoarseOsc{n}", lambda v: round((min(max(v, 0.0), 1.0) - 0.5) * 14.0, 3))
        put(f"osc{n}Vol", f"VCO_LevelOsc{n}", pot)
        put(f"osc{n}On", f"VCO_OnOsc{n}", switch)

    put("noiseVol", "VCO_LevelNoise", pot)
    put("noiseOn", "VCO_OnNoise", switch)
    put("noiseColor", "VCO_NoiseType", switch)
    # Arturia's EXT. IN feedback knob is Mini Moop's feedback patch with the
    # external input's mixer level.
    if "ExtInFeedback" in p:
        on = int(p["ExtInFeedback"] > 0.001)
        out.update(feedback=on, extOn=on, extVol=pot(p["ExtInFeedback"]) if on else 0)

    put("cutoff", "VCF_Cutoff", pot)
    put("emphasis", "VCF_Emphasis", pot)
    put("contourAmt", "VCF_EnvAmount", pot)
    put("kbd1", "VCF_KbdControl1", switch)
    put("kbd2", "VCF_KbdControl2", switch)
    put("fAttack", "VcfEnv_Attack", pot)
    put("fDecay", "VcfEnv_Decay", pot)
    put("fSustain", "VcfEnv_Sustain", pot)
    put("lAttack", "VcaEnv_Attack", pot)
    put("lDecay", "VcaEnv_Decay", pot)
    put("lSustain", "VcaEnv_Sustain", pot)
    put("decayOn", "ReleaseOn", switch)

    put("volume", "Synth_Master_Volume", pot)
    put("bendRange", "PitchBendRange", lambda v: choice(v, 11) + 1)
    # PlayMode: the mono settings sit below 0.5, the poly ones above.
    put("voiceMode", "PlayMode", switch)

    return {k: (int(v) if float(v).is_integer() else v) for k, v in out.items()}


def build_bank(library: Path) -> Dict[str, Any]:
    preset_dir = library / "Factory"
    if not preset_dir.is_dir():
        raise ValueError(f"{preset_dir} not found")
    files = featured_presets(library)
    seen = {f.resolve() for f in files}
    files += sorted((f for f in preset_dir.rglob("*") if f.is_file() and not f.name.startswith(".")
                     and f.resolve() not in seen), key=lambda f: f.name.casefold())
    if not files:
        raise ValueError(f"no preset found in {library}")

    categories: Dict[str, List[Dict[str, Any]]] = {}
    for f in files:
        try:
            meta, params = read_preset(f)
        except (OSError, ValueError) as exc:
            print(f"warning: skipped {f}: {exc}", file=sys.stderr)
            continue
        values = convert(params)
        if not values:
            print(f"warning: skipped {f}: no Mini V parameter found", file=sys.stderr)
            continue
        category = meta.get("Type") or "Uncategorized"
        categories.setdefault(category, []).append({"name": meta.get("OriginalPresetName") or f.name,
                                                    "values": values})

    return {
        "format": "MiniMoopBank",
        "version": 1,
        "name": "Arturia Mini V4",
        "author": "Arturia",
        "description": "Arturia Mini V4 presets, converted for Mini Moop (effects, arpeggiator and modulation matrix not converted).",
        "categories": [{"name": c, "presets": categories[c]} for c in sorted(categories, key=str.casefold)],
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Convert the Arturia Mini V4 preset library to a Mini Moop sound bank.")
    parser.add_argument("library", nargs="?", type=Path, default=DEFAULT_LIBRARY,
                        help=f"Mini V4 preset folder (default: {DEFAULT_LIBRARY})")
    parser.add_argument("output", nargs="?", type=Path, default=DEFAULT_OUTPUT,
                        help=f"bank file to write (default: {DEFAULT_OUTPUT})")
    args = parser.parse_args(argv)

    library = args.library.expanduser()
    if not library.is_dir():
        parser.error(f"library folder not found: {library}")
    try:
        bank = build_bank(library)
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
