#!/usr/bin/env python3
"""Downloads hardware references and writes their sidecars.

    python tools/compare/fetch_refs.py starsky-carr [--zip model-d.zip] [--dest DIR] [take ...]
    python tools/compare/fetch_refs.py behringer [--dest DIR] [slug ...]
    python tools/compare/fetch_refs.py legowelt [--dest DIR] [sample ...]
    python tools/compare/fetch_refs.py uad --zip 'UAD Minimoog.zip' [--dest DIR] [take ...]

Source `behringer`: a Behringer Model-D (a Minimoog Model D clone, not a
Moog), recorded by Idle Foundry for their CA-72 comparison
(https://www.idlefoundry.com/ca-72/comparison) at 48 kHz / 24-bit, each take
with its panel settings. The audio carries no licence (© Idle Foundry Ltd):
it is kept in DIR (default build/refs, outside version control) and is not
redistributed. The sidecars go to tools/compare/refs, which git ignores too.

The Model-D's own settings are published only as a photo of its panel
(model-d-1600.webp); each take's settings.toml is the settings file of
Idle Foundry's CA-72 plug-in, in its format. For the waveform and range
takes, Idle Foundry set it to the Model-D's panel (filter fully open,
EMPHASIS 0, VOLUME 8). For the filter takes it holds CA-72's controls
fitted to the recording, so the cutoff / emphasis are taken from the take's
name (the hardware knob) instead. The other controls of those takes were
checked against the photos (2026-12-12): CONTOUR 0, both contours at
minimum attack and decay with SUSTAIN 10, oscillator 1 on 8' sawtooth,
VOLUME as photographed, as the converted settings say.

Source `legowelt`: Legowelt's free Minimoog sample pack (2018): "my 1970s
era Moog MINIMOOG Serial number#5529 produced in Williamsville N.Y", 223
16-bit / 44.1 kHz WAV of played patches, no settings and no licence beyond
"Use its brute discrete analog power in your own sampler!". A real Moog, so
the few single-oscillator held notes are worth comparing, with their
settings estimated (`unknown`). Kept in DIR/legowelt, not redistributed.

Source `starsky-carr`: Starsky Carr's hardware Model D takes, shared as
attachments in the Gearspace thread "Software Minimoog Shootout" (recorded
through a UA Apollo, no preamp; 44.1 kHz / 24-bit AIFF), which go with Starsky
Carr's YouTube video "Minimoog Softsynth Shootout: Diva MiniV3 Monark Legend
Minimonsta vs Model D". The takes are downloaded from the thread's
attachment links, all eight of them; seven have sidecars so far. Gearspace
sits behind a Cloudflare check that refuses scripts: the script then lists
the links to download from a browser into DIR/starsky-carr/aif (or takes the
thread's zip with --zip). Their checksums are verified. Each file chains
several patches played from MIDI; the sidecars point at the parts with a
known patch through `window` (or `notes`): the single-oscillator passes (C2
then C3 held 7.6 s), the filter self-oscillating alone, the feedback patch
in overdrive with the clean pass before it, and high sawtooth notes. Their
settings were checked on the audio, not taken from a panel sheet, and each
take's level is judged against the sawtooth's (`level_ref`). Kept in
DIR/starsky-carr, not redistributed.

Source `uad`: the UAD Minimoog plug-in (Universal Audio's emulation: software,
not a Model D), bounced by the project at 48 kHz / 16-bit with a screenshot of
the panel for each take. Not downloadable: --zip takes the zip of bounces and
screenshots, checks the checksums and keeps them in DIR/uad. The tests replay
the other sources' patches (waveforms, the Behringer filter takes, Starsky
Carr's self-oscillation and feedback) from the plug-in's Default program; two
factory presets that end on a held plateau use the settings its preset files
give (tools/convert_uad_minimoog.py). Its audio is the output of a commercial
plug-in: kept out of the repository.

Standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys
import urllib.error
import urllib.request
import zipfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BEHRINGER_BASE = "https://www.idlefoundry.com/media/ca-72/comparison"
BEHRINGER_PAGE = "https://www.idlefoundry.com/ca-72/comparison"
BEHRINGER_LICENSE = "none stated (© Idle Foundry Ltd): local analysis only, do not redistribute"

# Behringer takes: the waveforms, then the sawtooth on each footage
BEHRINGER_WAVES = ["triangle", "triangle-saw-hybrid", "sawtooth", "square", "wide-rectangle", "narrow-rectangle"]
BEHRINGER_RANGES = ["sawtooth-32ft", "sawtooth-16ft", "sawtooth-8ft", "sawtooth-4ft", "sawtooth-2ft"]
# filter takes: the Model-D's knobs, named by the take and seen on its photo
# (CUTOFF 0 on the -5..+5 dial = 5 here); the emphasis and keyboard takes are at CUTOFF 0
BEHRINGER_FILTERS = {"filter-cutoff-0": {"cutoff": 5.0, "emphasis": 0.0},
                     "filter-cutoff-minus-2": {"cutoff": 3.0, "emphasis": 0.0},
                     "filter-emphasis-4": {"cutoff": 5.0, "emphasis": 4.0},
                     "filter-emphasis-8": {"cutoff": 5.0, "emphasis": 8.0},
                     # KEYBOARD CONTROL 1 and 2 on (CA-72's settings)
                     "keyboard-tracking": {"cutoff": 5.0, "emphasis": 0.0}}
BEHRINGER_SLUGS = BEHRINGER_WAVES + BEHRINGER_RANGES + list(BEHRINGER_FILTERS)

# the takes' settings.toml (CA-72's format) key -> (Mini Moop preset key, conversion)
SAME = lambda v: v  # noqa: E731
BEHRINGER_KEYS = {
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
    BEHRINGER_KEYS |= {f"osc{i}_on": (f"osc{i}On", SAME), f"osc{i}_range": (f"osc{i}Range", SAME),
                       f"osc{i}_waveform": (f"osc{i}Wave", SAME), f"osc{i}_volume": (f"osc{i}Vol", SAME)}
# controls of that format with no Model-D equivalent: the take is warned about when one is not at this value
BEHRINGER_NEUTRAL = {"drive": 0, "entropy": 0, "osc1_shape": 0, "osc1_shape_mod": 0, "osc2_shape": 0,
                     "osc2_shape_mod": 0, "osc3_shape": 0, "osc3_shape_mod": 0, "unison": 0, "double": 0,
                     "doubled": 0, "spread": 0, "filter_mode": 0, "inner": 0, "level": 0}


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "minimoop-compare/1"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def parse_behringer_settings(toml: str) -> dict:
    """The [values] table of a take's settings.toml (CA-72's format; flat numbers only)."""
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


def convert_behringer_settings(ca: dict) -> tuple[dict, list[str]]:
    values, warnings = {}, []
    for k, v in ca.items():
        if k in BEHRINGER_KEYS:
            key, f = BEHRINGER_KEYS[k]
            values[key] = round(f(v), 4)
        elif k in BEHRINGER_NEUTRAL and v != BEHRINGER_NEUTRAL[k]:
            warnings.append(f"{k} = {v} (CA-72 only, not modelled here)")
    return values, warnings


def fetch_behringer(slugs: list[str], dest: pathlib.Path, refs: pathlib.Path) -> int:
    index = json.loads(get(f"{BEHRINGER_BASE}/verification.json"))
    cases = {c["slug"]: c for c in index["cases"]}
    errors = 0
    for slug in slugs:
        if slug not in cases:
            print(f"{slug}: not in {BEHRINGER_BASE}/verification.json", file=sys.stderr)
            errors += 1
            continue
        d = dest / "behringer" / slug
        d.mkdir(parents=True, exist_ok=True)
        flac = d / "hardware.flac"
        if not flac.exists():
            flac.write_bytes(get(f"{BEHRINGER_BASE}/{slug}/hardware.flac"))
        toml = get(f"{BEHRINGER_BASE}/{slug}/settings.toml").decode()
        (d / "settings.toml").write_text(toml)
        prov = json.loads(get(f"{BEHRINGER_BASE}/{slug}/provenance.json"))
        (d / "provenance.json").write_text(json.dumps(prov, indent=1))

        values, warnings = convert_behringer_settings(parse_behringer_settings(toml))
        values.pop("tune", None)  # the pitch is matched to the recording
        values |= BEHRINGER_FILTERS.get(slug, {})
        expected = prov.get("pcm_sha256", {}).get("hardware.flac")
        sha = hashlib.sha256(flac.read_bytes()).hexdigest()
        note = "panel as photographed" if slug not in BEHRINGER_FILTERS else \
            "cutoff / emphasis from the take's name and photo (settings.toml holds CA-72's fit for the rest)"
        side = {
            "name": f"behringer-{slug}",
            "reference": "Behringer Model-D",
            "description": f"Behringer Model-D (Idle Foundry's recording), '{prov.get('example', slug)}', "
                           f"take {prov.get('hardware_round', '?')}; {note}",
            "audio": f"behringer/{slug}/hardware.flac",
            "source": f"{BEHRINGER_PAGE} ({BEHRINGER_BASE}/{slug}/)",
            "license": BEHRINGER_LICENSE,
            "photo": f"{BEHRINGER_BASE}/{slug}/model-d-1600.webp",
            "file_sha256": sha,
            "pcm_sha256": expected,  # published by Idle Foundry, of the decoded samples
            "values": values,
            "unknown": [],
        }
        if warnings:
            side["warnings"] = warnings
        (refs / f"behringer-{slug}.json").write_text(json.dumps(side, indent=1) + "\n")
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
            "reference": "Legowelt",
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


STARSKY_PAGE = "https://gearspace.com/threads/software-minimoog-shootout.1147110/"
STARSKY_LICENSE = "none stated (shared in a forum thread for comparison): local analysis only"
STARSKY_DESC = ("Minimoog Model D (version not stated), Starsky Carr's shootout take {file!r} {span}: "
                "{what}. Settings checked on the audio")
# the thread's attachments, all fetched (only some have sidecars yet): file -> (link, sha256)
STARSKY_FILES = {
    "Model D#01 Reso Harmonics.aif": ("https://gearspace.com/attachments/model-d-01-reso-harmonics-aif.652726/",
                                      "218b03f3ca6cd8ddd7faceb5ba7cced6edf177fc167ac503979577dba8de9d63"),
    "Model D#02.aif": ("https://gearspace.com/attachments/model-d-02-aif.652727/",
                       "07b54979bf507f1c244ee0e360e9a0df0728f147921272a485f1340ba51eddb5"),
    "Model D#03 1.aif": ("https://gearspace.com/attachments/model-d-03-1-aif.652731/",
                         "399b9221e12f2d3fccb515a12b8d7022576d6ba85035103384edc5ede307e6e3"),
    "Model D#03 2.aif": ("https://gearspace.com/attachments/model-d-03-2-aif.652732/",
                         "0469938197024ef6c8a97799e6ca38ce812aeeef746483b21e06afba4f44910a"),
    "Model D#05 4th LPF.aif": ("https://gearspace.com/attachments/model-d-05-4th-lpf-aif.652728/",
                               "471e593e70ddfc4097a1221e641dca8ec8aa81c03ed264a8a9f6d499de84c9e4"),
    "Model D#06 Reso tuning.aif": ("https://gearspace.com/attachments/model-d-06-reso-tuning-aif.652729/",
                                   "b29f20d5b7ebb0c9c5802fa066c40a2cff066ab733686754ce15c6a6811162b7"),
    "Model D#07 Distortion.aif": ("https://gearspace.com/attachments/model-d-07-distortion-aif.652730/",
                                  "f104565bd05109b85045a2d3cdbe1c8f6f279de75cc6824ec8976d93a1413675"),
    "Minimoog Shootout FM 2.aif": ("https://gearspace.com/attachments/minimoog-shootout-fm-2-aif.652733/",
                                   "b23a97e2ce614a080b221642cb5732352fe4c1d400950d2464dcb3a4857ad1ce"),
}
# window: the part of a file that chains several patches; notes: [start, end] of each note, for
# notes that silence does not separate. All the takes went through the same chain at one session:
# the sawtooth's C3 is at -10.4 dBFS in both #02 and #07, as is the VST's at VOLUME 8 and mixer 10.
# So `level_ref` judges each take's level against the sawtooth (or the clean pass of its own take).
# Mixer level: the video notes say about 5, but the audio says 10. A fit of osc1Vol on the
# sawtooth's spectrum gives 9.9, the triangle's wants 10 or more, and the passes' levels against
# the sawtooth (square +4.0 dB, triangle -0.2 dB) are the VST's at VOLUME 10 (at 5: +4.6, -0.8).
SAW10 = NEUTRAL | {"osc1Wave": 2, "osc1Vol": 10, "cutoff": 10}
# the filter alone: no oscillator in the mixer, EMPHASIS 10; its pitch is matched by CUTOFF
SELF_OSC = NEUTRAL | {"osc1On": 0, "emphasis": 10, "cutoff": 5}
STARSKY = {
    "saw": {"file": "Model D#02.aif", "window": [3.5, 25.0],
            "what": "one sawtooth, filter open; C2 then C3 held from MIDI",
            "values": SAW10, "unknown": []},
    # its odd harmonics dip 5-14 dB between 2 and 8 kHz then recover: not a low-pass (a fit on them
    # gives cutoff 10), so the filter is taken as open like the other passes
    "square": {"file": "Model D#03 1.aif", "window": [29.5, 51.0],
               "what": "one square, filter open; C2 then C3 held from MIDI",
               "values": NEUTRAL | {"osc1Wave": 3, "osc1Vol": 10, "cutoff": 10}, "unknown": [],
               "level_ref": "starsky-carr-saw"},
    "triangle": {"file": "Model D#03 2.aif", "window": [1.3, 23.0],
                 "what": "one triangle, filter open; C2 then C3 held from MIDI",
                 "values": NEUTRAL | {"osc1Wave": 0, "osc1Vol": 10, "cutoff": 10}, "unknown": [],
                 "level_ref": "starsky-carr-saw"},
    # the waveform chapters also play notes that die away (SUSTAIN 0, ATTACK 0, the level at 0 dB
    # within 5 ms): judged on their level over time (`kind: envelope`), DECAY fitted on the first
    # note and kept for the others. These three are the isolated ones (the others are struck again
    # before they end): C3, C2, C3
    "decay-saw": {"file": "Model D#03 1.aif", "notes": [[9.9, 11.4], [13.9, 15.4], [15.9, 17.4]],
                  "kind": "envelope",
                  "what": "one sawtooth, filter open, SUSTAIN 0: three notes dying away (C3, C2, C3)",
                  "values": SAW10 | {"lSustain": 0, "decayOn": 1}, "unknown": ["lDecay"],
                  "fit_range": {"lDecay": [2, 6]}, "level_ref": "starsky-carr-saw"},
    "decay-square": {"file": "Model D#03 1.aif", "notes": [[75.9, 77.4], [79.9, 81.4], [81.9, 83.4]],
                     "kind": "envelope",
                     "what": "one square, filter open, SUSTAIN 0: three notes dying away (C3, C2, C3)",
                     "values": NEUTRAL | {"osc1Wave": 3, "osc1Vol": 10, "cutoff": 10, "lSustain": 0, "decayOn": 1},
                     "unknown": ["lDecay"], "fit_range": {"lDecay": [2, 6]}, "level_ref": "starsky-carr-saw"},
    "decay-triangle": {"file": "Model D#03 2.aif", "notes": [[47.7, 49.2], [51.7, 53.2], [53.7, 55.2]],
                       "kind": "envelope",
                       "what": "one triangle, filter open, SUSTAIN 0: three notes dying away (C3, C2, C3)",
                       "values": NEUTRAL | {"osc1Wave": 0, "osc1Vol": 10, "cutoff": 10, "lSustain": 0, "decayOn": 1},
                       "unknown": ["lDecay"], "fit_range": {"lDecay": [2, 6]}, "level_ref": "starsky-carr-saw"},
    # chapter Filter Resonance: a pure sine (H2 -31, H3 -35 dB, nothing else). The video's card at
    # 21:21 gives the patch: "All oscillators off, Reso on full, Cutoff around 12 o'clock", then
    # the filter tuned by ear or analyser to one frequency on each synth. CUTOFF is matched to
    # that pitch (5.19 for 1002 Hz: about 12 o'clock); the keyboard tracking does not matter.
    # The video's panel shots are one still reused across the chapters, so they give no other
    # setting
    "self-osc": {"file": "Model D#06 Reso tuning.aif", "window": [2.9, 12.3],
                 "what": "the filter self-oscillating alone at about 1002 Hz (EMPHASIS 10, mixer off), "
                         "gated by one held key",
                 "values": SELF_OSC, "unknown": [], "pitch_by": "cutoff", "level_ref": "starsky-carr-saw"},
    # the same, higher, held for about a second during a sweep of the CUTOFF knob
    "self-osc-high": {"file": "Model D#05 4th LPF.aif", "window": [57.75, 58.6],
                      "what": "the filter self-oscillating alone at about 1475 Hz (EMPHASIS 10, mixer off), "
                              "a steady second of a sweep of CUTOFF",
                      "values": SELF_OSC | {"cutoff": 5.7}, "unknown": [], "pitch_by": "cutoff",
                      "level_ref": "starsky-carr-saw"},
    # chapter 4th LPF opens on two sawtooths a third apart (130.5 and 162.5 Hz, equal levels: the
    # mixer at 10 for both) through the filter. 5.5-10.5 s is steady, with the cutoff near 600 Hz
    # and EMPHASIS 0 (1 or 2 fit the knee worse); then EMPHASIS goes up and the cutoff moves
    # between chords, and the take ends on the filter self-oscillating alone (`self-osc-high`).
    # The cutoff is fitted on the knee (below 1.3 kHz) and the slope above it judged: the
    # harmonics go down to -95 dB re H1 at 4-8 kHz, far above the take's noise (-132 dB)
    "filter-two-saws": {"file": "Model D#05 4th LPF.aif", "notes": [[5.5, 10.5]], "kind": "two-osc",
                        "pitches": [130.4, 162.4],
                        "what": "two sawtooths a third apart (oscillators 1 and 2, mixer 10 each) through "
                                "the filter, EMPHASIS 0, held (the cutoff is fitted below 1.3 kHz)",
                        "values": SAW10 | {"osc2On": 1, "osc2Wave": 2, "osc2Vol": 10, "osc2Freq": 3.2,
                                           "cutoff": 5.5},
                        "unknown": ["cutoff"], "fit_below_hz": 1300, "fit_range": {"cutoff": [3, 8]},
                        "level_ref": "starsky-carr-saw"},
    # chapter Feedback/Overdrive: the take opens on a clean sawtooth (C3, 25 cents sharp), then the
    # output is patched back into EXTERNAL INPUT and its level raised by hand (15-23.5 s: the even
    # harmonics fall to -38 dB, then come back as the knob is turned back). The steady part
    # after it is compared, against the clean pass: same take, same chain
    "feedback-clean": {"file": "Model D#07 Distortion.aif", "window": [6.3, 8.1],
                       "what": "one sawtooth, filter open, before the feedback patch is raised",
                       "values": SAW10, "unknown": [], "level_ref": "starsky-carr-saw"},
    "feedback": {"file": "Model D#07 Distortion.aif", "window": [26.6, 28.32],
                 "what": "the same sawtooth with the output patched into EXTERNAL INPUT, its level "
                         "raised into overdrive: a steady part (the level is fitted)",
                 "values": SAW10 | {"feedback": 1, "extOn": 1, "extVol": 1.5}, "unknown": ["extVol"],
                 # the even harmonics trace one path as the level rises: H2 -10 dB at 21 s, then -38 dB
                 # at the take's peak (23.5 s), then back to -17 dB here, on the way down. With the
                 # patch's low-pass on (the default), the model's H2 has its null near extVol 1.9 and
                 # passes -17 dB at 1.3 below it; above 2.2 it breaks into subharmonics, which the take
                 # never does, and a fit over the whole dial can land in that chaotic part
                 "fit_range": {"extVol": [0.75, 2.0]}, "level_ref": "starsky-carr-feedback-clean"},
    # chapter Frequency Modulation opens on plain sawtooths high up (G6, C6 32 cents sharp, B5, A5,
    # G5), with the same spectrum as #02's up to 8 kHz. Above, the filter is not quite open, and
    # not by the same amount from note to note: at 19 kHz the take is 0.6 dB (G6) to 6.5 dB (C6)
    # darker than the open filter, and its 8-20 kHz energy moves by 1 to 1.5 dB within a note.
    # The cutoff moves during the take (a hand on the knob or a slow modulation): it is fitted
    # on each note. No `level_ref`: they are 1.3 to 1.7 dB louder than #02's sawtooth on the
    # hardware (the VST plays them at its level), and nothing says the chapter kept VOLUME
    "high-saw": {"file": "Minimoog Shootout FM 2.aif",
                 "notes": [[2.71, 3.05], [3.97, 4.29], [4.31, 4.63], [5.07, 5.51], [5.91, 6.35]],
                 "what": "one sawtooth, filter nearly open, five short notes from 1599 down to 798 Hz "
                         "(the cutoff is fitted on each)",
                 "values": SAW10, "unknown": ["cutoff"], "fit_each": True, "fit_range": {"cutoff": [5, 10]}},
}


def sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fetch_starsky(names: list[str], zpath: pathlib.Path | None, dest: pathlib.Path, refs: pathlib.Path) -> int:
    d = dest / "starsky-carr" / "aif"
    d.mkdir(parents=True, exist_ok=True)
    wanted = set(STARSKY_FILES)  # every take of the thread, whatever the sidecars asked for
    if zpath:
        with zipfile.ZipFile(zpath) as z:  # flat names only: nothing outside aif/
            for info in z.infolist():
                name = pathlib.PurePosixPath(info.filename).name
                if not info.filename.startswith("__MACOSX") and name in wanted:
                    (d / name).write_bytes(z.read(info))
    blocked = []
    for file in sorted(wanted):
        f = d / file
        link, digest = STARSKY_FILES[file]
        if f.exists() and sha256(f) == digest:
            continue
        try:
            data = get(link)
        except urllib.error.HTTPError as e:
            blocked.append((file, link, f"HTTP {e.code}"))
            continue
        if hashlib.sha256(data).hexdigest() != digest:
            blocked.append((file, link, "not the expected file (a check page?)"))
            continue
        f.write_bytes(data)
        print(f"{file}: downloaded ({len(data) // 1024} KiB, checksum OK) to {f}")
    if blocked:
        print(f"Gearspace refused the download ({blocked[0][2]}): its Cloudflare check stops scripts.\n"
              f"Download these from a browser (thread: {STARSKY_PAGE})\ninto {d}, then run this again:",
              file=sys.stderr)
        for file, link, _ in blocked:
            print(f"  {file}  {link}", file=sys.stderr)
    errors = 0
    for n in names:
        spec = STARSKY.get(n)
        f = d / spec["file"] if spec else None
        if not spec:
            print(f"{n}: unknown take (known: {' '.join(STARSKY)})", file=sys.stderr)
            errors += 1
            continue
        if not f.exists() or sha256(f) != STARSKY_FILES[spec["file"]][1]:
            errors += 1
            continue
        if "window" in spec:
            t0, t1 = spec["window"]
        else:
            t0, t1 = spec["notes"][0][0], spec["notes"][-1][1]
        span = f"{t0}-{t1} s"
        side = {
            "name": f"starsky-carr-{n}",
            "reference": "Starsky Carr",
            "description": STARSKY_DESC.format(file=spec["file"], span=span, what=spec["what"]),
            "audio": f"starsky-carr/aif/{spec['file']}",
            "source": f"{STARSKY_PAGE} ({STARSKY_FILES[spec['file']][0]})",
            "license": STARSKY_LICENSE,
            "file_sha256": STARSKY_FILES[spec["file"]][1],
            "values": spec["values"],
            "unknown": spec["unknown"],
        }
        side |= {k: spec[k] for k in ("window", "notes", "kind", "pitches", "fit_below_hz", "pitch_by", "level_ref",
                                  "fit_range", "fit_each") if k in spec}
        (refs / f"starsky-carr-{n}.json").write_text(json.dumps(side, indent=1) + "\n")
        print(f"{n}: {f} [{t0}, {t1}] s")
    return errors


UAD_LICENSE = "recorded by the project from a commercial plug-in (UAD Minimoog demo): local analysis only"
UAD_DESC = "UAD Minimoog plug-in (Universal Audio's emulation, not hardware), {file!r} {span}: {what}. {how}"
# the bounces, 48 kHz / 16-bit AIFF, 16 s: file -> sha256. Not downloadable: they come with
# the project's own zip of bounces and panel screenshots (--zip)
UAD_FILES = {
    "UAD - Sawtooth Bounced.aif": "2057f103ad0a33ba4635ac8f51be4ce9f5248fe9dcccf1871543ceeaf3103479",
    "UAD - Square Bounced .aif": "d031f0efa96fa2cdc5da32a27117414bca6706e83f06540e8998efa9db8281c0",
    "UAD - Triangle Bounced.aif": "398b4eb444344cf3d1c46cbfb320c21d97d50a23c9d9452342bc537a208634a6",
    "UAD - Cutoff -2.aif": "f9bf4dedcb02b0483f9c5b70a13499c6d014763dedd7dd2fbee0c9d91477d7ba",
    "UAD - Cutoff 0.aif": "7df429c4cb99fc1600fd246fcc18e9e748ac68de7dccda0e24985e1da56a10c6",
    "UAD - Cutoof 2.aif": "c1a105b5c52c1a59c9bdc922fe9b9515157c637d85404b5c1266053101e26a15",
    "UAD - Emphasis 4.aif": "c799475476b90b2feffa9b7438a3eedc0276df50e856ca7657a1656fb8ccb8a3",
    "UAD - Emphasis 8.aif": "075ee2233aa97f680387e239e5cf7d5239ad83bf0fbdc86a5425b49023d98b8a",
    "UAD - 1002 Hz.aif": "8d7c8ecd7208ab61259856fa26ae5e03bea1b5c53e43a990ecb40d729b6a99ba",
    "UAD - 1475 Hz.aif": "5af3d8361419f2ea7b61349e9297b39cc5fe5e406961f2d08de1320f5b9c372e",
    "UAD - feedback clean.aif": "d924093a1eb53435b67f508bcc979dd4b23f30782a08d2e843c522b57f904875",
    "UAD - feedback overriden.aif": "a5e1ac8c0211637d064e3e02223ded8f1b9f0404b553b2b2ca1319697b9bdeee",
    "UAD - Electrobass.aif": "217fcadea6ddf84e064e37841c8da379077d09c51f395c06462c389d060befc2",
    "UAD - On Holliday.aif": "b0cac4548f5070544a2572f20601dbd1f3f2e5e8ca01267fd460422677e9d98e",
    "UAD - Snare 1.aif": "3f4dc3f797366ca8a3846cf3c13e9a6cc6a37dd0161f9b851e27568ea121e4f7",
    "UAD - UFO Landing 1.aif": "026d6b5c4439885a6561630fcb84bfc80564e5a70439ec7f531bd008648d30c4",
}
# Every bounce plays the same MIDI clip: four legato notes of 4 s, C3, B3, C3, B3 (C2/B2 for
# the presets on 16'). The second pair repeats the first, so only the first two are compared.
UAD_NOTES = [[0.0, 4.0], [4.0, 8.0]]
# The patch tests start from the plug-in's Default program, as its screenshots show. Switches
# were read from the screenshots' rockers (the reading agrees with the four factory presets'
# stored settings): only oscillator 1 in the mixer, keyboard control off, DECAY off; MODULATION
# AMOUNT (the wheel) at 0, so FILTER MODULATION does nothing. Dials read from the screenshots:
# mixer 10, EMPHASIS and CONTOUR 0, loudness ATTACK minimum, DECAY about 600 ms and SUSTAIN 5
# (each note falls about 8 dB in its first 2 s, then holds; the plateau is what is compared),
# VOLUME about 4. CUTOFF sits at about +4 on the panel for the waveforms (fitted: see `cutoff`
# UAD_OPEN), at the named value for the filter takes.
UAD_BASE = NEUTRAL | {"osc1Range": 3, "osc1Vol": 10, "lDecay": 3.0, "lSustain": 5, "decayOn": 0, "volume": 4}
UAD_OPEN = 9.3  # the waveforms' CUTOFF: about +4 on the screenshots; a fit on the sawtooth gives 9.26 (C3), 9.45 (B3)
UAD = {
    "saw": {"file": "UAD - Sawtooth Bounced.aif", "what": "one sawtooth, filter nearly open (C3, B3)",
            "values": UAD_BASE | {"osc1Wave": 2, "cutoff": UAD_OPEN}},
    "square": {"file": "UAD - Square Bounced .aif", "what": "one square, filter nearly open (C3, B3)",
               "values": UAD_BASE | {"osc1Wave": 3, "cutoff": UAD_OPEN}, "level_ref": "uad-saw"},
    "triangle": {"file": "UAD - Triangle Bounced.aif", "what": "one triangle, filter nearly open (C3, B3)",
                 "values": UAD_BASE | {"osc1Wave": 0, "cutoff": UAD_OPEN}, "level_ref": "uad-saw"},
    # the Behringer filter takes' patches: sawtooth, CUTOFF -2 / 0 / +2, EMPHASIS 0 / 4 / 8
    "filter-cutoff-minus-2": {"file": "UAD - Cutoff -2.aif", "what": "one sawtooth, CUTOFF -2 (C3, B3)",
                              "values": UAD_BASE | {"osc1Wave": 2, "cutoff": 3.0}, "level_ref": "uad-saw"},
    "filter-cutoff-0": {"file": "UAD - Cutoff 0.aif", "what": "one sawtooth, CUTOFF 0 (C3, B3)",
                        "values": UAD_BASE | {"osc1Wave": 2, "cutoff": 5.0}, "level_ref": "uad-saw"},
    "filter-cutoff-2": {"file": "UAD - Cutoof 2.aif", "what": "one sawtooth, CUTOFF +2 (C3, B3)",
                        "values": UAD_BASE | {"osc1Wave": 2, "cutoff": 7.0}, "level_ref": "uad-saw"},
    "filter-emphasis-4": {"file": "UAD - Emphasis 4.aif", "what": "one sawtooth, CUTOFF 0, EMPHASIS 4 (C3, B3)",
                          "values": UAD_BASE | {"osc1Wave": 2, "cutoff": 5.0, "emphasis": 4.0},
                          "level_ref": "uad-saw"},
    "filter-emphasis-8": {"file": "UAD - Emphasis 8.aif", "what": "one sawtooth, CUTOFF 0, EMPHASIS 8 (C3, B3)",
                          "values": UAD_BASE | {"osc1Wave": 2, "cutoff": 5.0, "emphasis": 8.0},
                          "level_ref": "uad-saw"},
    # Starsky Carr's self-oscillation patch: mixer off, EMPHASIS 10, the pitch matched by CUTOFF
    "self-osc": {"file": "UAD - 1002 Hz.aif", "what": "the filter self-oscillating alone (EMPHASIS 10, mixer off)",
                 "values": UAD_BASE | {"osc1On": 0, "emphasis": 10, "cutoff": 5.0}, "pitch_by": "cutoff",
                 "level_ref": "uad-saw"},
    "self-osc-high": {"file": "UAD - 1475 Hz.aif",
                      "what": "the filter self-oscillating alone, higher (EMPHASIS 10, mixer off)",
                      "values": UAD_BASE | {"osc1On": 0, "emphasis": 10, "cutoff": 6.0}, "pitch_by": "cutoff",
                      "level_ref": "uad-saw"},
    # the plug-in's INPUT switch (bottom panel) on FEEDBACK emulates the output patched into
    # EXTERNAL INPUT; its EXTERNAL INPUT VOLUME reads about 1.5, but the spectrum fits ours at
    # about 0.5 (the two loops do not scale alike), so the range starts low. The clean take has
    # the switch on EXTERNAL (nothing plugged in)
    "feedback-clean": {"file": "UAD - feedback clean.aif",
                       "what": "one sawtooth, filter nearly open, EXTERNAL INPUT on with nothing plugged in",
                       "values": UAD_BASE | {"osc1Wave": 2, "cutoff": UAD_OPEN}, "level_ref": "uad-saw"},
    "feedback": {"file": "UAD - feedback overriden.aif",
                 "what": "the same sawtooth with the plug-in's feedback patch (INPUT on FEEDBACK), "
                         "EXTERNAL INPUT VOLUME about 1.5 on its panel (fitted)",
                 "values": UAD_BASE | {"osc1Wave": 2, "cutoff": UAD_OPEN, "feedback": 1, "extOn": 1, "extVol": 1.5},
                 "unknown": ["extVol"], "fit_range": {"extVol": [0.25, 2.5]},
                 "level_ref": "uad-feedback-clean"},
}
# Two factory presets that end on a held plateau, with the settings tools/convert_uad_minimoog.py
# reads from the plug-in's own preset files (uad-minimoog-export.json in the zip). The converter
# leaves out the LFO, velocity and trigger options; both presets have MODULATION AMOUNT 0.
# Snare 1 (noise hits) and UFO Landing 1 (a sweep) have no held note: not comparable here.
UAD_PRESETS = {
    "electrobass": ("UAD - Electrobass.aif", "Electrobass",
                    "two sawtooths a slow beat apart (16' and 8'), filter contour to SUSTAIN 0 (C2, B2)"),
    "on-holiday": ("UAD - On Holliday.aif", "On Holiday",
                   "two sawtooths a fourth apart, filter contour to SUSTAIN 0 (C2, B2)"),
}


def uad_preset_values(bank_path: pathlib.Path, preset: str) -> dict:
    bank = json.loads(bank_path.read_text())
    for cat in bank["categories"]:
        for p in cat["presets"]:
            if p["name"] == preset:
                v = dict(p["values"])
                v.pop("tune", None)  # the pitch is matched to the recording
                v.pop("bendRange", None)  # an instrument setting
                return v
    raise KeyError(preset)


def fetch_uad(names: list[str], zpath: pathlib.Path | None, dest: pathlib.Path, refs: pathlib.Path) -> int:
    d = dest / "uad"
    (d / "aif").mkdir(parents=True, exist_ok=True)
    if zpath:  # flat names only: nothing outside aif/ and panel/
        (d / "panel").mkdir(exist_ok=True)
        with zipfile.ZipFile(zpath) as z:
            for info in z.infolist():
                name = pathlib.PurePosixPath(info.filename).name
                if info.filename.startswith("__MACOSX") or not name:
                    continue
                if name in UAD_FILES:
                    (d / "aif" / name).write_bytes(z.read(info))
                elif name.endswith((".png", ".json")):
                    (d / "panel" / name).write_bytes(z.read(info))
    bank = d / "panel" / "uad-minimoog-export.json"
    errors = 0
    for n in names:
        if n in UAD:
            spec = dict(UAD[n])
            how = "Settings read from the plug-in's screenshots"
        elif n in UAD_PRESETS:
            file, preset, what = UAD_PRESETS[n]
            if not bank.exists():
                print(f"{n}: needs --zip (the preset's settings are in its uad-minimoog-export.json)",
                      file=sys.stderr)
                errors += 1
                continue
            spec = {"file": file, "what": f"factory preset '{preset}', {what}",
                    "values": uad_preset_values(bank, preset)}
            how = "Settings from the preset file (tools/convert_uad_minimoog.py)"
        else:
            print(f"{n}: unknown take (known: {' '.join(list(UAD) + list(UAD_PRESETS))})", file=sys.stderr)
            errors += 1
            continue
        f = d / "aif" / spec["file"]
        if not f.exists() or sha256(f) != UAD_FILES[spec["file"]]:
            print(f"{n}: {f} missing or not the expected file: run with --zip 'UAD Minimoog.zip'", file=sys.stderr)
            errors += 1
            continue
        notes = spec.get("notes", UAD_NOTES)
        side = {
            "name": f"uad-{n}",
            "reference": "UAD Minimoog",
            "description": UAD_DESC.format(file=spec["file"], span=f"{notes[0][0]}-{notes[-1][1]} s",
                                           what=spec["what"], how=how),
            "audio": f"uad/aif/{spec['file']}",
            "source": "the project's bounces of the UAD Minimoog plug-in, with panel screenshots",
            "license": UAD_LICENSE,
            "file_sha256": UAD_FILES[spec["file"]],
            "values": spec["values"],
            "unknown": spec.get("unknown", []),
            "notes": notes,
        }
        side |= {k: spec[k] for k in ("pitch_by", "level_ref", "fit_range", "fit_each") if k in spec}
        (refs / f"uad-{n}.json").write_text(json.dumps(side, indent=1) + "\n")
        print(f"{n}: {f}")
    return errors


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", choices=["starsky-carr", "behringer", "legowelt", "uad"])
    ap.add_argument("slugs", nargs="*", help=f"starsky-carr default: {' '.join(STARSKY)}; "
                                              f"behringer default: {' '.join(BEHRINGER_SLUGS)}; "
                                              f"legowelt default: {' '.join(LEGOWELT)}; "
                                              f"uad default: {' '.join(list(UAD) + list(UAD_PRESETS))}")
    ap.add_argument("--dest", type=pathlib.Path, default=ROOT / "build/refs")
    ap.add_argument("--zip", type=pathlib.Path, help="starsky-carr: the thread's zip, if downloaded by hand; "
                                                     "uad: the zip of bounces and screenshots")
    args = ap.parse_args(argv)
    refs = HERE / "refs"
    refs.mkdir(exist_ok=True)
    dest = args.dest.expanduser()
    if args.source == "starsky-carr":
        z = args.zip.expanduser() if args.zip else None
        return 1 if fetch_starsky(args.slugs or list(STARSKY), z, dest, refs) else 0
    if args.source == "uad":
        z = args.zip.expanduser() if args.zip else None
        return 1 if fetch_uad(args.slugs or list(UAD) + list(UAD_PRESETS), z, dest, refs) else 0
    if args.source == "legowelt":
        return 1 if fetch_legowelt(args.slugs or list(LEGOWELT), dest, refs) else 0
    return 1 if fetch_behringer(args.slugs or BEHRINGER_SLUGS, dest, refs) else 0


if __name__ == "__main__":
    sys.exit(main())
