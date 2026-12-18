// Mini Moop - circuit-simulation synthesizer
// Copyright (c) 2026 Thierry Fraudet
//
// SPDX-License-Identifier: MIT
// See the LICENSE file at the root of this repository.

#pragma once
// "About" overlay shown over the panel: logo, name, version, date, author,
// licence and a short description. Click anywhere, the close button or
// press Escape to close.

#include <juce_gui_basics/juce_gui_basics.h>

namespace mm::ui
{

/** Three-bar "burger" menu button. */
class BurgerButton : public juce::Button
{
public:
    BurgerButton() : juce::Button ("Menu") {}
    void paintButton (juce::Graphics&, bool highlighted, bool down) override;
};

/** Square button with a cross, to close an overlay. */
class CloseButton : public juce::Button
{
public:
    CloseButton() : juce::Button ("Close") { setTooltip ("Close (Esc)"); }
    void paintButton (juce::Graphics&, bool highlighted, bool down) override;
};

class AboutBox : public juce::Component
{
public:
    explicit AboutBox (const juce::Image& woodTexture);

    void paint (juce::Graphics&) override;
    void resized() override;
    void mouseDown (const juce::MouseEvent&) override;
    bool keyPressed (const juce::KeyPress&) override;

    void show();
    void hide();

private:
    juce::Rectangle<float> cardBounds() const;
    const juce::Image& wood;
    CloseButton closeButton;
};

} // namespace mm::ui
