// Mini Moop - circuit-simulation synthesizer
// Copyright (c) 2026 Thierry Fraudet
//
// SPDX-License-Identifier: MIT
// See the LICENSE file at the root of this repository.

#pragma once
// Vector-drawn panel hardware: skirted knobs with 0..10 scales, rotary
// selector switches with legends, rocker switches. No bitmaps. Two themes:
// "modern" (knurled skirts, flat rockers) and "classic" (flared black knobs
// with brushed caps, glossy rockers).

#include <juce_gui_basics/juce_gui_basics.h>

namespace mm::ui
{

namespace colours
{
inline const juce::Colour panel { 0xff1b1b1d };
inline const juce::Colour panelEdge { 0xff2a2a2e };
inline const juce::Colour legend { 0xffe9e6dc };
inline const juce::Colour legendDim { 0xffa7a49a };
inline const juce::Colour woodDark { 0xff4a2a14 };
inline const juce::Colour woodLight { 0xff8a5630 };
inline const juce::Colour rockerBlue { 0xff2f74c0 };
inline const juce::Colour rockerOrange { 0xffe07b22 };
inline const juce::Colour rockerWhite { 0xffe8e4d8 };
inline const juce::Colour knobSkirt { 0xff0d0d0e };
inline const juce::Colour knobCap { 0xffb9b9b4 };
inline const juce::Colour strip { 0xff19191b };          // settings strip / keyboard bed
inline const juce::Colour lcdBack { 0xff0f0c08 };
inline const juce::Colour lcdText { 0xfff0a536 };        // amber display text
inline const juce::Colour stripLabel { 0xffc9b48f };     // small tan captions
inline const juce::Colour classicBlue { 0xff2a9ed8 };    // classic theme rockers
inline const juce::Colour classicOrange { 0xffe2692f };
} // namespace colours

/** Look of the panel hardware and covering. */
enum class Theme { modern, classic };
/** "modern" / "classic" (stored in the settings file). */
juce::String themeId (Theme);
/** Unknown ids give modern. */
Theme themeFromId (const juce::String&);

/** Slider property keys understood by the look-and-feel. */
namespace props
{
inline constexpr const char* scale = "mmScale";      // "pot" (0..10), "bipolar", "stepped", "custom"
inline constexpr const char* labels = "mmLabels";    // '|' separated legends for stepped/bipolar;
                                                     // "custom": '|' separated "position=legend" ticks
                                                     // (position 0..1; empty legend = minor tick)
inline constexpr const char* rocker = "mmRocker";    // rocker colour for toggle buttons: blue/orange/white
inline constexpr const char* knobSize = "mmKnobSize"; // nominal knob size when the component box is larger
inline constexpr const char* rockerHorizontal = "mmRockerH"; // paddle rocks left/right (ON = right)
inline constexpr const char* rockerInactive = "mmRockerInactive"; // drawn dimmed, fixed in its left position
// Rack Extension artwork (tools/re_art): a rotary is drawn in two layers.
inline constexpr const char* part = "mmPart";             // "scale" or "body" only (default: both)
inline constexpr const char* legendScale = "mmLegendScale"; // scale legend size factor (default 1)
inline constexpr const char* skirtLift = "mmSkirtLift";     // classic knobs: skirt edge lightened, fading to black at the cap, 0..1 (default 0)
} // namespace props

class PanelLookAndFeel : public juce::LookAndFeel_V4
{
public:
    PanelLookAndFeel();

    void setTheme (Theme t) { theme = t; }
    Theme getTheme() const { return theme; }

    void drawRotarySlider (juce::Graphics&, int x, int y, int w, int h, float pos,
                           float startAngle, float endAngle, juce::Slider&) override;

    void drawToggleButton (juce::Graphics&, juce::ToggleButton&, bool highlighted, bool down) override;

    void drawComboBox (juce::Graphics&, int width, int height, bool isButtonDown,
                       int buttonX, int buttonY, int buttonW, int buttonH, juce::ComboBox&) override;
    void positionComboBoxText (juce::ComboBox&, juce::Label&) override;
    juce::Label* createSliderTextBox (juce::Slider&) override;
    void drawButtonBackground (juce::Graphics&, juce::Button&, const juce::Colour&, bool highlighted, bool down) override;
    void drawButtonText (juce::Graphics&, juce::TextButton&, bool highlighted, bool down) override;
    void drawLinearSlider (juce::Graphics&, int x, int y, int w, int h, float pos, float minPos, float maxPos,
                           juce::Slider::SliderStyle, juce::Slider&) override;

    juce::Font getLabelFont (juce::Label&) override;
    void drawLabel (juce::Graphics&, juce::Label&) override;
    juce::Font getComboBoxFont (juce::ComboBox&) override;
    juce::Font getPopupMenuFont() override;

    static juce::Font legendFont (float height, bool bold = true);
    static juce::Font lcdFont (float height);
    /** Recessed amber "LCD" window. */
    static void drawLcdWindow (juce::Graphics&, juce::Rectangle<float> area);

    /** Draws a small waveform pictogram for the oscillator selectors. */
    static void drawWaveIcon (juce::Graphics&, juce::Rectangle<float> area, const juce::String& token);

    /** Rocker in its bezel; `on` lights the bottom (vertical) or right (horizontal) half.
        Public for the Rack Extension artwork tool (tools/re_art). */
    static void drawRockerModern (juce::Graphics&, juce::Rectangle<float> r, juce::Colour body, bool horizontal,
                                  bool on, bool highlighted, bool inactive);
    static void drawRockerClassic (juce::Graphics&, juce::Rectangle<float> r, juce::Colour body, bool horizontal,
                                   bool on, bool highlighted, bool inactive);

private:
    /** Knob body (everything but the scale) of radius `knobR`, pointer at `angle`. */
    static void drawKnobModern (juce::Graphics&, juce::Point<float> centre, float knobR, float angle, float knobSize, bool enabled);
    /** Classic theme, selector switches: round skirt under a bar grip. */
    static void drawSelectorClassic (juce::Graphics&, juce::Point<float> centre, float knobR, float angle, float knobSize,
                                     bool enabled, float skirtLift);
    /** Classic theme, pots: scalloped grip and an index dot. */
    static void drawPotClassic (juce::Graphics&, juce::Point<float> centre, float knobR, float angle, float knobSize, bool enabled,
                                float skirtLift);
    /** Lightens a classic knob's skirt at its edge (see props::skirtLift). */
    static void liftSkirtEdge (juce::Graphics&, juce::Point<float> centre, float R, float lift);
    static void drawTurnedCap (juce::Graphics&, juce::Point<float> centre, float capR);

    Theme theme = Theme::modern;
};

} // namespace mm::ui
