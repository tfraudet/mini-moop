// Mini Moop - circuit-simulation synthesizer
// Copyright (c) 2026 Thierry Fraudet
//
// SPDX-License-Identifier: MIT
// See the LICENSE file at the root of this repository.

#pragma once
// The Rack Extension device: one Mini Moop engine driven by the Jukebox
// motherboard (MOM). It is the native object made in CreateNativeObject; like
// the engine it holds no heap memory and no pointer outside itself.

#include "Jukebox.h"
#include "ReProperties.h"
#include "engine/SynthEngine.h"

namespace mmre
{

class ReDevice
{
public:
    static constexpr int batch = 64; // frames per RenderRealtime call (Jukebox batch size)

    /** `sampleRate`, `quality`: first guesses; the host's rate and the QUALITY
        property are read in renderBatch, before anything is rendered.
        `quality`: 0 Eco, 1 High, 2 Ultra (the property's step index). Builds
        the units: this takes a moment, which Jukebox allows here only. A
        later QUALITY or sample rate change only re-prepares the engine, in
        renderBatch (allocation-free); only a new UNIT makes a new object. */
    ReDevice (double sampleRate, int unitSeed, int quality);

    void renderBatch (const TJBox_PropertyDiff diffs[], TJBox_UInt32 count);

    /** Internal rate per QUALITY step: the oversampling factor follows the host
        rate so that the CPU cost does not (Eco 88.2, High 176.4, Ultra
        352.8 kHz: 2x, 4x and 8x at 44.1 kHz, as the plug-in). */
    static int oversamplingFor (double sampleRate, int quality) noexcept;

private:
    void readProperties() noexcept;
    /** The panel with the CV inputs added (wheels, cutoff, volume), to the engine. */
    void applyPanel() noexcept;
    void handleNote (const TJBox_PropertyDiff& d) noexcept;
    void noteOn (int note, int velocity) noexcept;
    void noteOff (int note) noexcept;
    /** Gate/note CV in, with retrigger; the parameter CVs. */
    void readCv() noexcept;
    void writeCv() noexcept;
    void updateLamps() noexcept;
    /** Re-prepares the engine for a new rate or QUALITY; held notes end. */
    void configure (double sampleRate, int quality) noexcept;

    mm::SynthEngine engine;
    mm::PanelState panel;

    TJBox_ObjectRef customProps {}, noteStates {}, environment {}, transport {};
    TJBox_ObjectRef outLeft {}, outRight {}, extIn {};
    TJBox_PropertyRef props[propCount] {};
    TJBox_PropertyRef pitchBendRef {}, modWheelRef {}, sustainRef {}, noteOnRef {}, overloadRef {};

    // CV. Parameter inputs, in order: pitch wheel, mod wheel, cutoff, volume.
    static constexpr int paramCvCount = 4;
    TJBox_ObjectRef gateIn {}, noteIn {}, gateOut {}, noteOut {};
    TJBox_ObjectRef paramCvIn[paramCvCount] {};
    double paramCv[paramCvCount] {};
    int lastGateCv = 0, lastNoteCv = 0;
    int cvNote = -1;        // the note the gate CV holds, -1 none
    int lastNote = 60, lastVelocity = 0;
    double gateOutValue = -1.0, noteOutValue = -1.0;

    TJBox_Float64 lastReset = 0.0;
    bool firstBatch = true;
    double masterTuneCents = 0.0;
    double sampleRate = 0.0;
    int qualityStep = -1;
    bool dirty = true;     // custom properties changed since they were last read
    bool sustainDown = false;
    bool noteOnLamp = false;
    int overloadStep = 0;
    int lampCountdown = 0;
    int heldNotes = 0;
    bool held[128] {};
    float outBuffer[batch] {};
    float inBuffer[batch] {};
};

} // namespace mmre
