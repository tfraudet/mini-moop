// Mini Moop - circuit-simulation synthesizer
// Copyright (c) 2026 Thierry Fraudet
//
// SPDX-License-Identifier: MIT
// See the LICENSE file at the root of this repository.

// Renders the Rack Extension's panel artwork from the plug-in's vector panel
// (classic theme): the four panel backgrounds, a film strip per control, and
// re/GUI2D/layout.json, from which tools/re/generate.py writes device_2D.lua
// and hdgui_2D.lua.
//
//   MiniMoopReArt <re/GUI2D directory>
//
// Everything is drawn in the plug-in's panel units through a scale transform,
// so knobs, rockers and lamps keep the plug-in's look. The rack panel is
// 754 points wide in Reason (3770 px here), about half the plug-in's 1400, so
// the legends are enlarged (legendGrow) and the 5 U height spreads the rows
// out to make room for them.

#include "../../src/PluginProcessor.h"
#include "../../src/Parameters.h"
#include "../../src/ui/Logo.h"
#include "../../src/ui/Panel.h"
#include "../../src/ui/PanelLookAndFeel.h"
#include "../../src/ui/PanelTextures.h"

#include "MiniMoopAssets.h"

#include <juce_gui_basics/juce_gui_basics.h>

#include <map>
#include <set>
#include <tuple>

using namespace mm::ui;
namespace id = mm::params::id;

namespace
{
// ---------------------------------------------------------------- geometry
constexpr int W = 3770, H = 1725, FOLDED_H = 150;
constexpr float cheek = 70.0f;                                   // wooden side cheeks
const juce::Rectangle<float> topStrip { 90.0f, 25.0f, 3590.0f, 150.0f };
const juce::Rectangle<float> leftWell { 90.0f, 195.0f, 350.0f, 1505.0f };
const juce::Rectangle<float> mainPanel { 460.0f, 195.0f, 3220.0f, 1505.0f };
// The leather faces under them (the wells place the controls): from cheek to
// cheek, with a wooden post between the two. No gap lets the rack show through.
constexpr float faceLeft = cheek + 5.0f, faceRight = float (W) - cheek - 5.0f, railTop = float (H) - 28.0f;
constexpr float topBoard = 195.0f;
const juce::Rectangle<float> leftFace { faceLeft, 195.0f, 430.0f - faceLeft, railTop - 195.0f };
const juce::Rectangle<float> mainFace { 460.0f, 195.0f, faceRight - 460.0f, railTop - 195.0f };

// The plug-in's front panel (34..1366 x 26..446) mapped onto mainPanel.
constexpr float plugLeft = 34.0f, plugTop = 26.0f, plugW = 1332.0f, plugH = 420.0f;
const float S = mainPanel.getWidth() / plugW;      // uniform scale of every drawn part
const float SY = mainPanel.getHeight() / plugH;    // vertical spread of positions
constexpr float legendGrow = 1.6f;                 // legends, relative to the parts
constexpr float scaleGrow = 1.4f;                 // knob scale legends

// CONTROLLERS is one column of knobs here (34..190 instead of 34..234): the
// sections to its right share the width it gives up.
constexpr float plugRight = plugLeft + plugW, ctrlEnd = 234.0f, ctrlEndRe = 190.0f;
float MX (float x)
{
    return x <= ctrlEnd ? plugLeft + (x - plugLeft) * (ctrlEndRe - plugLeft) / (ctrlEnd - plugLeft)
                        : ctrlEndRe + (x - ctrlEnd) * (plugRight - ctrlEndRe) / (plugRight - ctrlEnd);
}
juce::Point<float> M (float x, float y) { return { mainPanel.getX() + (MX (x) - plugLeft) * S, mainPanel.getY() + (y - plugTop) * SY }; }

/** RE2DRender works in 5-pixel units (the lo-res GUI is a fifth): image sizes
    and offsets are multiples of 5. */
int up5 (float v) { return (int (std::ceil (v)) + 4) / 5 * 5; }
int near5 (float v) { return juce::roundToInt (v / 5.0f) * 5; }

const float startAngle = juce::MathConstants<float>::pi * 1.25f, endAngle = juce::MathConstants<float>::pi * 2.75f;

// ---------------------------------------------------------------- output
struct Node { juce::String panel, node, image; int frames = 1; int x = 0, y = 0; };
struct Widget { juce::String panel; juce::var json; };

class Art
{
public:
    explicit Art (juce::File dir) : out (std::move (dir))
    {
        lnf.setTheme (Theme::classic);
        wood = juce::ImageCache::getFromMemory (MiniMoopAssets::wood_jpg, MiniMoopAssets::wood_jpgSize);
        brushed = juce::ImageCache::getFromMemory (MiniMoopAssets::brushed_jpg, MiniMoopAssets::brushed_jpgSize);
        const auto tile = makeLeatherTile();
        covering = tile.isValid() ? makeClassicCovering (tile) : juce::Image();
        for (auto* p : proc.getParameters())
            if (auto* rp = dynamic_cast<juce::RangedAudioParameter*> (p))
                defaults[rp->getParameterID()] = rp->getDefaultValue();
    }

    PanelLookAndFeel lnf;
    MiniMoopProcessor proc;
    juce::File out;
    juce::Image wood, brushed, covering;
    std::map<juce::String, float> defaults;       // normalised default of each parameter
    std::map<juce::String, juce::Image> images;   // our images, by name (written at the end)
    std::vector<Node> nodes;
    std::vector<Widget> widgets;
    std::map<juce::String, juce::Image> previews; // panels with every control at its default
    juce::String panel;                           // panel being laid out

    // ------------------------------------------------------------ drawing helpers
    static void scaled (juce::Graphics& g, juce::Point<float> centre, float s = S)
    {
        g.addTransform (juce::AffineTransform::scale (s).translated (centre));
    }

    void paintWood (juce::Graphics& g, juce::Rectangle<float> area, bool vertical) const
    {
        juce::Graphics::ScopedSaveState save (g);
        g.reduceClipRegion (area.toNearestInt());
        auto t = juce::AffineTransform::scale (0.5f * S);
        t = vertical ? t.rotated (juce::MathConstants<float>::halfPi).translated (area.getRight(), area.getY())
                     : t.translated (area.getX(), area.getY());
        g.setFillType (juce::FillType (wood, t));
        g.fillRect (area);
        juce::ColourGradient profile (juce::Colours::black.withAlpha (0.35f), area.getTopLeft(),
                                      juce::Colours::black.withAlpha (0.45f), vertical ? area.getTopRight() : area.getBottomLeft(), false);
        profile.addColour (0.35, juce::Colours::transparentBlack);
        profile.addColour (0.6, juce::Colours::white.withAlpha (0.04f));
        g.setGradientFill (profile);
        g.fillRect (area);
    }

    void recess (juce::Graphics& g, juce::Rectangle<float> r) const
    {
        g.setColour (juce::Colours::black.withAlpha (0.55f));
        g.fillRect (r.expanded (2.0f * S));
        if (covering.isValid())
        {
            g.setFillType (juce::FillType (covering, juce::AffineTransform::scale (0.4f * S)));
            g.fillRect (r);
            juce::ColourGradient shade (juce::Colours::transparentBlack, r.getTopLeft(),
                                        juce::Colours::black.withAlpha (0.12f), r.getBottomLeft(), false);
            g.setGradientFill (shade);
            g.fillRect (r);
        }
        else
        {
            g.setColour (juce::Colour (0xff303030));
            g.fillRect (r);
        }
        juce::ColourGradient top (juce::Colours::black.withAlpha (0.5f), r.getTopLeft(),
                                  juce::Colours::transparentBlack, r.getTopLeft().translated (0.0f, 8.0f * S), false);
        g.setGradientFill (top);
        g.fillRect (r.withHeight (8.0f * S));
    }

    /** The wooden case, opaque: boards between the cheeks, `boardH` px high at
        the top, then a rail at the bottom (the leather covers what is between). */
    juce::Image background (int height, float boardH)
    {
        juce::Image img (juce::Image::ARGB, W, height, true);
        juce::Graphics g (img);
        const auto all = img.getBounds().toFloat();
        const auto boards = all.reduced (cheek, 0.0f);
        g.setColour (juce::Colour (0xff120f0c)); // opaque under the shaded edges of the leather
        g.fillRect (boards);
        paintWood (g, boards.withHeight (boardH), false);
        if (boardH < all.getHeight())
            paintWood (g, boards.withTop (railTop), false);
        paintWood (g, all.withWidth (cheek), true);
        paintWood (g, all.withLeft (float (W) - cheek), true);
        g.setColour (juce::Colours::black.withAlpha (0.6f));
        g.drawRect (all, 3.0f);
        return img;
    }

