# Mini Moop: detailed documentation

This companion file contains detail beyond [README.md](README.md).

## Architecture details

The engine (`minimoop_dsp`) is plain C++17 with no JUCE dependency. It holds no heap memory at all: every buffer is a fixed-size member, so an engine is one self-contained, trivially copyable block (checked at compile time), and after `prepare()` it allocates nothing (a test checks this). It has no mutable global either: the band-limited step tables are constexpr data (`src/circuit/components/BlepTablesData.h`, written by `tools/blep/make_blep_tables.cpp` from `BlepDesign.h`; `tests/test_portability.cpp` checks they match to the bit). These are the rules of the Reason Rack Extension runtime (Jukebox SDK), whose toolchain builds the engine as it is. Drawing and calibrating the eight units (`build`) takes about 0.35 s: it renders short bench measurements (the filter singing, noise through the whole chain, read at its real level), and is done when the plugin loads and when Unit changes.

### Validation

Each claim below is checked by a test in `tests/` (Catch2), run by `ctest` or `build/release/minimoop_tests`. A tag runs a group, for example `minimoop_tests "[manual]"`. The tests tagged `[spice]` run ngspice at test time and are skipped when it is not installed; the others that compare with ngspice hold its results as reference values (the netlists and benches that produced them are in `tools/spice`).

**The service manual's checks** (`test_service_manual.cpp`, tag `[manual]`). Section numbers are the service manual's; "Folkman" is R. J. Folkman's field service manual. Levels in dB are read as on a meter whose 0 dB is 0.775 V.

