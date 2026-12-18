// Mini Moop - circuit-simulation synthesizer
// Copyright (c) 2026 Thierry Fraudet
//
// SPDX-License-Identifier: MIT
// See the LICENSE file at the root of this repository.

#pragma once
// Mathematical constants. M_PI is a POSIX extension of <cmath>, which the
// Reason Rack Extension toolchain (Jukebox libc) does not provide.

namespace mm
{
inline constexpr double pi = 3.14159265358979323846;
}