    /** Legend at `centre` (canvas px): `size`, box `w` x `h` in plug-in units,
        all enlarged by `grow`. */
    void legend (juce::Graphics& g, const juce::String& text, juce::Point<float> centre, float w, float h, float size,
                 juce::Colour colour = colours::legend, float grow = legendGrow,
                 juce::Justification just = juce::Justification::centred)
    {
        juce::Graphics::ScopedSaveState save (g);
        scaled (g, centre);
        g.setColour (colour);
        g.setFont (PanelLookAndFeel::legendFont (size * grow));
        const auto box = juce::Rectangle<float> (w * grow, h * grow).withCentre ({}).toNearestInt();
        g.drawFittedText (text, box, just, 3, 0.8f);
    }

    /** A plug-in legend (area in plug-in front panel units), mapped. */
    void plugLegend (juce::Graphics& g, const juce::String& text, juce::Rectangle<float> area, float size, bool dim = false)
    {
        legend (g, text, M (area.getCentreX(), area.getCentreY()), area.getWidth(), area.getHeight(), size,
                dim ? colours::legendDim : colours::legend);
    }

    void addNode (const juce::String& node, const juce::String& image, int frames, juce::Point<float> topLeft)
    {
        nodes.push_back ({ panel, node, image, frames, near5 (topLeft.x), near5 (topLeft.y) });
    }

    void addWidget (const juce::String& type, const juce::String& node, const juce::String& value = {},
                    std::initializer_list<std::pair<const char*, juce::var>> extra = {})
    {
        auto* o = new juce::DynamicObject();
        o->setProperty ("type", type);
        o->setProperty ("node", node);
        if (value.isNotEmpty())
            o->setProperty (type.endsWith ("socket") || type == "cv_trim_knob" ? "socket" : "value", value);
        for (const auto& [k, v] : extra)
            o->setProperty (k, v);
        widgets.push_back ({ panel, juce::var (o) });
    }

    /** Film strip: `frames` frames of `size` px, frame i drawn by `draw`
        with the origin at the frame's centre. */
    juce::Image strip (juce::Point<int> size, int frames, const std::function<void (juce::Graphics&, int)>& draw)
    {
        juce::Image img (juce::Image::ARGB, size.x, size.y * frames, true);
        juce::Graphics g (img);
        for (int i = 0; i < frames; ++i)
        {
            juce::Graphics::ScopedSaveState save (g);
            g.reduceClipRegion (0, i * size.y, size.x, size.y);
            g.setOrigin (size.x / 2, i * size.y + size.y / 2);
            draw (g, i);
        }
        return img;
    }

    void keepImage (const juce::String& name, const std::function<juce::Image()>& make)
    {
        if (images.find (name) == images.end())
            images[name] = make();
    }

    int defaultFrame (const char* param, int frames) const
    {
        const auto it = defaults.find (param);
        const float v = it != defaults.end() ? it->second : 0.0f;
        return juce::jlimit (0, frames - 1, juce::roundToInt (v * float (frames - 1)));
    }

    /** The frame the preview shows for the node just added. */
    void previewNode (const juce::String&, int, int frame, juce::Point<float>)
    {
        previewFrames[nodes.back().node] = frame;
    }

    // ------------------------------------------------------------ controls
    /** Knob: scale into the background, body as a film strip. */
    void knob (juce::Graphics& bg, const char* param, juce::Point<float> centre, float size, const juce::String& kind = "pot",
               const juce::String& labels = {}, int steps = 0, bool withScale = true, float legendScale = scaleGrow)
    {
        juce::Slider s;
        s.setRotaryParameters (startAngle, endAngle, true);
        s.getProperties().set (props::scale, kind);
        s.getProperties().set (props::labels, labels);
        s.getProperties().set (props::knobSize, size);
        s.getProperties().set (props::legendScale, legendScale);
        s.getProperties().set (props::skirtLift, 0.15f); // sets the knobs apart from the dark leather at rack size
        if (withScale)
        {
            juce::Graphics::ScopedSaveState save (bg);
            scaled (bg, centre);
            s.getProperties().set (props::part, "scale");
            const int box = juce::roundToInt (size * 2.0f);
            lnf.drawRotarySlider (bg, -box / 2, -box / 2, box, box, 0.0f, startAngle, endAngle, s);
        }
        const bool stepped = kind == "stepped";
        const int frames = stepped ? steps : 63;
        const int px = up5 (size * S * 0.92f);
        const juce::String image = juce::String (stepped ? "Selector" : "Pot") + juce::String (px) + "_" + juce::String (frames);
        keepImage (image, [&] {
            s.getProperties().set (props::part, "body");
            return strip ({ px, px }, frames, [&] (juce::Graphics& g, int i) {
                g.addTransform (juce::AffineTransform::scale (S));
                const int box = juce::roundToInt (size);
                lnf.drawRotarySlider (g, -box / 2, -box / 2, box, box, float (i) / float (frames - 1), startAngle, endAngle, s);
            });
        });
        const juce::String node = juce::String ("knob_") + param;
        const auto topLeft = centre - juce::Point<float> (float (px) * 0.5f, float (px) * 0.5f);
        addNode (node, image, frames, topLeft);
        addWidget ("analog_knob", node, juce::String ("/custom_properties/") + param);
        previewNode (image, frames, defaultFrame (param, frames), topLeft);
    }

    /** Rocker switch (plug-in size 50 x 24, lying or standing). */
    void rocker (const char* param, juce::Point<float> centre, const juce::String& colour, bool horizontal)
    {
        const juce::Point<float> plug = horizontal ? juce::Point<float> (50.0f, 24.0f) : juce::Point<float> (24.0f, 50.0f);
        const juce::Point<int> px (up5 (plug.x * S), up5 (plug.y * S));
        const juce::String image = "Rocker" + colour + (horizontal ? "H" : "V");
        const auto body = colour == "Orange" ? colours::classicOrange : colours::classicBlue;
        keepImage (image, [&] {
            return strip (px, 2, [&] (juce::Graphics& g, int i) {
                g.addTransform (juce::AffineTransform::scale (S));
                PanelLookAndFeel::drawRockerClassic (g, juce::Rectangle<float> (plug.x, plug.y).withCentre ({}),
                                                     body, horizontal, i == 1, false, false);
            });
        });
        const juce::String node = juce::String ("rocker_") + param;
        const auto topLeft = centre - juce::Point<float> (float (px.x) * 0.5f, float (px.y) * 0.5f);
        addNode (node, image, 2, topLeft);
        addWidget ("toggle_button", node, juce::String ("/custom_properties/") + param);
        previewNode (image, 2, defaultFrame (param, 2), topLeft);
    }

    /** A rocker's legend, right under it (or over it); `dx` shifts it sideways, in plug-in units. */
    void rockerLegend (juce::Graphics& g, const juce::String& text, juce::Point<float> rockerCentre, bool horizontal,
                       bool above = false, float size = 9.0f, float dx = 0.0f)
    {
        constexpr float gap = 4.0f;
        const bool twoLines = text.contains ("\n");
        const float h = size * legendGrow * (twoLines ? 2.0f : 1.0f);
        const float dy = (horizontal ? 12.0f : 25.0f) + gap + h * 0.5f;
        legend (g, text, rockerCentre.translated (dx * S, (above ? -dy : dy) * S), 90.0f, twoLines ? 24.0f : 11.0f, size);
    }

    /** Lamp: `frames` brightness steps (2 = off/on). */
    void lamp (const juce::String& node, const juce::String& value, juce::Point<float> centre, float plugSize,
               const Lamp::Lens& lens, const juce::String& lensName, int frames, int previewFrame = 0)
    {
        const int px = up5 (plugSize * S);
        const juce::String image = "Lamp" + lensName + juce::String (px) + "_" + juce::String (frames);
        keepImage (image, [&] {
            std::atomic<float> level { 0.0f };
            return strip ({ px, px }, frames, [&] (juce::Graphics& g, int i) {
                level = float (i) / float (frames - 1);
                Lamp l (level, lens);
                l.setSize (juce::roundToInt (plugSize), juce::roundToInt (plugSize));
                g.addTransform (juce::AffineTransform::translation (-plugSize * 0.5f, -plugSize * 0.5f).scaled (S));
                l.paintEntireComponent (g, false);
            });
        });
        const auto topLeft = centre - juce::Point<float> (float (px) * 0.5f, float (px) * 0.5f);
        addNode (node, image, frames, topLeft);
        addWidget ("sequence_meter", node, value);
        previewNode (image, frames, previewFrame, topLeft);
    }