| Check | Manual | Simulated units |
|---|---|---|
| Oscillator range and scale (5.31 to 5.33; Folkman) | 3520 Hz on high A and 440 Hz on low A with RANGE at 2' | within 2 cents on both; a few cents in between and up to about 10 cents in the low octaves, unit by unit |
| Octave adjust (Folkman; 5.34) | oscillator 1 at 8' zero-beats two octaves below 2' (the later 5.34 uses 16') | within 1 cent; the other steps and oscillators within 5 to 10 cents; LO 4.75 octaves below 32' |
| Range of TUNE and FREQUENCY (5.35) | 4 to 6 and 14 to 17 semitones, oscillator 3 "the same" | 5.4 and 16.8 with nominal pots (15 to 18 with 20 % pots); oscillator 3 20 to 22, as IC8 is drawn (R181 51 kΩ; the 56 kΩ it replaced gave 19) |
| Oscillator 3 wide range (5.36) | OSC. 3 CONTROL off, LO, FREQUENCY at minimum: a click every 2 to 5 s; the keyboard has no effect; LO overlaps 32' | a click every 4.6 s on the drawn values; 3.9 to 5.7 s unit by unit, the median of eight units at 4.6 s (about a third of the units are a little slower than the check asks); FREQUENCY spans 6.6 to 7.6 octaves |
| Modulation of the oscillators (5.37) | 13 to 23 semitones with the MOD wheel fully up | 18.3 |
| Amount of modulation (5.19) | the filter from 440 Hz to at least 2.4 kHz | 4.6 octaves |
| Emphasis calibration (5.12; Folkman) | regeneration starts between 7 and 8 | does not at 7, does at 8, on every unit |
| Filter cutoff (5.13; Folkman) | 440 Hz at -1; at least 16 kHz fully clockwise; still singing under 300 Hz | within 5 cents; 24 to 34 kHz, unit by unit; sings at 220 Hz |
| Filter scale, KEYBOARD 1/3 (5.14, 5.15) | two then three octaves of keys track with switches 1 and 2; 880 +/- 50 Hz three octaves up with switch 1 | within 10 and 40 cents; within the 50 Hz |
| Amount of contour, filter control (5.17, 5.18) | fully clockwise: "35kHz +/- 10kHz"; two octaves for about two divisions | 38 to 40 kHz (the converter's limit); 1.96 octaves |
| Levels (5.8, 5.27, 5.7, 5.24) | triangle +1 +/- 3 dB; white and pink noise -5 +/- 3 dB; A-440 -8 +/- 2 dB at 440 +/- 1 Hz; residual noise -65 dB | +2.6 dB; -8.2 and -2.0 dB (read over 48 kHz, as a wideband meter): this unit's two lie 6.2 dB apart, more than the 6 dB the check leaves, so white falls 0.2 dB outside it; the test allows half a decibel, a needle meter's reading; -8.9 dB (ngspice on the drawn circuits: -8.3); -80 dB |
| Contour generator balance (5.25) | -55 dB maximum | -63 dB |
| Keyboard and glide (2.19, specifications) | 1 V an octave; 1 ms to 1 s an octave; the pitch is held when the key is released | GLIDE 10: 0.59 s an octave up, 1.06 down (ngspice on the drawn circuit: 0.58 and 1.07); held, drifting by a few cents a minute |
| Short term oscillator stability (specifications) | better than 0.25 % | 3.6 cents over a minute at Drift 1 |

**The models against ngspice and against the drawn networks**

| What is checked | Result | Test (`tests/…`: test case) |
|---|---|---|
| Diode and BJT models and the MNA solver against ngspice on identical netlists | RMS error below 0.5 % | `test_spice_validation.cpp`: "RC low-pass matches ngspice", "Diode clipper matches ngspice", "BJT differential pair with collector capacitor matches ngspice" |
| Solver and helpers | LU with pivoting, RC step against the analytic solution, deterministic tolerance draws, audio taper | `test_solver.cpp` |
| Reduced ladder against a transistor-level ladder in ngspice (10 NPN, 40 mV input, k = 2.5) | RMS error about 0.01 % | `test_ladder.cpp`: "Ladder reduced model matches transistor-level ngspice ladder" |
| Ladder small-signal response; self-oscillation | -12 dB at the cutoff; oscillates at the cutoff | `test_ladder.cpp`; `test_voice.cpp`: "Filter self-oscillates with emphasis at 10 and no input" |
| EMPHASIS: the drawn feedback path and REGEN CAL's range | loop gain 0.17 at 0; 2.3 to 9.2 at 10 over the trimmer; the trimmer can put the threshold at 7.5 | `test_ladder.cpp`: "EMPHASIS: the drawn feedback path, REGEN CAL's range" |
| Filter output stage (Q5 to Q8) against ngspice; passband gain against the whole of circuit 6 | table within 20 mV; 56.7; clipping at +6.4 / -3.7 V | `test_filter_output.cpp` (four test cases) |
| Cutoff converter against ngspice | the ladder's standing current against the control node, within 0.25 dB from 4 µA to the limit | `test_ladder.cpp`: "Cutoff converter: the octaves stretch, then Q28 saturates (ngspice)" |
| C10 in the emphasis loop | at EMPHASIS 10 the filter sings at a 50 Hz cutoff, not at 30 Hz | `test_ladder.cpp`: "C10 in the emphasis loop ..." |
| VCA (circuit 7) against ngspice, R40 10K and both VCA BAL trimmed: Q18's current, gain against the contour, clipping | within 3 %; within 0.15 dB (1.95 at a 5 V contour, the model 0.07 dB above); +/-2.95 V within 0.06 V | `test_vca.cpp` (three test cases) |
| Contour levels against ngspice; times from the drawn networks | rest, peaks (5.22 V loudness, 4.43 V filter) and the levels held at six SUSTAIN settings within 0.04 V of `contour.cir`; 1.4 ms to 11 s | `test_contour.cpp` |
| Trigger section's delays | 7.9 ms after a key struck after a rest, 10.8 ms after a release (ngspice), under 1.5 ms struck again 20 ms after a release | `test_contour.cpp`: "Trigger section: C7's delays on both edges (ngspice)" |
| Folkman's Visualign: the main output, A-440 included, patched into the external input, the OVERLOAD lamp just lit on the A-440 alone | the lamp blinks at the beat (2 Hz) when oscillator 1 joins | `test_service_manual.cpp`: "Folkman's Visualign ..." |
| Oscillator aliasing in the audio band, against the fundamental | sawtooth and rectangles below -100 dB at 3.5 and 7 kHz (2x and 4x); triangle below -75 dB | `test_vco.cpp`: "Band-limited steps and corners keep aliasing low at high pitch" |
| Waveform levels, the triangle's shape and the rectangle widths | +/-2.12 V sawtooth, +/-1.78 V triangle, 4.31 V rectangle unloaded from 2.67 kΩ (about 3.6 V at VOLUME 10); the triangle within 25 mV of ngspice's transfer (with ngspice's fold); 48.6, 30.4 and 18.8 % (ngspice); the triangle's reset step, −0.08 V (−0.25 V with ngspice's fold), and its spread across units (60 mV) | `test_vco.cpp` |
| Shark tooth's mix and the outputs' loading of the VOLUME pot | 17.8 % sawtooth; -4.2 / -1.3 / -0.4 dB at VOLUME 10 (shark tooth, sawtooth, triangle) | `test_vco.cpp`: "Shark tooth: the front panel's R030 / R031 against the board's outputs" |
| KEYBOARD CONTROL, modulation line and its polarity through the whole instrument | 1/3, 2/3 and 1 octave an octave; +-0.72 octave at full wheel, half way 52 %; filter 3 times as deep; a rising oscillator 3 lowers the pitch, so its falling sawtooth gives the manual's "upward glissandi" | `test_service_manual.cpp` |
| The MOD bus's standing currents (the MOD inputs to the summers' -5 V, R163 from +10 V) | the line at rest against ngspice within 3 mV; with OSC. 3 CONTROL off and the wheel fully forward, oscillator 3's square swings oscillator 1 about a centre 0.3 semitone higher, the amplifier's own offset: oscillator 3's input still loads the line | `test_noise_a440.cpp`: "Modulation amplifier ..."; `test_service_manual.cpp`: "Modulation line: the MOD bus's standing currents ..." |
| Pink noise against white; red against pink | the drawn network's transfer within 1 dB from 200 Hz to 10 kHz; ngspice's within 1 dB from 20 to 500 Hz | `test_service_manual.cpp`: "Pink and red noise follow board 3's drawn networks" |
| External input pre-amp and OVERLOAD lamp; its interpolation to the oversampled rate | gain 201, rails +9.8 / -7.7 V, lamp from about 1.5 V (ngspice); images below -80 dB | `test_extpreamp.cpp`; `test_service_manual.cpp` |
| MODULATION MIX, main VOLUME, A-440, noise levels independent of the sample rate | as wired on the original | `test_noise_a440.cpp` |
| Voice behaviour: level, extreme settings stay finite, poly, MOD. AMOUNT | | `test_voice.cpp` |
| No memory allocated during audio rendering, note events and panel changes | | `test_voice.cpp`: "Rendering, note events and panel changes do not allocate" |
| CPU load, 1 and 8 voices at 2x, 4x and 8x | reported (table below); one voice at 4x must stay under 10 % of a core | `test_voice.cpp`: "CPU load: 1 and 8 voices at 2x, 4x and 8x oversampling" |
| Sound banks: parsing, round trip, invalid banks, library, import / export, stored UI theme | | `test_soundbank.cpp` (`minimoop_bank_tests`) |

### CPU load (Apple M3 Pro, 48 kHz)

Share of one core, real time being 100 %: three oscillators, EMPHASIS 6, DRIFT 1; 8 voices are an 8-note chord in POLY. Measured by `test_voice.cpp`: "CPU load: 1 and 8 voices at 2x, 4x and 8x oversampling" (run `minimoop_tests "[perf]"`; the figures vary by about 10 % from run to run).

| Quality | 1 voice | 8 voices |
|---|---|---|
| Eco 2x | ~3 % | ~25 % |
| High 4x | ~5.5 % | ~48 % |
| Ultra 8x | ~11 % | ~90 % |

### Outside the test suite

- pluginval at strictness level 8: the VST3 passes consistently. Apple's `auval` passes for the AU.
- pluginval on the AU fails intermittently (about 1 run in 2) on the state-restoration tests, each time on a different random parameter. This is a timing race in the validator's AU host: JUCE's AU hosting code caches parameter values and updates that cache from queued main-thread notifications, which can arrive after a state restore and overwrite it with old values. The same seed passes on some runs and fails on others, and the failure is identical with JUCE 8.0.17 and 9.0.5.

## Which revision and which boards are simulated

Figure, table and circuit numbers below refer to the Minimoog Model D service manual.

A **board** is a physical part of the instrument: one of its six printed circuit boards, numbered 1 to 6 in the service manual (plus the front panel and the left-hand controller). A board carries several *circuits* (the service manual numbers them too: board 4 holds circuit 6, the filter, and circuit 7, the VCA, among others). A **block** is the code that simulates one of these circuits: a C++ class in `src/circuit/blocks/`, such as `LadderFilter` for circuit 6 or `Vca` for circuit 7. A board is therefore simulated by several blocks, and one block can serve more than once (`ExpoConverter` for the three oscillators, `ContourGen` for both contours of board 2). The table below says which blocks simulate each board, and what is left out.

Each block's equations are derived from the physical models of its components. The block is then solved implicitly, either with the trapezoidal rule and Newton-Raphson or by exact integration of RC segments. Blocks exchange voltages with each other, as the circuits do on the real boards.

Each voice draws its own component values from the "Unit" seed, then is **calibrated as the service manual prescribes** (`Voice::build`), each trimmer by its own procedure:

| Trimmer | Procedure (service manual section 5; R. J. Folkman's field service manual) |
|---|---|
| Oscillator RANGE (R11) and SCALE (R8), each oscillator | RANGE at 2': 3520 Hz on high A, 440 Hz on low A, repeated. The old board has no high-frequency trimmer: its compensation is the fixed R42 |
| OCTAVE (R168) | Folkman's procedure: oscillator 1 at 2', the second A tuned to the A-440 with TUNE, then at 8' the same key zero-beaten by the trimmer (the later service manual, 5.34, uses 16'). The other steps and oscillators keep the mismatch of their matched resistors |
| REGEN CAL (R73) | the filter starts to sing at EMPHASIS 7.5 with CUTOFF at -1 |
| Filter SCALE (R49) | KEYBOARD CONTROL 1 and 2 on, the third A tuned to 1760 Hz with CUTOFF: low A two octaves below, through the keys and the cutoff converter |
| Filter RANGE (R39) | KEYBOARD CONTROL off, CUTOFF at -1, EMPHASIS at 10: zero beats with the A-440. SCALE and RANGE repeated, as the manual asks, "until the filter will track three octaves" |
| 1ST VCA BAL (R14) | the contour's feedthrough nulled to the manual's -55 dB |
| 2ND VCA BAL (R12) | not set by the bench: nothing the player hears gives it away (no step, see below). Each unit draws what it leaves, 5 % of the trimmer's travel (assumed) |
| NOISE LEVEL (R26) | white and pink noise centred on -5 dB at the main output, read at the real level; "so that both white and pink fall within specification": a little further where the two lie close to 6 dB apart. Where they lie more than 6 dB apart, pink is kept inside and white ends a few tenths below |

The filter's trimmers are set on what the unit does (the pitch the filter sings at is measured), not on its formulas. Changing the "Unit" is like playing a different example of the instrument.

The hardware comparison (`tools/compare`) renders the **nominal unit** instead: every part at its rated value, the same procedures with every trim set exactly. A gap there is the model's, not one unit's tolerances. The plug-in does not offer it: its units are all drawn.

### Oscillator board revision: revision 2

The oscillator board (board 1) exists in three revisions, and they do not drift or track in the same way:

| Revision | Serial numbers | Expo converter | Simulated |
|---|---|---|---|
| 1, "discrete" | up to 1236 | discrete 2N4058 PNP pairs, no temperature compensation | no |
| **2, "old board"** | **1237 to 10174** | **RCA CA3046 transistor array at ambient temperature, 1 kΩ +3500 ppm/K tempco resistor (Fig. 9-3, 9-4)** | **yes** |
| 3, "new board" | 10175 and above | Fairchild µA726 heated pair held at about 80 °C, no tempco (Fig. 9-1, 9-2) | no |

Mini Moop models revision 2 as Fig. 9-3 draws it, that is with the 94-001 kit fitted (R69 / R105 / R141 15 kΩ, the RC networks at R78 / R106 / R128, R181 51 kΩ, R170 15 kΩ 1 %). Each oscillator has a 741 CV summer (IC1, IC4, …) working around the −5 V reference, with a 1 kΩ tempco resistor in its feedback (R20, R71, …) and 51.1 kΩ 1 % inputs (R27, …). It drives the CA3046 expo pair (IC2), whose reference transistor current is set by R50 = 39 kΩ with its collector held by a 741 (IC3) on the "−4 V" line, the divider R166 6.2 kΩ / R174 3.9 kΩ from −10 V (−3.86 V): about 99 µA. The pair sits at the temperature of the board, and the drift that results is what `DriftModel` reproduces. The front panel is Fig. 9-16's, with the octave buffer board.

### The six boards and the blocks that simulate them

| Board | Moog reference | Circuit (service manual) | Simulated by | Not simulated |
|---|---|---|---|---|
| **1** Oscillator (rev 2) | 93-113, Fig. 9-3 / 9-4 | 3 × CV summer, CA3046 expo converter with its fixed high-frequency compensation, sawtooth core (0.01 µF, reset Q10, Schmitt trigger Q5 / Q6, +0.014 to −3.98 V ramp), waveshapers, −5 V reference and OCTAVE trim | `ExpoConverter` (summer reduced to its gain and tempco), `VcoCore`, the RANGE string in `Voice` | the summers' op-amp dynamics; the triangle shaper Q2 as a circuit (a rounded fold fitted to ngspice's transfer) |
| **2** Contour generator and keyboard | 93-114, Fig. 9-6 / 9-7 | circuit 8: two contour generators (C5 / C2 = 10 µF) and their trigger section | 2 × `ContourGen` (filter, loudness), `TriggerSection` (C7's delays) | the S-TRIG input |
| | | circuit 1: keyboard circuit: 43 × 10 Ω key string, track and hold with glide (C6 = 1 µF) | the key string's tolerances in `Voice`, `Glide` (the hold when the key is released, the glide's two rails, the hold's sag) | the current source (its value goes into the oscillators' SCALE), C9 on the pitch input. Lowest-note priority and single triggering are handled by `VoiceAllocator` |
| **3** Power supply | 93-115, Fig. 9-8 / 9-9 | circuit 3: noise generator (white, pink, red) | `NoiseSource` | |
| | | circuit 15: modulation mix | `ModulationMix` (R3 25 kΩ linear pot with grounded wiper between the two 24 kΩ inputs, 43 kΩ summing resistors; the discrete amplifier's gain, offset and one-way output from ngspice) | the amplifier's dynamics |
| | | circuit 10: ±10 V regulators; circuit 11: headphone amplifier | | rails are ideal. ngspice on circuit 10 (`regulator.cir`): the +10 V is sensed at the oscillator board, where its impedance is 0.06 to 0.08 Ω, under a tenth of a cent of pitch per mA of supply current. Folkman's R45 change (a wire, "to reduce oscillator bleed through and cross modulation") raises it to 0.3 Ω on the drawn circuit: the bleed it cured comes from something the documents do not show. No headphone stage |
| **4** Filter and VCA | 93-116, Fig. 9-10 / 9-11 | circuit 6: ladder filter (C3, C7, C11, C16 = 0.068 µF), output stage Q5 to Q8, emphasis path with REGEN CAL, cutoff converter Q26 / Q28 | `LadderFilter`, `FilterOutputStage`, `CutoffConverter` | C27 (the mixer drives it as a current through its 33 kΩ resistors: its corner falls below 1 Hz) |
| | | circuit 7: first VCA (loudness contour), second VCA (EXT. LOUDNESS), output stage Q12 / Q17 | `Vca` | the EXT. LOUDNESS input (its jack is left unplugged) |
| | | circuit 12: external input pre-amp and OVERLOAD lamp driver | `ExtPreamp` (the panel lamp shows the brightest lamp among the sounding units) | |
| | | circuit 13: A-440 reference oscillator | its waveform (level and harmonics from ngspice on the drawn Wien bridge) in `SynthEngine`, into the first unit's VCA through R40 and C8 (`Vca`) | the Wien bridge's own dynamics (start-up, warm-up drift) |
| **5** Rectifier | 93-118, Fig. 9-13 | bridge rectifier, filter capacitors, fuses | | not simulated (no audible effect) |
| **6** Octave buffer | 93-119, Fig. 9-14 | three 741 followers buffering the range switches | ideal followers: the string's taps are not loaded | their offsets (the RANGE trims absorb them) |
| Front panel | Fig. 9-16, Tables 7-2 / 7-3 | passive mixer (pots, on/off switches, summing resistors), RANGE string, TUNE, FREQUENCY, the filter's control resistors | `Mixer`, `FrontPanel`, pot tapers in each block | |
| Left-hand controller | 93-060, Fig. 9-12 | pitch and modulation wheels, GLIDE and DECAY switches | the MOD wheel as the drawn rheostat; the pitch wheel's range is the Bend setting | the pitch wheel's network |

`DriftModel` (in `src/engine`) is not a board: it supplies the temperatures of boards 1 and 4 to the expo pairs, the cutoff converter and the ladder.

## Where the values come from

Every parameter of the model has one of these sources:

| Tag | Source |
|---|---|
| **Moog** | Moog's period documentation: the Model D service manual (figures, parts lists in Tables 7-x, circuit descriptions in section 2, adjustment procedures in section 5, specifications), R. J. Folkman's *Model D Technical Service Manual* (7/73) and the owner's manual (`doc/`). "Moog, ngspice" marks a figure computed by ngspice on the netlist transcribed from the named figure (`tools/spice`, whose README lists what was read on the scans and how surely) |
| **Other** | Component data sheets, standard SPICE models, usual part tolerances |
| **Assumed** | No source found: estimated. These are the values to refine first |

No value comes from another emulation or from a modern recreation of the instrument. All block values live in the `*Params` structs in `src/circuit/blocks/`; the panel's networks in `FrontPanel.h`, the bench calibration in `src/engine/Voice.cpp`.

### Oscillators (board 1, revision 2)

| Parameter | Value | Source |
|---|---|---|
| Summer inputs | keyboard, modulation, external 51.1 kΩ 1 %; BEND 150 kΩ; TUNE 560 kΩ; RNG 15 kΩ 1 %; feedback R20 1 kΩ +3500 ppm/K | Moog (Fig. 9-3) |
| Reference current | the "−4 V" line (R166 / R174 from −10 V: −3.86 V) across R50 39 kΩ (≈99 µA) | Moog (Fig. 9-3) |
| High-frequency compensation | R42 160 kΩ from the tail's R79 1 kΩ to the summing node: 319 V of control voltage per ampere, not adjustable | Moog (Fig. 9-3; 2.16) |
| The pair's emitter and base resistance | 4.7 Ω ± 15 %: what that compensation, less the reset time's share, cancels on a nominal unit | Assumed |
| CA3046 transistors: saturation current | 6.734 fA (generic; the trims absorb it) | Other |
| Timing capacitor, ramp | 0.01 µF polystyrene 2 %; the drawing's "0V / −4V": +0.014 to −3.977 V in ngspice on the drawn core. Q10 discharges C1 to ground; the Schmitt trigger Q5 / Q6 fires on the sawtooth itself, when Q5's base (R30 10.7 kΩ from it, R16 33.2 kΩ from +10 V, both 1 %, R17 10 kΩ from the output) reaches −0.70 V: the drawing marks that node "+2.7V / −.7V" (ngspice +2.74 / −0.70 V) and the output "−.7V / −5V" (−0.56 / −5.24 V) | Moog, ngspice (Fig. 9-3, 2.16; `core.cir`); the 2N4402 card: Other |
| Sawtooth's x2 amplifier | Q7's gate held on the ramp by R24 10.7 kΩ from Q3's collector, R4 33.2 kΩ from +10 V and R25 15 kΩ to −10 V (all 1 %): gain 2.036, +3.94 to −4.19 V on Q3's collector from the ramp above, the drawing's "+4 to −4 V" centred 0.12 V low (0.09 to 0.16 V over the 2N4402's card, `core_sweep.py`). The comparator and the triangle's fold see that offset | Moog, ngspice (Fig. 9-3; `core.cir`) |
| Sawtooth level | +3.94 to −4.19 V through R34 4300 / R33 4700: ±2.12 V, 2.25 kΩ source | Moog, ngspice (Fig. 9-3; `core.cir`) |
| Triangle, reverse sawtooth, rectangle levels | triangle ±1.78 V (ngspice on the drawn shaper; the drawing: "+1.7 TO −1.7V"), 0.69 kΩ source; "+1.7 TO −1.7V LOADED"; rectangle 0 to −4.30 V unloaded (ngspice on the transcribed Q12, R13 6.2 kΩ, R22 4.7 kΩ), 2.67 kΩ source (R13 ∥ R22, Q12 saturated; when it is off the output sits at 0 V whatever loads it). A VOLUME pot at 10 with its 33 kΩ loads it to about 3.6 V, the drawing's "(3.5V)". For comparison only: on a Behringer MODEL D's takes at VOLUME 8, the rectangles were about 1.3 dB louder against the sawtooth than with the drawn 3.5 V and no source; they are now 0.8 to 1.1 dB louder (`tools/compare`) | Moog, ngspice (Fig. 9-3; `shapers.cir`) |
| Rectangle widths | 48.6, 30.4 and 18.8 %: bias of 0, −1.5 and −2.5 V from −10 V, 7.5 kΩ, 1 kΩ, 1.5 kΩ, against the +3.94 to −4.19 V sawtooth through equal 43 kΩ into the Schmitt trigger Q11 / Q12 ("from a 50 percent to a 15 percent duty cycle", 2.16). Against an ideal ±4 V sawtooth they would be 50.1, 31.7 and 19.9 %. For comparison only: a Model D recording gives a 48.8 % square, a Behringer MODEL D 48.2, 30.0 and 18.0 % (`tools/compare`) | Moog, ngspice (Fig. 9-16, 9-3; `shapers.cir`) |
| Shark-tooth mix | sawtooth through R030 47 kΩ, triangle through R031 10 kΩ, against the outputs' dividers: 17.8 % sawtooth, 8.8 kΩ source | Moog (Fig. 9-16, Table 7-2, Fig. 9-3) |
| Reset dead time | 1.6 µs | Assumed |
| Triangle fold | rounding 1.87 % of the swing, and slopes 2.2 % apart, steeper after the fold (Q2 saturated, then inverting): fitted to ngspice's transfer (4.2 mV rms; 11 mV without the slopes' difference). The difference holds over the cards and the temperature (2.15 to 2.35 %). The fold's place does not: ngspice puts it 1.2 % of the cycle before the ramp's middle (the sawtooth's offset), a −0.25 V reset step, but the step moves 7 mV per degree C, and −0.18 to −0.30 V when Q5's or Q2's saturation current triples or is a third (`triangle_fit.py`). The fold is therefore taken from a Model D's recording (Starsky Carr's triangle at C2 and C3, fitted through the model's filter and VCA): in the ramp's middle. The step then comes from the slopes alone, −0.08 V | Moog, ngspice (`shapers.cir`, `triangle_fit.py`); recording (`tools/compare`) |
| Triangle's reset step and the sawtooth's offset, per unit | no trimmer sets them. R3 10.7 kΩ and R29 10 kΩ (both 1 % on Fig. 9-3), R14 150 kΩ (5 %) move Q2's fold; the x2 amplifier's R24 / R4 / R25 (the sawtooth's top) and the Schmitt trigger's R30 / R16 (its end, all 1 %) move the sawtooth's middle (25 mV sigma), and with it the fold and the comparator's thresholds together. The step spreads by 60 mV (one sigma). Not drawn: Q5's base-emitter voltage, which moves the middle by 33 mV when its saturation current triples. The nominal fold comes from a Model D recording (Starsky Carr, a step of about 0.08 V); a Behringer MODEL D shows about 0.16 V (`tools/compare`) | Moog, ngspice (Fig. 9-3; `core.cir`, `fold_spread.py`) |
| Rectangle slew, comparator jitter | 2 V/µs, 4·10⁻⁵ | Assumed |
| Reverse sawtooth's source resistance | not modelled (0) | Assumed |
| Band-limiting kernel (not a circuit value) | windowed sinc at 0.48 of the rate, Kaiser β 8, 32 taps | a numerical choice, held to its aliasing by `test_vco.cpp` |
| RANGE | one string for the three switches, from the −5 V reference at 2' down towards −10 V: R25 to R28 1 kΩ matched (0.1 %), R29 4.75 kΩ 1 % (32' to LO), then R59, R169 and OCTAVE R168, which trims the string as a whole: LO is 4.75 octaves below 32' | Moog (Fig. 9-16, 9-3, Table 7-2, 2.15) |
| TUNE | R1 5 kΩ linear from +10 V to R22 5.1 kΩ to ground, into 560 kΩ: 5.4 semitones over the travel (manual: 4 to 6) | Moog (Fig. 9-16, 9-3; 5.35) |
| FREQUENCY (oscillators 2 and 3) | 5 kΩ linear from +10 V to 3.3 kΩ to ground (R35, R41). Oscillator 2: into R95 220 kΩ, 16.8 semitones over the travel, linear (manual: 14 to 17). Oscillator 3: inverted by IC8 (R181 51 kΩ in, R170 15 kΩ feedback) into R143 51.1 kΩ, 20.8 semitones, its centre 0.17 semitone above the middle as R181 loads the wiper; the manual's "OSCILLATOR-3 the same" is not what the drawn values give | Moog (Fig. 9-16, 9-3; 5.35; Folkman's modifications, kit 94-001) |
| OSC. 3 CONTROL off | takes keyboard, modulation, pitch wheel and TUNE off oscillator 3; R180 15 kΩ joins R181 51 kΩ at IC8's input: FREQUENCY 4.1 times wider, 7.1 octaves (owner's manual: "6 octaves") | Moog (Fig. 9-3, 9-16, Table 7-5; 2.18; owner's manual) |
| Oscillator 3's pitch with OSC. 3 CONTROL off | SW2 takes off the bus that carries the RANGE trim, so no trimmer sets it: R179 from the octave string (nothing at 2', whose tap is the −5 V reference), R42's standing current from the tail's emitter, and IC8's output through R143. IC8 inverts FREQUENCY against R162 3.01 kΩ from +10 V, its + input at 7.51 V (R150 1 kΩ / R155 3.01 kΩ, 1 %). At FREQUENCY's middle that is 1.6 to 2.3 octaves above the pitch on the lowest key, unit by unit; at LO and FREQUENCY's minimum, a click every 4.6 s on the drawn values (5.36: 2 to 5 s) | Moog (Fig. 9-3, Table 7-5; 5.36) |
| Tuning error left by ear | 0.5 cent rms | Assumed |

