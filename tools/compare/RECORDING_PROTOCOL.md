# Recording a Minimoog Model D for Mini Moop

**Looking for:** a Minimoog Model D owner who could spend about 30 minutes recording held notes.

Mini Moop is a free, open-source Model D emulation built from the Moog schematics and service manual. To check it against the real thing, I need a few plain, documented notes: one oscillator, known knob positions, no processing. The only references available so far are a Behringer clone and a sample pack with unknown settings. A real Moog would settle questions such as how fast the filter's EMPHASIS rises in the middle of its travel.

The recordings are only analysed. They are not put in the repository and not redistributed unless you say so. If they lead to a change in Mini Moop, you will be credited, if you want to be.

## What you need

- A Minimoog Model D. Please tell me the serial number, the year if you know it, any modifications, and when it was last calibrated.
- An audio interface and any recording software.
- A phone camera.

## Recording setup

- **Signal path:** connect the **main OUTPUT** jack straight to a line input of the interface. Do not use an amp, pedal, mixer channel EQ, or a plug-in on the input.
- **Format:** 48 kHz (or 96 kHz), 24-bit, mono, WAV or FLAC.
- **Level:** peaks between −12 and −6 dBFS. Keep the input gain the same for every take, and write it down.
- **No processing:** no normalising, fades, EQ, compression or noise reduction. Trimming is not needed either: leave the silences in.
- **Warm-up:** switch the Minimoog on at least 30 minutes before recording, so the oscillators settle.
- **Each take:** one file, as follows:
  1. 1 s of silence;
  2. the **three lowest A keys** in turn, each held **2 s** with 1 s of silence after it;
  3. 1 s of silence at the end.

  Exact tuning does not matter, because the pitch is measured from the recording.
- **Photos:** take one photo of the whole panel per take, straight on and with the knobs readable. If only one knob changes between takes, one close-up of that knob is enough.

## Base panel settings

Set the panel as follows for every take, unless the take says otherwise.

| Section | Setting |
|---|---|
| Controllers | TUNE centred, GLIDE 0, MODULATION MIX fully to OSC 3 (it is unused here) |
| Switches | OSC MODULATION off, FILTER MODULATION off, KEYBOARD CONTROL 1 and 2 off, GLIDE off, DECAY off, OSC 3 CONTROL on |
| Oscillator 1 | RANGE 8', waveform as given by the take |
| Oscillators 2 and 3 | mixer switches off; RANGE and waveform do not matter |
| Mixer | OSC 1 **on, volume 8**; OSC 2, OSC 3, EXTERNAL INPUT and NOISE **off** |
| Filter | CUTOFF **+5** (fully open), EMPHASIS **0**, AMOUNT OF CONTOUR **0**; ATTACK 0, DECAY 0, SUSTAIN 10 |
| Loudness contour | ATTACK 0, DECAY 0, SUSTAIN **10** |
| Output | MAIN OUTPUT on, VOLUME **8**, A-440 off |

## Takes

Name each file after its take, e.g. `wave-sawtooth.wav`.

### 1. Waveforms: oscillator 1 at 8'

| File | Oscillator 1 waveform |
|---|---|
| `wave-triangle` | triangle |
| `wave-tri-saw` | triangle/sawtooth (the shark tooth) |
| `wave-sawtooth` | sawtooth |
| `wave-square` | square |
| `wave-wide-rect` | wide rectangle |
| `wave-narrow-rect` | narrow rectangle |

### 2. Ranges: sawtooth

| File | Oscillator 1 RANGE |
|---|---|
| `range-32` | 32' |
| `range-16` | 16' |
| `range-4` | 4' |
| `range-2` | 2' |

The 8' range is already covered by `wave-sawtooth`.

### 3. Filter cutoff: sawtooth 8', EMPHASIS 0

| File | CUTOFF |
|---|---|
| `cutoff-m2` | −2 |
| `cutoff-m1` | −1 |
| `cutoff-0` | 0 |
| `cutoff-p2` | +2 |

Please set each position carefully on the scale marks, and take a close-up photo of the knob.

### 4. Emphasis: sawtooth 8', CUTOFF 0

| File | EMPHASIS |
|---|---|
| `emphasis-2` | 2 |
| `emphasis-4` | 4 |
| `emphasis-6` | 6 |

### 5. Filter oscillation, with no oscillator

Set the mixer with **every source off**, EMPHASIS **10**, and the KEYBOARD CONTROL switches off. Hold one key for 4 s, so that the loudness contour opens.

| File | CUTOFF |
|---|---|
| `sing-m1` | −1 |
| `sing-0` | 0 |
| `sing-p1` | +1 |

**Written note:** at CUTOFF 0 and with a key held, turn EMPHASIS up slowly from 6. Write down the dial position where the filter starts to sing.

### 6. Noise floor

Record `silence.wav`: 5 s with the base settings, but OSC 1 switched off in the mixer and no key pressed.

## What to send

1. The files, zipped, or a link to download them.
2. The photos.
3. A short text file containing:

   ```text
   Instrument: Minimoog Model D, serial ____, year ____, modifications: ____
   Last calibration: ____
   Interface and input: ____, input gain ____
   Sample rate / bit depth: ____
   Deviations from the protocol: ____
   Emphasis threshold (take 5): starts singing at ____
   Permission: [ ] analysis only, not redistributed
               [ ] may be redistributed under licence ____ (e.g. CC BY 4.0)
   Credit as: ____ (or anonymous)
   ```

Thank you! Partial sets are welcome too: takes 1, 3 and 4 alone would already help a lot.

---

### For the maintainer: turning a take into a sidecar

Write one `tools/compare/refs/<name>.json` per file, using the base values of the README example (`osc1Vol` 8, `volume` 8, `lSustain` 10, `contourAmt` 0, `kbd1`/`kbd2` 0, `osc2On`/`osc3On` 0, `cutoff` 10, `emphasis` 0).

- Map the panel to our 0–10 dials: CUTOFF is `cutoff = panel + 5`, the waveforms are `osc1Wave` 0–5 in the order of take 1, and the ranges are `osc1Range` 1–5 for 32'…2'.
- For take 5, set `osc1On` to 0. The tool judges the singing frequency only, so it compares the filter calibration directly (440 Hz at CUTOFF −1).
- Leave `unknown` empty: these takes are documented, so everything is judged.
- Put the owner's permission in `license`, and the serial number and calibration date in `description`.
