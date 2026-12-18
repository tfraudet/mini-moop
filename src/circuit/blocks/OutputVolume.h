// Mini Moop - circuit-simulation synthesizer
// Copyright (c) 2026 Thierry Fraudet
//
// SPDX-License-Identifier: MIT
// See the LICENSE file at the root of this repository.

#pragma once
// Main output VOLUME: a passive divider, not a VCA (front panel wiring
// Fig. 9-16, board 4 circuit 7). The output VCA drives board 4 pin 21 through
// R75 1k into the top of R20, a 5k LINEAR pot (Table 7-3) whose other end is
// grounded; the wiper goes through the MAIN OUTPUT ON switch SW19 to the jack.
// The load on the wiper (the input of whatever is plugged in) is assumed to be
// 10k. The gain is the divider's: volts at the jack for a volt at the
// output stage (after C2), 0.77 fully clockwise into that load.

namespace mm
{

struct OutputVolume
{
    static constexpr double rSource = 1.0e3;  // R75
    static constexpr double rPot = 5.0e3;     // R20, linear
    static constexpr double rLoad = 10.0e3;   // assumed input of the next device

    /** Gain for a knob position 0..1: jack volts per volt at R75's input. */
    static double gain (double pos) noexcept
    {
        auto divider = [] (double a) {
            const double bottom = a * rPot * rLoad / (a * rPot + rLoad); // lower track || load
            return bottom / (rSource + (1.0 - a) * rPot + bottom);
        };
        const double a = pos < 0.0 ? 0.0 : pos > 1.0 ? 1.0 : pos;
        return divider (a);
    }
};

} // namespace mm
