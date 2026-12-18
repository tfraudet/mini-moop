// Mini Moop - circuit-simulation synthesizer
// Copyright (c) 2026 Thierry Fraudet
//
// SPDX-License-Identifier: MIT
// See the LICENSE file at the root of this repository.

#pragma once
// Band-limited steps and corners (BLEP and BLAMP) at sub-sample times, from
// one windowed sinc: a low-pass at 0.48 of the sample rate, Kaiser-windowed
// (beta 8) over 32 taps, linear phase, tabulated at 256 points a sample. A
// numerical choice, not a circuit value: tests/test_vco.cpp holds it to the
// aliasing it must keep out of the audio band (below -100 dB for the sawtooth
// and the rectangles), which a 2-point polyBLEP does not reach.
//
// BlepLine holds a waveform's naive samples for `delay` samples so that a
// discontinuity can correct the samples on both sides of it: a value jump
// adds the band-limited step's residual (step - its ideal), a slope jump the
// band-limited ramp's. The output comes `delay` samples late.

#include "BlepTablesData.h"
#include <algorithm>
#include <array>
#include <cmath>

namespace mm
{

struct BlepTables
{
    static constexpr int half = 16;                 // kernel reach each side, samples
    static constexpr int perSample = 256;           // table points per sample
    static constexpr int points = 2 * half * perSample + 1;
    // The tables are generated constexpr data (BlepTablesData.h, from the
    // design in BlepDesign.h): no run-time initialisation, no mutable global.
    static constexpr const std::array<double, points>& step = blepStepTable; // band-limited step (0 to 1)
    static constexpr const std::array<double, points>& ramp = blepRampTable; // band-limited ramp (its integral)

    /** Linear interpolation of a (smooth) table at `x` samples from the event. */
    static double lookup (const std::array<double, points>& t, double x) noexcept
    {
        const double u = (x + half) * perSample;
        const int i = std::min (int (u), points - 2);
        const double f = u - double (i);
        return t[size_t (i)] + f * (t[size_t (i + 1)] - t[size_t (i)]);
    }

    /** Band-limited step minus the ideal step, `x` samples from the event. The
        ideal is subtracted after interpolating the smooth curve, so that the
        jump at 0 is exact wherever the sample falls. */
    double stepResidual (double x) const noexcept
    {
        if (x <= -half || x >= half) return 0.0;
        return lookup (step, x) - (x >= 0.0 ? 1.0 : 0.0);
    }

    /** Band-limited ramp minus the ideal ramp. */
    double rampResidual (double x) const noexcept
    {
        if (x <= -half || x >= half) return 0.0;
        return lookup (ramp, x) - (x > 0.0 ? x : 0.0);
    }

    /** The tables (constant data). */
    static const BlepTables& get() noexcept
    {
        static constexpr BlepTables tables {};
        return tables;
    }
};

class BlepLine
{
public:
    static constexpr int delay = BlepTables::half;

    void reset (double value = 0.0) noexcept
    {
        buf.fill (0.0);
        for (int j = 1; j <= delay; ++j) buf[size_t ((w - j) & mask)] = value; // the samples still to come out
    }

    /** A value jump of `height`, `after` samples before the current sample
        (0..1: the event lies between the previous sample and this one). */
    void step (double height, double after) noexcept
    {
        const auto& t = BlepTables::get();
        for (int j = -delay; j <= delay; ++j)
            buf[size_t ((w + j) & mask)] += height * t.stepResidual (j + after);
    }

    /** A slope jump of `slope` (value per sample), `after` samples before the
        current sample. */
    void corner (double slope, double after) noexcept
    {
        const auto& t = BlepTables::get();
        for (int j = -delay; j <= delay; ++j)
            buf[size_t ((w + j) & mask)] += slope * t.rampResidual (j + after);
    }

    /** Adds the current sample's naive value; returns the band-limited sample
        `delay` samples back, and moves on. Corrections of the current sample
        (step() / corner()) must come before. */
    double push (double naive) noexcept
    {
        buf[size_t (w & mask)] += naive;
        const size_t out = size_t ((w - delay) & mask);
        const double y = buf[out];
        buf[out] = 0.0;
        w = (w + 1) & mask;
        return y;
    }

private:
    static constexpr int size = 64, mask = size - 1;
    std::array<double, size> buf {};
    int w = 0;
};

} // namespace mm