    /** Pitch (bipolar, springs back) or modulation wheel, 34 x 128 plug-in units. */
    void wheel (bool pitch, juce::Point<float> centre)
    {
        const juce::Point<int> px (up5 (34.0f * S), up5 (128.0f * S));
        constexpr int frames = 63;
        const juce::String image = pitch ? "WheelPitch" : "WheelMod";
        keepImage (image, [&] {
            std::atomic<float> v { 0.0f };
            return strip (px, frames, [&] (juce::Graphics& g, int i) {
                const float t = float (i) / float (frames - 1);
                v = pitch ? -1.0f + 2.0f * t : t;
                Wheel w (v, pitch, {});
                w.setSize (34, 128);
                w.refresh();
                g.addTransform (juce::AffineTransform::translation (-17.0f, -64.0f).scaled (S));
                w.paintEntireComponent (g, false);
            });
        });
        const juce::String node = pitch ? "wheel_pitch" : "wheel_mod";
        const auto topLeft = centre - juce::Point<float> (float (px.x) * 0.5f, float (px.y) * 0.5f);
        addNode (node, image, frames, topLeft);
        if (pitch)
            addWidget ("pitch_wheel", node, "/custom_properties/pitchBend");
        else
            addWidget ("analog_knob", node, "/custom_properties/modWheel");
        previewNode (image, frames, pitch ? frames / 2 : 0, topLeft);
    }

    /** LCD window image of `size` px (value displays, patch name). */
    juce::String lcdImage (juce::Point<int> size)
    {
        const juce::String image = "Lcd" + juce::String (size.x) + "x" + juce::String (size.y);
        keepImage (image, [&] {
            juce::Image img (juce::Image::ARGB, size.x, size.y, true);
            juce::Graphics g (img);
            // The plug-in's window is translucent: make it opaque so it reads on wood too.
            g.setColour (juce::Colour (0xff0d0c0b));
            g.fillRoundedRectangle (img.getBounds().toFloat().reduced (2.0f), 8.0f);
            g.addTransform (juce::AffineTransform::scale (S));
            PanelLookAndFeel::drawLcdWindow (g, juce::Rectangle<float> (float (size.x) / S, float (size.y) / S));
            return img;
        });
        return image;
    }

    /** Up/down buttons: frame 0 idle, 1 up pressed, 2 down pressed. */
    juce::String upDownImage (juce::Point<int> size)
    {
        const juce::String image = "UpDown" + juce::String (size.x) + "x" + juce::String (size.y);
        keepImage (image, [&] {
            return strip (size, 3, [&] (juce::Graphics& g, int i) {
                const auto r = juce::Rectangle<float> (float (size.x), float (size.y)).withCentre ({});
                for (int half = 0; half < 2; ++half)
                {
                    const auto b = (half == 0 ? r.withTrimmedBottom (r.getHeight() * 0.5f) : r.withTrimmedTop (r.getHeight() * 0.5f)).reduced (2.0f);
                    const bool down = i == half + 1;
                    g.setColour (juce::Colours::black);
                    g.fillRoundedRectangle (b, 6.0f);
                    juce::ColourGradient face (juce::Colour (down ? 0xff202022 : 0xff3c3c40), b.getTopLeft(),
                                               juce::Colour (down ? 0xff2a2a2c : 0xff222224), b.getBottomLeft(), false);
                    g.setGradientFill (face);
                    g.fillRoundedRectangle (b.reduced (3.0f), 4.0f);
                    juce::Path arrow;
                    const auto c = b.getCentre();
                    const float a = b.getHeight() * 0.22f;
                    if (half == 0) arrow.addTriangle (c.x - a, c.y + a * 0.6f, c.x + a, c.y + a * 0.6f, c.x, c.y - a * 0.7f);
                    else arrow.addTriangle (c.x - a, c.y - a * 0.6f, c.x + a, c.y - a * 0.6f, c.x, c.y + a * 0.7f);
                    g.setColour (colours::legend.withAlpha (down ? 0.6f : 0.9f));
                    g.fillPath (arrow);
                }
            });
        });
        return image;
    }

    /** A stepped setting: caption above, LCD value display, up/down buttons. */
    void selector (juce::Graphics& bg, const char* param, const juce::String& caption, juce::Point<float> topLeft, int width,
                   float captionSize = 8.5f, bool onWood = false, int height = 75)
    {
        const juce::Point<int> lcd (up5 (float (width)), height), ud (up5 (float (height) * 0.72f), height);
        const float k = captionSize / 8.5f;
        if (onWood)
        {
            // On the wooden strip the caption sits left of the display, right-aligned.
            const float boxW = 70.0f * legendGrow * S;
            woodLegend (bg, caption, { topLeft.x - 22.0f - boxW * 0.5f, topLeft.y + float (lcd.y) * 0.5f },
                        juce::Justification::centredRight, captionSize);
        }
        else
        {
            const auto captionAt = topLeft + juce::Point<float> ((float (width + ud.x) + 12.0f) * 0.5f, -26.0f * k);
            legend (bg, caption, captionAt,
                    juce::jmax (float (width + ud.x) / S / legendGrow + 20.0f, 9.0f * captionSize), 14.0f * k, captionSize,
                    colours::stripLabel);
        }
        const auto lcdName = lcdImage (lcd);
        const juce::String node = juce::String ("display_") + param;
        if (height > 75)
        {
            // Reason sets a value display's text lower in taller boxes: draw the
            // window into the panel and give the text a 75 px box in its middle.
            bg.drawImageAt (images[lcdName], juce::roundToInt (topLeft.x), juce::roundToInt (topLeft.y));
            const juce::String blank = "Blank" + juce::String (lcd.x) + "x75";
            keepImage (blank, [&] { return juce::Image (juce::Image::ARGB, lcd.x, 75, true); });
            addNode (node, blank, 1, topLeft.translated (0.0f, float ((height - 75) / 2 / 5 * 5)));
        }
        else
            addNode (node, lcdName, 1, topLeft);
        addWidget ("value_display", node, juce::String ("/custom_properties/") + param,
                   { { "text_style", "Bold LCD font" }, // as the patch name
                     { "text_color", juce::Array<juce::var> { 240, 165, 54 } } });
        previewNode (lcdName, 1, 0, topLeft);
        const auto udName = upDownImage (ud);
        const juce::String udNode = juce::String ("updown_") + param;
        const auto udPos = topLeft + juce::Point<float> (float (width) + 12.0f, 0.0f);
        addNode (udNode, udName, 3, udPos);
        addWidget ("up_down_button", udNode, juce::String ("/custom_properties/") + param, { { "show_automation_rect", false } });
        previewNode (udName, 3, 0, udPos);
    }

    void reasonPart (const juce::String& node, const juce::String& image, int frames, juce::Point<float> topLeft,
                     const juce::String& type, const juce::String& value = {},
                     std::initializer_list<std::pair<const char*, juce::var>> extra = {})
    {
        addNode (node, image, frames, topLeft);
        addWidget (type, node, value, extra);
    }

