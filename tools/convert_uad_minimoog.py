#!/usr/bin/env python3
"""Convert UAD Minimoog NKS factory presets to a Mini Moop sound bank.

Usage: python3 tools/convert_uad_minimoog.py [library] [output]

The NKS RIFF file contains MessagePack metadata and a VST3 state containing
the UAD panel as JSON. Envelope times are interpreted as seconds; oscillator
tuning is mapped from UAD's +/-8 range to Mini Moop's +/-7 dial marks.
LFO, alternate modulation sources, velocity and trigger options are omitted.
"""

import argparse
import json
import math
import struct
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

DEFAULT_LIBRARY = Path("/Library/Application Support/Universal Audio/Plug-Ins/"
                       "uaudio_minimoog.lunacomponent/extras/nks")
DEFAULT_OUTPUT = Path("uad-minimoog-export.json")


def read_msgpack(data: bytes) -> Any:
    """Read the MessagePack types used by NKS metadata without dependencies."""
    pos = 0

    def take(n: int) -> bytes:
        nonlocal pos
        if n < 0 or pos + n > len(data):
            raise ValueError("truncated MessagePack metadata")
        result = data[pos:pos + n]
        pos += n
        return result

    def integer(n: int) -> int:
        return int.from_bytes(take(n), "big")

    def mapping(count: int, depth: int) -> Dict[Any, Any]:
        result: Dict[Any, Any] = {}
        for _ in range(count):
            key = parse(depth + 1)
            result[key] = parse(depth + 1)
        return result

    def parse(depth: int = 0) -> Any:
        if depth > 64:
            raise ValueError("MessagePack metadata is too deeply nested")
        tag = integer(1)
        if tag <= 0x7f:
            return tag
        if tag >= 0xe0:
            return tag - 256
        if 0xa0 <= tag <= 0xbf:
            return take(tag & 31).decode("utf-8")
        if 0x90 <= tag <= 0x9f:
            return [parse(depth + 1) for _ in range(tag & 15)]
        if 0x80 <= tag <= 0x8f:
            return mapping(tag & 15, depth)
        if tag in (0xc0, 0xc2, 0xc3):
            return {0xc0: None, 0xc2: False, 0xc3: True}[tag]
        if tag in (0xcc, 0xcd, 0xce, 0xcf):
            return integer({0xcc: 1, 0xcd: 2, 0xce: 4, 0xcf: 8}[tag])
        if tag in (0xd0, 0xd1, 0xd2, 0xd3):
            return int.from_bytes(take({0xd0: 1, 0xd1: 2, 0xd2: 4, 0xd3: 8}[tag]),
                                  "big", signed=True)
        if tag in (0xca, 0xcb):
            return struct.unpack(">f" if tag == 0xca else ">d", take(4 if tag == 0xca else 8))[0]
        if tag in (0xd9, 0xda, 0xdb):
            return take(integer({0xd9: 1, 0xda: 2, 0xdb: 4}[tag])).decode("utf-8")
        if tag in (0xc4, 0xc5, 0xc6):
            return take(integer({0xc4: 1, 0xc5: 2, 0xc6: 4}[tag]))
        if tag in (0xdc, 0xdd):
            return [parse(depth + 1) for _ in range(integer(2 if tag == 0xdc else 4))]
        if tag in (0xde, 0xdf):
            return mapping(integer(2 if tag == 0xde else 4), depth)
        raise ValueError(f"unsupported MessagePack tag 0x{tag:02x}")

    result = parse()
    if pos != len(data):
        raise ValueError("extra data in MessagePack metadata")
    return result


def riff_chunks(data: bytes) -> Dict[bytes, bytes]:
    if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"NIKS":
        raise ValueError("not an NKS RIFF file")
    if struct.unpack_from("<I", data, 4)[0] + 8 != len(data):
        raise ValueError("invalid RIFF length")
    chunks: Dict[bytes, bytes] = {}
    pos = 12
    while pos < len(data):
        if pos + 8 > len(data):
            raise ValueError("truncated RIFF chunk header")
        tag, size = struct.unpack_from("<4sI", data, pos)
        pos += 8
        if pos + size + (size & 1) > len(data):
            raise ValueError("truncated RIFF chunk")
        if tag in chunks:
            raise ValueError(f"duplicate RIFF chunk {tag!r}")
        chunks[tag] = data[pos:pos + size]
        pos += size + (size & 1)
    return chunks


def read_preset(path: Path) -> Tuple[str, str, Dict[str, Any]]:
    try:
        chunks = riff_chunks(path.read_bytes())
        nisi = chunks[b"NISI"]
        if nisi[:4] != b"\x01\x00\x00\x00":
            raise ValueError("unsupported NKS metadata version")
        metadata = read_msgpack(nisi[4:])
        if not isinstance(metadata, dict) or "UADx Moog Minimoog Synth" not in metadata.get("bankchain", []):
            raise ValueError("not a UAD Minimoog preset")

        # The first payload is the active state; alternate_state follows it.
        # UBJSON typed byte array: key, [$i#I, big-endian int16 byte count.
        state = chunks[b"PCHK"]
        marker = b"plugin_state_payload[$i#I"
        start = state.find(marker)
        if start < 0:
            raise ValueError("missing plugin state payload")
        start += len(marker)
        if start + 2 > len(state):
            raise ValueError("truncated plugin state length")
        size = int.from_bytes(state[start:start + 2], "big", signed=True)
        start += 2
        if size <= 0 or start + size > len(state):
            raise ValueError("invalid plugin state length")
        payload = json.loads(state[start:start + size].rstrip(b"\0").decode("utf-8"))
        controls = payload["controls"]
        if not isinstance(controls, dict) or not controls:
            raise ValueError("empty plugin controls")
        values = {key: entry["real_value"] for key, entry in controls.items()}
        types = metadata.get("types", [])
        category = types[0][0] if types and types[0] else "Uncategorized"
        name = metadata.get("name")
        if not isinstance(name, str) or not name.strip() or not isinstance(category, str):
            raise ValueError("invalid preset name or category")
        return name.strip(), category.strip() or "Uncategorized", values
    except (KeyError, TypeError, IndexError, UnicodeError, json.JSONDecodeError, struct.error) as exc:
        raise ValueError(f"{path.name}: invalid UAD preset ({exc})") from exc
    except ValueError as exc:
        raise ValueError(f"{path.name}: {exc}") from exc


