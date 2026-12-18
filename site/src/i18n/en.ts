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
      'A Factory bank of 101 presets, and your own sound banks to create, import and export',
      'Two panel themes, Modern and Classic, on a resizable vector panel',
      'Adjustable pitch-bend range, stored modulation depth, output-to-input feedback patch',
      'Universal binaries for Apple Silicon and Intel Macs, and x64 binaries for Windows',
    ],
    compare: {
      text: 'How close does it get? Mini Moop is measured against recordings of a real Model D.',
      link: 'See the comparison with a real Minimoog',
    },
  },
  hardware: {
    metaTitle: 'Mini Moop compared with a real Minimoog Model D',
    metaDescription:
      'Harmonic-by-harmonic measurements of Mini Moop against recordings of a real Minimoog Model D: sawtooth, square and triangle, filter open, plus the self-oscillating filter, the feedback patch and notes dying away.',
    back: 'How the emulation works',
    title: 'Compared with a real Minimoog',
    intro:
      'Mini Moop is built from the schematics, not tuned by ear. To check the result, it is measured against recordings of a real Model D made by Starsky Carr. Five patches are shown in full: the three waveforms of one oscillator with the filter fully open, each played on two notes, then the filter self-oscillating and the feedback patch. Mini Moop plays the same patch at the same pitch on its nominal unit, with every part at its rated value and every trim set exactly.',
    methodTitle: 'How the results are judged',
    method: [
      'Only the held part of each note is measured. The level of every harmonic up to 20 kHz is taken relative to the fundamental.',
      'Harmonics H2 to H30 are judged when they are louder than −40 dB. A gap within ±1 dB is a match and within ±3 dB is close; above H10 these limits are ±2 and ±6 dB. Weaker harmonics are shown but not judged.',
      'The energy of each octave band up to 20 kHz is compared in the same way: a match within ±1 dB, close within ±3 dB.',
    ],
    tutorial: {
      title: 'Reading the measurements',
      intro: 'A few notions are enough to read the charts below, and none of them needs any maths.',
      cards: [
        {
          title: 'A note is a stack of harmonics',
          text: 'A note played at 65 Hz is not a single frequency. It is the sum of a fundamental at 65 Hz and of harmonics at 2, 3, 4… times that frequency: 130, 196, 261 Hz and so on. Each waveform has its own recipe. The sawtooth has every harmonic, each a little weaker than the one before; the square has almost only the odd ones; the triangle too, but they fade much faster. The ear hears this recipe as the timbre.',
        },
        {
          title: 'Levels in decibels',
          text: 'Each harmonic is measured in decibels (dB) relative to the fundamental, which therefore sits at 0 dB. Every 6 dB down halves the amplitude, and 20 dB down divides it by ten. On a steady tone, 1 dB is about the smallest change in level the ear can notice; a few tenths of a dB cannot be heard.',
        },
        {
          title: 'Reading a harmonics chart',
          text: 'Each harmonic gets a blue ring for the Model D and an orange dot for Mini Moop. When the dot sits in the middle of its ring, the two instruments agree on that harmonic. A dot above its ring means that Mini Moop plays that harmonic louder; below, softer.',
        },
        {
          title: 'Why phases are ignored',
          text: 'Two waves can contain exactly the same harmonics at the same levels and still look different on a scope, because their harmonics are shifted in time against each other. On a steady tone like these, they sound the same. Microphones, converters and cables shift these phases by themselves, so only the levels are compared.',
        },
        {
          title: 'Octave bands',
          text: 'Harmonics are also grouped by octave: H2–H3, H4–H7, H8–H15 and so on, up to 20 kHz, the limit of hearing. The power of each band is added up for both instruments, then compared. A band gap reveals a trend, such as “slightly brighter in the treble”, even where the harmonics are too many or too weak to judge one by one.',
        },
        {
          title: 'Slope and centroid',
          text: 'Two figures sum up a whole spectrum. The spectral slope says how fast the harmonics fall, in dB per octave: about −6 dB/oct for a sawtooth, steeper for a triangle. The spectral centroid is the centre of gravity of the spectrum, in hertz: the higher it is, the brighter the sound.',
        },
      ],
      amplitude: 'Amplitude',
      match: 'match',
      stronger: 'louder',
      weaker: 'softer',
      inPhase: 'Harmonics in phase',
      shifted: 'Same harmonics, phases shifted',
      bandsCaption: 'Sawtooth harmonics grouped by octave',
      slopeCaption: 'Sawtooth at 65 Hz, harmonics on an octave scale',
      slopeLabel: '−6 dB/oct',
      centroidLabel: 'centroid',
    },
    summaryTitle: 'At a glance',
    columns: {
      waveform: 'Patch',
      note: 'Note',
      verdict: 'Result',
      harmonics: 'Harmonics that match',
      bands: 'Largest octave-band gap',
    },
    verdicts: { OK: 'Match', watch: 'Close', KO: 'Off' },
    waves: {
      sawtooth: {
        name: 'Sawtooth',
        text: 'Every harmonic is within 0.2 dB of the Moog, and every octave band within 0.4 dB, up to 20 kHz.',
      },
      square: {
        name: 'Square',
        text: 'The Mini Moop square is a little further from 50 % than this Moog’s: about 48.6 % against 48.75 %, well within the parts’ tolerances. Its weak even harmonics come out about 1 dB stronger, and its odd harmonics near H25–H29 fall off a little sooner. The energy of every octave band stays within about 0.1 dB.',
      },
      selfOsc: {
        name: 'Filter self-oscillating',
        text: 'Emphasis at 10 and no oscillator: the filter whistles on its own, an almost pure sine whose pitch is set with the cutoff knob, as on the Moog. The only harmonics loud enough to judge, H2 and H3, sit about 32 and 35 dB below the tone; Mini Moop has them 2 to 3 dB weaker, hence “Close”. Its level is about 0.6 dB below the Moog’s, measured against the sawtooth of the same session.',
      },
      feedback: {
        name: 'Feedback patch',
        text: 'The output patched back into the external input, the classic overdrive trick. The take opens on a clean sawtooth, then the input level is raised until the sound saturates; that level is not known, so it is estimated from the sound. The clean note matches within 0.2 dB. The saturated one stays within 1.5 dB from H2 up to 20 kHz; its octave bands above 4 kHz are 1 to 1.5 dB too bright, hence “Close”. It needs the low-pass described further down: on the scope, the edge made by the loop is rounded as on the Moog.',
      },
      triangle: {
        name: 'Triangle',
        text: 'The triangle has few strong harmonics: only four are loud enough to be judged one by one, so a single one can decide the result. Three of them match. The fourth, H2 (the octave above the note), is 2.8 dB too soft at C2, just inside the 3 dB limit, hence “Close”; at C3 it is 3.4 dB too soft, just past the limit, hence “Off”. Everything else matches: the octave bands stay within about 0.5 dB up to 20 kHz. The cause lies in the recorded Moog rather than in the model: one of its internal trims (the balance of the VCA, the amplifier) seems slightly off, which adds this kind of harmonic. Each unit in the plugin has such a small offset, but the unit measured here is trimmed perfectly. With the same offset, both notes match. The difference concerns a harmonic about 30 dB below the note itself, and is barely audible.',
      },
    },
    others: {
      title: 'Other tests',
      intro: 'More of Starsky Carr’s takes test other parts of the instrument. When a recording does not tell a setting, it is estimated from the sound itself.',
      columns: { test: 'Test', result: 'Result per note' },
      rows: {
        highSaw: {
          name: 'High sawtooths',
          text: 'Five short notes from 800 to 1600 Hz, within 0.1 dB up to 8 kHz. Above that, the recorded filter is not quite open and moves from note to note, so the cutoff is estimated on each note.',
        },
        decay: {
          name: 'Notes dying away',
          text: 'Sustain at 0: the level is followed over time instead of the spectrum (decay time estimated). On C3 it matches within 5 %; on C2 the end of the decay is about 3 % slow.',
        },
      },
      labels: { clean: 'clean', overdriven: 'overdriven' },
      correctionsTitle: 'Two corrections drawn from these recordings',
      corrections: [
        'The overdriven feedback patch was too bright. A gentle 1 kHz low-pass on the patch matches the Moog; it is on by default and can be switched off in the Settings screen of the menu (FEEDBACK LOW-PASS).',
        'Uncorrected, notes dying away hold their full level for too short a time. The loudness contour now drives the amplifier a little harder, which holds the start of the note as long as on the Moog.',
      ],
      correctionsNote: 'Nothing in the schematics explains these two differences: they are fitted in this plugin.',
    },
    listen: {
      miniMoop: 'Listen to Mini Moop:',
      play: 'Play Mini Moop, {note}',
      pause: 'Pause Mini Moop, {note}',
      error: 'This clip cannot be played.',
    },
    scopeTitle: 'Oscilloscope: {periods} periods ({note}), from the held part',
    scopeNote: 'Raw recording against Mini Moop at the same level, shifted in time to line up. The recording chain alters the phases of the harmonics and so the shape a little: it is shown, not judged.',
    inverted: 'inverted',
    harmonicsTitle: 'Harmonics, dB relative to the fundamental',
    harmonicsAxis: 'Harmonic number',
    gapsTitle: 'Gap per harmonic: Mini Moop minus Model D, dB',
    gapsNote: 'Judged harmonics only. Shaded: match and close, ±1 and ±3 dB up to H10, ±2 and ±6 dB above. ✕ off, ≈ close.',
    bandsTitle: 'Octave bands: Mini Moop minus Model D, dB',
    bandsAxis: 'Band, Hz',
    legendRef: 'Model D',
    legendVst: 'Mini Moop',
    notJudged: 'not judged',
    tolerance: 'Shaded: match (±1 dB) and close (±3 dB)',
    slope: 'Spectral slope',
    centroid: 'Spectral centroid',
    perOctave: 'dB/oct',
    showValues: 'Show the values',
    harmonic: 'Harmonic',
    band: 'Band',
    gap: 'Gap',
    credit:
      'Reference recordings by Starsky Carr, shared in the “Software Minimoog Shootout” thread on Gearspace. They are used here for measurement only: the site shows the figures and a few periods drawn as curves, not the recordings. The clips you can play are Mini Moop’s renders of the same patches.',
    creditLink: 'The Gearspace thread',
    tool: 'Measured with the repository’s comparison tool, on the model at commit {commit}:',
    toolLink: 'tools/compare',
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
    license: 'Mini Moop is free and open-source software; its source code is released under the MIT License.',
    trademark:
      'Minimoog and Model D are trademarks of Moog Music Inc. Mini Moop is an independent personal project, not affiliated with or endorsed by Moog Music, and uses no original logo or artwork.',
    builtWith: 'Built with JUCE.',
    vstTrademark: 'VST is a registered trademark of Steinberg Media Technologies GmbH.',
    auTrademark: 'Audio Units and the Audio Units logo are trademarks of Apple Inc.',
    source: 'Source code',
  },
};

export default en;
