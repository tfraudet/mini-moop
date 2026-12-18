# Mini Moop Rack Extension

The Reason Rack Extension (RE) version of Mini Moop, built with the Jukebox SDK
4.6.0 (Reason 10.1 and later). It runs the same engine as the plug-in
(`../src/engine`, `../src/circuit`). Work in progress.

The SDK is not included and is not redistributed here. Download it from the
Reason Studios developer site and accept its license agreement.

## Requirements

- Jukebox SDK 4.6.0, by default in `../../Reason/SDK` (set `JUKEBOX_SDK_DIR`
  otherwise).
- RE2DRender, by default in
  `../../Reason/RE2DRender/RE2DRender-2.0.11/RE2DRender` (set `RE2D_RENDER`).
- Reason Recon 13 (RESDK4) to run the device.
- Python 3.10 or later (`python3.12` on macOS, whose `python3` is 3.9).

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

After changing the patches, bump the development version in `info.lua`
(`1.0.0d2`, `d3`...) and regenerate them: Recon and Reason index a device's
patches once per version, so otherwise the browser keeps the old list.

## Layout

| Path | Contents |
|---|---|
| `info.lua`, `realtime_controller.lua`, `build45.py` | device description, native object creation, build configuration |
| `motherboard_def.lua` | properties, Remote, sockets (generated) |
| `Resources/English/texts.lua` | all user-visible strings (generated) |
| `Resources/Public/<Category>/*.repatch` | the Factory bank's programs, one folder per category; `Basic/Init` is the default patch (generated) |
| `GUI2D/layout.json` | control positions and images, written by `tools/re_art` (MiniMoopReArt) |
| `GUI2D/*.lua` | the panels, from `layout.json` (generated) |
| `src/ReDevice.*` | the device: properties to engine, notes, lamps, silence |
| `src/ReProperties.h` | property ids (generated) |

`tools/re/generate.py` holds the property table. Its order, names and
`property_tag`s mirror the plug-in's parameters (`src/Parameters.cpp`). The
list is frozen in `tools/re/property_tags.json`: properties can only be
appended (`generate.py --add-tags`), never renamed, removed or renumbered.

## Licensing

The code here is MIT like the rest of the repository. The panel artwork is
drawn from the plug-in's own vector panel (classic theme) by `tools/re_art`.
Reason's own parts (device-name tape, patch browse group, sockets, power cord)
are copied from the SDK at build time and are not part of this repository.
Before an RE built from this code is distributed outside the Reason Studios
Shop, the RE SDK License Agreement requires its text to ship with it.