    // ------------------------------------------------------------ name plate
    void namePlate (juce::Graphics& g, juce::Point<float> centre, float scale)
    {
        juce::Graphics::ScopedSaveState save (g);
        scaled (g, centre, scale);
        const auto plate = juce::Rectangle<float> (140.0f, 44.0f).withCentre ({});
        g.setColour (juce::Colours::black.withAlpha (0.6f));
        g.fillRoundedRectangle (plate.translated (1.0f, 2.0f).expanded (1.0f), 3.5f);
        {
            juce::Graphics::ScopedSaveState clip (g);
            juce::Path outline;
            outline.addRoundedRectangle (plate, 3.0f);
            g.reduceClipRegion (outline);
            const float s = plate.getWidth() / float (brushed.getWidth());
            g.drawImageTransformed (brushed, juce::AffineTransform::scale (s).translated (plate.getX(), plate.getCentreY() - 0.5f * float (brushed.getHeight()) * s));
            juce::ColourGradient sheen (juce::Colours::white.withAlpha (0.12f), plate.getTopLeft(),
                                        juce::Colours::black.withAlpha (0.25f), plate.getBottomLeft(), false);
            g.setGradientFill (sheen);
            g.fillRect (plate);
        }
        g.setColour (juce::Colours::white.withAlpha (0.28f));
        g.drawLine (plate.getX() + 3.0f, plate.getY() + 0.75f, plate.getRight() - 3.0f, plate.getY() + 0.75f, 1.0f);
        g.setColour (juce::Colours::black.withAlpha (0.7f));
        g.drawRoundedRectangle (plate, 3.0f, 1.0f);
        for (float sx : { plate.getX() + 9.0f, plate.getRight() - 9.0f })
        {
            const auto screw = juce::Rectangle<float> (6.0f, 6.0f).withCentre ({ sx, plate.getCentreY() });
            juce::ColourGradient head (juce::Colour (0xffd0d0cc), screw.getTopLeft(), juce::Colour (0xff5a5a58), screw.getBottomRight(), false);
            g.setGradientFill (head);
            g.fillEllipse (screw);
            g.setColour (juce::Colours::black.withAlpha (0.6f));
            g.drawEllipse (screw, 0.6f);
            g.drawLine (screw.getX() + 1.2f, screw.getBottom() - 1.2f, screw.getRight() - 1.2f, screw.getY() + 1.2f, 0.8f);
        }
        auto engrave = [&] (const juce::String& text, juce::Rectangle<float> area, float height, juce::Colour paint) {
            juce::GlyphArrangement glyphs;
            glyphs.addFittedText (PanelLookAndFeel::legendFont (height), text, area.getX(), area.getY(),
                                  area.getWidth(), area.getHeight(), juce::Justification::centred, 1);
            juce::Path letters;
            glyphs.createPath (letters);
            g.setColour (juce::Colours::white.withAlpha (0.22f));
            g.fillPath (letters, juce::AffineTransform::translation (0.0f, 0.9f));
            g.setColour (paint);
            g.fillPath (letters);
        };
        engrave ("mini moop", plate.withHeight (28.0f).translated (0.0f, 2.0f), 21.0f, juce::Colour (0xfff4f1e8));
        engrave ("CIRCUIT SIMULATION SYNTH", plate.withTop (plate.getY() + 27.0f).withHeight (13.0f).reduced (14.0f, 0.0f), 7.5f,
                 juce::Colour (0xffd9d5ca));
    }

    // ------------------------------------------------------------ panels
    void front()
    {
        panel = "front";
        auto bg = background (H, topBoard);
        juce::Graphics g (bg);
        paintWood (g, { leftFace.getRight(), leftFace.getY(), mainFace.getX() - leftFace.getRight(), leftFace.getHeight() }, true);
        recess (g, leftFace);
        recess (g, mainFace);

        topStripControls (g);
        leftWellControls (g);
        mainPanelControls (g);
        makePreview (bg);
        images["Front"] = bg;
    }

    /** The panel with every control at its default (to check the layout). */
    void makePreview (const juce::Image& bg)
    {
        auto finished = bg.createCopy();
        {
            juce::Graphics pg (finished);
            for (const auto& n : nodes)
                if (n.panel == panel)
                {
                    const auto found = images.find (n.image);
                    int frame = 0;
                    if (auto it = previewFrames.find (n.node); it != previewFrames.end()) frame = it->second;
                    if (found != images.end())
                    {
                        const auto& img = found->second;
                        const int fh = img.getHeight() / n.frames;
                        pg.setOpacity (1.0f); // the magenta below leaves its alpha behind
                        pg.drawImage (img, n.x, n.y, img.getWidth(), fh, 0, frame * fh, img.getWidth(), fh);
                    }
                    else
                    {
                        pg.setColour (juce::Colours::magenta.withAlpha (0.4f)); // a Reason part: its place
                        pg.fillRect (n.x, n.y, reasonPartSize (n.image).x, reasonPartSize (n.image).y);
                    }
                }
        }
        previews[panel] = finished;
    }

    std::map<juce::String, int> previewFrames;

    static juce::Point<int> reasonPartSize (const juce::String& image)
    {
        if (image == "TapeHorz") return { 400, 65 };
        if (image == "PatchBrowseGroup") return { 290, 110 };
        if (image == "SharedAudioJack") return { 95, 105 };
        if (image == "PowercordOut") return { 545, 550 };
        if (image == "SharedCVJack") return { 80, 90 };
        if (image == "TrimKnob") return { 100, 100 };
        return { 50, 50 };
    }

    void topStripControls (juce::Graphics& g)
    {
        // Reason's parts, the Note On lamp, the patch name, the name plate.
        const float cy = topStrip.getCentreY();
        reasonPart ("tape", "TapeHorz", 1, { 130.0f, cy - 32.0f }, "device_name");
        lamp ("lamp_noteOn", "/custom_properties/noteOn", { 640.0f, cy - 18.0f }, 22.0f, Lamp::green, "Green", 2);
        woodLegend (g, "NOTE ON", { 640.0f, cy + 40.0f });
        reasonPart ("browse", "PatchBrowseGroup", 1, { 760.0f, cy - 55.0f }, "patch_browse_group");
        const auto nameLcd = lcdImage ({ 980, 110 });
        addNode ("patch_name", nameLcd, 1, { 1080.0f, cy - 55.0f });
        addWidget ("patch_name", "patch_name", {}, { { "fg_color", juce::Array<juce::var> { 240, 165, 54 } },
                                                     { "loader_alt_color", juce::Array<juce::var> { 150, 120, 70 } },
                                                     { "center", true }, { "text_style", "Bold LCD font" } });
        namePlate (g, { 3420.0f, cy }, S * 1.05f);

        // VOICES and POLY, left of the name plate
        // Displays the height of the patch name, in its font
        selector (g, id::voiceMode, "VOICES", { 2455.0f, cy - 55.0f }, 260, 11.0f, true, 110);
        selector (g, id::voices, "POLY", { 2965.0f, cy - 55.0f }, 140, 11.0f, true, 110);
    }

    /** Dark ink on the wood, with a light edge as if printed into it. */
    void woodLegend (juce::Graphics& g, const juce::String& text, juce::Point<float> centre,
                     juce::Justification just = juce::Justification::centred, float size = 8.0f)
    {
        const float h = 12.0f * size / 8.0f;
        legend (g, text, centre.translated (0.0f, 2.5f), 70.0f, h, size, juce::Colours::white.withAlpha (0.18f), legendGrow, just);
        legend (g, text, centre, 70.0f, h, size, juce::Colour (0xf0181008), legendGrow, just);
    }

    void leftWellControls (juce::Graphics& g)
    {
        // MOD. AMT over FEEDBACK at the top; the left-hand controller at the bottom.
        const float cx = leftWell.getCentreX();
        // MOD. AMT the size of TUNE (no scale); legends under the controls
        // (at the top of the well, white legends like GLIDE / DECAY)
        knob (g, id::modAmount, { cx, 350.0f }, 92.0f, "pot", {}, 0, false);
        legend (g, "MOD. AMT", { cx, 462.0f }, 50.0f, 11.0f, 9.0f);
        rocker (id::feedback, { cx, 610.0f }, "Orange", true);
        rockerLegend (g, "FEEDBACK", { cx, 610.0f }, true);
        g.setColour (colours::stripLabel.withAlpha (0.3f));
        g.drawLine (leftWell.getX() + 40.0f, 900.0f, leftWell.getRight() - 40.0f, 900.0f, 2.0f);

        // The plug-in's left-hand controller (GLIDE / DECAY rockers over the
        // PITCH and MOD. wheels, x 44..152, y 536..785), down to the bottom.
        auto L = [&] (float x, float yy) { return juce::Point<float> (cx + (x - 98.0f) * S, 1290.0f + (yy - 655.0f) * S * 1.25f); };
        // (GLIDE / DECAY a little lower too, nearer the wheels)
        constexpr float rockerDrop = 50.0f;
        rocker (id::glideOn, L (69.0f, 561.0f).translated (0.0f, rockerDrop), "Orange", false);
        rocker (id::decayOn, L (127.0f, 561.0f).translated (0.0f, rockerDrop), "Blue", false);
        rockerLegend (g, "GLIDE", L (69.0f, 561.0f).translated (0.0f, rockerDrop), false);
        rockerLegend (g, "DECAY", L (127.0f, 561.0f).translated (0.0f, rockerDrop), false);
        // (the wheels a little lower, nearer their legends)
        wheel (true, L (69.0f, 680.0f).translated (0.0f, 60.0f));
        wheel (false, L (127.0f, 680.0f).translated (0.0f, 60.0f));
        legend (g, "PITCH", L (69.0f, 770.0f), 50.0f, 11.0f, 9.0f);
        legend (g, "MOD.", L (127.0f, 770.0f), 50.0f, 11.0f, 9.0f);
    }

