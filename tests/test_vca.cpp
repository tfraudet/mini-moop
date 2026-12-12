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


#include "circuit/blocks/Vca.h"

#include <catch2/catch_approx.hpp>
#include <catch2/catch_test_macros.hpp>
#include <cmath>
#include <utility>

using namespace mm;
using Catch::Approx;

// Reference values: ngspice at 25 C on the netlist transcribed from Fig. 9-11
// (tools/spice/board4-vca.lib; vca_op.cir, vca_large.cir), the output loaded
// by C2, R75 1K and the VOLUME pot's 5K, with R40 10K (the model's) and both
// VCA BAL trimmed as a technician would (vca_trim.py: 1ST at 0.543).

TEST_CASE ("VCA: Q18's tail current against the loudness contour (ngspice)", "[vca]")
{
    struct Point { double volts, amps; };
    const Point ngspice[] = { { 1.0, 96.46e-6 }, { 2.0, 239.98e-6 }, { 3.0, 385.07e-6 }, { 4.0, 530.61e-6 },
                              { 4.5, 552.26e-6 }, { 5.0, 549.20e-6 }, { 5.5, 544.62e-6 } };
    Vca v;
    v.setParams ({});
    for (const auto& p : ngspice)
    {
        INFO (p.volts << " V");
        CHECK (v.tailCurrent (p.volts) == Approx (p.amps).epsilon (0.03));
    }
    // Closed at the contour's rest (-0.5 V); saturated from about 4.3 V: the
    // attack's peak and the top of the decay play at full gain.
    CHECK (v.tailCurrent (-0.5) < 1.0e-9);
    CHECK (v.tailCurrent (0.2) < 2.0e-6);
}

TEST_CASE ("VCA: gain from the filter's output against the contour (ngspice)", "[vca]")
{
    const double fs = 192000.0;
    auto gain = [fs] (double contour) {
        Vca v;
        v.setParams ({});
        v.prepare (fs);
        double lo = 1e9, hi = -1e9;
        for (int n = 0; n < int (0.06 * fs); ++n)
        {
            const double y = v.process (0.01 * std::sin (2.0 * M_PI * 1000.0 * n / fs), contour);
            if (n > int (0.04 * fs)) { lo = std::fmin (lo, y); hi = std::fmax (hi, y); }
        }
        return 0.5 * (hi - lo) / 0.01;
    };
    struct Point { double volts, gain; };
    const Point ngspice[] = { { 0.5, 0.1018 }, { 1.0, 0.3535 }, { 2.0, 0.8724 }, { 3.0, 1.3853 },
                              { 4.0, 1.8908 }, { 4.5, 1.9650 }, { 5.0, 1.9545 }, { 6.0, 1.9213 } };
    Vca model;
    model.setParams ({});
    for (const auto& p : ngspice)
    {
        INFO (p.volts << " V: " << gain (p.volts) << " against " << p.gain);
        CHECK (20.0 * std::log10 (gain (p.volts) / p.gain) == Approx (0.0).margin (0.15)); // dB
        CHECK (model.smallSignalGain (p.volts) == Approx (gain (p.volts)).epsilon (0.01));
    }
    CHECK (gain (-0.5) < 1.0e-3); // closed between notes ("dynamic range 80 dB")
}

