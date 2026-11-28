// English texts: the reference. fr.ts must have exactly the same keys
// (checked when the site is built, see index.ts).

const en = {
  meta: {
    title: 'Mini Moop: a Minimoog Model D simulated component by component',
    description:
      'Mini Moop is a free synthesizer for macOS and Windows (VST® 3, standalone app, and AU on macOS) that simulates the Minimoog Model D at the level of its electronic components.',
  },
  nav: {
    signal: 'Signal flow',
    how: 'How it works',
    listen: 'Listen',
    download: 'Download',
    github: 'GitHub',
    otherLanguageLabel: 'Lire cette page en français',
  },
  blockDiagram: {
    title: 'From oscillators to output',
    intro: 'This is the signal flow diagram of the Model D. Audio runs from left to right. Control voltages feed the blocks, and each knob and switch sits where it acts.',
    scrollHint: 'Swipe horizontally to follow the diagram',
    svgTitle: 'Mini Moop block diagram',
    svgDescription: 'Oscillators 1 to 3, noise and the external input feed the mixer, then the voltage-controlled low-pass filter, the VCA and the output stage. Tune, the pitch wheel, glide and the keyboard set the oscillator pitch. The modulation mix of oscillator 3 and noise, scaled by the modulation wheel, can modulate the oscillators and the filter. The keyboard gate triggers the filter and loudness contours.',
    to: 'to',
    from: 'from',
    blocks: {
      glide: 'portamento',
      keyboard: '1 V/oct · gate',
      noise: 'white / pink',
      vcf: '24 dB/oct ladder',
      vca: 'amplifier',
      a440: 'reference',
      mainLamp: 'lamp',
    },
    sheetSubtitle: 'Block diagram · one voice',
    legend: {
      audio: 'Audio',
      cv: 'Control voltage (CV)',
      gate: 'Gate / trigger',
      knob: 'Panel knob',
      switch: 'Panel switch',
      sum: 'Sum of voltages',
      selector: 'Rotary selector',
      lamp: 'Panel lamp (LED)',
    },
    notes: [
      'OSC. 3 CONTROL off: Oscillator 3 no longer follows the keyboard or the modulation and runs freely over a wide range, down to slow modulation rates.',
      'WHITE gives white noise to the mixer and pink noise to MOD. MIX. PINK gives pink noise to the mixer and red noise to MOD. MIX.',
      'The blue DECAY switch acts on both contours. On: after you release the key, the sound fades out over the DECAY time. Off: the sound stops almost at once.',
      'MOD. AMOUNT (not on the original) sets a minimum position for the modulation wheel.',
      'FEEDBACK (not on the original) sends the main output back into the external input, like the classic patch cable on the Model D.',
      'The orange GLIDE switch turns the glide on or off. On: the pitch slides smoothly from one note to the next, at the speed set by the GLIDE knob. Off: the pitch jumps straight to the new note.',
      'The orange OSCILLATOR MODULATION switch sends the modulation mix to the pitch of Oscillators 1 and 2, and to Oscillator 3 when OSC. 3 CONTROL is on. Use it for vibrato, trills or FM; the MOD. wheel sets the depth.',
    ],
    caption: 'One voice is shown. In polyphonic mode, Mini Moop repeats it for each voice.',
  },
  hero: {
    tagline: 'A Minimoog Model D, simulated component by component',
    lead:
      'A free synthesizer for macOS and Windows, as a VST® 3 plugin and a standalone app, plus an Audio Unit on macOS. Instead of imitating the sound, it calculates what every transistor, capacitor and resistor of the original circuit does, many thousands of times per second.',
    compatibility: 'Platforms and formats',
    platforms: 'Operating systems',
    formats: 'Formats',
    standalone: 'Standalone',
    download: 'Download',
    source: 'Source code on GitHub',
    themes: 'Panel theme',
    modern: 'Modern',
    classic: 'Classic',
    panelAlt: 'The Mini Moop panel: controllers, oscillator bank, mixer, modifiers, output, and the keyboard with its wheels',
  },
  how: {
    title: 'How the emulation works',
    intro:
      'Most software synthesizers imitate the sound of an instrument with recipes tuned by ear. Mini Moop imitates the circuit: it rebuilds the schematics of the original and lets the sound come out of them.',
    cards: [
      {
        title: 'The circuit, not a recipe',
        text: 'Each section, from the oscillators and ladder filter to the mixer and noise source, is built from the parts listed in Moog’s service manual.',
      },
      {
        title: 'Real parts, real quirks',
        text: 'Transistors respond to temperature and small manufacturing differences. These quirks shape the sound, from warm mixer overdrive to a whistling filter at high resonance.',
      },
      {
        title: 'Every voice is unique',
        text: 'Each voice gets its own component values and is calibrated using the service manual. The Unit setting lets you choose another example of the instrument.',
      },
      {
        title: 'Natural pitch drift',
        text: 'The circuits warm and cool over time, causing small pitch changes, just like the original. Drift ranges from perfectly stable to a hot stage.',
      },
      {
        title: 'Checked against the manual',
        text: 'The circuits are compared with ngspice, then each unit is checked against the service manual for tuning, ranges and levels.',
      },
      {
        title: 'One specific Model D',
        text: 'Mini Moop simulates revision 2 of the Model D oscillator board: the “old board” with a CA3046 transistor array (serial numbers 1237–10174).',
      },
    ],
    featuresTitle: 'On top of the original',
    features: [
      'Monophonic like the original, or polyphonic with 2 to 8 voices',
      'Quality setting: 2x, 4x or 8x oversampling',
      'A Factory bank of 52 presets, and your own sound banks to create, import and export',
      'Two panel themes, Modern and Classic, on a resizable vector panel',
      'Adjustable pitch-bend range, stored modulation depth, output-to-input feedback patch',
      'Universal binaries for Apple Silicon and Intel Macs, and x64 binaries for Windows',
    ],
  },
  listen: {
    title: 'Listen',
    intro: 'The only added effects on some samples are reverb and delay.',
    soon: 'Recording coming soon',
    play: 'Play',
    pause: 'Pause',
    seek: 'Seek through recording',
    playError: 'Unable to play this recording.',
    waveformError: 'Unable to display the waveform.',
    samples: {
      'sample-1': 'A pulsing, highly resonant bass with a feedback edge (Factory bank).',
      'sample-2': 'A dense bass built from three slightly detuned sawtooths, shaped by a punchy filter envelope (inpired by CA-72).',
      'sample-3': 'A sawtooth bass line joined by a lower triangle and a resonant filter (inspired by Arturia Mini V4).',
      'sample-4': 'A percussive, metallic tone combining a high rectangle wave, a low triangle and noise (Factory bank).',
      'sample-5': 'A gliding lead combining a high square wave and a lower triangle through a resonant filter (Factory bank).',
      'sample-6': 'A gliding sawtooth bass sequence with a resonant filter (inspred by Arturia Mini V4).',
    },
  },
  download: {
    title: 'Download',
    intro: 'Free and open source. Choose your platform: one ZIP contains the app and plugins.',
    version: 'Version {version}, released on {date}',
    noRelease: 'The first release is on its way: the buttons open the releases page on GitHub.',
    downloadZip: 'Download ZIP',
    archivePending: 'Archive not uploaded yet — view release',
    platforms: {
      macos: {
        name: 'macOS',
        detail: 'Standalone app + VST3 + Audio Unit',
        requirements: 'macOS 11 or later · Apple Silicon & Intel',
        install: 'Extract the ZIP. Move Mini Moop.app to /Applications, Mini Moop.vst3 to ~/Library/Audio/Plug-Ins/VST3, and Mini Moop.component to ~/Library/Audio/Plug-Ins/Components. Create these plugin folders if needed, then restart your music software.',
      },
      windows: {
        name: 'Windows',
        detail: 'Standalone app + VST3',
        requirements: 'Windows 10 or later · x64',
        install: 'Extract the ZIP before launching Mini Moop.exe. Copy the entire Mini Moop.vst3 folder to C:\\Program Files\\Common Files\\VST3 (administrator permission may be needed), then restart your music software. Audio Units are only available on macOS.',
      },
    },
    installIntro: 'The standalone app works with a MIDI keyboard, without a host. Use VST3 in compatible music software, or Audio Unit in Logic Pro, GarageBand and MainStage.',
    quarantineTitle: 'macOS: before the first launch',
    quarantineText:
      'Mini Moop is not signed with an Apple developer certificate, so macOS blocks it after a download. Clear the quarantine flag once, in the Terminal app, on the bundles you installed:',
    copy: 'Copy',
    copied: 'Copied',
    allReleases: 'All releases and release notes',
  },
  footer: {
    license: 'Mini Moop is free software, licensed under the GNU AGPLv3 or later.',
    trademark:
      'Minimoog and Model D are trademarks of Moog Music Inc. Mini Moop is an independent personal project, not affiliated with or endorsed by Moog Music, and uses no original logo or artwork.',
    builtWith: 'Built with JUCE.',
    vstTrademark: 'VST is a registered trademark of Steinberg Media Technologies GmbH.',
    auTrademark: 'Audio Units and the Audio Units logo are trademarks of Apple Inc.',
    source: 'Source code',
  },
};

export default en;