### Mixer and external input (front panel, board 4)

| Parameter | Value | Source |
|---|---|---|
| VOLUME pots, summing resistors | 25 kΩ linear (R6, R7, R8, R10); 33 kΩ (R45, R46, R47, R49), 11 kΩ for noise (R48); a channel switched off goes to ground, not to the bus | Moog (Fig. 9-16, Tables 7-2 / 7-3) |
| Summing node into the ladder's input pair | C27 10 µF, R54 470 Ω | Moog (Fig. 9-11) |
| EXTERNAL INPUT volume, pre-amp gain, couplings | R9 1 MΩ audio, R66 100 kΩ, gain 201 (1 + R61/R62), C23, C26, C20 | Moog (Fig. 9-11, 9-16) |
| Pre-amp saturation | +9.8 / −7.7 V | Moog (derived from the rails, R57 and the mixer load) |
| FEEDBACK patch low-pass (FEEDBACK LOW-PASS, on by default) | one pole at 1 kHz from the output to the external input. Nothing drawn explains it: the pre-amp is flat to 42 kHz and slews at 2.5 V/µs in ngspice. But a recorded Model D rounds the edge the saturated loop makes over about 0.5 ms; without it the patch is about 6 dB too bright from H32 to H63 | Fitted (`tools/compare`, starsky-carr-feedback: within 1.5 dB up to H149) |
| OVERLOAD lamp driver: C14 peak detector, R56 / R48, Q31, Q34, threshold | the lamp from a 1.5 V peak at the pre-amp's output: Q31's base current lifts its base by some 0.7 V (the manual's 2.12: "approximately 1.2 volts"); C14 relaxes towards −4.5 V | Moog, ngspice (Fig. 9-11; drawing 1442; `overload.cir`); the transistor cards: Other |
| C14's charge through Q25; the lamp filament's heating and cooling | 50 µs; 25 / 60 ms | Assumed |

### Filter (board 4, circuit 6)

| Parameter | Value | Source |
|---|---|---|
| Ladder capacitors | 4 × 68 nF ±10 % (C3, C7, C11, C16) | Moog (Fig. 9-11) |
| Ladder transistors | TIS97 matched pairs: about 1 mV of offset; current gain 440 (bin 250 to 700); input noise 2 µV rms | Moog (Table 7-8) / Other / Assumed (noise) |
| CUTOFF | R11 5 kΩ linear between +10 V and −10 V through R55 200 kΩ to the control node, where 100 kΩ is an octave a volt: 10 octaves over the dial, an octave a mark ("approximately 2 divisions" for two octaves, 5.18). 440 Hz at −1 by Filter Range: 27.5 Hz to 28 kHz | Moog (Fig. 9-16, 9-11; 5.13, 5.18; Folkman) |
| KEYBOARD CONTROL | R53 300 kΩ and R54 150 kΩ (5 %): 1/3 and 2/3, together the octave a volt that Filter Scale trims | Moog (Fig. 9-16; 5.14, 5.15) |
| Keyboard voltage zero | the lowest key, F (MIDI 41) | Moog (Fig. 9-7: the key string's grounded end) |
| AMOUNT OF CONTOUR | R17 5 kΩ linear from the filter contour, its wiper through R74 47 kΩ: 2.1 octaves per volt of contour at 10 (the specification's "0 to 4 octaves" is exceeded: the manual's own check, 5.17, drives the filter to its top) | Moog (Fig. 9-16, 9-11; 5.17) |
| FILTER MODULATION | the modulation line through R52 33 kΩ: 100K / 33K as deep as the oscillators' | Moog (Fig. 9-16) |
| Cutoff converter | PNP follower Q26 (TIS93) into Q28 (TIS92), no temperature compensation: the scale falls by 0.33 % a kelvin about the CUTOFF knob's centre. RANGE (R39) and SCALE (R49) set on the singing filter | Moog (Fig. 9-11; 2.8) |
| The converter's limit | Q28 against R60 680 Ω: 1.765 mA, 38 kHz ("35kHz ± 10kHz", 5.17), a sharp knee (r^11.5) | Moog, ngspice (Fig. 9-11; 5.17; `cutoff.cir`) |
| The converter's octaves | 17.9 mV an octave at the bottom, stretching to 21.7 mV at 1.1 mA: 4.0 Ω in series with the exponential (Q28's base current out of Q26's emitter current, the junctions' own resistances); within 0.04 dB rms of ngspice over the whole sweep | Moog, ngspice (Fig. 9-11; `cutoff.cir`); the device cards: Other |
| Output stage Q5 to Q8: transfer, gain 68.0, clipping +6.4 / −3.7 V | table; the gain follows the TIS97's current gain (63 to 71 over its bin), drawn per unit | Moog, ngspice (Fig. 9-11); Other (TIS97: hFE 250 to 700) |
| EMPHASIS path | the output's load tap (R7 180 Ω over R3 1 kΩ + R7), C10, R14 50 kΩ reverse audio as a rheostat, REGEN CAL R73 1 kΩ with its wiper on Q30's base, R76 330 Ω: loop gain 0.17 at 0 (passband 56.7 for a stage gain of 68.0) | Moog, ngspice (Fig. 9-11, 9-16) |
| Self-oscillation | from EMPHASIS 7.5, by Regeneration Cal | Moog (5.12; Folkman) |
| Output coupling | C5 / C1 0.22 µF into R31 / R38 47 kΩ | Moog (Fig. 9-11) |
| Emphasis coupling | C10 10 µF into the emphasis path (R3 // R7, R14, R73, R76): about 10 Hz at EMPHASIS 10, inside the loop. At 10 the filter sings at a 50 Hz cutoff, not at 30 Hz | Moog (Fig. 9-11) |

### Contour generators (board 2, circuit 8)

| Parameter | Value | Source |
|---|---|---|
| Timing capacitors, series resistors, ATTACK / DECAY pots | C5 / C2 10 µF, R7 / R42 100 Ω, 1 MΩ audio rheostats: 1.4 ms to 11 s to the peak, decay time constant 1.3 ms to 10 s ("10 milliseconds to 10 seconds", specifications) | Moog (Fig. 9-7, Table 7-3) |
| +9.3 V rail, peak detector, sustain networks | Q26; R24 6.8 kΩ / R33 5.6 kΩ against R27 / R29 16.9 kΩ; R19 / R18 5 kΩ, R57 / R13 4.7 kΩ, 4.7 kΩ, R1 3 kΩ, R17 150 kΩ | Moog (Fig. 9-7) |
| Peak detector's diodes and threshold | CR6 / CR3 1N34A (germanium) into the flip-flop: peaks of 5.22 V (loudness) and 4.43 V (filter); "approximately 5 volts" (2.10). R. A. Moog drawing 1437 marks "+4.5 V" and "+4.0 V": with the drawn dividers no single junction voltage gives both, and they are read as rounded marks | Moog, ngspice (Fig. 9-7; 2.10; `contour.cir`) |
| Junction drops: output followers, sustain follower, rest | 1.127 / 0.505 V (the mean over the output's range, ±0.02 V); the sustain follower's Vbe and base load fitted to six held levels (0.746 V and 0.988; filter 0.739 V and 0.990, within 3 mV); 0.645 V | Moog, ngspice (Fig. 9-7; `contour.cir`); the device cards: Other |
| Release dump with DECAY off | R1401 1.5 kΩ | Moog (Fig. 9-12; 2.10) |
| Decay path at minimum setting | R11 100 Ω | Moog (Fig. 9-7) |
| Lowest-note priority, single trigger | | Moog (2.19) |
| Trigger section | the bus through CR10 (germanium) and R60 100 kΩ into C7 0.1 µF, R55 47 kΩ into Q20: the V-trigger rises 7.9 ms after a key struck after a rest (CR10's leakage has let C7 drift to −10 V), under 1 ms for a key struck again soon after a release, and falls 10.8 ms after the release | Moog, ngspice (Fig. 9-7; `trigger.cir`); CR10's leakage: Other (the 1N34A card) |

### VCA and output (board 4, circuit 7, front panel)

| Parameter | Value | Source |
|---|---|---|
| Input | R2 82 kΩ, C6 0.33 µF, R34 820 Ω | Moog (Fig. 9-11) |
| First VCA: Q16 / Q15, loads, V→I converter Q18 | R19 / R23 100 Ω, R14 25 Ω; R59 68 kΩ, R37 6.8 kΩ, R43 270 kΩ to −10 V, R35 1 kΩ | Moog (Fig. 9-11; 2.9) |
| Second VCA: Q14 / Q13, loads, tail | R18 / R21 330 Ω, R12 100 Ω; Q21 held on by the EXT. LOUDNESS jack (+10 V through R56 and R51 33 kΩ): 1.37 mA | Moog, ngspice (Fig. 9-11, 9-16; 2.9) |
| Output stage: Q12 / Q17, current source Q1 | R8 / R28 8.2 Ω, 9.7 mA, R29 680 Ω beside the 6 kΩ after C2: swings ±2.95 V. The model's 9.93 Ω emitter resistance and 607.5 Ω load reproduce ngspice's gain (19.96) and swing | Moog, ngspice (Fig. 9-11; `vca_large.cir`, `vca_stages.cir`) |
| The pairs' losses | the first pair's base input (83 kΩ at full tail) beside R34; alpha; about 1.05 Ω of emitter-side resistance in each transistor (RE, RB / (β + 1), Vt / IKF), so each pair follows tanh (v / (2Vt + I rx)); the second pair's bases on the first pair's loads; R40 / C8 on Q14's collector. Without them the model was 0.4 to 0.7 dB above the netlist, so closer to the clipping: narrow rectangle compressed 1.64 dB at VOLUME 8, now 1.28 (ngspice 1.21) | Moog, ngspice (Fig. 9-11; `vca_stages.cir`); the transistor cards: Other |
| 1ST and 2ND VCA BAL | trimmed for no output with the contour at rest, then no step when it opens (Folkman VII, "VCA Balance"): the output pair then rests balanced and clips evenly. Centred, the netlist's first pair is off by Q16's base current through R34 and clips at +3.05 / −2.84 V | Moog, ngspice (Folkman VII; `vca_trim.py`) |
| Gain from the filter's output | 1.95 at a 5 V contour; Q18 saturates from about 4.3 V | Moog, ngspice (Fig. 9-11) |
| The loudness contour as Q18 sees it | its swing above Q18's turn-on (0.25 V) 1.3 times larger than drawn, as if Q18 saturated near 3.4 V; the contour itself (its 5.22 V peak, its times) and the VCA block stay as drawn. A recorded Model D holds the plateau of a note dying away longer than the drawn circuit: 1 dB down at 265 ms against 150 ms, the tail the same (SUSTAIN 0, three waveforms, C2 and C3). Not the output's clipping: the square, 4 dB louder, does the same. Notes held below full SUSTAIN come out louder than with the drawn law (the same contour opens the VCA further) | Fitted (`tools/compare`, starsky-carr-decay-*: 1 dB and 3 dB times within 5 % on the C3 notes) |
| Q18 and the pairs (TIS97) | hFE 440 (bin 250 to 700), saturation current 10 fA (generic) | Other |
| Balance left after 1ST VCA BAL; closed VCA | −55 dB or better (5.25); 80 dB (specifications) | Moog (5.25, specifications) |
| Balance left after 2ND VCA BAL | Q21's tail is constant, so a mistrim leaves no step when the contour opens: it only puts the output pair off balance, which then clips unevenly. Near full level (a 1.33 V input at a 5 V contour, 2.3 V out) it adds H2: −42 / −38 / −36 dB at 5 / 8 / 10 % of R12's travel, 0.577 mV on v3 per ohm of the loads' difference (ngspice: within −0.4 to +1.8 dB). Each unit draws 5 % (10 Ω) of travel, an assumption: how closely it is set, and how far it drifts, is not documented. Starsky Carr's Model D (`tools/compare`) has its triangle's H2 to H6 3 dB above the trimmed model's, which 6 to 7 % fits (both notes OK); the Behringer MODEL D less. The nominal unit, trimmed exactly, leaves that recording's second note KO on H2 (−3.4 dB, 3 dB allowed): the unit's trim, not the model | Moog, ngspice (Fig. 9-11; `board4-vca.lib`); recordings |
| Main VOLUME | C2 10 µF, R75 1 kΩ into R20, 5 kΩ linear | Moog (Fig. 9-11, 9-16) |
| A-440 | a Wien bridge (Q22, Q9, the limiter CR3 / CR4 and R27, Q4 saturated on R1): 0.854 V peak at Q4's emitter, into the output pair's base through R40 and C8: after both VCAs, through the output stage, VOLUME, the OUTPUT switch and the feedback patch; 440 ± 1 Hz (5.7) | Moog, ngspice (Fig. 9-11; drawing 1443; `a440.cir`) |
| R40 | 10 kΩ, the 94-002 kit's value (Folkman). Fig. 9-11 and Table 7-8 read 2.2 kΩ, the original board 1 kΩ: ngspice puts the A-440 at −1.3 and 0 dB at the main output with them, against the manual's −8 ± 2 dB (5.7); 10 kΩ gives −8.3 dB | Moog, ngspice (Folkman XII; 5.7; `a440_level.cir`) |
| A-440's harmonics | 14.3, 6.1, 2.9, 1.9, 0.8 % (2nd to 6th): "a somewhat imperfect sinewave which increases its harmonic content" (Folkman) | Moog, ngspice (`a440.cir`, `a440_harmonics.py`); the diode and transistor cards: Other |
| The manual's 0 dB | 0.775 V: with it the circuit gives the manual's A-440 and triangle levels | Assumed |
| Load on the output | 10 kΩ | Assumed |
| Digital full scale | ±2.85 V | Assumed (a level choice, not part of the circuit) |

### Noise (board 3, circuit 3) and modulation (circuit 15, left-hand controller)

| Parameter | Value | Source |
|---|---|---|
| Pink network | R16 10 kΩ; C3 0.12 µF with R8 3.3 kΩ; C2 0.033 µF with R13 220 Ω; C1 2.5 µF into Q3 | Moog (Fig. 9-8) |
| Q3's input resistance and gain | 26.9 kΩ, 16.9: Q3 at 2.3 mA between +10 V and the board's −10 V rail (drawing 1431: its collector at +3.8 V) | Moog, ngspice (Fig. 9-8; drawing 1431) |
| Red noise | R12 10 kΩ / C7 0.15 µF into the common emitter stage Q6 (R24 10 kΩ, R15 3.9 kΩ, gain 1.81), C22 0.15 µF across its load: two poles at 106 and 149 Hz | Moog, ngspice (Fig. 9-8; drawing 1431) |
| Output couplings | white C18 0.15 µF, pink C20 2.5 µF, red C28 10 µF, into about 25 kΩ | Moog (Fig. 9-8) |
| Noise level | NOISE LEVEL trimmed for white and pink centred on −5 dB at the main output: 0.16 to 0.19 V rms (−14 to −12 dBm) of white noise at the board, unit by unit. Drawing 1431 (1970) marks −4 dBm, which would put the main output near +4 dB, outside 5.27: only its relative levels are used | Moog (2.5, 5.27; Folkman) |
| White noise bandwidth | 37 kHz: white, pink and red come out closest to one level (pink +1.1 dB, red −0.7 dB against white), as drawing 1431 marks them ("−4 dBm" each) | Moog, ngspice (drawing 1431; `tools/spice/noise_levels.py`) |
| Junction noise: 1/f corner, popcorn | 20 Hz, rare 0.03 steps | Assumed |
| MODULATION MIX | R3 25 kΩ linear with its wiper grounded, 24 kΩ inputs, 43 kΩ into the amplifier's virtual ground, R60 91 kΩ feedback | Moog (Fig. 9-8, 9-16) |
| Modulation amplifier | discrete (Q18 / Q17, Q7): gain 0.987 of the ideal; +0.041 V of standing offset (Q18's base current through R60; drawn per unit with the 2N3392's gain); its output sources current up but is pulled down only by R30 10 kΩ to −10 V, so it bends into a floor set by the line's load: −1.66 V with the wheel forward, −1.05 V near its back end. Oscillator 3's sawtooth and rectangles and the noise's peaks are cut on that side | Moog, ngspice (Fig. 9-8; drawing 1444; `modulation.cir`) |
| Modulation line | the amplifier through R57 1 kΩ, against the MOD. wheel and the loads the switches connect: OSC. MODULATION (SW1) moves board 1's MOD bus from ground to the line, with the oscillators' 51.1 kΩ MOD inputs (oscillator 3's only with OSC. 3 CONTROL on) and R52 33 kΩ | Moog (Fig. 9-8, 9-12, 9-3, 9-16) |
| The MOD bus's standing currents | the MOD inputs end on the summers' nodes, held at −5 V, and draw from the line; R163 33 kΩ from +10 V on the bus gives back about what three of them draw. The oscillators are tuned with OSC. MODULATION off (Folkman). With OSC. 3 CONTROL on the two nearly cancel. With it off SW2 lifts oscillator 3's input bus (16A) off its summer, but R136 still joins it to the line, and the bus, held near −6 V by the RANGE trim's R108 to −10 V, draws about what a summer's input does: the line at rest moves by 4 mV (two inputs alone would lift it by 0.055 V) | Moog, ngspice (Fig. 9-3, 9-16; Folkman; `modulation.cir`) |
| MOD. wheel | R1402 50 kΩ audio used as a rheostat from the line to ground, "90° rotation used from counterclockwise stop", "1.2K when fully forward" | Moog (Fig. 9-12) |
| MOD. wheel's shape over its travel | the audio taper's first 30 %, scaled to the drawn 1.2 kΩ (the taper alone would give 1.7 kΩ) | Assumed |
| Modulation polarity | inverted: the amplifier inverts and the line enters the oscillators' summer as the keyboard does | Moog (Fig. 9-3, 9-8) |

### Keyboard and glide (board 2, circuit 1)

| Parameter | Value | Source |
|---|---|---|
| Key string | 43 resistors of 10 Ω 1 % under a constant current; low A and high A, on which the oscillators are scaled, are exact | Moog (Fig. 9-7; 2.19) |
| Glide capacitor, GLIDE pot | C6 1 µF, R2 5 MΩ "No. 1 taper", R61 330 Ω | Moog (Fig. 9-7, Table 7-3) |
| Glide law | C6 charged through the pot from the saturated amplifier: towards +9.87 V going up, towards −4.44 V (R59 3.9 kΩ / R54 1.5 kΩ) going down, seen through the follower Q10 (out = 0.927 C6 + 0.88 V); 0.59 and 1.06 s an octave at 10 ("1 millisecond to 1 second/octave") | Moog, ngspice (Fig. 9-7; 2.19; specifications; `keyboard.cir`) |
| Hold | the glide stops and the voltage is held when the last key is released | Moog (2.19) |
| The amplifier's gain, Q13's channel, the hold's leakage | 2000, 250 Ω, the net of the two FETs' gate leakages, 30 pA either way (a few cents a minute) | Assumed / Other (2N4303) |

### Components, tolerances and drift

| Parameter | Value | Source |
|---|---|---|
| Supply rails | ±10 V (ideal) | Moog |
| Potentiometer tapers | linear as named; "audio" and "reverse audio": logarithmic law with 10 % of the track at half rotation | Moog (the names, Table 7-3); Assumed (the law) |
| BJT and diode models | Ebers-Moll / Gummel-Poon as in SPICE; `tools/spice/models.lib`: only the type and the gain bin are from data sheets | Other |
| Tolerances | rated values where the drawing or the parts lists give them (1 %, 10 %, matched sets, R20's 3 %, the contours' electrolytics "+50/−10 %", Tables 7-5 to 7-8); otherwise 5 % resistors, 20 % pots and electrolytics | Moog / Other |
| Board temperatures and drift (`DriftModel`) | time constants, amplitudes; within the specification's "short term oscillator stability: better than 0.25 %" at Drift 1 | Assumed |
| Pitch wheel | its range is the Bend setting (default 7 semitones each way). The manual asks for 13 to 17 semitones over the travel (5.35); the drawn network (R1403 25 kΩ, "90° rotation used", R12 150 kΩ) comes to 11 to 12 | Moog (5.35) / Assumed |

