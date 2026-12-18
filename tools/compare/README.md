# Hardware comparison

Measures how far Mini Moop is from recordings of a Model D on simple patches:
one oscillator on a held note, two oscillators through the filter, the filter
self-oscillating alone, the feedback patch in overdrive, and notes dying away,
judged on their level over time.
The C++ renderer `MiniMoopRender` plays the patch on the nominal unit: every
part at its rated value and every trim set exactly, so the comparison judges
the model and not one unit's tolerances (the plug-in's units are drawn;
`MiniMoopRender --unit N` renders one of them). The Python scripts measure
both sounds, compare them and write an HTML report.

## Setup

```sh
cmake --build build/release --target MiniMoopRender
uv venv --python 3.12 tools/compare/.venv
uv pip install --python tools/compare/.venv/bin/python -r tools/compare/requirements.txt
```

Use `tools/compare/.venv/bin/python` to run the scripts below.

## Run

```sh
python tools/compare/fetch_refs.py starsky-carr  # Starsky Carr's Model D takes (real Moog) into build/refs
python tools/compare/fetch_refs.py behringer     # the Behringer Model-D takes from Idle Foundry's site
python tools/compare/fetch_refs.py legowelt      # Legowelt's Minimoog pack (real Moog, settings fitted)
python tools/compare/fetch_refs.py uad --zip 'UAD Minimoog.zip'  # bounces of the UAD Minimoog plug-in
python tools/compare/compare.py             # every refs/*.json; or name sidecars (the others' results are kept; --fresh drops them)
open build/compare/index.html               # one tab per source, Starsky Carr first
python tools/compare/selftest.py            # checks the tool itself
python tools/compare/export_site.py         # Starsky Carr's results for the presentation site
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
- `notes` is optional: `[[start, end], ...]` in seconds of the file, one per note, for notes that silence does not separate. It replaces `window` and the search for notes.
- `pitch_by` is optional. With `"cutoff"`, the renderer matches the reference's f0 with CUTOFF instead of the note and TUNE: use it for a self-oscillating filter (EMPHASIS 10, the mixer off), whose pitch the keys do not set. It cannot be combined with `unknown`.
- `level_ref` is optional: the name of another sample recorded through the same chain at the same session, such as the sawtooth of the same set of takes. Each note's level is then judged against it. See *Level against another sample* below.
- `fit_range` is optional: `{"extVol": [0.75, 2.0]}` searches a fitted setting in that range instead of the whole dial. Use it when the model behaves differently beyond the travel the take used, as the feedback patch does when it breaks into subharmonics above 2.2.
- `fit_each` is optional: `true` fits `unknown` on every note instead of the first only, with each note's fit starting from the previous one's. Use it when the take moved that setting between notes, as `high-saw`'s cutoff does.
- `kind` is optional. With `"envelope"`, the notes are judged on their level over time instead of their spectrum: see *Envelope tests* below. With `"two-osc"`, one steady clip of oscillators 1 and 2 at two pitches is judged on each oscillator's harmonics: see *Two-oscillator tests* below.
- `pitches` and `fit_below_hz` go with `"two-osc"`: oscillator 1's and oscillator 2's frequencies in Hz, to within a few percent, and the frequency below which the harmonics fit `unknown`.
- `note` is optional. The renderer finds the note and TUNE that play the measured f0, to within 0.5 cent.
- `unknown` lists the settings to estimate for samples whose patch is not documented, such as commercial packs:
  - Continuous dials (`cutoff`, `emphasis`, `osc1Vol`…) and waveforms (`osc1Wave`) can be estimated.
  - RANGE and TUNE cannot: the pitch does not tell them apart.
  - The fit only uses the **calibration harmonics**. These are every other judged harmonic of the reference, ranked by harmonic number (H2, H4, H7…). They are shown in purple and are not judged. The others are left to judge the model.
  - A fixed low band (H2–H6) would not work: below the cutoff, it carries no information about the filter.
  - Limit: when the cutoff is unknown, a slightly different cutoff can absorb a smooth tilt in the model. Fitted samples therefore judge the *shape* of the spectrum, while documented samples judge everything.
  - The fit runs a coarse grid, then Nelder–Mead, at 4x oversampling.

## Takes and notes

A take can hold several notes separated by silence. The Behringer Model-D range and filter takes, for example, contain three A notes an octave apart. Each note is compared on its own and is named `<name>-n1`, `-n2`… When some settings are unknown, they are fitted on the first note and reused for the others.

## Measurements

All measurements are taken on the held part of the note, with phase ignored. The recording chain shifts the phases of the harmonics, so the shape of the waveform is not judged.

| Measurement | Verdict |
|---|---|
| Harmonics H1…20 kHz, dB re H1, DFT at k·f0 (Blackman-Harris) on frames of 32 periods, each at its own f0, powers averaged | H2–H10 ±1/±3 dB, H11–H30 ±2/±6 dB |
| Reference noise floor around each harmonic | harmonics less than 6 dB above it are hollow and not judged |
| Energy gap per octave band (H2–3, H4–7, H8–15…): the band's power in the render against the reference's, over the same harmonics | ±1/±3 dB: shows a tilt such as "brighter at the top". Not the mean of the harmonics' gaps: a pulse's duty cycle combs its spectrum, and 0.2 % of duty moves the comb's zeros enough to put that mean several dB off with the band's power unchanged |
| Spectral slope (dB/octave) and centroid | ±0.5/±1.5 dB/oct, ±3/±10 % |
| Even/odd ratio (from H3) | ±3/±6 dB: waveform asymmetry |
| Level against the `level_ref` sample, in dB (VST − reference, both taken relative to that sample) | ±0.5/±1.5 dB |
| THD, f0 drift and jitter, 20 ms RMS level, averaged period | shown only |

**Why frames:** a hardware unit's pitch wanders. A tenth of a cent is 1 Hz at 20 kHz. A single DFT over a held note of several seconds smears the top harmonics off their bins: a Model D sawtooth at 65 Hz then looks 4 dB darker at 18–20 kHz than a render that does not wander. On frames of 32 periods the wander is negligible (the selftest checks it).

f0 is not judged: on the hardware it depends on the TUNE knob. The VST is rendered at the reference's f0:
- f0 is estimated with YIN, with a check for octave errors, then refined by the phase advance of the fundamental;
- the renderer chooses a note and a TUNE that come within 0.5 cent of that f0.

**Inharmonic references:** a note can carry more than −20 dB of its energy between the harmonics, for example when the filter self-oscillates (the Behringer Model-D emphasis 8 take). Such a sound is not periodic, so its harmonics are not judged. Only the frequency of its strongest inharmonic component is judged, within ±50/±200 cents.

Thresholds are in `thresholds.json`. Harmonics weaker than −40 dB re H1 in the reference are shown but not judged: the even/odd ratio judges them as a group. The spectral slope is not judged either when the reference has fewer than four harmonics (H1 included) above that level, as with a self-oscillating filter's near-sine.

**Envelope tests** (`"kind": "envelope"`, `envelope.py`): notes that die away, typically SUSTAIN at 0, where the whole note is the loudness contour seen through the VCA. Each note's level is followed in 1 ms steps, smoothed over one period, aligned on its onset (its first point within 20 dB of its peak) and taken relative to its plateau (its highest level in the first 150 ms). Judged: the rms gap between the two curves down to 45 dB below the reference's plateau (±1/±2 dB), and the times at which each has fallen 1, 3, 10, 20 and 40 dB (±5/±15 %). The level of the plateau is judged with `level_ref`. One `unknown` at most (typically `lDecay`) is fitted on the curve, on a grid then by Brent's method. The pitch is matched on a held version of the patch.

**Two-oscillator tests** (`"kind": "two-osc"`, `twoosc.py`): one steady clip where oscillators 1 and 2 play two pitches, for instance two sawtooths a third apart through the filter. Each oscillator's harmonics are measured on their own, in dB re its own H1, from one Blackman-Harris DFT of the whole clip: a 5 s clip resolves 0.2 Hz, so the intermodulation products that sit a few Hz from the harmonics (an interval near a just one) stay apart. Each harmonic's power is summed over ±1 Hz around its peak, for the hardware's pitch wander. Harmonics within 12 Hz of one of the other oscillator's are skipped. Oscillator 1 is tuned by the note and TUNE, oscillator 2 by its FREQUENCY knob. One `unknown` at most is fitted on the harmonics below `fit_below_hz` (purple, not judged): a cutoff fitted on the filter's knee leaves the slope above it to judge. Judged: the harmonics one by one, as for a single note; the energy gap per octave of frequency, both oscillators pooled (±1/±3 dB); the balance, oscillator 2's H1 against oscillator 1's (±0.5/±1.5 dB); the level with `level_ref`.

**Level against another sample:** every render is matched to its reference's level, so a single sample says nothing about its absolute level. Takes recorded through the same chain at one session do. With `level_ref`, the gain that matches the VST on the anchor sample is compared with the gain on this note. The difference is the VST's level minus the reference's, relative to the anchor, so a positive value means the VST is too loud there. The note of the same rank is used when both samples have as many notes; otherwise the mean of the anchor's notes is used. Anchors run first. An anchor that is not in the run is read from its `.measured.json`, which records each note's `gain_db`.

## Sources

The sidecars are grouped by who recorded the samples, one tab each in `index.html`.

- **`starsky-carr`** (tab *Starsky Carr*, shown first): Starsky Carr's hardware Model D takes, a **real Moog**, shared as attachments in the Gearspace thread [Software Minimoog Shootout](https://gearspace.com/threads/software-minimoog-shootout.1147110/). They go with Starsky Carr's YouTube video [Minimoog Softsynth Shootout: Diva MiniV3 Monark Legend Minimonsta vs Model D](https://www.youtube.com/watch?v=S1h07ws--CM).
  - The script downloads all eight takes from the thread's attachment links (seven have sidecars so far) and checks their checksums. Gearspace sits behind a Cloudflare check that may refuse scripts: the script then lists the links to download from a browser into `build/refs/starsky-carr/aif` (or takes the thread's zip with `--zip`).
  - The files are 44.1 kHz / 24-bit AIFF, recorded through a UA Apollo. The version of the Model D is not stated.
  - Each file chains several patches played from MIDI. The parts with a patch that can be read from the audio are used, through `window` or `notes`:
    - sawtooth (`saw`): `Model D#02`, 3.5–25 s;
    - square (`square`): `Model D#03 1`, 29.5–51 s;
    - triangle (`triangle`): `Model D#03 2`, 1.3–23 s. Each of these three passes is C2, then C3, held for 7.6 s;
    - filter self-oscillating alone, EMPHASIS 10, mixer off, pitch matched by CUTOFF (`self-osc`, `self-osc-high`): `Model D#06 Reso tuning`, 2.9–12.3 s (1002 Hz), and `Model D#05 4th LPF`, 57.75–58.6 s (1475 Hz, a steady second of a CUTOFF sweep);
    - the filter's slope above its cutoff (`filter-two-saws`, a two-oscillator test): `Model D#05 4th LPF`, 5.5–10.5 s, two sawtooths a third apart (130.5 and 162.5 Hz, mixer 10 each), EMPHASIS 0, the cutoff steady near 600 Hz. The rest of the take moves: EMPHASIS goes up and the cutoff changes between chords, then the CUTOFF sweep is the filter self-oscillating alone, with no harmonics to filter. The cutoff fits 5.14 on the knee (below 1.3 kHz). Above it the Moog and Mini Moop agree within 0.1 dB up to 3 kHz and 0.4 dB up to 6 kHz, down to −65 dB re H1; at 6–12 kHz, around −89 dB re H1, Mini Moop is 2.2 dB darker (watch). The level is OK against the sawtooth. The UAD plug-in and the Behringer Model-D, 4 to 12 dB brighter than Mini Moop in that region, are the ones that depart from the Moog;
    - feedback (`feedback-clean`, `feedback`): `Model D#07 Distortion`. The take opens on a clean sawtooth (6.3–8.1 s, C3 25 cents sharp). The output is then patched into EXTERNAL INPUT and its level raised by hand into overdrive. The steady part at 26.6–28.32 s is compared with EXTERNAL INPUT's level fitted, and its level is judged against the clean pass. This take is what the patch's low-pass (FEEDBACK LOW-PASS, on by default: one pole at 1 kHz) was fitted on: the Moog rounds the edge the saturated loop makes over about half a millisecond, which nothing in the drawn path does. Without it the VST is about 6 dB too bright from H32 to H63;
    - notes dying away (`decay-saw`, `decay-square`, `decay-triangle`): `Model D#03 1` and `Model D#03 2`, SUSTAIN 0, three isolated notes each (C3, C2, C3), as envelope tests. DECAY fits 3.72 on all three waveforms. The Moog holds its plateau longer than the drawn circuit: 1 dB down at about 265 ms against 150 ms, 3 dB down at 360 against 265 ms, then the curves meet (−20 dB at about 880 ms on both). The same on every note, whatever the waveform and its level (the square is 4 dB louder), so it is not the output stage's clipping: the contour's peak sits further above the point where the VCA stops opening (Q18 saturating). The model now scales the contour's swing above Q18's turn-on by 1.3 (`Voice::loudnessDriveScale`): the C3 notes are OK (1 dB times within 5 %); the C2 notes are watch, their tail 3 % slower than the Moog's at the same DECAY;
    - high sawtooths (`high-saw`): the opening of `Minimoog Shootout FM 2`, five short notes from 1599 down to 798 Hz. Up to 8 kHz they match the open filter within 0.1 dB. Above that the take is darker, by 0.6 dB (G6) to 6.5 dB (C6) at 19 kHz, and its 8–20 kHz energy moves by 1 to 1.5 dB within a note: the cutoff moved during the take. It is fitted on each note (`fit_each`): 9.94, 9.36, 9.82, 9.61, 9.36.
  - Their settings were checked on the audio. The mixer level is 10. The video's chapters are known: Sawtooth 1:00, Pulse 7:45, Triangle 10:45, Detuned oscillators 11:45, Filter Cutoff 14:30, Filter Resonance 21:20, Frequency Modulation 26:30, Feedback/Overdrive 29:30. Its panel shots are one still image reused across the chapters (frames from 10:39 to 13:30 are identical), so they show no chapter's settings. The exception is a card at 21:21, which gives the self-oscillation patch: "All oscillators off, Reso on full, Cutoff around 12 o'clock". The cutoff matched to the take's 1002 Hz is 5.19, about 12 o'clock.
  - Levels: all the takes went through the same chain. The C3 sawtooth is at −10.4 dBFS in both `Model D#02` and `Model D#07`, and so is the VST's at VOLUME 8. Every sample therefore has its level judged against the sawtooth (`level_ref`), and `feedback` against its own clean pass. The exception is `high-saw`: it is 1.3–1.7 dB louder than the sawtooth on the hardware, and the FM chapter may have moved VOLUME.
  - No licence is given. The files stay in `build/refs/starsky-carr` for local analysis.
