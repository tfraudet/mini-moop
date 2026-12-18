// Mini Moop - circuit-simulation synthesizer
// Copyright (c) 2026 Thierry Fraudet
//
// SPDX-License-Identifier: MIT
// See the LICENSE file at the root of this repository.

#pragma once

#include "PluginProcessor.h"
#include "ui/Panel.h"

/** Hosts the panel at its design size and scales it to the window,
    keeping the aspect ratio (vector drawing: sharp at any size). */
class MiniMoopEditor : public juce::AudioProcessorEditor
{
public:
    explicit MiniMoopEditor (MiniMoopProcessor&);
    void resized() override;
    void paint (juce::Graphics& g) override { g.fillAll (juce::Colours::black); }
    void showAbout() { panel.showAbout(); }
    void showBanks() { panel.showBanks(); }
    void showSettings() { panel.showSettings(); }
    void applyTheme (mm::ui::Theme theme) { panel.applyTheme (theme); }

private:
    mm::ui::Panel panel;
    juce::TooltipWindow tooltips { this, 600 };
};
