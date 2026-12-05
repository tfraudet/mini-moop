#!/usr/bin/env python3
"""Downloads hardware references and writes their sidecars.

    python tools/compare/fetch_refs.py ca72 [--dest DIR] [slug ...]

Source `ca72`: Idle Foundry's CA-72 comparison
(https://www.idlefoundry.com/ca-72/comparison): a Behringer MODEL D (a
Minimoog Model D clone, not a Moog) recorded at 48 kHz / 24-bit, each take
with its panel settings. The audio carries no licence (© Idle Foundry Ltd):
it is kept in DIR (default build/refs, outside version control) and is not
redistributed; only the sidecars (settings, URLs, checksums) are committed.

The waveform and range takes use the hardware panel as photographed (filter
fully open, EMPHASIS 0, VOLUME 8). For the filter takes, settings.toml holds
CA-72's own fitted controls, so the cutoff / emphasis are taken from the
take's name (the hardware knob) instead.

Standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "https://www.idlefoundry.com/media/ca-72/comparison"
PAGE = "https://www.idlefoundry.com/ca-72/comparison"
LICENSE = "none stated (© Idle Foundry Ltd): local analysis only, do not redistribute"

# v1 scope: one oscillator, held note
WAVES = ["triangle", "triangle-saw-hybrid", "sawtooth", "square", "wide-rectangle", "narrow-rectangle"]
RANGES = ["sawtooth-32ft", "sawtooth-16ft", "sawtooth-8ft", "sawtooth-4ft", "sawtooth-2ft"]
# filter takes: the knobs named by the take (CUTOFF 0 on the -5..+5 dial = 5 here);
# the emphasis takes are at CUTOFF 0, as CA-72's fitted 0.07..0.1 suggests
FILTERS = {"filter-cutoff-0": {"cutoff": 5.0, "emphasis": 0.0}, "filter-cutoff-minus-2": {"cutoff": 3.0, "emphasis": 0.0},
           "filter-emphasis-4": {"cutoff": 5.0, "emphasis": 4.0}, "filter-emphasis-8": {"cutoff": 5.0, "emphasis": 8.0},
           # KEYBOARD CONTROL 1 and 2 on; the photo shows CUTOFF 0, EMPHASIS 0
           "keyboard-tracking": {"cutoff": 5.0, "emphasis": 0.0}}
DEFAULT_SLUGS = WAVES + RANGES + list(FILTERS)

# CA-72 settings.toml key -> (Mini Moop preset key, conversion)
SAME = lambda v: v  # noqa: E731
CA72_KEYS = {
    "cutoff": ("cutoff", lambda v: v + 5.0),      # CA-72 / the panel: -5..+5; Mini Moop: 0..10
    "emphasis": ("emphasis", SAME), "contour_amount": ("contourAmt", SAME),
    "keyboard_control_1": ("kbd1", SAME), "keyboard_control_2": ("kbd2", SAME),
    "filter_attack": ("fAttack", SAME), "filter_decay": ("fDecay", SAME), "filter_sustain": ("fSustain", SAME),
    "loudness_attack": ("lAttack", SAME), "loudness_decay": ("lDecay", SAME), "loudness_sustain": ("lSustain", SAME),
    "osc_mod": ("oscMod", SAME), "filter_mod": ("filterMod", SAME), "osc3_control": ("osc3Control", SAME),
    "mod_mix": ("modMix", SAME), "glide": ("glide", SAME), "glide_on": ("glideOn", SAME),
    "decay_on": ("decayOn", SAME), "volume": ("volume", SAME), "main_output": ("mainOn", SAME),
    "a440": ("a440", SAME), "feedback": ("feedback", SAME),
    "noise_on": ("noiseOn", SAME), "noise_volume": ("noiseVol", SAME), "noise_type": ("noiseColor", SAME),
    "ext_on": ("extOn", SAME), "ext_volume": ("extVol", SAME),
    "osc2_frequency": ("osc2Freq", SAME), "osc3_frequency": ("osc3Freq", SAME),
}
for i in (1, 2, 3):
    CA72_KEYS |= {f"osc{i}_on": (f"osc{i}On", SAME), f"osc{i}_range": (f"osc{i}Range", SAME),
                  f"osc{i}_waveform": (f"osc{i}Wave", SAME), f"osc{i}_volume": (f"osc{i}Vol", SAME)}
# CA-72 extras that change the sound when not at these values
CA72_NEUTRAL = {"drive": 0, "entropy": 0, "osc1_shape": 0, "osc1_shape_mod": 0, "osc2_shape": 0,
                "osc2_shape_mod": 0, "osc3_shape": 0, "osc3_shape_mod": 0, "unison": 0, "double": 0,
                "doubled": 0, "spread": 0, "filter_mode": 0, "inner": 0, "level": 0}


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "minimoop-compare/1"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def parse_values(toml: str) -> dict:
    """The [values] table of a CA-72 settings file (flat numbers only)."""
    out, inside = {}, False
    for line in toml.splitlines():
        line = line.split("#", 1)[0].strip()
        if line.startswith("["):
            inside = line == "[values]"
        elif inside and "=" in line:
            k, v = (s.strip() for s in line.split("=", 1))
            try:
                out[k] = float(v)
            except ValueError:
                pass
    return out


def convert(ca: dict) -> tuple[dict, list[str]]:
    values, warnings = {}, []
    for k, v in ca.items():
        if k in CA72_KEYS:
            key, f = CA72_KEYS[k]
            values[key] = round(f(v), 4)
        elif k in CA72_NEUTRAL and v != CA72_NEUTRAL[k]:
            warnings.append(f"{k} = {v} (CA-72 only, not modelled here)")
    return values, warnings


def fetch_ca72(slugs: list[str], dest: pathlib.Path, refs: pathlib.Path) -> int:
    index = json.loads(get(f"{BASE}/verification.json"))
    cases = {c["slug"]: c for c in index["cases"]}
    errors = 0
    for slug in slugs:
        if slug not in cases:
            print(f"{slug}: not in {BASE}/verification.json", file=sys.stderr)
            errors += 1
            continue
        d = dest / "ca72" / slug
        d.mkdir(parents=True, exist_ok=True)
        flac = d / "hardware.flac"
        if not flac.exists():
            flac.write_bytes(get(f"{BASE}/{slug}/hardware.flac"))
        toml = get(f"{BASE}/{slug}/settings.toml").decode()
        (d / "settings.toml").write_text(toml)
        prov = json.loads(get(f"{BASE}/{slug}/provenance.json"))
        (d / "provenance.json").write_text(json.dumps(prov, indent=1))

        values, warnings = convert(parse_values(toml))
        values.pop("tune", None)  # the pitch is matched to the recording
        values |= FILTERS.get(slug, {})
        expected = prov.get("pcm_sha256", {}).get("hardware.flac")
        sha = hashlib.sha256(flac.read_bytes()).hexdigest()
        note = "panel as photographed" if slug not in FILTERS else \
            "cutoff / emphasis from the take's name (settings.toml holds CA-72's fitted values)"
        side = {
            "name": f"ca72-{slug}",
            "description": f"Behringer MODEL D, '{prov.get('example', slug)}', take {prov.get('hardware_round', '?')}; {note}",
            "audio": f"ca72/{slug}/hardware.flac",
            "source": f"{PAGE} ({BASE}/{slug}/)",
            "license": LICENSE,
            "photo": f"{BASE}/{slug}/model-d-1600.webp",
            "file_sha256": sha,
            "pcm_sha256": expected,  # published by Idle Foundry, of the decoded samples
            "values": values,
            "unknown": [],
        }
        if warnings:
            side["warnings"] = warnings
        (refs / f"ca72-{slug}.json").write_text(json.dumps(side, indent=1) + "\n")
        print(f"{slug}: {flac} ({flac.stat().st_size // 1024} KiB){'  ' + '; '.join(warnings) if warnings else ''}")
    return errors


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", choices=["ca72"])
    ap.add_argument("slugs", nargs="*", help=f"default: {' '.join(DEFAULT_SLUGS)}")
    ap.add_argument("--dest", type=pathlib.Path, default=ROOT / "build/refs")
    args = ap.parse_args(argv)
    refs = HERE / "refs"
    refs.mkdir(exist_ok=True)
    return 1 if fetch_ca72(args.slugs or DEFAULT_SLUGS, args.dest.expanduser(), refs) else 0


if __name__ == "__main__":
    sys.exit(main())
