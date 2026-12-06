#!/usr/bin/env python3
"""Downloads hardware references and writes their sidecars.

    python tools/compare/fetch_refs.py ca72 [--dest DIR] [slug ...]
    python tools/compare/fetch_refs.py legowelt [--dest DIR] [sample ...]
    python tools/compare/fetch_refs.py gearspace --zip model-d.zip [--dest DIR]

Source `ca72`: Idle Foundry's CA-72 comparison
(https://www.idlefoundry.com/ca-72/comparison): a Behringer MODEL D (a
Minimoog Model D clone, not a Moog) recorded at 48 kHz / 24-bit, each take
with its panel settings. The audio carries no licence (© Idle Foundry Ltd):
it is kept in DIR (default build/refs, outside version control) and is not
redistributed. The sidecars go to tools/compare/refs, which git ignores too.

The waveform and range takes use the hardware panel as photographed (filter
fully open, EMPHASIS 0, VOLUME 8). For the filter takes, settings.toml holds
CA-72's own fitted controls, so the cutoff / emphasis are taken from the
take's name (the hardware knob) instead.

Source `legowelt`: Legowelt's free Minimoog sample pack (2018): "my 1970s
era Moog MINIMOOG Serial number#5529 produced in Williamsville N.Y", 223
16-bit / 44.1 kHz WAV of played patches, no settings and no licence beyond
"Use its brute discrete analog power in your own sampler!". A real Moog, so
the few single-oscillator held notes are worth comparing, with their
settings estimated (`unknown`). Kept in DIR/legowelt, not redistributed.

Source `gearspace`: the hardware Model D takes shared in the Gearspace thread
"Software Minimoog Shootout" (recorded through a UA Apollo, no preamp;
44.1 kHz / 24-bit AIFF), which go with the YouTube video "Minimoog Softsynth
Shootout: Diva MiniV3 Monark Legend Minimonsta vs Model D". The zip is
downloaded by hand from the thread (--zip). Each file chains several patches
played from MIDI; the sidecars point at the single-oscillator passes (C2 then
C3 held 7.6 s) through `window`. Their settings were checked on the audio,
not taken from a panel sheet. Kept in DIR/gearspace, not redistributed.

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
import zipfile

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


LEGOWELT_TRANSFER = ("f1471b9a8a28ab96a7a8b7b4ee28332020180329170955", "1b03c9")  # https://we.tl/AjC4FCLeMv
LEGOWELT_PAGE = "https://www.synthtopia.com/content/2018/03/30/free-legowelt-minimoog-sample-library-features-uncorrupted-walnut-wooden-sensuality/"
LEGOWELT_LICENSE = 'none stated ("Use its brute discrete analog power in your own sampler!"): local analysis only'
# the single-oscillator held notes found in the pack (open-filter sawtooth, by
# their spectrum and waveform); the rest are multi-oscillator or moving patches.
# SYNTH-Senstrillia2 looked like the triangle/saw hybrid but fits only with
# EMPHASIS ~9 and stays KO in the bass: not a plain single oscillator.
NEUTRAL = {"osc1On": 1, "osc2On": 0, "osc3On": 0, "osc1Vol": 8, "noiseOn": 0, "extOn": 0, "emphasis": 0,
           "contourAmt": 0, "kbd1": 0, "kbd2": 0, "lAttack": 0, "lSustain": 10, "volume": 8}
LEGOWELT = {
    "SYNTH-SimpleWave1": {"values": NEUTRAL | {"osc1Wave": 2, "cutoff": 10}, "unknown": ["osc1Wave", "cutoff"]},
    "SYNTH-SimpleWave2": {"values": NEUTRAL | {"osc1Wave": 2, "cutoff": 10}, "unknown": ["osc1Wave", "cutoff"]},
}


def fetch_legowelt(names: list[str], dest: pathlib.Path, refs: pathlib.Path) -> int:
    d = dest / "legowelt"
    zpath = d / "legowelt-minimoog.zip"
    if not zpath.exists():
        d.mkdir(parents=True, exist_ok=True)
        tid, sec = LEGOWELT_TRANSFER
        req = urllib.request.Request(f"https://wetransfer.com/api/v4/transfers/{tid}/download",
                                     data=json.dumps({"security_hash": sec, "intent": "entire_transfer"}).encode(),
                                     headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as r:
            link = json.loads(r.read())["direct_link"]
        zpath.write_bytes(get(link))
    wav = d / "wav"
    wav.mkdir(exist_ok=True)
    with zipfile.ZipFile(zpath) as z:  # flat names only: nothing outside wav/
        for info in z.infolist():
            name = pathlib.PurePosixPath(info.filename).name
            if info.filename.startswith("__MACOSX") or not name.lower().endswith((".wav", ".txt")):
                continue
            target = wav / name
            if not target.exists():
                target.write_bytes(z.read(info))
    errors = 0
    for n in names:
        f = wav / f"{n}.wav"
        if n not in LEGOWELT or not f.exists():
            print(f"{n}: not a known single-oscillator sample of the pack", file=sys.stderr)
            errors += 1
            continue
        side = {
            "name": f"legowelt-{n}",
            "description": "Moog Minimoog #5529 (1970s, Williamsville N.Y.), Legowelt's sample pack; "
                           "a played patch: settings estimated",
            "audio": f"legowelt/wav/{n}.wav",
            "source": LEGOWELT_PAGE,
            "license": LEGOWELT_LICENSE,
            "file_sha256": hashlib.sha256(f.read_bytes()).hexdigest(),
            **LEGOWELT[n],
        }
        (refs / f"legowelt-{n}.json").write_text(json.dumps(side, indent=1) + "\n")
        print(f"{n}: {f}")
    return errors


GEARSPACE_PAGE = "https://gearspace.com/threads/software-minimoog-shootout.1147110/"
GEARSPACE_LICENSE = "none stated (shared in a forum thread for comparison): local analysis only"
GEARSPACE_DESC = ("Minimoog Model D (version not stated), Gearspace shootout take {file!r} {t0}-{t1} s: "
                  "{what}; C2 then C3 held from MIDI. Settings checked on the audio; mixer level 10 from the "
                  "audio (the video notes' ~5 does not fit)")
# window: the single-oscillator pass of a file that chains several patches.
# Mixer level: the video notes say about 5, but the audio says 10. A fit of osc1Vol on the
# sawtooth's spectrum gives 9.9, the triangle's wants 10 or more, and the passes' levels against
# the sawtooth (square +4.0 dB, triangle -0.2 dB) are the VST's at VOLUME 10 (at 5: +4.6, -0.8).
GEARSPACE = {
    "saw": {"file": "Model D#02.aif", "window": [3.5, 25.0], "what": "one sawtooth, filter open",
            "values": NEUTRAL | {"osc1Wave": 2, "osc1Vol": 10, "cutoff": 10}, "unknown": []},
    # its odd harmonics dip 5-14 dB between 2 and 8 kHz then recover: not a low-pass (a fit on them
    # gives cutoff 10), so the filter is taken as open like the other passes
    "square": {"file": "Model D#03 1.aif", "window": [29.5, 51.0], "what": "one square, filter open",
               "values": NEUTRAL | {"osc1Wave": 3, "osc1Vol": 10, "cutoff": 10}, "unknown": []},
    "triangle": {"file": "Model D#03 2.aif", "window": [1.3, 23.0], "what": "one triangle, filter open",
                 "values": NEUTRAL | {"osc1Wave": 0, "osc1Vol": 10, "cutoff": 10}, "unknown": []},
}


def fetch_gearspace(names: list[str], zpath: pathlib.Path | None, dest: pathlib.Path, refs: pathlib.Path) -> int:
    d = dest / "gearspace" / "aif"
    if zpath:
        d.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zpath) as z:  # flat names only: nothing outside aif/
            for info in z.infolist():
                name = pathlib.PurePosixPath(info.filename).name
                if not info.filename.startswith("__MACOSX") and name.lower().endswith((".aif", ".aiff", ".wav")):
                    (d / name).write_bytes(z.read(info))
    errors = 0
    for n in names:
        spec = GEARSPACE.get(n)
        f = d / spec["file"] if spec else None
        if not spec or not f.exists():
            print(f"{n}: unknown take, or {f} missing (give --zip, from {GEARSPACE_PAGE})", file=sys.stderr)
            errors += 1
            continue
        t0, t1 = spec["window"]
        side = {
            "name": f"gearspace-{n}",
            "description": GEARSPACE_DESC.format(file=spec["file"], t0=t0, t1=t1, what=spec["what"]),
            "audio": f"gearspace/aif/{spec['file']}",
            "window": spec["window"],
            "source": GEARSPACE_PAGE,
            "license": GEARSPACE_LICENSE,
            "file_sha256": hashlib.sha256(f.read_bytes()).hexdigest(),
            "values": spec["values"],
            "unknown": spec["unknown"],
        }
        (refs / f"gearspace-{n}.json").write_text(json.dumps(side, indent=1) + "\n")
        print(f"{n}: {f} [{t0}, {t1}] s")
    return errors


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", choices=["ca72", "legowelt", "gearspace"])
    ap.add_argument("slugs", nargs="*", help=f"ca72 default: {' '.join(DEFAULT_SLUGS)}; "
                                              f"legowelt default: {' '.join(LEGOWELT)}; "
                                              f"gearspace default: {' '.join(GEARSPACE)}")
    ap.add_argument("--dest", type=pathlib.Path, default=ROOT / "build/refs")
    ap.add_argument("--zip", type=pathlib.Path, help="gearspace: the zip downloaded from the thread")
    args = ap.parse_args(argv)
    refs = HERE / "refs"
    refs.mkdir(exist_ok=True)
    if args.source == "gearspace":
        z = args.zip.expanduser() if args.zip else None
        return 1 if fetch_gearspace(args.slugs or list(GEARSPACE), z, args.dest.expanduser(), refs) else 0
    if args.source == "legowelt":
        return 1 if fetch_legowelt(args.slugs or list(LEGOWELT), args.dest.expanduser(), refs) else 0
    return 1 if fetch_ca72(args.slugs or DEFAULT_SLUGS, args.dest.expanduser(), refs) else 0


if __name__ == "__main__":
    sys.exit(main())
