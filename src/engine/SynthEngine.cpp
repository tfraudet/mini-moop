// Mini Moop - circuit-simulation synthesizer
// Copyright (c) 2026 Thierry Fraudet
//
// SPDX-License-Identifier: MIT
// See the LICENSE file at the root of this repository.

#include "../circuit/components/MathConstants.h"
#include "SynthEngine.h"

#include <algorithm>
#include <cmath>

namespace mm
{

void SynthEngine::build (uint64_t unitSeed, bool nominal)
{
    // Drawing and calibrating eight units takes a moment (the bench renders of
    // Voice::build): nothing to do when the units asked for are already there.
    if (built && unitSeed == builtSeed && nominal == builtNominal)
        return;
    built = true;
    builtSeed = unitSeed;
    builtNominal = nominal;
    for (int i = 0; i < maxVoices; ++i)
        voices[size_t (i)].build (unitSeed * 1000003ull + uint64_t (i) * 7919ull + 1ull, nominal);
    // A-440 Adjustment (service manual 5.7): the trim is set "for 440 +/- 1Hz".
    Rng rng = nominal ? Rng::centred() : Rng (unitSeed ^ 0xA440ull);
    refHz = 440.0 + 0.3 * rng.normal();
}

void SynthEngine::prepare (double hostSampleRate, int maxBlockSize, int oversampling)
{
    hostRate = hostSampleRate;
    maxBlock = std::max (1, maxBlockSize);
    osFactor = oversampling >= 8 ? 8 : oversampling >= 4 ? 4 : oversampling >= 2 ? 2 : 1;
    decimator.prepare (osFactor);
    interpolator.prepare (osFactor);
    osBuffer.fill (0.0);
    extBuffer.fill (0.0);
    refBuffer.fill (0.0);
    for (auto& v : voices)
        v.prepare (hostRate * osFactor);
    // Output coupling capacitor: ~3 Hz high-pass
    dcCoeff = std::exp (-2.0 * pi * 3.0 / hostRate);
    smoothCoeff = 1.0 - std::exp (-double (smoothChunk) / (0.010 * hostRate));
    dcState = dcPrevIn = 0.0;
    lastChunkPeak = 0.0;
}

bool SynthEngine::isSilent (double threshold) const noexcept
{
    if (panel.a440 || target.a440 || lastChunkPeak > threshold)
        return false;
    const int active = alloc.activeVoiceCount();
    for (int v = 0; v < active; ++v)
        if (voices[size_t (v)].isActive())
            return false;
    return true;
}

void SynthEngine::setVoiceMode (bool poly, int n) noexcept
{
    if (poly != alloc.poly() || (poly && n != alloc.activeVoiceCount()))
    {
        alloc.setPoly (poly, n);
        polyGain = poly ? 1.0 / std::sqrt (double (std::max (1, alloc.activeVoiceCount()))) : 1.0;
        for (auto& v : voices) v.noteOff();
        alloc.consumeAllOff();
    }
}

void SynthEngine::apply (const VoiceCommand& c) noexcept
{
    if (c.voice < 0) return;
    auto& v = voices[size_t (c.voice)];
    if (c.gate)
        v.noteOn (c.note, c.retrigger);
    else
        v.noteOff();
}

void SynthEngine::noteOn (int note, float velocity) noexcept
{
    VoiceCommand cmd[2];
    const int n = alloc.noteOn (note, velocity, cmd);
    for (int i = 0; i < n; ++i) apply (cmd[i]);
}

void SynthEngine::noteOff (int note) noexcept
{
    VoiceCommand cmd[2];
    const int n = alloc.noteOff (note, cmd);
    for (int i = 0; i < n; ++i) apply (cmd[i]);
}

void SynthEngine::allNotesOff() noexcept
{
    alloc.allNotesOff();
    alloc.consumeAllOff();
    for (auto& v : voices) v.noteOff();
}

void SynthEngine::process (float* out, const float* in, int n) noexcept
{
    int done = 0;
    while (done < n)
    {
        const int chunk = std::min ({ maxBlock, smoothChunk, n - done });
        panel.smoothToward (target, smoothCoeff);
        const int m = chunk * osFactor;
        std::fill (osBuffer.begin(), osBuffer.begin() + m, 0.0);

        const double* ext = nullptr;
        if (in != nullptr)
        {
            // External input: volts = sample * 4 V, brought to the oversampled
            // rate by the half-band interpolator.
            for (int i = 0; i < chunk; ++i)
                interpolator.process (double (in[done + i]) / inputScale, extBuffer.data() + size_t (i * osFactor));
            ext = extBuffer.data();
        }

        // A-440 reference (board 4, circuit 13): a Wien bridge oscillator whose
        // output goes through R40 and C8 into the VCA's output stage (see Vca):
        // after both VCAs, so it sounds with no key down. One per instrument:
        // into the first unit.
        const double* ref = nullptr;
        if (panel.a440)
        {
            const double inc = refHz / (hostRate * osFactor);
            for (int i = 0; i < m; ++i)
            {
                refPhase += inc;
                if (refPhase >= 1.0) refPhase -= 1.0;
                const double th = 2.0 * pi * refPhase;
                double wave = std::sin (th);
                for (size_t k = 0; k < refHarmonics.size(); ++k)
                    wave += refHarmonics[k] * std::sin (double (k + 2) * th);
                refBuffer[size_t (i)] = refPeak * wave;
            }
            ref = refBuffer.data();
        }

        const int active = alloc.activeVoiceCount();
        double brightest = -1.0;
        for (int v = 0; v < active; ++v)
            if (voices[size_t (v)].isActive() || (v == 0 && ref != nullptr))
            {
                voices[size_t (v)].render (panel, osBuffer.data(), ext, m, v == 0 ? ref : nullptr);
                brightest = std::max (brightest, voices[size_t (v)].overloadLamp());
            }
        // No unit sounding: the lamp filament simply cools down.
        lamp = brightest >= 0.0 ? brightest : lamp * std::exp (-double (chunk) / (hostRate * 0.06));

        double peak = 0.0;
        for (int i = 0; i < chunk; ++i)
        {
            double y = decimator.process (osBuffer.data() + size_t (i * osFactor));
            // Output coupling capacitor (DC block)
            const double hp = y - dcPrevIn + dcCoeff * dcState;
            dcPrevIn = y;
            dcState = hp;
            y = hp * outputScale * polyGain;
            if (! std::isfinite (y))
            {
                y = 0.0;
                dcState = dcPrevIn = 0.0;
            }
            peak = std::max (peak, std::abs (y));
            out[done + i] = float (y);
        }
        lastChunkPeak = peak;
        done += chunk;
    }
}

} // namespace mm
