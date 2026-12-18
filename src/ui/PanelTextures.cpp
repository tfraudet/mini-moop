// Mini Moop - circuit-simulation synthesizer
// Copyright (c) 2026 Thierry Fraudet
//
// SPDX-License-Identifier: MIT
// See the LICENSE file at the root of this repository.

#include "PanelTextures.h"

#include "MiniMoopAssets.h"

#include <vector>

namespace mm::ui
{

/** Turns a texture photo into a seamlessly tiling image:
    1. flattens the photo's large-scale lighting (subtracts a heavily blurred copy),
    2. cross-fades an overlap band of each edge into the opposite edge, so the
       tile's right/bottom border continues exactly into its left/top border. */
juce::Image makeSeamlessTile (const juce::Image& photo)
{
    const int w = photo.getWidth(), h = photo.getHeight();
    auto rgb = photo.convertedToFormat (juce::Image::RGB);

    // low-frequency lighting map: shrink to a few pixels, then stretch back smoothly
    juce::Image small (juce::Image::RGB, 24, 16, false), lighting (juce::Image::RGB, w, h, false);
    {
        juce::Graphics gs (small);
        gs.setImageResamplingQuality (juce::Graphics::highResamplingQuality);
        gs.drawImage (rgb, 0, 0, 24, 16, 0, 0, w, h);
        juce::Graphics gl (lighting);
        gl.setImageResamplingQuality (juce::Graphics::highResamplingQuality);
        gl.drawImage (small, 0, 0, w, h, 0, 0, 24, 16);
    }

    std::vector<float> flat (size_t (w * h * 3));
    {
        const juce::Image::BitmapData src (rgb, juce::Image::BitmapData::readOnly);
        const juce::Image::BitmapData low (lighting, juce::Image::BitmapData::readOnly);
        double mean[3] {};
        for (int y = 0; y < h; ++y)
            for (int x = 0; x < w; ++x)
            {
                const auto c = src.getPixelColour (x, y), l = low.getPixelColour (x, y);
                float* f = &flat[size_t ((y * w + x) * 3)];
                f[0] = float (c.getRed() - l.getRed());
                f[1] = float (c.getGreen() - l.getGreen());
                f[2] = float (c.getBlue() - l.getBlue());
                mean[0] += l.getRed(); mean[1] += l.getGreen(); mean[2] += l.getBlue();
            }
        for (size_t i = 0; i < flat.size(); ++i)
            flat[i] += float (mean[i % 3] / double (w * h));
    }

    // Edge cross-fade. Tile size (w - ox) x (h - oy); for the first `o` pixels the
    // tile blends from the pixels just past its far edge (t = 0) to its own (t = 1),
    // so the wrap-around neighbour of the last pixel is its true neighbour in the photo.
    const int ox = w / 6, oy = h / 6;
    const int tw = w - ox, th = h - oy;
    auto at = [&] (int x, int y, int k) { return flat[size_t ((y * w + x) * 3 + k)]; };
    auto blendX = [&] (int x, int y, int k) {
        if (x >= ox) return at (x, y, k);
        const float t = (float (x) + 0.5f) / float (ox);
        return t * at (x, y, k) + (1.0f - t) * at (x + tw, y, k);
    };

    juce::Image tile (juce::Image::RGB, tw, th, false);
    juce::Image::BitmapData out (tile, juce::Image::BitmapData::writeOnly);
    for (int y = 0; y < th; ++y)
        for (int x = 0; x < tw; ++x)
        {
            float v[3];
            for (int k = 0; k < 3; ++k)
            {
                if (y >= oy)
                    v[k] = blendX (x, y, k);
                else
                {
                    const float t = (float (y) + 0.5f) / float (oy);
                    v[k] = t * blendX (x, y, k) + (1.0f - t) * blendX (x, y + th, k);
                }
            }
            auto c8 = [] (float f) { return (juce::uint8) juce::jlimit (0.0f, 255.0f, f); };
            out.setPixelColour (x, y, juce::Colour (c8 (v[0]), c8 (v[1]), c8 (v[2])));
        }
    return tile;
}

/** Classic theme covering: the leather tile desaturated and lifted to a dark
    grey, its grain softened. */
juce::Image makeClassicCovering (const juce::Image& tile)
{
    auto out = tile.createCopy();
    juce::Image::BitmapData px (out, juce::Image::BitmapData::readWrite);
    double sum = 0.0;
    for (int y = 0; y < px.height; ++y)
        for (int x = 0; x < px.width; ++x)
            sum += px.getPixelColour (x, y).getPerceivedBrightness();
    const float mean = float (sum / double (px.width * px.height));
    constexpr float target = 0.12f, grain = 0.45f; // mean grey level, grain contrast
    for (int y = 0; y < px.height; ++y)
        for (int x = 0; x < px.width; ++x)
        {
            const float v = juce::jlimit (0.0f, 1.0f, target + (px.getPixelColour (x, y).getPerceivedBrightness() - mean) * grain);
            px.setPixelColour (x, y, juce::Colour::fromFloatRGBA (v, v, v * 0.98f, 1.0f));
        }
    return out;
}

juce::Image makeLeatherTile()
{
    const auto src = juce::ImageCache::getFromMemory (MiniMoopAssets::leather_jpg, MiniMoopAssets::leather_jpgSize);
    if (! src.isValid())
        return {};
    auto leather = src.createCopy();
    {
        juce::Graphics tg (leather);
        const float sx = float (src.getWidth()) / 1920.0f, sy = float (src.getHeight()) / 1282.0f;
        const int px = int (1062.0f * sx), py = int (732.0f * sy), pw = int (30.0f * sx), ph = int (30.0f * sy);
        tg.drawImage (src, px, py, pw, ph, px - int (70.0f * sx), py, pw, ph);
    }
    return makeSeamlessTile (leather);
}

} // namespace mm::ui
