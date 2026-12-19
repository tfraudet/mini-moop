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

ReDevice::ReDevice (double rate, int unitSeed, int q)
{
    engine.build (uint64_t (std::clamp (unitSeed, 1, 999)));
    sampleRate = rate;
    qualityStep = std::clamp (q, 0, 2);
    engine.prepare (sampleRate, batch, oversamplingFor (sampleRate, qualityStep));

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
    gateIn = JBox_GetMotherboardObjectRef ("/cv_inputs/gate");
    noteIn = JBox_GetMotherboardObjectRef ("/cv_inputs/note");
    gateOut = JBox_GetMotherboardObjectRef ("/cv_outputs/gate");
    noteOut = JBox_GetMotherboardObjectRef ("/cv_outputs/note");
    const char* paramCvName[paramCvCount] = { "/cv_inputs/pitch", "/cv_inputs/mod", "/cv_inputs/cutoff", "/cv_inputs/volume" };
    for (int i = 0; i < paramCvCount; ++i)
        paramCvIn[i] = JBox_GetMotherboardObjectRef (paramCvName[i]);
    // No MOM reads here: Jukebox forbids them in CreateNativeObject. The
    // reset counter is first read in the first batch.
}

void ReDevice::configure (double rate, int q) noexcept
{
    sampleRate = rate;
    qualityStep = q;
    engine.allNotesOff();
    engine.prepare (sampleRate, batch, oversamplingFor (sampleRate, qualityStep));
    for (bool& h : held) h = false;
    heldNotes = 0;
    cvNote = -1;
    lastGateCv = 0;
}

void ReDevice::readProperties() noexcept
{
    TJBox_Float64 v[propCount];
    for (int i = 0; i < propCount; ++i)
        v[i] = JBox_GetNumber (JBox_LoadMOMProperty (props[i]));
    auto on = [&v] (Prop p) { return v[p] >= 0.5; };
    auto step = [&v] (Prop p) { return int (std::lround (v[p])); };

    if (const int q = std::clamp (step (Prop::quality), 0, 2); q != qualityStep)
        configure (sampleRate, q);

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
    applyPanel();
}

void ReDevice::applyPanel() noexcept
{
    // The parameter CVs (-1..1, after the trim knobs) add to the panel's value.
    auto p = panel;
    p.pitchWheel = std::clamp (p.pitchWheel + paramCv[0], -1.0, 1.0);
    p.modWheel = std::clamp (p.modWheel + paramCv[1], 0.0, 1.0);
    p.cutoff = std::clamp (p.cutoff + paramCv[2], 0.0, 1.0);
    p.volume = std::clamp (p.volume + paramCv[3], 0.0, 1.0);
    engine.setPanel (p);
}

namespace
{
/** A note or gate CV (0..1 in 1/127 steps) as 0..127. */
int cvTo127 (double v, double bias = 0.0) noexcept
{
    return std::clamp (int (v * 127.0 + bias), 0, 127);
}
} // namespace

void ReDevice::readCv() noexcept
{
    // Parameter inputs: one value per batch
    bool changed = false;
    for (int i = 0; i < paramCvCount; ++i)
    {
        double v = 0.0;
        if (JBox_GetBoolean (JBox_LoadMOMPropertyByTag (paramCvIn[i], kJBox_CVInputConnected)))
            v = std::clamp (JBox_LoadMOMPropertyAsNumber (paramCvIn[i], kJBox_CVInputValue), -1.0, 1.0);
        if (v != paramCv[i])
        {
            paramCv[i] = v;
            changed = true;
        }
    }
    if (changed)
        applyPanel();

    // Gate and note: a rising gate plays the note, a falling one releases it,
    // and a new note under an open gate retriggers (Reason's rule).
    int gate = 0, note = lastNoteCv;
    if (JBox_GetBoolean (JBox_LoadMOMPropertyByTag (gateIn, kJBox_CVInputConnected)))
    {
        gate = cvTo127 (JBox_GetNumber (JBox_LoadMOMPropertyByTag (gateIn, kJBox_CVInputValue)));
        note = cvTo127 (JBox_GetNumber (JBox_LoadMOMPropertyByTag (noteIn, kJBox_CVInputValue)), 0.1);
    }
    if (gate > 0 && (lastGateCv == 0 || note != cvNote))
    {
        if (cvNote >= 0)
            noteOff (cvNote);
        cvNote = note;
        noteOn (note, gate);
    }
    else if (gate == 0 && cvNote >= 0)
    {
        noteOff (cvNote);
        cvNote = -1;
    }
    lastGateCv = gate;
    lastNoteCv = note;
}

void ReDevice::writeCv() noexcept
{
    // The last note played (MIDI or CV), and its velocity while a note is held
    const double gate = (heldNotes > 0 || cvNote >= 0) ? double (lastVelocity) / 127.0 : 0.0;
    const double note = double (lastNote) / 127.0;
    if (gate != gateOutValue)
    {
        gateOutValue = gate;
        JBox_StoreMOMPropertyAsNumber (gateOut, kJBox_CVOutputValue, gate);
    }
    if (note != noteOutValue)
    {
        noteOutValue = note;
        JBox_StoreMOMPropertyAsNumber (noteOut, kJBox_CVOutputValue, note);
    }
}

void ReDevice::noteOn (int note, int velocity) noexcept
{
    engine.noteOn (note, float (velocity) / 127.0f);
    lastNote = note;
    lastVelocity = velocity;
}

void ReDevice::noteOff (int note) noexcept
{
    // A note held by MIDI and the gate CV is released when both let go.
    const bool byMidi = held[note], byCv = note == cvNote;
    if (! (byMidi && byCv))
        engine.noteOff (note);
}

void ReDevice::handleNote (const TJBox_PropertyDiff& d) noexcept
{
    const int note = int (d.fPropertyTag);
    if (note < 0 || note > 127)
        return;
    const double velocity = JBox_GetNumber (d.fCurrentValue); // 0 = released, 1..127
    if (velocity > 0.0)
    {
        noteOn (note, std::clamp (int (velocity), 1, 127));
        if (! held[note]) { held[note] = true; ++heldNotes; }
    }
    else
    {
        noteOff (note);
        if (held[note]) { held[note] = false; --heldNotes; }
    }
}

void ReDevice::updateLamps() noexcept
{
    const bool lamp = heldNotes > 0 || cvNote >= 0;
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
        cvNote = -1;
        lastGateCv = 0;
    }

    if (const double rate = JBox_LoadMOMPropertyAsNumber (environment, kJBox_EnvironmentSystemSampleRate);
        rate > 0.0 && rate != sampleRate)
        configure (rate, qualityStep);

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
    readCv();
    writeCv();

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
