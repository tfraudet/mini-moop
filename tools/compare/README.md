# Hardware comparison

Measures how far Mini Moop is from recordings of a Model D on simple patches
(v1: one oscillator, held note). The C++ renderer `MiniMoopRender` plays the
patch on the nominal unit: every part at its rated value and every trim set
exactly, so the comparison judges the model and not one unit's tolerances (the
plug-in's units are drawn; `MiniMoopRender --unit N` renders one of them). The
Python scripts measure both sounds, compare them and write an HTML report.

## Setup

```sh
cmake --build build/release --target MiniMoopRender
uv venv --python 3.12 tools/compare/.venv
uv pip install --python tools/compare/.venv/bin/python -r tools/compare/requirements.txt
```

Use `tools/compare/.venv/bin/python` to run the scripts below.

## Run

```sh
python tools/compare/fetch_refs.py ca72     # downloads the CA-72 references into build/refs
python tools/compare/fetch_refs.py legowelt # Legowelt's Minimoog pack (real Moog, settings fitted)
python tools/compare/fetch_refs.py gearspace --zip ~/Downloads/model-d.zip  # Gearspace shootout takes (real Model D)
python tools/compare/compare.py             # every refs/*.json; or name sidecars
open build/compare/index.html
python tools/compare/selftest.py            # checks the tool itself
```

`compare.py` writes these files:

- `build/compare/<name>.html` for each sample. It has A/B listening with matched levels (A / B / space keys), the spectra, the gaps for each harmonic, the octave bands, the averaged period, and the level and pitch over time.
- `build/compare/index.html`, a summary with the verdicts.
- `refs/<name>.measured.json`, the measurements of the reference and of the VST for each note (no audio).

## Sidecar (`refs/<name>.json`)

`tools/compare/refs/` is ignored by git: `fetch_refs.py` writes the sidecars of the downloaded sources, and `compare.py` writes the `.measured.json` files. Write the sidecars of your own recordings by hand.

```json
{
  "name": "my-saw",
  "audio": "mine/saw-A2.wav",
  "description": "Model D #1234, osc 1 saw 8', filter open",
  "source": "where it comes from",
  "license": "what it allows",
  "note": 45,
  "values": { "osc1Wave": 2, "osc1Range": 3, "osc1Vol": 8, "osc2On": 0, "osc3On": 0,
              "cutoff": 10, "emphasis": 0, "contourAmt": 0, "kbd1": 0, "kbd2": 0,
              "lSustain": 10, "volume": 8 },
  "unknown": []
}
```

- `audio` is looked up in `--samples`, then `$MINIMOOP_REF_DIR`, then `build/refs`, and finally next to the sidecar. **Audio is never committed:** commercial samples cannot be redistributed.
- `values` uses the preset keys and units of `presets/Factory.json`, with 0–10 dials. `cutoff` 10 is +5 on the panel and fully open. Every parameter not listed keeps the plug-in's **parameter default**, which is not the Init program: give at least the contour, keyboard control and volume, as in the example above.
- `window` is optional: `[start, end]` in seconds. Only that part of the file is compared, for takes that chain several patches.
- `note` is optional. The renderer finds the note and TUNE that play the measured f0, to within 0.5 cent.
- `unknown` lists the settings to estimate for samples whose patch is not documented, such as commercial packs:
  - Continuous dials (`cutoff`, `emphasis`, `osc1Vol`…) and waveforms (`osc1Wave`) can be estimated.
  - RANGE and TUNE cannot: the pitch does not tell them apart.
  - The fit only uses the **calibration harmonics**. These are every other judged harmonic of the reference, ranked by harmonic number (H2, H4, H7…). They are shown in purple and are not judged. The others are left to judge the model.
  - A fixed low band (H2–H6) would not work: below the cutoff, it carries no information about the filter.
  - Limit: when the cutoff is unknown, a slightly different cutoff can absorb a smooth tilt in the model. Fitted samples therefore judge the *shape* of the spectrum, while documented samples judge everything.
  - The fit runs a coarse grid, then Nelder–Mead, at 4x oversampling.

## Takes and notes

A take can hold several notes separated by silence. The CA-72 range and filter takes, for example, contain three A notes an octave apart. Each note is compared on its own and is named `<name>-n1`, `-n2`… When some settings are unknown, they are fitted on the first note and reused for the others.

## Measurements

All measurements are taken on the held part of the note, with phase ignored. The recording chain shifts the phases of the harmonics, so the shape of the waveform is not judged.

