// Mini Moop - circuit-simulation synthesizer
// Copyright (c) 2026 Thierry Fraudet
//
// SPDX-License-Identifier: MIT
// See the LICENSE file at the root of this repository.

// What the engine must guarantee to run as a Reason Rack Extension (Jukebox
// SDK 4.6.0): one self-contained block of memory with no mutable global, the
// BLEP tables as constant data, a constant internal rate at every host rate,
// and silence detection.

#include "circuit/components/BlepDesign.h"
#include "engine/SynthEngine.h"

#include <catch2/catch_test_macros.hpp>
#include <cmath>
#include <cstring>
#include <memory>
#include <new>
#include <type_traits>
#include <vector>

using namespace mm;

// A Jukebox native object may only hold pointers into itself: no std::vector or
// other owning member. Trivially copyable rules them out at compile time.
static_assert (std::is_trivially_copyable_v<SynthEngine>, "the engine must be one self-contained block");
static_assert (std::is_trivially_copyable_v<Voice>, "a voice must be one self-contained block");

TEST_CASE ("BLEP tables: the generated data is the design", "[portability]")
{
    // Not to the bit: the tables were generated with one libm, and another
    // (MSVC's) may round std::sin or std::sqrt one ulp differently. A change to
    // BlepDesign.h moves the values by far more than this tolerance.
    const auto design = std::make_unique<BlepDesign>();
    REQUIRE (BlepDesign::points == BlepTables::points);
    auto differs = [] (double a, double b) { return std::abs (a - b) > 1.0e-12 * std::fmax (1.0, std::abs (b)); };
    int stepMismatch = 0, rampMismatch = 0;
    for (size_t i = 0; i < size_t (BlepTables::points); ++i)
    {
        stepMismatch += differs (design->step[i], BlepTables::step[i]);
        rampMismatch += differs (design->ramp[i], BlepTables::ramp[i]);
    }
    INFO ("regenerate with tools/blep/make_blep_tables.cpp after changing BlepDesign.h");
    CHECK (stepMismatch == 0);
    CHECK (rampMismatch == 0);
}

TEST_CASE ("The engine is self-contained: a byte copy renders like the original", "[portability]")
{
    auto a = std::make_unique<SynthEngine>();
    a->build (3);
    a->prepare (48000.0, 64, 4);
    PanelState p;
    p.emphasis = 0.6;
    a->setPanel (p);
    a->noteOn (52, 1.0f);
    std::vector<float> outA (64), outB (64);
    for (int b = 0; b < 20; ++b) a->process (outA.data(), nullptr, 64);

    // Copy the raw bytes into fresh storage, as a host moving the block would.
    struct Deleter { void operator() (SynthEngine* e) const { ::operator delete (e, std::align_val_t (alignof (SynthEngine))); } };
    std::unique_ptr<SynthEngine, Deleter> b (
        static_cast<SynthEngine*> (::operator new (sizeof (SynthEngine), std::align_val_t (alignof (SynthEngine)))));
    std::memcpy (static_cast<void*> (b.get()), a.get(), sizeof (SynthEngine));

    bool same = true;
    for (int blk = 0; blk < 50; ++blk)
    {
        a->process (outA.data(), nullptr, 64);
        b->process (outB.data(), nullptr, 64);
        same = same && std::memcmp (outA.data(), outB.data(), outA.size() * sizeof (float)) == 0;
    }
    CHECK (same);
}

TEST_CASE ("Oversampling per host rate keeps the internal rate near 176-192 kHz", "[portability]")
{
    CHECK (SynthEngine::oversamplingForRate (22050.0) == 8);
    CHECK (SynthEngine::oversamplingForRate (44100.0) == 4);
    CHECK (SynthEngine::oversamplingForRate (48000.0) == 4);
    CHECK (SynthEngine::oversamplingForRate (88200.0) == 2);
    CHECK (SynthEngine::oversamplingForRate (96000.0) == 2);
    CHECK (SynthEngine::oversamplingForRate (192000.0) == 1);
}

TEST_CASE ("Silence detection: silent at rest, not while a note or the A-440 sounds", "[portability]")
{
    constexpr double sr = 44100.0;
    auto e = std::make_unique<SynthEngine>();
    e->build (2);
    e->prepare (sr, 64, SynthEngine::oversamplingForRate (sr));
    PanelState p;
    e->setPanel (p);
    std::vector<float> out (64);
    auto run = [&] (double seconds) {
        for (int b = 0; b < int (seconds * sr / 64); ++b) e->process (out.data(), nullptr, 64);
    };

    run (0.5);
    CHECK (e->isSilent());

    e->noteOn (57, 1.0f);
    run (0.1);
    CHECK_FALSE (e->isSilent());

    e->noteOff (57);
    run (3.0); // release (DECAY off: short) and the output filter's tail
    CHECK (e->isSilent());

    p.a440 = true;
    e->setPanel (p);
    run (0.1);
    CHECK_FALSE (e->isSilent());
}
