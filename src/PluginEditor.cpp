// Mini Moop - circuit-simulation synthesizer
// Copyright (c) 2026 Thierry Fraudet
//
// SPDX-License-Identifier: MIT
// See the LICENSE file at the root of this repository.

#include "PluginEditor.h"

MiniMoopEditor::MiniMoopEditor (MiniMoopProcessor& p)
    : AudioProcessorEditor (p), panel (p)
{
    addAndMakeVisible (panel);
    constexpr int w = mm::ui::Panel::baseWidth, h = mm::ui::Panel::baseHeight;
    setResizable (true, true);
    getConstrainer()->setFixedAspectRatio (double (w) / double (h));
    setResizeLimits (w / 2, h / 2, w * 2, h * 2);
    setSize (int (w * 0.85), int (h * 0.85));
}

void MiniMoopEditor::resized()
{
    const float scale = float (getWidth()) / float (mm::ui::Panel::baseWidth);
    panel.setTransform (juce::AffineTransform::scale (scale));
}