| Measurement | Verdict |
|---|---|
| Harmonics H1…20 kHz, dB re H1, DFT at k·f0 (Blackman-Harris) on frames of 32 periods, each at its own f0, powers averaged | H2–H10 ±1/±3 dB, H11–H30 ±2/±6 dB |
| Reference noise floor around each harmonic | harmonics less than 6 dB above it are hollow and not judged |
| Mean gap per octave band (H2–3, H4–7, H8–15…) | ±1/±3 dB: shows a tilt such as "brighter at the top" |
| Spectral slope (dB/octave) and centroid | ±0.5/±1.5 dB/oct, ±3/±10 % |
| Even/odd ratio (from H3) | ±3/±6 dB: waveform asymmetry |
| THD, f0 drift and jitter, 20 ms RMS level, averaged period | shown only |

**Why frames:** a hardware unit's pitch wanders. A tenth of a cent is 1 Hz at 20 kHz. A single DFT over a held note of several seconds smears the top harmonics off their bins: a Model D sawtooth at 65 Hz then looks 4 dB darker at 18–20 kHz than a render that does not wander. On frames of 32 periods the wander is negligible (the selftest checks it).

f0 is not judged: on the hardware it depends on the TUNE knob. The VST is rendered at the reference's f0:
- f0 is estimated with YIN, with a check for octave errors, then refined by the phase advance of the fundamental;
- the renderer chooses a note and a TUNE that come within 0.5 cent of that f0.

**Inharmonic references:** a note can carry more than −20 dB of its energy between the harmonics, for example when the filter self-oscillates (the CA-72 emphasis 8 take). Such a sound is not periodic, so its harmonics are not judged. Only the frequency of its strongest inharmonic component is judged, within ±50/±200 cents.

Thresholds are in `thresholds.json`. Harmonics weaker than −40 dB re H1 in the reference are shown but not judged: the even/odd ratio judges them as a group.

## Sources

- **`ca72`**: [Idle Foundry's CA-72 comparison](https://www.idlefoundry.com/ca-72/comparison).
  - The recordings are 48 kHz / 24-bit. Each take has a panel photo, a `settings.toml` and checksums.
  - The instrument is a **Behringer MODEL D**, a clone and not a Moog, so it is a proxy reference.
  - The takes used are the 6 waveforms, the 5 sawtooth ranges, and 4 filter takes (cutoff 0 and −2, emphasis 4 and 8).
  - For the filter takes, `settings.toml` holds CA-72's *fitted* values, so the cutoff and emphasis are taken from the take's name.
  - No licence is given for the audio. It stays in `build/refs` for local analysis.
- **`legowelt`**: Legowelt's free Minimoog pack (2018), recorded from a **real 1970s Moog** (serial #5529).
  - The 223 WAV files (44.1 kHz / 16-bit) are played patches with no settings. Only two are plain held notes on one oscillator: `SYNTH-SimpleWave1` (C4) and `SYNTH-SimpleWave2` (C3), both an open-filter sawtooth.
  - Their waveform and cutoff are fitted (`unknown`), so they judge the *shape* of the spectrum only. The recording chain is not documented either.
  - No licence beyond "use it in your own sampler". The pack stays in `build/refs/legowelt` for local analysis.

- **`gearspace`**: the hardware Model D takes shared in the Gearspace thread [Software Minimoog Shootout](https://gearspace.com/threads/software-minimoog-shootout.1147110/), which goes with the YouTube video [Minimoog Softsynth Shootout: Diva MiniV3 Monark Legend Minimonsta vs Model D](https://www.youtube.com/watch?v=S1h07ws--CM).
  - Download the zip by hand from the thread and pass it with `--zip`.
  - The files are 44.1 kHz / 24-bit AIFF, recorded through a UA Apollo. The version of the Model D is not stated.
  - Each file chains several patches played from MIDI. Only the three single-oscillator passes are used, through `window`:
    - sawtooth: `Model D#02`, 3.5–25 s;
    - square: `Model D#03 1`, 29.5–51 s;
    - triangle: `Model D#03 2`, 1.3–23 s.

    Each pass is C2, then C3, held for 7.6 s.
  - Their settings were checked on the audio: one oscillator, filter open. The mixer level is 10.
  - No licence is given. The files stay in `build/refs/gearspace` for local analysis.

To record a new reference on a real Minimoog, see [RECORDING_PROTOCOL.md](RECORDING_PROTOCOL.md).