    void mainPanelControls (juce::Graphics& g)
    {
        // Section borders and titles
        const juce::Range<float> sectionX[] = { { 34, 234 }, { 234, 614 }, { 614, 912 }, { 912, 1256 }, { 1256, 1366 } };
        const juce::Range<float> borderGap[] = { {}, { 128.0f, 196.0f }, {}, { 58.0f, 240.0f }, {} };
        const char* sectionTitle[] = { "CONTROLLERS", "OSCILLATOR BANK", "MIXER", "MODIFIERS", "OUTPUT" };
        constexpr float titleLine = 398.0f;
        for (size_t i = 0; i < 5; ++i)
        {
            const auto& r = sectionX[i];
            if (i > 0)
            {
                g.setColour (colours::legend.withAlpha (0.25f));
                const float x = M (r.getStart(), 0).x, top = M (0, 36.0f).y, bottom = mainPanel.getBottom();
                const auto gap = borderGap[i];
                const float lw = 1.0f * S;
                if (gap.isEmpty())
                    g.drawLine (x, top, x, bottom, lw);
                else
                {
                    g.drawLine (x, top, x, M (0, gap.getStart()).y, lw);
                    g.drawLine (x, M (0, gap.getEnd()).y, x, bottom, lw);
                }
            }
            const float x0 = MX (r.getStart()), x1 = MX (r.getEnd());
            legend (g, sectionTitle[i], { (M (r.getStart(), 0).x + M (r.getEnd(), 0).x) * 0.5f, M (0, (titleLine + 446.0f) * 0.5f).y },
                    juce::jmax ((x1 - x0) / legendGrow * 1.05f, 140.0f), 30.0f, 21.0f, colours::legend, 1.05f);
        }

        auto legendAbove = [&] (const juce::String& text, juce::Point<float> plugCentre, float size) {
            plugLegend (g, text, juce::Rectangle<float> (size + 40.0f, 12.0f).withCentre ({ plugCentre.x, plugCentre.y - size * 0.5f - 18.0f }), 9.5f);
        };
        // The name right under the knob's scale, clear of the next heading.
        auto knobLegend = [&] (const juce::String& text, juce::Point<float> plugCentre, float size) {
            constexpr float font = 9.5f, scaleBottom = 0.45f, gap = 4.0f; // scaleBottom: of the knob size
            const float h = font * legendGrow * (text.contains ("\n") ? 2.0f : 1.0f);
            legend (g, text, M (plugCentre.x, plugCentre.y).translated (0.0f, (size * scaleBottom + gap + h * 0.5f) * S),
                    size - 4.0f, text.contains ("\n") ? 22.0f : 12.0f, font);
        };
        auto K = [&] (const char* param, juce::Point<float> p, float size, const juce::String& kind = "pot",
                      const juce::String& labels = {}, int steps = 0, float legendScale = scaleGrow) {
            knob (g, param, M (p.x, p.y), size, kind, labels, steps, true, legendScale);
        };
        auto R = [&] (const char* param, juce::Point<float> p, const juce::String& colour, bool horizontal) {
            rocker (param, M (p.x, p.y), colour, horizontal);
        };

        // ------------------------------------------------------------ CONTROLLERS
        // One column, in canvas pixels: TUNE, GLIDE, MODULATION MIX.
        {
            const float cx = std::round ((mainPanel.getX() + M (ctrlEnd, 0).x) * 0.5f); // centre of the section
            const float rowY[3] = { 444.0f, 872.0f, 1300.0f };
            auto column = [&] (const char* param, const juce::String& title, float y, const juce::String& kind = "pot",
                               const juce::String& labels = {}) {
                knob (g, param, { cx, y }, 92.0f, kind, labels);
                legend (g, title, { cx, y - 170.0f }, 120.0f, 12.0f, 9.5f);
            };
            column (id::tune, "TUNE", rowY[0], "bipolar", juce::String::fromUTF8 ("\xe2\x88\x92" "2|\xe2\x88\x92" "1|0|1|2"));
            column (id::glide, "GLIDE", rowY[1]);
            column (id::modMix, "MODULATION MIX", rowY[2]);
            // Under the 0 and 10 marks (at about (-80, +86) and (+80, +86))
            legend (g, "OSC. 3", { cx - 80.0f, rowY[2] + 132.0f }, 40.0f, 11.0f, 9.0f);
            legend (g, "NOISE", { cx + 80.0f, rowY[2] + 132.0f }, 40.0f, 11.0f, 9.0f);

            // OSCILLATOR MODULATION on the border, between TUNE and GLIDE
            const float bx = M (ctrlEnd, 0).x;
            rocker (id::oscMod, { bx, 705.0f }, "Orange", true);
            rockerLegend (g, "OSCILLATOR\nMODULATION", { bx, 705.0f }, true, true);
            rockerLegend (g, "ON", { bx, 705.0f }, true);
        }

        // (The reissue's inactive modulation source rockers are left out: they do nothing.)

        // -------------------------------------------------------- OSCILLATOR BANK
        const float colX[3] = { 330.0f, 440.0f, 552.0f };
        auto oscName = [] (int n) { return juce::String::fromUTF8 ("OSCILLATOR\xe2\x80\x94") + juce::String (n); };
        plugLegend (g, "RANGE", { colX[0] - 50.0f, 40.0f, 100.0f, 13.0f }, 10.5f);
        plugLegend (g, oscName (1), { colX[1] - 60.0f, 33.0f, 120.0f, 13.0f }, 10.5f);
        plugLegend (g, "FREQUENCY", { colX[1] - 50.0f, 47.0f, 100.0f, 13.0f }, 10.5f);
        plugLegend (g, "WAVEFORM", { colX[2] - 50.0f, 40.0f, 100.0f, 13.0f }, 10.5f);
        const float rowY[3] = { 114.0f, 224.0f, 334.0f };
        for (int i = 0; i < 3; ++i)
        {
            const juce::String waves = i == 2 ? "~tri|~rsaw|~saw|~sq|~wide|~narrow" : "~tri|~shark|~saw|~sq|~wide|~narrow";
            K (id::oscRange[i], { colX[0], rowY[i] }, 92, "stepped", "LO|32'|16'|8'|4'|2'", 6);
            K (id::oscWave[i], { colX[2], rowY[i] }, 92, "stepped", waves, 6);
            if (i > 0)
            {
                K (id::oscFreq[i], { colX[1], rowY[i] }, 92, "bipolar", "-7|0|+7");
                legendAbove (oscName (i + 1), { colX[1], rowY[i] }, 92);
            }
        }
        R (id::osc3Control, { 256, 340 }, "Orange", false);
        rockerLegend (g, "OSC. 3\nCTRL", M (256.0f, 340.0f), false, true);

        // ------------------------------------------------------------------ MIXER
        const float mixY[5] = { 98, 163, 228, 293, 358 };
        constexpr float volX = 672, switchX = 732, rightX = 840, mixKnob = 72;
        const char* mixVol[5] = { id::oscVol[0], id::extVol, id::oscVol[1], id::noiseVol, id::oscVol[2] };
        const char* mixOn[5] = { id::oscOn[0], id::extOn, id::oscOn[1], id::noiseOn, id::oscOn[2] };
        plugLegend (g, "VOLUME", { volX - 40.0f, 40.0f, 80.0f, 13.0f }, 10.5f);
        g.setColour (colours::legend);
        for (int i = 0; i < 5; ++i)
        {
            const bool right = i == 1 || i == 3;
            const float y = mixY[i];
            K (mixVol[i], { right ? rightX : volX, y }, mixKnob);
            R (mixOn[i], { switchX + 25.0f, y }, "Blue", true);
            rockerLegend (g, "ON", M (switchX + 25.0f, y), true, false, 9.0f, 12.5f);
            g.setColour (colours::legend);
            const auto a = right ? M (switchX + 51.0f, y) : M (volX + 42.0f, y);
            const auto b = right ? M (rightX - 41.0f, y) : M (switchX - 1.0f, y);
            g.drawLine (a.x, a.y, b.x, b.y, 2.0f * S);
        }
        plugLegend (g, "EXTERNAL\nINPUT\nVOLUME", { rightX - 32.0f, mixY[1] - 72.0f, 64.0f, 34.0f }, 9.0f);
        plugLegend (g, "NOISE\nVOLUME", { rightX - 32.0f, mixY[3] - 62.0f, 64.0f, 24.0f }, 9.0f);
        plugLegend (g, "OVERLOAD", { rightX - 40.0f, 36.0f, 80.0f, 13.0f }, 9.0f);
        lamp ("lamp_overload", "/custom_properties/overload", M (rightX, 66.0f), 26.0f, Lamp::red, "Red", 16);
        R (id::noiseColor, { rightX, 360 }, "Blue", false);
        rockerLegend (g, "WHITE", M (rightX, 360.0f), false, true);
        rockerLegend (g, "PINK", M (rightX, 360.0f), false);

        // Border switches: FILTER MODULATION, KEYBOARD CONTROL 1 / 2
        constexpr float borderX = 912.0f;
        rockerLegend (g, "FILTER\nMODULATION", M (borderX, 102.0f), true, true, 9.0f, -6.0f);
        R (id::filterMod, { borderX, 102 }, "Orange", true);
        rockerLegend (g, "ON", M (borderX, 102.0f), true, false, 9.0f, 12.5f);
        rockerLegend (g, "ON", M (borderX, 156.0f), true, true, 9.0f, 12.5f);
        R (id::kbd1, { borderX, 156 }, "Orange", true);
        plugLegend (g, "KEYBOARD\nCONTROL", { borderX - 36.0f, 171.0f, 68.0f, 24.0f }, 9.0f);
        R (id::kbd2, { borderX, 209 }, "Orange", true);
        rockerLegend (g, "ON", M (borderX, 209.0f), true, false, 9.0f, 12.5f);
        plugLegend (g, "1", { borderX + 26.0f, 150.0f, 12.0f, 12.0f }, 10.0f);
        plugLegend (g, "2", { borderX + 26.0f, 203.0f, 12.0f, 12.0f }, 10.0f);

        // -------------------------------------------------------------- MODIFIERS
        constexpr float headingX = 964.0f;
        auto heading = [&] (const juce::String& text, float y) {
            const auto font = PanelLookAndFeel::legendFont (10.5f * legendGrow * S);
            const auto p = M (headingX, y);
            const float w = juce::GlyphArrangement::getStringWidth (font, text);
            g.setColour (colours::legend);
            g.setFont (font);
            g.drawText (text, juce::Rectangle<float> (p.x, p.y - font.getHeight() * 0.5f, w + 8.0f, font.getHeight()),
                        juce::Justification::centredLeft);
            g.setColour (colours::legend.withAlpha (0.35f));
            g.drawLine (p.x + w + 24.0f, p.y, M (1244.0f, 0).x, p.y, 1.0f * S);
        };
        heading ("FILTER", 40.0f);
        const float modX[3] = { 1012.0f, 1108.0f, 1204.0f };
        constexpr float filterKnob = 86.0f;
        K (id::cutoff, { modX[0], 102 }, filterKnob, "custom",
           juce::String::fromUTF8 ("0=|0.1=\xe2\x88\x92" "4|0.2=|0.3=\xe2\x88\x92" "2|0.4=|0.5=0|0.6=|0.7=2|0.8=|0.9=4|1="));
        knobLegend ("CUTOFF\nFREQUENCY", { modX[0], 102 }, filterKnob);
        K (id::emphasis, { modX[1], 102 }, filterKnob);
        knobLegend ("EMPHASIS", { modX[1], 102 }, filterKnob);
        K (id::contourAmt, { modX[2], 102 }, filterKnob);
        knobLegend ("AMOUNT OF\nCONTOUR", { modX[2], 102 }, filterKnob);

        heading ("FILTER CONTOUR", 180.0f);
        heading ("LOUDNESS CONTOUR", 296.0f);
        const char* fEnv[3] = { id::fAttack, id::fDecay, id::fSustain };
        const char* lEnv[3] = { id::lAttack, id::lDecay, id::lSustain };
        const char* envName[3] = { "ATTACK\nTIME", "DECAY\nTIME", "SUSTAIN\nLEVEL" };
        const juce::String timeScale = "0=M-SEC.|0.08=10|0.12=|0.165=200|0.28=|0.385=600|0.5=|0.615=1|0.68=|0.735=5|0.815=|0.89=10|1=SEC.";
        constexpr float timeGrow = 1.2f; // smaller: M-SEC. and 10 sit close together
        for (int i = 0; i < 3; ++i)
        {
            const bool time = i < 2;
            K (fEnv[i], { modX[i], 228 }, 80, time ? "custom" : "pot", time ? timeScale : juce::String(), 0, time ? timeGrow : scaleGrow);
            knobLegend (envName[i], { modX[i], 228 }, 80);
            K (lEnv[i], { modX[i], 342 }, 80, time ? "custom" : "pot", time ? timeScale : juce::String(), 0, time ? timeGrow : scaleGrow);
            knobLegend (envName[i], { modX[i], 342 }, 80);
        }

        // ----------------------------------------------------------------- OUTPUT
        constexpr float outX = 1311.0f;
        K (id::volume, { outX, 88 }, 92);
        knobLegend ("VOLUME", { outX, 88 }, 92);
        R (id::mainOn, { outX, 215 }, "Blue", false);
        lamp ("lamp_mainOn", "/custom_properties/mainOn", M (outX + 34.0f, 215.0f), 20.0f, Lamp::green, "Green", 2, 1);
        rockerLegend (g, "ON", M (outX, 215.0f), false, false, 9.5f);
        R (id::a440, { outX, 319 }, "Orange", false);
        rockerLegend (g, "A-440", M (outX, 319.0f), false, false, 9.5f);
    }

