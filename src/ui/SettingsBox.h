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
