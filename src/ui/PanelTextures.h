// Mini Moop - circuit-simulation synthesizer
// Copyright (c) 2026 Thierry Fraudet
//
// SPDX-License-Identifier: MIT
// See the LICENSE file at the root of this repository.

#pragma once
// Panel covering textures, shared by the plug-in panel and the Rack Extension
// artwork tool (tools/re_art).

#include <juce_graphics/juce_graphics.h>

namespace mm::ui
{

/** Turns a texture photo into a seamlessly tiling image. */
juce::Image makeSeamlessTile (const juce::Image& photo);

/** Classic theme covering: the leather tile desaturated and lifted to a dark
    grey, its grain softened. */
juce::Image makeClassicCovering (const juce::Image& tile);

/** The panel covering: resources/leather.jpg, a stray speck cloned over,
    made into a seamless tile. Invalid if the asset is missing. */
juce::Image makeLeatherTile();

} // namespace mm::ui
