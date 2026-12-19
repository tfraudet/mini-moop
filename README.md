# Mini Moop

Mini Moop is a synthesizer plugin that simulates the Minimoog Model D at the level of its electronic components. It is available as a VST® 3 plugin, an AU (Audio Unit) plugin and a standalone application, and also as a Rack Extension for Reason (in [`re/`](re/README.md)). Every format runs the same engine. On top of the original monophonic instrument, it adds an optional polyphonic mode.

**[Downloads and sound samples](https://tfraudet.github.io/mini-moop/)**

![The Mini Moop panel, Classic theme](site/src/assets/panel-classic.jpg)

## How the simulation works

Most software synthesizers imitate the *sound* of an instrument with signal-processing recipes tuned by ear. Mini Moop instead imitates the *circuit*: it takes the electronic schematics of the original and calculates, many thousands of times per second, what every part of the circuit does.

- **Each block of the schematic is rebuilt from its parts.** The oscillators, the famous transistor ladder filter, the envelopes, the amplifier, the mixer and the noise source are each described by their actual components: transistors, diodes, capacitors, resistors and op-amps, with values taken from the service manual.
- **The components behave like the real ones.** A transistor is not a perfect switch or amplifier: its behaviour depends on its temperature and on small manufacturing differences. These imperfections are modelled, and they are what give the instrument its character, such as the warm overdrive when the mixer is pushed or the way the filter whistles at high resonance.
- **Every voice is a slightly different instrument.** Real components are never exactly at their nominal value. Each voice draws its own set of component values, then goes through the adjustment procedures of Moog's service manual, trimmer by trimmer, as a technician would calibrate a real unit. Changing the "Unit" setting is like playing another example of the instrument.
- **Tuning drift comes from physics, not from a random wobble.** The circuits warm up and cool down slightly over time, and the pitch drifts as a consequence, as on the original.
- **The models are checked against the documentation.** The circuits are transcribed from the service manual's schematics into netlists for ngspice, a standard circuit simulator used by electronics engineers, and the models are compared with it. The finished units are then put through the service manual's own acceptance checks (tuning, ranges, levels).
- **One specific version of the instrument.** The Model D's oscillator board went through three revisions. Mini Moop simulates **revision 2** (the "old board" with a CA3046 transistor array, serial numbers 1237 to 10174). See [Which revision and which boards are simulated](DETAILS.md#which-revision-and-which-boards-are-simulated).

Minimoog and Model D are trademarks of Moog Music Inc. Mini Moop is an independent personal project, not affiliated with or endorsed by Moog Music, and uses no original logo or artwork. VST is a registered trademark of Steinberg Media Technologies GmbH.

## Build the VST

This builds the VST3 and AU plugins, the standalone app and the tests.

Dependencies:

- CMake 3.24+
- Ninja
- JUCE 9.0.5
- Catch2 3.16.1
- ngspice

For a local build on macOS with Command Line Tools:

```sh
# install build and validation tools. ngspice only needed for the live circuit validation tests
brew install cmake ninja ngspice  

# 1. configure
cmake -S . -B build/release -G Ninja -DCMAKE_BUILD_TYPE=Release 

# 2. build
cmake --build build/release

# 3. test
(cd build/release && ctest --output-on-failure)
```

The build creates the standalone app, VST3 and AU.

1. **Configure** (once per build folder): reads CMakeLists.txt from the sources (-S .), fetches the dependencies, checks the compiler and writes the build files into build/release (-B), keeping the source tree clean. -G Ninja generates files for Ninja rather than Makefiles or Xcode. -DCMAKE_BUILD_TYPE=Release turns the optimisations on; a Debug build is much slower to run, which matters for a circuit simulation. These choices are stored in build/release/CMakeCache.txt: run this step again only for a new build folder or to change an option.
2. **Build** (after every code change): runs Ninja in build/release to compile and link the app, the plugins, the tests and the snapshot tool. It is incremental: only the files changed since the last build are recompiled, and an edited CMakeLists.txt is picked up automatically. Add --target <name> to build a single target (examples above). The targets are MiniMoop_All, MiniMoop_Standalone, MiniMoop_VST3, MiniMoop_AU, MiniMoopSnapshot, minimoop_tests and minimoop_bank_tests; cmake --build build/release --target help lists them all. --clean-first deletes the compiled files before building, so everything is recompiled with the same configuration (it can be combined with --target). Deleting the build folder and configuring again also resets the configuration: needed after changing the architecture, or when the build is broken by a compiler update (see below).
3. **Test**: runs the test suite built in step 2.

### Building a single target instead of everything

```sh
# the standalone app only
cmake --build build/release --target MiniMoop_Standalone   

# the VST3 only (also MiniMoop_AU, MiniMoop_All)
cmake --build build/release --target MiniMoop_VST3   

# the panel snapshot tool             
cmake --build build/release --target MiniMoopSnapshot 
```

### Forcing a rebuild
```sh
 # recompile everything, keep the configuration
cmake --build build/release --clean-first     

# from scratch                   
rm -rf build/release && cmake -S . -B build/release -G Ninja -DCMAKE_BUILD_TYPE=Release && cmake --build build/release   
```

If the link step fails with "linking with album file" after a Command Line Tools update, delete `build/release` and build again from scratch. LTO objects built by an older compiler cannot be linked by the new linker.

### Universal binaries (Apple Silicon and Intel)

By default the build produces **universal** binaries containing both an Apple Silicon (`arm64`) and an Intel (`x86_64`) version, for macOS 11 or later. Check with:

```sh
lipo -archs ~/Library/Audio/Plug-Ins/VST3/Mini\ Moop.vst3/Contents/MacOS/Mini\ Moop   # x86_64 arm64
```

During development, building only for your own machine is about twice as fast. Use a separate build folder so the universal build is not overwritten:

```sh
cmake -S . -B build/arm64 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_OSX_ARCHITECTURES=arm64
cmake --build build/arm64
```

The architecture setting is stored in the CMake cache, so changing it requires a new build folder (or deleting the existing one). Note that every build copies its plugins to `~/Library/Audio/Plug-Ins`, so an `arm64`-only build replaces the installed universal plugins until you rebuild `build/release`.

To test the Intel version on an Apple Silicon Mac, install Rosetta (`softwareupdate --install-rosetta --agree-to-license`) and prefix commands with `arch -x86_64`, for example `arch -x86_64 build/release/minimoop_tests`. If `arch -x86_64 auval` reports "didn't find the component" right after installing, run `killall -9 AudioComponentRegistrar` to refresh the Audio Unit registry.

### Rendering panel snapshots and application icons

`build/release/MiniMoopSnapshot_artefacts/Release/MiniMoopSnapshot panel.png [scale] [about|banks|settings|modern|classic]` renders the panel to an image without a host (optionally scaled, with an overlay open, or in a given theme). With `icon` as the third argument it renders the application icon instead (the About box logo on a transparent 1024 x 1024 canvas, times the scale): `resources/icon.png` (scale 1) and `resources/icon_small.png` (scale 0.25) are made this way and given to the Standalone app through `ICON_BIG` / `ICON_SMALL` in `CMakeLists.txt`. If the Finder or the Dock keeps showing the old icon, `touch` the app or run `killall Dock`.

## Build the Rack Extension

The Rack Extension (RE) for Reason is built with the Reason Studios Jukebox SDK 4.6.0 (Reason 10.1 and later). The SDK is not included in this repository: download it from the Reason Studios developer site and accept its license agreement. You also need RE2DRender (Reason Studios' GUI renderer), Reason Recon 13 (RESDK4) to run the device, and Python 3.10 or later. The panel artwork tool is built with CMake, so configure `build/release` as in [Build the VST](#build-the-vst) first.

From the repository root, on macOS:

```sh
# 1. draw the panels and render the GUI (re/GUI2D, re/GUI)
cmake --build build/release --target MiniMoopReArt
python3.12 tools/re/build_gui.py

# 2. the optimised (Deployment) build, installed into Recon's development folder
cd re
python3.12 build45.py local45 Deployment

# 3. the .u45 package for the Reason Studios developer portal: re/Output/Universal45/MiniMoop.u45
python3.12 build45.py universal45
```

Restart Recon after a new build. The SDK and RE2DRender are looked for next to the repository (`../Reason/SDK`, `../Reason/RE2DRender`); see [`re/README.md`](re/README.md) for other locations, the Testing build, the code generators and the device's layout.

## Architecture

```text
src/circuit/components   Diodes, BJTs, op-amps, potentiometers and tolerances
src/circuit/solver       Modified nodal analysis and Newton-Raphson solving
src/circuit/blocks       One C++ block per schematic circuit
src/engine               Voices, allocation, drift, oversampling and synthesis
src/                     JUCE parameters and audio processor
src/ui                   Resizable vector panel and sound-bank manager
presets                  Built-in Factory sound bank
tools/spice              Service-manual netlists and ngspice benchmarks
tools/blep               Generator of the engine's BLEP tables (constexpr data)
re/, tools/re            Reason Rack Extension (see re/README.md)
tests/                   Catch2 circuit, service-manual and performance tests
```

The engine is plain C++17 with no JUCE dependency, and also builds with the Reason Rack Extension toolchain. Full architecture notes are in [Architecture details](DETAILS.md#architecture-details).

## Added controls (not on the original)

On the strip above the keyboard:

- **Voices**: mono or 2–8 voice polyphonic mode.
- **Quality**: 2x, 4x or 8x oversampling.
- **Mod. Amt**: stored modulation depth.
- **Feedback**: output to External Input, with the mixer controlling the level.

In the **Settings** screen (burger menu, left of the PROGRAM display), for the settings rarely touched:

- **Drift**: from 0 (stable) to 3 (hot stage).
- **Unit**: tolerance seed, choosing another example of the instrument.
- **Bend Range**: pitch bend range.
- **Feedback Low-Pass**: rounds the feedback patch's overdrive with a 1 kHz low-pass, fitted on a recorded Model D (on by default; kept across programs).

## Sound banks

Programs come from **sound banks**: each bank holds presets grouped by category and is stored as one JSON file. The PROGRAM display and the host's program list show the presets of the **active bank**, numbered in category order.

- The **Factory** bank (`presets/Factory.json`) is built into the plugin and is read-only. It is active by default.
- Banks live in `~/Library/Application Support/Zazart/Mini Moop/presets/`. Factory is mirrored there so it can be seen and copied. A copy edited by hand is restored from the built-in version.
- The **Sound Banks** screen (burger menu, left of the PROGRAM display) shows the banks and their content. From it you can activate a bank and load a preset. You can also create, duplicate, rename, delete (to the Trash), import and export banks, save the current sound into a user bank, and rename or delete presets.
- Each project remembers its active bank. The last bank you activate becomes the default for new instances.

Format (values in parameter units, keyed by parameter ID; a parameter that is not listed takes its default value, and Unit, Quality and Drift are never stored):

```json
{
  "format": "MiniMoopBank", "version": 1,
  "name": "My Bank", "author": "", "description": "",
  "categories": [
    { "name": "Bass", "presets": [ { "name": "Deep", "values": { "cutoff": 3.5, "osc1Wave": 2 } } ] }
  ]
}
```

Rocker switches are two-state choice parameters (Off/On) rather than boolean parameters, so they survive a host state save and restore unchanged (required to pass pluginval).

### Importing sounds from other Minimoog plugins

The `tools/` folder has interoperability tools for people who own other Minimoog plugins. Each tool reads the presets of your own installation, converts them into a Mini Moop bank, and writes it as a JSON file. You then add that file with **Import** on the Sound Banks screen. Mini Moop does not ship any third-party sounds. You need your own licensed copy of the plugin, and the converted bank is for your own use.

| Plugin | Command | Default source | Default output |
|---|---|---|---|
| Arturia Mini V4 | `python3 tools/convert_arturia_mini_v4.py [library] [output]` | `/Library/Arturia/Presets/Mini V4` | `arturia-mini-v4-export.json` |
| Cherry Audio Miniverse | `python3 tools/convert_miniverse.py [library] [output]` | `~/Library/Application Support/CherryAudio/Minimode/Factory Presets/Miniverse Presets` | `miniverse-export.json` |
| Idle Foundry CA-72 | `python3 tools/convert_ca72.py [source] [output]` | `presets.toml` on GitHub (local file or URL accepted) | `ca-72-export.json` |
| UAD Minimoog | `python3 tools/convert_uad_minimoog.py [library] [output]` | `/Library/Application Support/Universal Audio/Plug-Ins/uaudio_minimoog.lunacomponent/extras/nks` | `uad-minimoog-export.json` |

The tools need only Python 3, with no extra packages. The plugins all model the same instrument, so each panel control is converted into Mini Moop's units, such as pot positions, semitones and the switches. Controls that Mini Moop does not have are dropped:

- **Arturia Mini V4**: effects, arpeggiator, LFO and modulation matrix.
- **Miniverse**: MIDI learn, MPE settings and the limiter. Each sub-folder becomes a category.
- **CA-72**: LFOs, arpeggiator, macros, drive and continuous waveforms. Each preset's first tag becomes its category.
- **UAD Minimoog**: LFO, alternate modulation sources, velocity sensitivity, note priority and trigger options are not converted. The first NKS type becomes the category. Envelope times and oscillator tuning are approximated; modulation using non-original sources will sound different.

Some units are not documented by the vendors, for example Miniverse's contour times and glide, or Arturia's filter modulation and glide switches. These are estimated, so a converted sound can need small adjustments by ear.

## References

* Moog Music, Minimoog Service Manual (Model 204D):
  * Complete scan, with the calibration procedure: [archive.org/details/moog_Moog_Minimoog_Service_Manual](https://archive.org/details/moog_Moog_Minimoog_Service_Manual)
  * Scan of sections 8 and 9: [archive.org/details/JL11387](https://archive.org/details/JL11387/mode/2up)
* [R. J. Folkman, The minimoog Model D Technical Service Manual](https://archive.org/details/moog_MINIMOOG-D_SERVICE_MANUAL/mode/2up)
* [Moog Music, A Guide to the Operation of the Mini Moog Model D, the original owner's manual](https://archive.org/details/synthmanual-moog-minimoog-owners-manual)
* [the reissue's Minimoog Model D Manual](https://cdn.inmusicbrands.com/Moog/Model%20D/Minimoog_Model_D_Manual.pdf)
* [Synth block diagrams](https://syntherjack.net/synth-block-diagram-guidelines/)

## License

Mini Moop's source code is licensed under the **MIT License** (`MIT`). The full license text is in [`LICENSE`](LICENSE). Releases up to 1.3.0 were published under the GNU Affero General Public License v3.0 or later, and they stay available under that license.

Third-party components keep their own licenses:

- **JUCE 9.0.5** is used by the plugin and the standalone app (the DSP engine does not use it). JUCE is available under the AGPLv3 or a commercial JUCE license. The released binaries link JUCE under the AGPLv3, so each binary as a whole is distributed under the AGPLv3; its source is this repository.
- **Catch2** is used by the unit tests only, under the Boost Software License 1.0.

**Rack Extension.** The `re/` folder contains the source of the Mini Moop Rack Extension for Reason. Like the rest of this repository, it is licensed under the MIT License. Building it requires the Reason Studios Jukebox SDK, which is not included and is subject to the Reason Studios Rack Extension SDK License Agreement. That agreement is reproduced in [`re/RE-SDK-LICENSE.txt`](re/RE-SDK-LICENSE.txt), as it requires, and it also applies to anyone who uses, changes or distributes the `re/` code. Rack Extensions sold in the Reason Studios Shop are compiled, copy-protected and licensed by Reason Studios under their own terms.

### Image credits

The panel textures in `resources/` are royalty-free images from their authors. They are not covered by the MIT License, and they keep their source sites' license terms:

- `resources/wood.jpg`: `rawpixel.com - Magnific.com`, image from [Magnific](https://www.magnific.com/fr/photos-gratuite/conception-fond-texture-pour-planchers-bois_16014663.htm).
- `resources/brushed.jpg`: `rawpixel.com - Magnific.com`, image from [Magnific](https://www.magnific.com/fr/photos-gratuite/plancher-bois-noir_4139256.htm).
- `resources/leather.jpg`: `Fabric 135`, image from [Texturelabs](https://texturelabs.org/textures/fabric_135/).