    void back()
    {
        panel = "back";
        auto bg = background (H, 28.0f);
        juce::Graphics g (bg);
        recess (g, { faceLeft, 28.0f, faceRight - faceLeft, railTop - 28.0f });
        reasonPart ("tape", "TapeHorz", 1, { 130.0f, 62.0f }, "device_name");
        namePlate (g, { 3330.0f, 150.0f }, S * 1.6f);

        // Text at a size in canvas px; `left`: x is the left edge of a box `boxW` wide.
        const float u = legendGrow * S;
        auto text = [&] (const juce::String& t, float x, float y, float px, juce::Colour c, bool left = false,
                         float boxW = 400.0f, int lines = 1) {
            legend (g, t, { left ? x + boxW * 0.5f : x, y }, boxW / u, px / u * 1.4f * float (lines), px / u, c, legendGrow,
                    left ? juce::Justification::centredLeft : juce::Justification::centred);
        };
        auto frame = [&] (juce::Rectangle<float> r, juce::Colour c, float thickness = 5.0f) {
            g.setColour (juce::Colours::black.withAlpha (0.2f));
            g.fillRoundedRectangle (r, 18.0f);
            g.setColour (c);
            g.drawRoundedRectangle (r.reduced (thickness * 0.5f), 18.0f, thickness);
        };
        /** A coloured tag with dark text; `x` is its centre, or its right edge if `right`. */
        auto badge = [&] (const juce::String& t, float x, float y, juce::Colour c, bool right = false) {
            const float px = 34.0f;
            const auto font = PanelLookAndFeel::legendFont (px);
            const float w = juce::GlyphArrangement::getStringWidth (font, t) + 36.0f, h = px + 16.0f;
            const auto r = juce::Rectangle<float> (w, h).withCentre ({ right ? x - w * 0.5f : x, y });
            g.setColour (c);
            g.fillRoundedRectangle (r, 7.0f);
            g.setColour (colours::panel);
            g.setFont (font);
            g.drawText (t, r, juce::Justification::centred);
        };
        /** Horizontal arrow from `a` to `b` (chevron head), solid or dashed. */
        auto arrow = [&] (juce::Point<float> a, juce::Point<float> b, bool dashed, juce::Colour c, float t = 5.0f) {
            const float head = 20.0f;
            g.setColour (c);
            const juce::Line<float> shaft (a, b.translated (-t, 0.0f));
            if (dashed)
            {
                const float dash[] = { 13.0f, 10.0f };
                g.drawDashedLine (shaft, dash, 2, t);
            }
            else
                g.drawLine (shaft, t);
            juce::Path chevron;
            chevron.startNewSubPath (b.x - head, b.y - head * 0.7f);
            chevron.lineTo (b);
            chevron.lineTo (b.x - head, b.y + head * 0.7f);
            g.strokePath (chevron, juce::PathStrokeType (t, juce::PathStrokeType::mitered, juce::PathStrokeType::butt));
        };
        auto cvJack = [&] (const juce::String& node, juce::Point<float> c, const juce::String& type, const juce::String& socket) {
            reasonPart (node, "SharedCVJack", 3, { c.x - 40.0f, c.y - 45.0f }, type, socket);
        };
        auto audioJack = [&] (const juce::String& node, juce::Point<float> c, const juce::String& type, const juce::String& socket) {
            reasonPart (node, "SharedAudioJack", 3, { c.x - 47.5f, c.y - 52.5f }, type, socket);
        };
        auto trim = [&] (const char* name, juce::Point<float> c) {
            reasonPart (juce::String ("trim_") + name, "TrimKnob", 1, { c.x - 50.0f, c.y - 50.0f }, "cv_trim_knob",
                        juce::String ("/cv_inputs/") + name);
        };
        const juce::Colour cvIn (0xff5aa2e6), cvOut (0xffb79ef2), audio (0xffeaa64a);
        const auto neutral = colours::stripLabel.withAlpha (0.35f);

        // Instrument settings (left): kept with the song, not in patches, not automatable.
        const juce::Rectangle<float> box { 120.0f, 295.0f, 965.0f, 1250.0f };
        frame (box, neutral, 4.0f);
        text ("INSTRUMENT SETTINGS", box.getCentreX(), box.getY() + 96.0f, 58.0f, colours::legend, false, 900.0f);
        const float col[2] = { box.getX() + 260.0f, box.getX() + 700.0f };
        auto setting = [&] (const char* param, const juce::String& caption, float x, float lcdTop, int width) {
            selector (g, param, caption, { std::round (x - float (width + 67) * 0.5f), lcdTop }, width, 48.0f / u);
        };
        setting (id::quality, "QUALITY", col[0], 640.0f, 250);
        setting (id::drift, "ANALOG DRIFT", col[1], 640.0f, 130);
        setting (id::unitSeed, "UNIT", col[0], 885.0f, 150);
        setting (id::bendRange, "BEND RANGE", col[1], 885.0f, 110);
        // FEEDBACK LOW-PASS on its own row, centred in the box.
        const float fbX = box.getCentreX();
        text ("FEEDBACK LOW-PASS", fbX, 1084.0f, 48.0f, colours::stripLabel, false, 520.0f);
        rocker (id::fbLowPass, { fbX, 1166.0f }, "Blue", true);
        text ("OFF", fbX - 125.0f, 1166.0f, 40.0f, colours::legendDim, false, 120.0f);
        text ("ON", fbX + 120.0f, 1166.0f, 40.0f, colours::legendDim, false, 120.0f);
        g.setColour (neutral);
        g.drawLine (box.getX() + 60.0f, 1408.0f, box.getRight() - 60.0f, 1408.0f, 3.0f);
        text ("SAVED WITH THE SONG, NOT WITH PATCHES", box.getCentreX(), 1467.0f, 38.0f, colours::legendDim, false, 880.0f);

        // Signal path (right): one box per stage, the CV inputs on the stage they modulate.
        const float stageX0 = 1160.0f, stagePitch = 428.0f, stageW = 356.0f, top = 349.0f, bottom = 1025.0f;
        text ("SIGNAL PATH", stageX0 + 4.0f, 301.0f, 36.0f, colours::legendDim, true, 400.0f);
        auto stage = [&] (int i) { return juce::Rectangle<float> (stageX0 + float (i) * stagePitch, top, stageW, bottom - top); };
        const char* stageName[6] = { "KEYBOARD", "OSC", "MIXER", "FILTER", "VCA", "OUTPUT" };
        for (int i = 0; i < 6; ++i)
        {
            const auto r = stage (i);
            frame (r, i == 2 || i == 5 ? audio : cvIn);
            text (stageName[i], r.getCentreX(), top + 69.0f, 52.0f, colours::legend, false, stageW - 30.0f);
            if (i < 5)
            {
                const float y = (top + bottom) * 0.5f;
                arrow ({ r.getRight() + 12.0f, y }, { stage (i + 1).getX() - 12.0f, y }, i == 0, colours::legend.withAlpha (0.8f));
            }
        }
        {
            // KEYBOARD: gate and note, the modulation wheel CV with its trim.
            const float cx = stage (0).getCentreX();
            text ("GATE", cx - 72.0f, top + 150.0f, 46.0f, colours::legend, false, 140.0f);
            text ("NOTE", cx + 72.0f, top + 150.0f, 46.0f, colours::legend, false, 140.0f);
            cvJack ("cv_in_gate", { cx - 72.0f, top + 243.0f }, "cv_input_socket", "/cv_inputs/gate");
            cvJack ("cv_in_note", { cx + 72.0f, top + 243.0f }, "cv_input_socket", "/cv_inputs/note");
            text ("MOD", cx, top + 347.0f, 46.0f, colours::legend, false, 200.0f);
            cvJack ("cv_in_mod", { cx - 62.0f, top + 440.0f }, "cv_input_socket", "/cv_inputs/mod");
            trim ("mod", { cx + 66.0f, top + 440.0f });
        }
        const std::pair<int, const char*> modulated[3] = { { 1, "pitch" }, { 3, "cutoff" }, { 4, "volume" } };
        const char* modulatedLegend[3] = { "PITCH", "CUTOFF", "VOLUME" };
        for (int k = 0; k < 3; ++k)
        {
            const auto [i, name] = modulated[k];
            const float cx = stage (i).getCentreX();
            text (modulatedLegend[k], cx, top + 150.0f, 46.0f, colours::legend, false, stageW - 30.0f);
            cvJack (juce::String ("cv_in_") + name, { cx, top + 243.0f }, "cv_input_socket", juce::String ("/cv_inputs/") + name);
            trim (name, { cx, top + 353.0f });
            text ("AMOUNT", cx, top + 443.0f, 40.0f, colours::legendDim, false, stageW - 30.0f);
        }
        {
            const float cx = stage (2).getCentreX();
            badge ("AUDIO IN", cx, top + 146.0f, audio);
            text ("EXT IN", cx, top + 222.0f, 46.0f, colours::legend, false, stageW - 30.0f);
            audioJack ("jack_ext", { cx, top + 315.0f }, "audio_input_socket", "/audio_inputs/ext");
            text ("MONO", cx, top + 410.0f, 40.0f, colours::legendDim, false, stageW - 30.0f);
        }
        {
            const float cx = stage (5).getCentreX();
            badge ("AUDIO OUT", cx, top + 146.0f, audio);
            text ("L", cx - 72.0f, top + 224.0f, 46.0f, colours::legend, false, 80.0f);
            text ("R", cx + 72.0f, top + 224.0f, 46.0f, colours::legend, false, 80.0f);
            audioJack ("jack_left", { cx - 72.0f, top + 318.0f }, "audio_output_socket", "/audio_outputs/left");
            audioJack ("jack_right", { cx + 72.0f, top + 318.0f }, "audio_output_socket", "/audio_outputs/right");
            text ("SAME MONO\nSIGNAL ON BOTH", cx, top + 435.0f, 38.0f, colours::legendDim, false, stageW - 20.0f, 2);
        }

        // CV OUT, fed by the keyboard (dotted link), for other devices.
        const float lowTop = 1121.0f, lowBottom = 1545.0f;
        {
            const juce::Rectangle<float> r { stage (0).getX(), lowTop, stage (1).getRight() - stage (0).getX(), lowBottom - lowTop };
            g.setColour (cvOut.withAlpha (0.8f));
            const float dots[] = { 8.0f, 9.0f };
            g.drawDashedLine ({ stage (0).getCentreX(), bottom + 6.0f, stage (0).getCentreX(), lowTop - 6.0f }, dots, 2, 4.0f);
            frame (r, cvOut);
            text ("CV OUT", r.getX() + 50.0f, lowTop + 70.0f, 52.0f, colours::legend, true, 300.0f);
            badge ("TO OTHER DEVICES", r.getRight() - 50.0f, lowTop + 70.0f, cvOut, true);
            const float gx = r.getCentreX() - 117.0f, nx = r.getCentreX() + 117.0f;
            text ("GATE", gx, lowTop + 150.0f, 46.0f, colours::legend, false, 160.0f);
            text ("NOTE", nx, lowTop + 150.0f, 46.0f, colours::legend, false, 160.0f);
            cvJack ("cv_out_gate", { gx, lowTop + 243.0f }, "cv_output_socket", "/cv_outputs/gate");
            cvJack ("cv_out_note", { nx, lowTop + 243.0f }, "cv_output_socket", "/cv_outputs/note");
        }

        // How to read the colours and the arrows.
        {
            const juce::Rectangle<float> r { stage (2).getX(), lowTop, 3120.0f - stage (2).getX(), lowBottom - lowTop };
            frame (r, neutral, 4.0f);
            const float x0 = r.getX() + 50.0f;
            text ("HOW TO READ", x0, lowTop + 70.0f, 48.0f, colours::legend, true, 500.0f);
            const std::tuple<float, juce::Colour, const char*> keys[3] = {
                { 0.0f, cvIn, "CV IN" }, { 225.0f, cvOut, "CV OUT" }, { 475.0f, audio, "AUDIO IN / OUT" } };
            for (const auto& [dx, c, name] : keys)
            {
                g.setColour (c);
                g.drawRoundedRectangle ({ x0 + dx, lowTop + 129.0f, 66.0f, 42.0f }, 6.0f, 4.0f);
                text (name, x0 + dx + 88.0f, lowTop + 150.0f, 40.0f, colours::legend, true, 400.0f);
            }
            const float ay = lowTop + 228.0f;
            arrow ({ x0, ay }, { x0 + 70.0f, ay }, false, colours::legend.withAlpha (0.8f), 4.0f);
            text ("AUDIO PATH", x0 + 100.0f, ay, 38.0f, colours::legendDim, true, 300.0f);
            arrow ({ x0 + 350.0f, ay }, { x0 + 420.0f, ay }, true, colours::legend.withAlpha (0.8f), 4.0f);
            text ("CONTROL PATH", x0 + 450.0f, ay, 38.0f, colours::legendDim, true, 350.0f);
            text ("CV INPUTS SIT ON THE STAGE THEY MODULATE.", x0, lowTop + 305.0f, 36.0f, colours::legendDim, true, 960.0f);
            text ("KNOB = CV AMOUNT.", x0, lowTop + 355.0f, 36.0f, colours::legendDim, true, 960.0f);
        }

        // Power cord (Reason's Powercord_14, cut by build_gui.py), bottom right:
        // cut against the right cheek, the cord leaves the device behind it.
        reasonPart ("powercord", "PowercordOut", 1, { float (W) - cheek - 545.0f, 1150.0f }, "static_decoration");

        makePreview (bg);
        images["Back"] = bg;
    }

