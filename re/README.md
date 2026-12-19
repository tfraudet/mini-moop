# Mini Moop Rack Extension

The Reason Rack Extension (RE) version of Mini Moop, built with the Jukebox SDK
4.6.0 (Reason 10.1 and later). It runs the same engine as the plug-in
(`../src/engine`, `../src/circuit`).

Rack Extension 1.0.0, based on the Mini Moop 1.4.0 engine. The RE has its
own version numbers (`version_number` in `info.lua`), separate from the
plug-in's.

The SDK is not included and is not redistributed here. Download it from the
Reason Studios developer site and accept its license agreement.

## Requirements

- Jukebox SDK 4.6.0, by default in `../../Reason/SDK` (set `JUKEBOX_SDK_DIR`
  otherwise).
- RE2DRender, by default in
  `../../Reason/RE2DRender/RE2DRender-2.0.11/RE2DRender` (set `RE2D_RENDER`).
- Reason Recon 13 (RESDK4) to run the device.
- Python 3.10 or later.

## Build

From the repository root:

```
python3.12 tools/re/generate.py     # after changing the property table
python3.12 tools/re/bank_to_repatch.py   # after changing presets/Factory.json
cmake --build build/release --target MiniMoopReArt   # the panel artwork tool
python3.12 tools/re/build_gui.py    # draws the panels, renders the GUI
cd re
python3.12 build45.py local45 Testing      # installs into Recon's dev folder
python3.12 build45.py local45 Deployment   # optimised: measure CPU with this
python3.12 build45.py universal45          # the .u45 package
```

Restart Recon after changing `info.lua` or the GUI.

After changing the patches, bump the version in `info.lua` (`1.0.1`, or a
development `1.0.1d1`...) and regenerate them: Recon and Reason index a device's
patches once per version, so otherwise the browser keeps the old list.

## Layout

| Path | Contents |
|---|---|
| `info.lua`, `realtime_controller.lua`, `build45.py` | device description, native object creation, build configuration |
| `motherboard_def.lua` | properties, Remote, sockets (generated) |
| `Resources/English/texts.lua`, `Resources/French/texts.lua` | all user-visible strings (generated; the French ones are in `tools/re/texts_fr.py`, and Reason requires them complete) |
| `Resources/Public/<Category>/*.repatch` | the Factory bank's programs, one folder per category; `Basic/Init` is the default patch (generated) |
| `Resources/Public/*.repatch` | copies of a dozen examples (`ROOT_PATCHES` in `bank_to_repatch.py`), as Reason's checklist asks (generated) |
| `GUI2D/layout.json` | control positions and images, written by `tools/re_art` (MiniMoopReArt) |
| `GUI2D/*.lua` | the panels, from `layout.json` (generated) |
| `src/ReDevice.*` | the device: properties to engine, notes, CV, lamps, silence |
| `src/ReProperties.h` | property ids (generated) |

`tools/re/generate.py` holds the property table. Its order, names and
`property_tag`s mirror the plug-in's parameters (`src/Parameters.cpp`). The
list is frozen in `tools/re/property_tags.json`: properties can only be
appended (`generate.py --add-tags`), never renamed, removed or renumbered.

## In the rack

- **Front:**
  - the plug-in's panel;
  - VOICES and POLY on the wooden strip;
  - MOD. AMT, FEEDBACK, GLIDE/DECAY and the wheels in the left well.
- **Back:**
  - the instrument settings (quality, analog drift, unit, bend range,
    feedback low-pass). They are saved with the song, not in patches, and
    are not automatable;
  - the audio sockets;
  - the CV sockets.
- **CV inputs:**
  - **GATE and NOTE** play a note. A rising gate starts it, its level is
    the velocity, and a falling gate releases it. A new note while the gate
    is open retriggers. A note held by both MIDI and the gate is released
    when both let go.
  - **PITCH, MOD, CUTOFF and VOLUME** add to the pitch wheel, the mod
    wheel, the CUTOFF knob and the VOLUME knob, scaled by their trim knobs.
- **CV outputs:** GATE (the velocity while a note is held) and NOTE (the
  last note played, from MIDI or CV).
- **MIDI CC:**
  - 1: mod wheel (Reason's);
  - 5: glide;
  - 7: volume;
  - 65: glide on;
  - 71: emphasis;
  - 73: loudness attack;
  - 74: cutoff;
  - 75: loudness decay.
- **Groups:** every automatable parameter is in a group for Reason's menus:
  controllers, the three oscillators, mixer, filter, loudness contour,
  output and voices.

## Licensing

The code here is MIT like the rest of the repository. The panel artwork is
drawn from the plug-in's own vector panel (classic theme) by `tools/re_art`.
Reason's own parts (device-name tape, patch browse group, sockets, power cord)
are copied from the SDK at build time and are not part of this repository.
This code is a result of using the Rack Extension SDK. Outside the Reason
Studios Shop, the RE SDK License Agreement requires its text and copyright
notice to ship with every copy of such results. The agreement is reproduced
unchanged in [`RE-SDK-LICENSE.txt`](RE-SDK-LICENSE.txt); keep it with any
copy of this folder or of an RE built from it. Anyone who uses, changes or
distributes this code is also bound by that agreement. A build sold in the
Shop is licensed by Reason Studios under the Shop's terms.
