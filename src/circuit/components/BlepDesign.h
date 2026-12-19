// Mini Moop - circuit-simulation synthesizer
// Copyright (c) 2026 Thierry Fraudet
//
// SPDX-License-Identifier: MIT
// See the LICENSE file at the root of this repository.

#pragma once
// The design of the BLEP/BLAMP tables (see Blep.h), computed at run time. The
// engine does not use it: it reads the same tables as constexpr data from the
// generated BlepTablesData.h, because the Reason Rack Extension toolchain
// forbids mutable globals (a function-local static included).
// tools/blep/make_blep_tables.cpp writes BlepTablesData.h from this design,
// and tests/test_portability.cpp checks that the two agree (to 1e-12: libms
// differ in the last bit).

#include "MathConstants.h"

#include <array>
#include <cmath>

namespace mm
{

struct BlepDesign
{
    static constexpr int half = 16;                 // kernel reach each side, samples
    static constexpr int perSample = 256;           // table points per sample
    static constexpr int points = 2 * half * perSample + 1;
    std::array<double, points> step {};             // band-limited step (0 to 1)
    std::array<double, points> ramp {};             // band-limited ramp (its integral)

    BlepDesign() noexcept
    {
        auto bessel0 = [] (double x) {
            double s = 1.0, t = 1.0;
            for (int k = 1; k < 40; ++k) { t *= (x / (2.0 * k)) * (x / (2.0 * k)); s += t; }
            return s;
        };
        constexpr double cutoff = 0.48, beta = 8.0;
        const double dx = 1.0 / perSample;
        std::array<double, points> kernel {};
        double area = 0.0;
        for (int i = 0; i < points; ++i)
        {
            const double x = -half + i * dx;
            const double a = 2.0 * pi * cutoff * x;
            const double sinc = std::abs (a) < 1e-12 ? 1.0 : std::sin (a) / a;
            const double r = x / half;
            const double w = bessel0 (beta * std::sqrt (std::fmax (0.0, 1.0 - r * r))) / bessel0 (beta);
            kernel[size_t (i)] = sinc * w;
            area += kernel[size_t (i)] * dx;
        }
        // Integrate (trapezoidal) into the step, and the step into the ramp.
        double s = 0.0, q = 0.0, prevK = 0.0, prevS = 0.0;
        for (int i = 0; i < points; ++i)
        {
            const double k = kernel[size_t (i)] / area;
            if (i > 0) s += 0.5 * (k + prevK) * dx;
            if (i > 0) q += 0.5 * (s + prevS) * dx;
            prevK = k;
            prevS = s;
            step[size_t (i)] = s;
            ramp[size_t (i)] = q;
        }
        // Beyond the kernel the ramp must be the ideal one: remove the
        // integration's tiny drift so that it ends at `half`.
        const double drift = ramp.back() - half;
        for (int i = 0; i < points; ++i)
            ramp[size_t (i)] -= drift * double (i) / double (points - 1);
    }

};

} // namespace mm