    void foldedFront()
    {
        panel = "folded_front";
        auto bg = background (FOLDED_H, float (FOLDED_H));
        juce::Graphics g (bg);
        reasonPart ("tape", "TapeHorz", 1, { 130.0f, 42.0f }, "device_name");
        lamp ("lamp_noteOn", "/custom_properties/noteOn", { 640.0f, 75.0f }, 22.0f, Lamp::green, "Green", 2);
        reasonPart ("browse", "PatchBrowseGroup", 1, { 760.0f, 20.0f }, "patch_browse_group");
        addNode ("patch_name", lcdImage ({ 980, 110 }), 1, { 1080.0f, 20.0f });
        addWidget ("patch_name", "patch_name", {}, { { "fg_color", juce::Array<juce::var> { 240, 165, 54 } },
                                                     { "loader_alt_color", juce::Array<juce::var> { 150, 120, 70 } },
                                                     { "center", true }, { "text_style", "Bold LCD font" } });
        namePlate (g, { 3420.0f, 75.0f }, S * 0.95f);
        selector (g, id::voiceMode, "VOICES", { 2455.0f, 20.0f }, 260, 11.0f, true, 110);
        selector (g, id::voices, "POLY", { 2965.0f, 20.0f }, 140, 11.0f, true, 110);
        images["FoldedFront"] = bg;
    }

