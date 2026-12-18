// Mini Moop - circuit-simulation synthesizer
// Copyright (c) 2026 Thierry Fraudet
//
// SPDX-License-Identifier: MIT
// See the LICENSE file at the root of this repository.

#pragma once
// "Settings" overlay shown over the panel (opened from the burger menu): the
// instrument settings that are set once and rarely touched (analog drift,
// unit, bend range, feedback low-pass), one row each with a caption, the
// control and a short description. The panel creates the controls and adds
// them to the rows. Click outside the card, the close button or press Escape
// to close.

#include "AboutBox.h"

#include <juce_gui_basics/juce_gui_basics.h>

namespace mm::ui
{

class SettingsBox : public juce::Component
{
public:
    SettingsBox();

    /** Adds a row for `control`, which must already be a child of this
        component: it keeps its size and is placed after the caption. */
    void addRow (const juce::String& caption, const juce::String& description, juce::Component& control);

    void paint (juce::Graphics&) override;
    void resized() override;
    void mouseDown (const juce::MouseEvent&) override;
    bool keyPressed (const juce::KeyPress&) override;

    void show();
    void hide();

private:
    struct Row { juce::String caption, description; juce::Component* control; };
    juce::Rectangle<float> cardBounds() const;
    juce::Rectangle<float> rowBounds (int index) const;

    std::vector<Row> rows;
    CloseButton closeButton;
};

} // namespace mm::ui
