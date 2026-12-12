// Mini Moop - circuit-simulation synthesizer
// Copyright (C) 2026 Thierry Fraudet
//
// This program is free software: you can redistribute it and/or modify
// it under the terms of the GNU Affero General Public License as published
// by the Free Software Foundation, either version 3 of the License, or
// (at your option) any later version.
//
// This program is distributed in the hope that it will be useful,
// but WITHOUT ANY WARRANTY; without even the implied warranty of
// MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
// GNU Affero General Public License for more details.
//
// You should have received a copy of the GNU Affero General Public License
// along with this program.  If not, see <https://www.gnu.org/licenses/>.
//
// SPDX-License-Identifier: AGPL-3.0-or-later

#pragma once
// Top-level engine: voice allocation, oversampled rendering of the voices,
// decimation back to the host rate, output coupling capacitor, A-440
// reference. Pure C++ (no JUCE), real-time safe after prepare().

#include "Decimator.h"
#include "PanelState.h"
#include "Voice.h"
#include "VoiceAllocator.h"

#include <array>
#include <vector>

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

    /** New target panel state; continuous controls are smoothed (~10 ms). */
    void setPanel (const PanelState& p) noexcept { target = p; if (! panelInitialised) { panel = p; panelInitialised = true; } }
    const PanelState& getPanel() const noexcept { return panel; }
    void setVoiceMode (bool poly, int voices) noexcept;

    void noteOn (int note, float velocity) noexcept;
    void noteOff (int note) noexcept;
    void sustainPedal (bool down) noexcept { alloc.setSustainPedal (down); }
    void allNotesOff() noexcept;

    /** Renders `n` host samples (mono) into `out`. `in` may be null. */
    void process (float* out, const float* in, int n) noexcept;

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
    static constexpr int smoothChunk = 16; // host samples per smoothing step
    std::vector<double> osBuffer, extBuffer;
    double hostRate = 48000.0;
    int osFactor = 4, maxBlock = 512;
    double dcState = 0.0, dcPrevIn = 0.0, dcCoeff = 0.9995;
    double refPhase = 0.0, refHz = 440.0;
    std::vector<double> refBuffer;
    // The A-440 oscillator's output at Q4's emitter (board 4, circuit 13): ngspice
    // on the drawn Wien bridge (tools/spice/a440.cir, a440_harmonics.py): a
    // 0.854 V peak fundamental, and the harmonics its limiter and its
    // saturated follower leave, "a somewhat imperfect sinewave" (Folkman).
    static constexpr double refPeak = 0.854;
    static constexpr std::array<double, 5> refHarmonics { 0.143, 0.061, 0.029, 0.019, 0.008 }; // 2nd to 6th
    double polyGain = 1.0; // 1/sqrt(voices) in poly mode: a full chord stays below full scale
    double lamp = 0.0;
};

} // namespace mm
