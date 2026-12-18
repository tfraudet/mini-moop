// Mini Moop - circuit-simulation synthesizer
// Copyright (c) 2026 Thierry Fraudet
//
// SPDX-License-Identifier: MIT
// See the LICENSE file at the root of this repository.

#include "ReDevice.h"

#include "circuit/blocks/FrontPanel.h"

#include <algorithm>
#include <cmath>

namespace mmre
{

namespace
{
/** The plug-in's TUNE knob span: semitones over the knob's travel on a
    nominal unit (see src/Parameters.cpp). */
double tuneSemitoneToKnob (double semitones) noexcept
{
    return semitones / (12.0 * (mm::FrontPanel::tuneOctaves (1.0) - mm::FrontPanel::tuneOctaves (0.0)));
}
} // namespace

int ReDevice::oversamplingFor (double sampleRate, int quality) noexcept
{
    const int q = std::clamp (quality, 0, 2);
    return mm::SynthEngine::oversamplingForRate (sampleRate, 88200.0 * double (1 << q));
}

ReDevice::ReDevice (double sampleRate, int unitSeed, int quality)
{
    engine.build (uint64_t (std::clamp (unitSeed, 1, 999)));
    engine.prepare (sampleRate, batch, oversamplingFor (sampleRate, quality));

    customProps = JBox_GetMotherboardObjectRef ("/custom_properties");
    noteStates = JBox_GetMotherboardObjectRef ("/note_states");
    environment = JBox_GetMotherboardObjectRef ("/environment");
    transport = JBox_GetMotherboardObjectRef ("/transport");
    outLeft = JBox_GetMotherboardObjectRef ("/audio_outputs/left");
    outRight = JBox_GetMotherboardObjectRef ("/audio_outputs/right");
    extIn = JBox_GetMotherboardObjectRef ("/audio_inputs/ext");
    for (int i = 0; i < propCount; ++i)
        props[i] = JBox_MakePropertyRef (customProps, propNames[i]);
    pitchBendRef = JBox_MakePropertyRef (customProps, "pitchBend");
    modWheelRef = JBox_MakePropertyRef (customProps, "modWheel");
    sustainRef = JBox_MakePropertyRef (customProps, "sustain");
    noteOnRef = JBox_MakePropertyRef (customProps, "noteOn");
    overloadRef = JBox_MakePropertyRef (customProps, "overload");
    // No MOM reads here: Jukebox forbids them in CreateNativeObject. The
    // reset counter is first read in the first batch.
}

void ReDevice::readProperties() noexcept
{
    TJBox_Float64 v[propCount];
    for (int i = 0; i < propCount; ++i)
        v[i] = JBox_GetNumber (JBox_LoadMOMProperty (props[i]));
    auto on = [&v] (Prop p) { return v[p] >= 0.5; };
    auto step = [&v] (Prop p) { return int (std::lround (v[p])); };

    // TUNE (-2.5..+2.5 semitones) plus Reason's master tune (cents)
    panel.tune = 0.5 + tuneSemitoneToKnob ((v[tune] - 0.5) * 5.0 + masterTuneCents / 100.0);
    panel.glide = v[glide];
    panel.modMix = v[modMix];
    panel.oscModulation = on (oscMod);
    panel.filterModulation = on (filterMod);
    panel.osc3Control = on (osc3Control);

    const Prop range[3] = { osc1Range, osc2Range, osc3Range };
    const Prop wave[3] = { osc1Wave, osc2Wave, osc3Wave };
    const Prop vol[3] = { osc1Vol, osc2Vol, osc3Vol };
    const Prop oscOn[3] = { osc1On, osc2On, osc3On };
    for (int i = 0; i < 3; ++i)
    {
        auto& o = panel.osc[size_t (i)];
        o.range = mm::Range (std::clamp (step (range[i]), 0, 5));
        o.wave = mm::Waveform (std::clamp (step (wave[i]), 0, 5));
        o.volume = v[vol[i]];
        o.on = on (oscOn[i]);
    }
    // FREQUENCY: the property's 0..1 is the knob's travel (-7..+7 marks)
    panel.osc[0].frequency = 0.5;
    panel.osc[1].frequency = v[osc2Freq];
    panel.osc[2].frequency = v[osc3Freq];

    panel.extVolume = v[extVol];
    panel.extOn = on (extOn);
    panel.noiseVolume = v[noiseVol];
    panel.noiseOn = on (noiseOn);
    panel.noisePink = on (noiseColor);
    panel.cutoff = v[cutoff];
    panel.emphasis = v[emphasis];
    panel.contourAmount = v[contourAmt];
    panel.kbd1 = on (kbd1);
    panel.kbd2 = on (kbd2);
    panel.fAttack = v[fAttack];
    panel.fDecay = v[fDecay];
    panel.fSustain = v[fSustain];
    panel.lAttack = v[lAttack];
    panel.lDecay = v[lDecay];
    panel.lSustain = v[lSustain];
    panel.volume = v[volume];
    panel.mainOn = on (mainOn);
    panel.a440 = on (a440);
    panel.glideOn = on (glideOn);
    panel.decayOn = on (decayOn);
    panel.feedbackPatch = on (feedback);
    panel.feedbackLowPass = on (fbLowPass);
    panel.drift = 0.1 * double (step (drift));
    panel.bendRange = double (1 + step (bendRange));
    panel.modAmount = v[modAmount];

    panel.pitchWheel = (JBox_GetNumber (JBox_LoadMOMProperty (pitchBendRef)) - 0.5) * 2.0;
    panel.modWheel = JBox_GetNumber (JBox_LoadMOMProperty (modWheelRef));
    const bool sustain = JBox_GetNumber (JBox_LoadMOMProperty (sustainRef)) >= 0.5;
    if (sustain != sustainDown)
    {
        sustainDown = sustain;
        engine.sustainPedal (sustain);
    }

    engine.setVoiceMode (step (voiceMode) == 1, 2 + step (voices));
    engine.setPanel (panel);
}

void ReDevice::handleNote (const TJBox_PropertyDiff& d) noexcept
{
    const int note = int (d.fPropertyTag);
    if (note < 0 || note > 127)
        return;
    const double velocity = JBox_GetNumber (d.fCurrentValue); // 0 = released, 1..127
    if (velocity > 0.0)
    {
        engine.noteOn (note, float (velocity / 127.0));
        if (! held[note]) { held[note] = true; ++heldNotes; }
    }
    else
    {
        engine.noteOff (note);
        if (held[note]) { held[note] = false; --heldNotes; }
    }
}

void ReDevice::updateLamps() noexcept
{
    const bool lamp = heldNotes > 0;
    if (lamp != noteOnLamp)
    {
        noteOnLamp = lamp;
        JBox_StoreMOMProperty (noteOnRef, JBox_MakeBoolean (lamp));
    }
    // OVERLOAD: the lamp's brightness, sent every 4 batches at most (~6 ms)
    if (--lampCountdown > 0)
        return;
    lampCountdown = 4;
    const int s = std::clamp (int (std::lround (engine.overloadLamp() * 15.0)), 0, 15);
    if (s != overloadStep)
    {
        overloadStep = s;
        JBox_StoreMOMProperty (overloadRef, JBox_MakeNumber (s));
    }
}

void ReDevice::renderBatch (const TJBox_PropertyDiff diffs[], TJBox_UInt32 count)
{
    // Reset Device / transport "reset audio": silence every unit
    const TJBox_Float64 reset = JBox_LoadMOMPropertyAsNumber (transport, kJBox_TransportRequestResetAudio);
    if (firstBatch)
    {
        firstBatch = false;
        lastReset = reset;
    }
    else if (reset != lastReset)
    {
        lastReset = reset;
        engine.allNotesOff();
        for (bool& h : held) h = false;
        heldNotes = 0;
    }

    const double tuneCents = JBox_LoadMOMPropertyAsNumber (environment, kJBox_EnvironmentMasterTune);
    if (tuneCents != masterTuneCents)
    {
        masterTuneCents = tuneCents;
        dirty = true;
    }

    // Properties first, so that a note played with a patch change uses it.
    for (TJBox_UInt32 i = 0; i < count; ++i)
        if (diffs[i].fPropertyRef.fObject == customProps)
            dirty = true;
    if (dirty)
    {
        dirty = false;
        readProperties();
    }
    for (TJBox_UInt32 i = 0; i < count; ++i)
        if (diffs[i].fPropertyRef.fObject == noteStates)
            handleNote (diffs[i]);

    updateLamps();

    // Silence detection: write nothing while the engine is silent (Reason
    // then treats the outputs as silent and can skip what follows).
    if (engine.isSilent())
        return;

    const float* in = nullptr;
    if (JBox_GetBoolean (JBox_LoadMOMPropertyByTag (extIn, kJBox_AudioInputConnected)))
    {
        JBox_GetDSPBufferData (JBox_LoadMOMPropertyByTag (extIn, kJBox_AudioInputBuffer), 0, batch, inBuffer);
        in = inBuffer;
    }
    engine.process (outBuffer, in, batch);
    JBox_SetDSPBufferData (JBox_LoadMOMPropertyByTag (outLeft, kJBox_AudioOutputBuffer), 0, batch, outBuffer);
    JBox_SetDSPBufferData (JBox_LoadMOMPropertyByTag (outRight, kJBox_AudioOutputBuffer), 0, batch, outBuffer);
}

} // namespace mmre
