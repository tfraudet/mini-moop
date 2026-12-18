// Mini Moop - circuit-simulation synthesizer
// Copyright (c) 2026 Thierry Fraudet
//
// SPDX-License-Identifier: MIT
// See the LICENSE file at the root of this repository.

#include "SettingsBox.h"

#include "PanelLookAndFeel.h"

namespace mm::ui
{
namespace
{
constexpr float cardWidth = 720.0f, padX = 26.0f, titleHeight = 62.0f, rowHeight = 64.0f, footer = 34.0f;
constexpr float captionWidth = 150.0f, controlLeft = padX + captionWidth, descriptionLeft = controlLeft + 140.0f;
} // namespace

SettingsBox::SettingsBox()
{
    setWantsKeyboardFocus (true);
    setInterceptsMouseClicks (true, true);
    closeButton.onClick = [this] { hide(); };
    addAndMakeVisible (closeButton);
}

void SettingsBox::addRow (const juce::String& caption, const juce::String& description, juce::Component& control)
{
    rows.push_back ({ caption, description, &control });
    resized();
}

juce::Rectangle<float> SettingsBox::cardBounds() const
{
    const float h = titleHeight + rowHeight * float (rows.size()) + footer;
    return juce::Rectangle<float> (cardWidth, h).withCentre (getLocalBounds().toFloat().getCentre());
}

juce::Rectangle<float> SettingsBox::rowBounds (int index) const
{
    const auto card = cardBounds();
    return { card.getX() + padX, card.getY() + titleHeight + rowHeight * float (index), card.getWidth() - 2.0f * padX, rowHeight };
}

void SettingsBox::resized()
{
    const auto card = cardBounds().toNearestInt();
    closeButton.setBounds (card.getRight() - 14 - 30, card.getY() + 14, 30, 30);
    for (size_t i = 0; i < rows.size(); ++i)
    {
        const auto row = rowBounds (int (i));
        auto& c = *rows[i].control;
        c.setTopLeftPosition (int (row.getX() + controlLeft - padX), int (row.getCentreY()) - c.getHeight() / 2);
    }
}

void SettingsBox::show()
{
    setVisible (true);
    toFront (true);
    grabKeyboardFocus();
}

void SettingsBox::hide() { setVisible (false); }

void SettingsBox::mouseDown (const juce::MouseEvent& e)
{
    if (! cardBounds().contains (e.position)) hide();
}

bool SettingsBox::keyPressed (const juce::KeyPress& k)
{
    if (k == juce::KeyPress::escapeKey)
    {
        hide();
        return true;
    }
    return false;
}

void SettingsBox::paint (juce::Graphics& g)
{
    // dim the instrument behind
    g.fillAll (juce::Colours::black.withAlpha (0.65f));

    const auto card = cardBounds();
    juce::Path shape;
    shape.addRoundedRectangle (card, 10.0f);
    juce::DropShadow (juce::Colours::black.withAlpha (0.8f), 24, { 0, 8 }).drawForPath (g, shape);
    juce::ColourGradient face (juce::Colour (0xff26262a), card.getTopLeft(), juce::Colour (0xff161618), card.getBottomLeft(), false);
    g.setGradientFill (face);
    g.fillPath (shape);
    g.setColour (colours::lcdText.withAlpha (0.55f));
    g.strokePath (shape, juce::PathStrokeType (1.2f));

    g.setColour (colours::legend);
    g.setFont (PanelLookAndFeel::legendFont (24.0f));
    g.drawText ("SETTINGS", card.reduced (padX, 0.0f).withTrimmedTop (16.0f).withHeight (34.0f), juce::Justification::centredLeft);

    for (size_t i = 0; i < rows.size(); ++i)
    {
        const auto row = rowBounds (int (i));
        if (i > 0)
        {
            g.setColour (colours::legendDim.withAlpha (0.18f));
            g.fillRect (row.withHeight (1.0f));
        }
        g.setColour (colours::stripLabel);
        g.setFont (PanelLookAndFeel::legendFont (12.5f));
        g.drawText (rows[i].caption, row.withWidth (captionWidth - 10.0f), juce::Justification::centredLeft);
        g.setColour (colours::legendDim);
        g.setFont (PanelLookAndFeel::legendFont (13.0f, false));
        g.drawFittedText (rows[i].description, row.withTrimmedLeft (descriptionLeft - padX).reduced (0.0f, 6.0f).toNearestInt(),
                          juce::Justification::centredLeft, 3, 1.0f);
    }

    g.setColour (colours::legendDim.withAlpha (0.6f));
    g.setFont (PanelLookAndFeel::legendFont (11.5f, false));
    g.drawText ("Click outside or press Esc to close",
                card.withTop (card.getBottom() - footer + 4.0f), juce::Justification::centred);
}

} // namespace mm::ui