TEST_CASE ("VCA: the output stage clips softly near 3 V each way (ngspice)", "[vca]")
{
    // 1 kHz sine from the filter at a 5 V contour; Q17's collector's swing
    // about its rest: +0.96 / -0.96 V for 0.5 V, +1.81 / -1.81 for 1 V,
    // +2.79 / -2.78 for 2 V, +2.95 / -2.95 for 8 V (the pair fully switched).
    // Untrimmed, the netlist swings +3.05 / -2.84: the imbalance of the first
    // pair, which 1ST VCA BAL nulls, reaches the output pair.
    const double fs = 192000.0;
    auto peaks = [fs] (double amplitude) {
        Vca v;
        v.setParams ({});
        v.prepare (fs);
        double lo = 1e9, hi = -1e9;
        for (int n = 0; n < int (0.06 * fs); ++n)
        {
            const double y = v.process (amplitude * std::sin (2.0 * M_PI * 1000.0 * n / fs), 5.0);
            if (n > int (0.04 * fs)) { lo = std::fmin (lo, y); hi = std::fmax (hi, y); }
        }
        return std::pair<double, double> { hi, lo };
    };
    struct Point { double amplitude, hi, lo; };
    for (const auto& p : { Point { 0.5, 0.96, -0.96 }, Point { 1.0, 1.81, -1.81 }, Point { 2.0, 2.79, -2.78 }, Point { 8.0, 2.95, -2.95 } })
    {
        const auto [hi, lo] = peaks (p.amplitude);
        INFO (p.amplitude << " V in: " << hi << " / " << lo);
        CHECK (hi == Approx (p.hi).margin (0.06));
        CHECK (lo == Approx (p.lo).margin (0.06));
    }
    Vca v;
    v.setParams ({});
    CHECK (v.swing() == Approx (2.95).margin (0.03));
}

TEST_CASE ("VCA: what 2ND VCA BAL leaves clips the output unevenly, with no step (ngspice)", "[vca]")
{
    // ngspice (tools/spice/board4-vca.lib, 1ST VCA BAL trimmed, a 220 Hz sine
    // of 1.33 V from the filter at a 5.22 V contour, near the output's
    // clipping): H2 against 2ND VCA BAL off its trimmed 0.5, as the loads'
    // difference (200 ohm per unit of travel): -43.6 / -39.0 / -36.9 dB at
    // 0.45 / 0.42 / 0.40, -41.4 / -37.7 / -35.8 dB at 0.55 / 0.58 / 0.60.
    // Trimmed, -60 dB: the netlist's own residue, which makes it uneven.
    const double fs = 192000.0, f0 = 220.0;
    auto h2 = [=] (double balance2) {
        VcaParams p;
        p.balance2 = balance2;
        Vca v;
        v.setParams (p);
        v.prepare (fs);
        const int n0 = int (0.2 * fs), n = int (44 * fs / f0);
        double c1 = 0.0, s1 = 0.0, c2 = 0.0, s2 = 0.0;
        for (int i = 0; i < n0 + n; ++i)
        {
            const double y = v.process (1.33 * std::sin (2.0 * M_PI * f0 * i / fs), 5.22);
            if (i < n0) continue;
            const double ph = 2.0 * M_PI * f0 * (i - n0) / fs;
            c1 += y * std::cos (ph); s1 += y * std::sin (ph);
            c2 += y * std::cos (2.0 * ph); s2 += y * std::sin (2.0 * ph);
        }
        return 10.0 * std::log10 ((c2 * c2 + s2 * s2) / (c1 * c1 + s1 * s1));
    };
    CHECK (h2 (0.0) < -90.0); // the model's trimmed pair is exact
    struct Point { double ohms, db; };
    for (const auto& p : { Point { 10.0, -42.5 }, Point { 16.0, -38.35 }, Point { 20.0, -36.35 } })
    {
        // the netlist's two sides average its residue out
        INFO (p.ohms << " ohm: " << h2 (p.ohms) << " dB, " << h2 (-p.ohms) << " dB");
        CHECK (h2 (p.ohms) == Approx (p.db).margin (1.0));
        CHECK (h2 (-p.ohms) == Approx (p.db).margin (1.0));
    }

    // Q21's tail does not follow the contour: opening the VCA with no signal
    // leaves the output where it was
    auto step = [=] (double balance2) {
        VcaParams p;
        p.balance2 = balance2;
        Vca v;
        v.setParams (p);
        v.prepare (fs);
        double rest = 0.0, peak = 0.0;
        for (int i = 0; i < int (1.0 * fs); ++i)
            rest = v.process (0.0, -0.5);
        for (int i = 0; i < int (0.1 * fs); ++i)
            peak = std::fmax (peak, std::abs (v.process (0.0, 5.22) - rest));
        return peak;
    };
    CHECK (step (-20.0) == Approx (step (0.0)).margin (1.0e-4));
}