def number(value: float, low: float, high: float) -> float:
    value = round(min(max(value, low), high), 4)
    return int(value) if value.is_integer() else value


def contour_position(seconds: float) -> float:
    # Mini Moop's attack display and decay both use tau = (130 + 1M*taper)*10uF.
    taper = min(max((seconds - 0.0013) / 10.0, 0.0), 1.0)
    return number(10.0 * math.log1p(80.0 * taper) / math.log(81.0), 0.0, 10.0)


POTS = {
    "glide": "glide", "modmix": "modMix", "modamt": "modAmount",
    "extmix": "extVol", "noisemix": "noiseVol", "filtres": "emphasis",
    "filtcontamt": "contourAmt", "fenvsustain": "fSustain",
    "aenvsustain": "lSustain", "volume": "volume",
    **{f"osc{n}mix": f"osc{n}Vol" for n in (1, 2, 3)},
}
SWITCHES = {
    "glideon": "glideOn", "oscmod": "oscMod", "osc3ctrlon": "osc3Control",
    "exton": "extOn", "noiseon": "noiseOn", "noisepink": "noiseColor",
    "filtmod": "filterMod", "filtkbd13": "kbd1", "filtkbd23": "kbd2",
    "decayon": "decayOn", "power": "mainOn", "extfbonoff": "feedback",
    **{f"osc{n}on": f"osc{n}On" for n in (1, 2, 3)},
}
TIMES = {"fenvattack": "fAttack", "fenvdecay": "fDecay",
         "aenvattack": "lAttack", "aenvdecay": "lDecay"}


def convert(values: Dict[str, Any]) -> Dict[str, float]:
    required = set(POTS) | set(SWITCHES) | set(TIMES) | {
        "tune", "filtcutoff", "pbrange", "osc2tune", "osc3tune",
        *(f"osc{n}{suffix}" for n in (1, 2, 3) for suffix in ("oct", "type")),
    }
    for key in required:
        value = values.get(key)
        if not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"missing or invalid control {key}")
    out = {target: number(float(values[source]), 0.0, 10.0) for source, target in POTS.items()}
    out.update({target: int(values[source] >= 0.5) for source, target in SWITCHES.items()})
    out.update({target: contour_position(values[source]) for source, target in TIMES.items()})
    out["tune"] = number(float(values["tune"]), -2.5, 2.5)
    out["cutoff"] = number(float(values["filtcutoff"]) + 5.0, 0.0, 10.0)
    out["bendRange"] = int(number(float(values["pbrange"]) + 1.0, 1.0, 12.0))
    for n in (1, 2, 3):
        out[f"osc{n}Range"] = int(number(float(values[f"osc{n}oct"]), 0.0, 5.0))
        out[f"osc{n}Wave"] = int(number(float(values[f"osc{n}type"]), 0.0, 5.0))
        if n > 1:
            out[f"osc{n}Freq"] = number(float(values[f"osc{n}tune"]) * 7.0 / 8.0, -7.0, 7.0)
    return out


def build_bank(library: Path) -> Dict[str, Any]:
    if not library.is_dir():
        raise ValueError(f"{library} is not a folder")
    files = sorted(library.rglob("*.nksf"), key=lambda p: str(p).casefold())
    if not files:
        raise ValueError(f"no .nksf files in {library}")
    categories: Dict[str, List[Dict[str, Any]]] = {}
    for path in files:
        try:
            name, category, controls = read_preset(path)
            values = convert(controls)
        except (OSError, ValueError) as exc:
            print(f"warning: {path}: {exc}; skipped", file=sys.stderr)
            continue
        categories.setdefault(category, []).append({"name": name, "values": values})
    if not categories:
        raise ValueError("no valid UAD Minimoog presets found")
    return {
        "format": "MiniMoopBank", "version": 1, "name": "UAD Minimoog",
        "author": "Universal Audio",
        "description": "UAD Minimoog presets converted for Mini Moop (LFO, alternate modulation sources, "
                       "velocity and trigger options not converted).",
        "categories": [{"name": category, "presets": sorted(categories[category], key=lambda p: p["name"].casefold())}
                       for category in sorted(categories, key=str.casefold)],
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", nargs="?", type=Path, default=DEFAULT_LIBRARY,
                        help=f"folder of NKS presets (default: {DEFAULT_LIBRARY})")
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
    count = sum(len(category["presets"]) for category in bank["categories"])
    print(f"Converted {count} presets in {len(bank['categories'])} categories to {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