    void foldedBack()
    {
        panel = "folded_back";
        auto bg = background (FOLDED_H, float (FOLDED_H));
        juce::Graphics g (bg);
        recess (g, { faceLeft, 12.0f, faceRight - faceLeft, float (FOLDED_H) - 24.0f });
        reasonPart ("tape", "TapeHorz", 1, { 130.0f, 42.0f }, "device_name");
        images["FoldedBack"] = bg;
    }

    // ------------------------------------------------------------ output
    bool write()
    {
        bool ok = true;
        juce::PNGImageFormat png;
        // Only the backdrops and the images nodes use: the .u45 archive takes
        // every PNG in GUI2D. (A tall selector draws its LCD into the panel.)
        std::set<juce::String> used { "Front", "Back", "FoldedFront", "FoldedBack" };
        for (const auto& n : nodes)
            used.insert (n.image);
        for (const auto& [name, img] : images)
        {
            const auto f = out.getChildFile (name + ".png");
            if (used.count (name) == 0)
            {
                f.deleteFile();
                continue;
            }
            f.deleteFile();
            juce::FileOutputStream s (f);
            ok = ok && s.openedOk() && png.writeImageToStream (img, s);
        }
        // Previews go to build/re-preview (ignored), not GUI2D: the .u45
        // archive takes every PNG in GUI2D.
        const auto previewDir = out.getParentDirectory().getSiblingFile ("build").getChildFile ("re-preview");
        previewDir.createDirectory();
        for (const auto& [name, img] : previews)
        {
            const auto f = previewDir.getChildFile ("preview_" + name + ".png");
            f.deleteFile();
            juce::FileOutputStream s (f);
            png.writeImageToStream (img, s);
        }

        auto* root = new juce::DynamicObject();
        root->setProperty ("generator", "tools/re_art/ReArt.cpp");
        const std::pair<const char*, const char*> backdrops[] = {
            { "front", "Front" }, { "back", "Back" }, { "folded_front", "FoldedFront" }, { "folded_back", "FoldedBack" } };
        for (const auto& [name, backdrop] : backdrops)
        {
            auto* p = new juce::DynamicObject();
            p->setProperty ("backdrop", backdrop);
            juce::Array<juce::var> ns, ws;
            for (const auto& n : nodes)
                if (n.panel == name)
                {
                    auto* o = new juce::DynamicObject();
                    o->setProperty ("node", n.node);
                    o->setProperty ("image", n.image);
                    o->setProperty ("frames", n.frames);
                    o->setProperty ("x", n.x);
                    o->setProperty ("y", n.y);
                    ns.add (juce::var (o));
                }
            for (const auto& w : widgets)
                if (w.panel == name)
                    ws.add (w.json);
            p->setProperty ("nodes", ns);
            p->setProperty ("widgets", ws);
            root->setProperty (name, juce::var (p));
        }
        const auto json = juce::JSON::toString (juce::var (root), juce::JSON::FormatOptions{}.withSpacing (juce::JSON::Spacing::multiLine));
        ok = ok && out.getChildFile ("layout.json").replaceWithText (json.replace ("\r\n", "\n") + "\n", false, false, "\n");
        std::printf ("%s %d images and layout.json in %s\n", ok ? "wrote" : "FAILED writing", int (images.size()),
                     out.getFullPathName().toRawUTF8());
        return ok;
    }
};
} // namespace

int main (int argc, char** argv)
{
    juce::ScopedJuceInitialiser_GUI init;
    if (argc < 2)
    {
        std::fprintf (stderr, "usage: %s <re/GUI2D directory>\n", argv[0]);
        return 2;
    }
    const auto dir = juce::File::getCurrentWorkingDirectory().getChildFile (argv[1]);
    if (! dir.isDirectory())
    {
        std::fprintf (stderr, "not a directory: %s\n", dir.getFullPathName().toRawUTF8());
        return 2;
    }
    Art art (dir);
    art.front();
    art.back();
    art.foldedFront();
    art.foldedBack();
    return art.write() ? 0 : 1;
}
