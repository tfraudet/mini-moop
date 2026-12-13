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

// Renders one note of a patch to a mono WAV, without a host (hardware
// comparison, tools/compare).
//
// Usage: MiniMoopRender <patch.json> <out.wav> [options]
//   patch.json   { "note": 57, "values": { "osc1Wave": 2, "cutoff": 10, ... } }
//                `values` uses the preset keys and units (presets/Factory.json);
//                every other sound parameter is at its default, as in the
//                plug-in's parameter layout (not the Init program).
//   --note N         MIDI note (overrides the patch's, default 57)
//   --set key=value  overrides one value (repeatable)
//   --rate Hz        sample rate (default 48000)
//   --seconds s      length of the file (default 3)
//   --hold s         note-off after s seconds (default: held to the end)
//   --quality q      0 = 2x, 1 = 4x, 2 = 8x oversampling (default 2)
//   --drift d        analog drift 0..3 (default 0: deterministic)
//   --unit u         `nominal` (default) or a unit number 1..999
//
// The nominal unit has every part at its rated value and every trim set
// exactly: the comparison then judges the model, not one unit's tolerances.
// A unit number renders that drawn unit, as the plug-in's Unit setting does.

#include "../../src/PluginProcessor.h"

#include <juce_audio_formats/juce_audio_formats.h>

namespace
{
int fail (const juce::String& message)
{
    std::fprintf (stderr, "MiniMoopRender: %s\n", message.toRawUTF8());
    return 1;
}

/** Sets every sound parameter to its default, then to `values`; returns the
    keys that are not parameters. */
juce::StringArray applyValues (MiniMoopProcessor& proc, const juce::NamedValueSet& values)
{
    juce::StringArray unknown;
    for (const auto& v : values)
        unknown.add (v.name.toString());

    for (auto* p : proc.getParameters())
    {
        auto* rp = dynamic_cast<juce::RangedAudioParameter*> (p);
        if (rp == nullptr) continue;
        const auto pid = rp->getParameterID();
        float value = rp->convertFrom0to1 (rp->getDefaultValue());
        if (const auto* v = values.getVarPointer (pid))
        {
            value = float (static_cast<double> (*v));
            unknown.removeString (pid);
        }
        rp->setValueNotifyingHost (rp->convertTo0to1 (value));
    }
    return unknown;
}

void setParam (MiniMoopProcessor& proc, const char* pid, float value)
{
    if (auto* rp = proc.state.getParameter (pid))
        rp->setValueNotifyingHost (rp->convertTo0to1 (value));
}
} // namespace

int main (int argc, char** argv)
{
    juce::ScopedJuceInitialiser_GUI init;
    if (argc < 3)
        return fail ("usage: MiniMoopRender <patch.json> <out.wav> [--note N] [--set key=value]... "
                     "[--rate Hz] [--seconds s] [--hold s] [--quality 0|1|2] [--drift d]");

    const auto cwd = juce::File::getCurrentWorkingDirectory();
    const auto patchFile = cwd.getChildFile (argv[1]);
    const auto outFile = cwd.getChildFile (argv[2]);

    const auto patch = juce::JSON::parse (patchFile);
    if (! patch.isObject())
        return fail ("cannot read " + patchFile.getFullPathName());

    juce::NamedValueSet values;
    if (auto* obj = patch["values"].getDynamicObject())
        values = obj->getProperties();
    int note = patch.hasProperty ("note") ? int (patch["note"]) : 57;
    double rate = 48000.0, seconds = 3.0, hold = -1.0, drift = 0.0;
    int quality = 2, unit = 0; // 0: the nominal unit

    for (int i = 3; i < argc; ++i)
    {
        const juce::String arg (argv[i]);
        if (i + 1 >= argc)
            return fail ("missing value after " + arg);
        const juce::String val (argv[++i]);
        if (arg == "--note") note = val.getIntValue();
        else if (arg == "--rate") rate = val.getDoubleValue();
        else if (arg == "--seconds") seconds = val.getDoubleValue();
        else if (arg == "--hold") hold = val.getDoubleValue();
        else if (arg == "--quality") quality = juce::jlimit (0, 2, val.getIntValue());
        else if (arg == "--drift") drift = val.getDoubleValue();
        else if (arg == "--unit") unit = val == "nominal" ? 0 : val.getIntValue();
        else if (arg == "--set" && val.containsChar ('='))
            values.set (juce::Identifier (val.upToFirstOccurrenceOf ("=", false, false).trim()),
                        val.fromFirstOccurrenceOf ("=", false, false).trim().getDoubleValue());
        else
            return fail ("unknown option " + arg + " " + val);
    }
    if (rate < 8000.0 || seconds <= 0.0 || ! juce::isPositiveAndBelow (note, 128) || unit < 0 || unit > 999)
        return fail ("bad --rate, --seconds, --note or --unit");

    MiniMoopProcessor proc;
    const auto unknown = applyValues (proc, values);
    if (! unknown.isEmpty())
        return fail ("not a parameter: " + unknown.joinIntoString (", "));
    setParam (proc, mm::params::id::quality, float (quality));
    setParam (proc, mm::params::id::drift, float (drift));
    setParam (proc, mm::params::id::voiceMode, 0.0f);
    if (unit > 0)
        setParam (proc, mm::params::id::unitSeed, float (unit));
    proc.setNominalUnit (unit == 0); // builds the unit now (the plug-in does it asynchronously)

    constexpr int block = 512;
    proc.setPlayConfigDetails (0, 2, rate, block);
    proc.prepareToPlay (rate, block); // reads the oversampling factor just set

    const int total = int (std::lround (seconds * rate));
    const int offAt = hold >= 0.0 ? int (std::lround (hold * rate)) : -1;
    juce::AudioBuffer<float> out (1, total);
    juce::AudioBuffer<float> buf (2, block);
    juce::MidiBuffer midi;

    for (int pos = 0; pos < total; pos += block)
    {
        const int n = std::min (block, total - pos);
        buf.setSize (2, n, false, false, true);
        buf.clear();
        midi.clear();
        if (pos == 0)
            midi.addEvent (juce::MidiMessage::noteOn (1, note, 1.0f), 0);
        if (offAt >= pos && offAt < pos + n)
            midi.addEvent (juce::MidiMessage::noteOff (1, note), offAt - pos);
        proc.processBlock (buf, midi);
        out.copyFrom (0, pos, buf, 0, 0, n);
    }

    for (int i = 0; i < total; ++i)
        if (! std::isfinite (out.getSample (0, i)))
            return fail ("non-finite output");

    outFile.deleteFile();
    juce::WavAudioFormat wav;
    std::unique_ptr<juce::OutputStream> stream (outFile.createOutputStream());
    if (stream == nullptr)
        return fail ("cannot write " + outFile.getFullPathName());
    const auto options = juce::AudioFormatWriterOptions()
                             .withSampleRate (rate)
                             .withNumChannels (1)
                             .withBitsPerSample (32)
                             .withSampleFormat (juce::AudioFormatWriterOptions::SampleFormat::floatingPoint);
    auto writer = wav.createWriterFor (stream, options);
    if (writer == nullptr || ! writer->writeFromAudioSampleBuffer (out, 0, total))
        return fail ("cannot write " + outFile.getFullPathName());
    writer.reset();

    std::printf ("wrote %s (note %d, %.0f Hz, %.2f s, peak %.4f)\n", outFile.getFullPathName().toRawUTF8(),
                 note, rate, seconds, double (out.getMagnitude (0, 0, total)));
    return 0;
}