- **`behringer`** (tab *Behringer Model-D*): a **Behringer Model-D**, a clone and not a Moog, so a proxy reference. The samples come from [Idle Foundry's site](https://www.idlefoundry.com/ca-72/comparison), which recorded them for the comparison of its CA-72.
  - The recordings are 48 kHz / 24-bit. Each take has a panel photo, a `settings.toml` and checksums.
  - The takes used are the 6 waveforms, the 5 sawtooth ranges, and 4 filter takes (cutoff 0 and −2, emphasis 4 and 8).
  - The Model-D's settings are published only as a photo of its panel; `settings.toml` is CA-72's settings file. For the waveform and range takes it holds the Model-D's panel.
  - For the filter takes, `settings.toml` holds CA-72's *fitted* values, so the cutoff and emphasis are taken from the take's name. The other controls were checked against the photos and agree.
  - No licence is given for the audio (© Idle Foundry). It stays in `build/refs/behringer` for local analysis.
- **`legowelt`** (tab *Legowelt*): Legowelt's free Minimoog pack (2018), recorded from a **real 1970s Moog** (serial #5529).
  - The 223 WAV files (44.1 kHz / 16-bit) are played patches with no settings. Only two are plain held notes on one oscillator: `SYNTH-SimpleWave1` (C4) and `SYNTH-SimpleWave2` (C3), both an open-filter sawtooth.
  - Their waveform and cutoff are fitted (`unknown`), so they judge the *shape* of the spectrum only. The recording chain is not documented either.
  - No licence beyond "use it in your own sampler". The pack stays in `build/refs/legowelt` for local analysis.
- **`uad`** (tab *UAD Minimoog*): bounces of Universal Audio's **UAD Minimoog plug-in**, an emulation and not hardware, made for this project with a screenshot of the panel for each take. It shows how far Mini Moop is from another model, not from a Model D: where the two differ, the Moog recordings above decide.
  - There is nothing to download: `fetch_refs.py uad --zip 'UAD Minimoog.zip'` copies the bounces into `build/refs/uad/aif` and the screenshots into `build/refs/uad/panel`, and checks the checksums.
  - The files are 48 kHz / 16-bit AIFF of 16 s. Each plays four legato notes of 4 s, C3, B3, C3, B3; only the first two are compared (`notes`). Each note falls by about 8 dB over its first 2 s (loudness DECAY about 600 ms, SUSTAIN 5), then holds: the held part is what is compared.
  - The tests replay the other sources' patches from the plug-in's Default program: sawtooth, square and triangle (`saw`, `square`, `triangle`); the Behringer filter takes (`filter-cutoff-minus-2`, `-0`, `-2`, `filter-emphasis-4`, `-8`); Starsky Carr's self-oscillating filter (`self-osc`, `self-osc-high`, pitch matched by CUTOFF) and feedback (`feedback-clean`, `feedback`, the plug-in's INPUT switch on FEEDBACK, EXTERNAL INPUT VOLUME fitted). Levels are judged against the sawtooth.
  - Settings were read from the screenshots. The rocker switches' states were checked against four factory presets whose stored settings are known, and agree. The dials are read to about half a mark: CUTOFF is about +4 for the waveforms, and a fit on the sawtooth gives 9.26 (C3) and 9.45 (B3) on the 0–10 dial, so 9.3 is used.
  - Two factory presets end on a held plateau and are compared with the settings `tools/convert_uad_minimoog.py` reads from the plug-in's preset files (`electrobass`, `on-holiday`). The converter approximates the envelope times and leaves out the LFO and velocity, so a KO there judges the conversion as much as the model. The other two bounces (Snare 1, UFO Landing 1) have no held note and have no sidecar.
  - The audio is the output of a commercial plug-in. It stays in `build/refs/uad` for local analysis.

To record a new reference on a real Minimoog, see [RECORDING_PROTOCOL.md](RECORDING_PROTOCOL.md).
