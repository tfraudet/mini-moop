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

    /** `quality`: 0 Eco, 1 High, 2 Ultra (the property's step index). Builds
        the units: this takes a moment, which Jukebox allows here only. */
    ReDevice (double sampleRate, int unitSeed, int quality);

    void renderBatch (const TJBox_PropertyDiff diffs[], TJBox_UInt32 count);

    /** Internal rate per QUALITY step: the oversampling factor follows the host
        rate so that the CPU cost does not (Eco 88.2, High 176.4, Ultra
        352.8 kHz: 2x, 4x and 8x at 44.1 kHz, as the plug-in). */
    static int oversamplingFor (double sampleRate, int quality) noexcept;

private:
    void readProperties() noexcept;
    void handleNote (const TJBox_PropertyDiff& d) noexcept;
    void updateLamps() noexcept;

    mm::SynthEngine engine;
    mm::PanelState panel;

    TJBox_ObjectRef customProps {}, noteStates {}, environment {}, transport {};
    TJBox_ObjectRef outLeft {}, outRight {}, extIn {};
    TJBox_PropertyRef props[propCount] {};
    TJBox_PropertyRef pitchBendRef {}, modWheelRef {}, sustainRef {}, noteOnRef {}, overloadRef {};

    TJBox_Float64 lastReset = 0.0;
    bool firstBatch = true;
    double masterTuneCents = 0.0;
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
