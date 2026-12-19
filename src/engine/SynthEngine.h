// Mini Moop - circuit-simulation synthesizer
// Copyright (c) 2026 Thierry Fraudet
//
// SPDX-License-Identifier: MIT
// See the LICENSE file at the root of this repository.

#pragma once
// Top-level engine: voice allocation, oversampled rendering of the voices,
// decimation back to the host rate, output coupling capacitor, A-440
// reference. Pure C++ (no JUCE), real-time safe after prepare().

#include "Decimator.h"
#include "PanelState.h"
#include "Voice.h"
#include "VoiceAllocator.h"

#include <array>
#include <cstdint>

namespace mm
{

class SynthEngine
{
public:
    static constexpr int maxVoices = VoiceAllocator::maxVoices;

    /** Builds the voices ("units") from a seed. Not real-time: call from prepare
        or when the user changes the unit seed. `nominal` builds the nominal
        unit instead: no tolerance draw, every trim exact (Voice::build). */
    void build (uint64_t unitSeed, bool nominal = false);

    void prepare (double hostSampleRate, int maxBlockSize, int oversampling);
    int oversampling() const noexcept { return osFactor; }

    /** The oversampling factor (1, 2, 4 or 8) that brings `hostSampleRate`
        to about `internalRate`: 4x at 44.1/48 kHz, 2x at 88.2/96 kHz, 1x at
        192 kHz, 8x at 22.05 kHz. The CPU cost follows the internal rate, so
        this keeps it the same at every host rate (used by the Rack Extension;
        the plug-in's QUALITY setting chooses the factor itself). */
    static constexpr int oversamplingForRate (double hostSampleRate, double internalRate = 176400.0) noexcept
    {
        int f = 1;
        while (f < maxOversampling && hostSampleRate * f < 0.99 * internalRate)
            f *= 2;
        return f;
    }

    /** New target panel state; continuous controls are smoothed (~10 ms). */
    void setPanel (const PanelState& p) noexcept { target = p; if (! panelInitialised) { panel = p; panelInitialised = true; } }
    const PanelState& getPanel() const noexcept { return panel; }
    void setVoiceMode (bool poly, int voices) noexcept;

    void noteOn (int note, float velocity) noexcept;
    void noteOff (int note) noexcept;
    void sustainPedal (bool down) noexcept { alloc.setSustainPedal (down); }
    void allNotesOff() noexcept;

    /** Renders `n` host samples (mono) into `out`. `in` may be null. A
        non-finite sample (which should never happen) is written as 0 and
        resets the output filter, so that a host never receives NaN or Inf. */
    void process (float* out, const float* in, int n) noexcept;

    /** True when nothing sounds: no unit active, the A-440 off, and the
        last rendered chunk's peak below `threshold` (the output filter's and
        the decimator's tails have died away). A host can then skip rendering
        (Jukebox silence detection). The external input alone does not sound
        without a unit gated, so it does not matter here. */
    bool isSilent (double threshold = 1.0e-6) const noexcept;

    Voice& voice (int i) noexcept { return voices[size_t (i)]; }

    /** OVERLOAD lamp brightness, 0..1: the brightest lamp of the sounding units. */
    double overloadLamp() const noexcept { return lamp; }
    // Volts -> digital full scale (+/-2.85 V). The absolute level of an analogue
    // instrument in a DAW is set by the interface's gain, so this is a choice,
    // not part of the circuit: one oscillator at full volume peaks near -7 dBFS
    // and three near -5 dBFS. The FEEDBACK patch with the external input
    // pre-amp saturated can go above 0 dBFS (floating point keeps it intact).
    static constexpr double outputScale = 0.35;
    static constexpr double inputScale = 0.25;  // external input: digital full scale = +/-4 V

private:
    void apply (const VoiceCommand& c) noexcept;

    std::array<Voice, maxVoices> voices;
    VoiceAllocator alloc;
    Decimator decimator;
    Interpolator interpolator;
    PanelState panel, target;
    bool panelInitialised = false, built = false;
    uint64_t builtSeed = 0;
    bool builtNominal = false;
    double smoothCoeff = 0.1;
    static constexpr int smoothChunk = 16; // host samples per smoothing step (and per render chunk)
    static constexpr int maxOversampling = 8;
    // Fixed-size work buffers (no heap): one render chunk at the oversampled
    // rate. The engine is then one self-contained block of memory, as a
    // Reason Rack Extension native object must be.
    static constexpr int chunkCapacity = smoothChunk * maxOversampling;
    std::array<double, chunkCapacity> osBuffer {}, extBuffer {};
    double hostRate = 48000.0;
    int osFactor = 4, maxBlock = 512;
    double dcState = 0.0, dcPrevIn = 0.0, dcCoeff = 0.9995;
    double refPhase = 0.0, refHz = 440.0;
    std::array<double, chunkCapacity> refBuffer {};
    // The A-440 oscillator's output at Q4's emitter (board 4, circuit 13): ngspice
    // on the drawn Wien bridge (tools/spice/a440.cir, a440_harmonics.py): a
    // 0.854 V peak fundamental, and the harmonics its limiter and its
    // saturated follower leave, "a somewhat imperfect sinewave" (Folkman).
    static constexpr double refPeak = 0.854;
    static constexpr std::array<double, 5> refHarmonics { 0.143, 0.061, 0.029, 0.019, 0.008 }; // 2nd to 6th
    double polyGain = 1.0; // 1/sqrt(voices) in poly mode: a full chord stays below full scale
    double lamp = 0.0;
    double lastChunkPeak = 0.0; // |output| peak of the last chunk (isSilent)
};

} // namespace mm
