# Mini Moop - circuit-simulation synthesizer
# Copyright (c) 2026 Thierry Fraudet
#
# SPDX-License-Identifier: MIT
# See the LICENSE file at the root of this repository.

"""Generates the Rack Extension's property-dependent files from one table, so
that the Lua definitions and the C++ code cannot disagree:

  re/motherboard_def.lua           properties, Remote, sockets, routing
  re/Resources/English/texts.lua   every user-visible string
  re/src/ReProperties.h            property ids and names for the C++ side
  re/GUI2D/device_2D.lua           placeholder GUI (Phase 2; replaced in Phase 4)
  re/GUI2D/hdgui_2D.lua

Usage: python3 tools/re/generate.py   (from the repository root or anywhere)
The patches come from the sound bank: tools/re/bank_to_repatch.py.

The property table mirrors src/Parameters.cpp (the plug-in's parameters: same
ids, ranges and defaults).

The property list is frozen: tools/re/property_tags.json records each
property's tag, and this script refuses a table that renames, removes or
renumbers one (songs and patches refer to them). New properties go at the
end of the table; run with --add-tags to record them.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
RE = os.path.join(ROOT, "re")



def _info(key):
    """A string field of re/info.lua (the single source of the id and version)."""
    import re as _re
    with open(os.path.join(RE, "info.lua"), encoding="utf-8") as f:
        m = _re.search(r'^%s\s*=\s*"([^"]*)"' % key, f.read(), _re.M)
    assert m, key
    return m.group(1)


# Bump version_number in re/info.lua (1.0.0d2, d3...) whenever the patches
# change: Recon and Reason index a device's patches once per version.
PRODUCT_ID = _info("product_id")
VERSION = _info("version_number")
DEVICE_NAME = "Mini Moop"

# ---------------------------------------------------------------------------
# Property table
#
# kind:
#   pot      continuous 0..1, shown 0..10 (the panel's scale); default in 0..10
#   bipolar  continuous 0..1, shown -span..+span; default 0 (centre)
#   switch   2 steps, Off/On; default False/True
#   choice   N steps with names; default index
#   int      N steps shown as offset + index * scale; default displayed value
# persistence "song": instrument settings, kept with the song but not stored
# in patches (the plug-in keeps them across programs).

OFF_ON = ["Off", "On"]
RANGES = ["LO", "32'", "16'", "8'", "4'", "2'"]
WAVES12 = ["Triangle", "Shark tooth", "Sawtooth", "Square", "Wide rectangle", "Narrow rectangle"]
WAVES3 = ["Triangle", "Reverse sawtooth", "Sawtooth", "Square", "Wide rectangle", "Narrow rectangle"]


def pot(name, label, short, shortest, default):
    return dict(name=name, kind="pot", label=label, short=short, shortest=shortest, default=default)


def bipolar(name, label, short, shortest, span, unit=""):
    return dict(name=name, kind="bipolar", label=label, short=short, shortest=shortest, span=span, unit=unit)


def switch(name, label, short, shortest, default, options=OFF_ON):
    return dict(name=name, kind="switch", label=label, short=short, shortest=shortest,
                default=1 if default else 0, options=options)


def choice(name, label, short, shortest, options, default):
    return dict(name=name, kind="choice", label=label, short=short, shortest=shortest,
                options=options, default=default)


def integer(name, label, short, shortest, lo, hi, default, scale=1.0, decimals=0):
    steps = int(round((hi - lo) / scale)) + 1
    return dict(name=name, kind="int", label=label, short=short, shortest=shortest, lo=lo, scale=scale,
                steps=steps, default=int(round((default - lo) / scale)), decimals=decimals)


PROPS = [
    # Controllers
    bipolar("tune", "Tune", "Tune", "Tune", 2.5, "st"),
    pot("glide", "Glide", "Glide", "Gld", 0.0),
    pot("modMix", "Modulation Mix", "Mod Mix", "MMix", 0.0),
    switch("oscMod", "Oscillator Modulation", "Osc Mod", "OMod", False),
    switch("filterMod", "Filter Modulation", "Filt Mod", "FMod", False),
    switch("osc3Control", "Osc 3 Control", "Osc3 Ctl", "O3Ct", True),
    # Oscillator bank
    choice("osc1Range", "Osc 1 Range", "O1 Range", "O1Rg", RANGES, 3),
    choice("osc1Wave", "Osc 1 Waveform", "O1 Wave", "O1Wv", WAVES12, 2),
    pot("osc1Vol", "Osc 1 Volume", "O1 Vol", "O1Vl", 10.0),
    switch("osc1On", "Osc 1 On", "O1 On", "O1On", True),
    choice("osc2Range", "Osc 2 Range", "O2 Range", "O2Rg", RANGES, 3),
    choice("osc2Wave", "Osc 2 Waveform", "O2 Wave", "O2Wv", WAVES12, 2),
    bipolar("osc2Freq", "Osc 2 Frequency", "O2 Freq", "O2Fq", 7.0),
    pot("osc2Vol", "Osc 2 Volume", "O2 Vol", "O2Vl", 6.0),
    switch("osc2On", "Osc 2 On", "O2 On", "O2On", False),
    choice("osc3Range", "Osc 3 Range", "O3 Range", "O3Rg", RANGES, 3),
    choice("osc3Wave", "Osc 3 Waveform", "O3 Wave", "O3Wv", WAVES3, 0),
    bipolar("osc3Freq", "Osc 3 Frequency", "O3 Freq", "O3Fq", 7.0),
    pot("osc3Vol", "Osc 3 Volume", "O3 Vol", "O3Vl", 6.0),
    switch("osc3On", "Osc 3 On", "O3 On", "O3On", False),
    # Mixer
    pot("extVol", "External Input Volume", "Ext Vol", "ExtV", 0.0),
    switch("extOn", "External Input On", "Ext On", "ExtO", False),
    pot("noiseVol", "Noise Volume", "Noise Vl", "NsVl", 0.0),
    switch("noiseOn", "Noise On", "Noise On", "NsOn", False),
    choice("noiseColor", "Noise Color", "Noise Cl", "NsCl", ["White", "Pink"], 0),
    # Modifiers
    pot("cutoff", "Cutoff Frequency", "Cutoff", "Cut", 6.0),
    pot("emphasis", "Emphasis", "Emphasis", "Emph", 2.0),
    pot("contourAmt", "Amount of Contour", "Contour", "CAmt", 5.0),
    switch("kbd1", "Keyboard Control 1", "Kbd Ctl1", "Kb1", False),
    switch("kbd2", "Keyboard Control 2", "Kbd Ctl2", "Kb2", True),
    pot("fAttack", "Filter Attack", "F Attack", "FAtk", 0.0),
    pot("fDecay", "Filter Decay", "F Decay", "FDec", 4.0),
    pot("fSustain", "Filter Sustain", "F Sustn", "FSus", 5.0),
    pot("lAttack", "Loudness Attack", "L Attack", "LAtk", 0.0),
    pot("lDecay", "Loudness Decay", "L Decay", "LDec", 4.0),
    pot("lSustain", "Loudness Sustain", "L Sustn", "LSus", 10.0),
    # Output and left-hand controller
    pot("volume", "Volume", "Volume", "Vol", 7.0),
    switch("mainOn", "Main Output On", "Main On", "Main", True),
    switch("a440", "A-440", "A-440", "A440", False),
    switch("glideOn", "Glide On", "Glide On", "GlOn", False),
    switch("decayOn", "Decay", "Decay", "Dcy", False),
    # Non-original
    switch("feedback", "Feedback Patch", "Feedback", "FdBk", False),
    dict(switch("fbLowPass", "Feedback Patch Low-Pass", "FB LowPs", "FBLP", True), persistence="song"),
    choice("voiceMode", "Voice Mode", "V Mode", "VMod", ["Mono", "Poly"], 0),
    integer("voices", "Poly Voices", "Voices", "Vcs", 2, 8, 6),
    # Named as in the plug-in: the factors are those at 44.1/48 kHz. At higher
    # host rates the factor drops to keep the same internal rate (and CPU):
    # 88.2/96 kHz halves it, 192 kHz divides it by four (ReDevice::oversamplingFor).
    dict(choice("quality", "Quality", "Quality", "Qual", ["Eco 2x", "High 4x", "Ultra 8x"], 1), persistence="song"),
    dict(integer("drift", "Analog Drift", "Drift", "Drft", 0.0, 3.0, 1.0, scale=0.1, decimals=1), persistence="song"),
    dict(integer("unitSeed", "Unit", "Unit", "Unit", 1, 999, 1), persistence="song"),
    dict(integer("bendRange", "Bend Range", "Bend Rng", "BRng", 1, 12, 7), persistence="song"),
    pot("modAmount", "Modulation Amount", "Mod Amt", "MAmt", 0.0),
]

for i, p in enumerate(PROPS):
    p["tag"] = i + 1  # permanent once released
    assert len(p["short"]) <= 8 and len(p["shortest"]) <= 4, p["name"]
    assert len(p["label"]) <= 64, p["name"]

BY_NAME = {p["name"]: p for p in PROPS}

# Instrument settings. Reason requires every automatable property to have a
# control on the front panel, so they cannot live on the back alone.
SETTINGS = ["fbLowPass", "drift", "unitSeed", "bendRange"]


def steps(p):
    if p["kind"] in ("switch", "choice"):
        return len(p["options"])
    if p["kind"] == "int":
        return p["steps"]
    return 0


def default_data(p):
    """The default as stored in the property (0..1, or the step index)."""
    if p["kind"] == "pot":
        return p["default"] / 10.0
    if p["kind"] == "bipolar":
        return 0.5
    return p["default"]


def lua_num(x):
    s = repr(float(x)) if isinstance(x, float) else str(x)
    return s[:-2] if s.endswith(".0") else s


def text_key(p, what):
    return "%s %s" % (what, p["name"])


# ---------------------------------------------------------------------------
# motherboard_def.lua

def lua_property(p):
    name = p["name"]
    lines = []
    if p["kind"] == "pot":
        ui = "jbox.ui_linear{ min = 0, max = 10, units = {{ decimals = 1 }} }"
    elif p["kind"] == "bipolar":
        unit = ""
        if p["unit"]:
            unit = ", unit = { template = jbox.ui_text(\"unit %s\"), base = 1 }" % p["unit"]
        ui = "jbox.ui_linear{ min = -%s, max = %s, units = {{ decimals = 2%s }} }" % (
            lua_num(p["span"]), lua_num(p["span"]), unit)
    elif p["kind"] in ("switch", "choice"):
        ui = "jbox.ui_selector{ %s }" % ", ".join(
            "jbox.ui_text(\"%s\")" % option_key(p, i) for i in range(len(p["options"])))
    else:  # int: index -> offset + index * scale
        lo, scale = lua_num(p["lo"]), lua_num(p["scale"])
        ui = ("jbox.ui_nonlinear{\n"
              "\t\t\t\t\tdata_to_gui = function(v) return %s + v * %s end,\n"
              "\t\t\t\t\tgui_to_data = function(g) return (g - %s) / %s end,\n"
              "\t\t\t\t\tunits = {{ decimals = %d }},\n"
              "\t\t\t\t}") % (lo, scale, lo, scale, p["decimals"])
    lines.append("\t\t\t%s = jbox.number{" % name)
    lines.append("\t\t\t\tproperty_tag = %d," % p["tag"])
    if steps(p):
        lines.append("\t\t\t\tsteps = %d," % steps(p))
    lines.append("\t\t\t\tdefault = %s," % lua_num(default_data(p)))
    lines.append("\t\t\t\tui_name = jbox.ui_text(\"%s\")," % text_key(p, "name"))
    lines.append("\t\t\t\tui_type = %s," % ui)
    if p.get("persistence"):
        lines.append("\t\t\t\tpersistence = \"%s\"," % p["persistence"])
    lines.append("\t\t\t},")
    return "\n".join(lines)


def option_key(p, i):
    if p["options"] is OFF_ON:
        return "option %s" % OFF_ON[i]
    return "option %s %d" % (p["name"], i)


def motherboard():
    props = "\n".join(lua_property(p) for p in PROPS)
    remote = "\n".join(
        "\t[\"/custom_properties/%s\"] = { internal_name = \"%s\", short_ui_name = jbox.ui_text(\"%s\"), "
        "shortest_ui_name = jbox.ui_text(\"%s\") }," % (p["name"], p["label"], text_key(p, "short"), text_key(p, "shortest"))
        for p in PROPS)
    return f"""-- GENERATED by tools/re/generate.py. Do not edit: change the table there.
format_version = "1.0"

custom_properties = jbox.property_set{{
	document_owner = {{
		properties = {{
{props}

			-- Performance controllers (not stored in patches)
			pitchBend = jbox.performance_pitchbend{{}},
			modWheel = jbox.performance_modwheel{{}},
			sustain = jbox.performance_sustainpedal{{}},
		}}
	}},

	rtc_owner = {{
		properties = {{
			instance = jbox.native_object{{}},
		}}
	}},

	rt_owner = {{
		properties = {{
			noteOn = jbox.boolean{{
				default = false,
				ui_name = jbox.ui_text("name noteOn"),
				ui_type = jbox.ui_selector{{ jbox.ui_text("option Off"), jbox.ui_text("option On") }},
			}},
			-- OVERLOAD lamp brightness (the plug-in's lamp), 16 levels
			overload = jbox.number{{
				steps = 16,
				default = 0,
				ui_name = jbox.ui_text("name overload"),
				ui_type = jbox.ui_linear{{ min = 0, max = 15, units = {{{{ decimals = 0 }}}} }},
			}},
		}}
	}},
}}

midi_implementation_chart = {{
	midi_cc_chart = {{
		[5] = "/custom_properties/glide",
		[7] = "/custom_properties/volume",
		[71] = "/custom_properties/emphasis",
		[74] = "/custom_properties/cutoff",
	}}
}}

remote_implementation_chart = {{
{remote}
}}

ui_groups = {{}}

audio_outputs = {{
	left = jbox.audio_output{{ ui_name = jbox.ui_text("socket left") }},
	right = jbox.audio_output{{ ui_name = jbox.ui_text("socket right") }},
}}

audio_inputs = {{
	ext = jbox.audio_input{{ ui_name = jbox.ui_text("socket ext") }},
}}

jbox.add_stereo_audio_routing_pair{{
	left = "/audio_outputs/left",
	right = "/audio_outputs/right",
}}

jbox.add_stereo_instrument_routing_hint{{
	left_output = "/audio_outputs/left",
	right_output = "/audio_outputs/right",
}}

jbox.add_stereo_audio_routing_target{{
	signal_type = "normal",
	left = "/audio_outputs/left",
	right = "/audio_outputs/right",
	auto_route_enable = true,
}}

jbox.add_mono_audio_routing_target{{
	signal_type = "normal",
	path = "/audio_inputs/ext",
	auto_route_enable = false,
}}
"""


# ---------------------------------------------------------------------------
# texts.lua (English)

def texts():
    rows = []

    def add(key, value):
        rows.append("\t[\"%s\"] = \"%s\"," % (key, value.replace("\"", "\\\"")))

    for p in PROPS:
        add(text_key(p, "name"), p["label"])
        add(text_key(p, "short"), p["short"])
        add(text_key(p, "shortest"), p["shortest"])
        if p["kind"] == "choice":
            for i, o in enumerate(p["options"]):
                add(option_key(p, i), o)
    for o in OFF_ON:
        add("option " + o, o)
    add("unit st", "^0 st")
    add("name noteOn", "Note On")
    add("name overload", "Overload")
    add("socket left", "Audio Output Left")
    add("socket right", "Audio Output Right")
    add("socket ext", "External Input")
    return ("-- GENERATED by tools/re/generate.py. Do not edit: change the table there.\n"
            "format_version = \"1.0\"\n\ntexts = {\n" + "\n".join(rows) + "\n}\n")


# ---------------------------------------------------------------------------
# ReProperties.h

def header():
    enum = "\n".join("    %s, // tag %d" % (p["name"], p["tag"]) for p in PROPS)
    names = "\n".join("    \"%s\"," % p["name"] for p in PROPS)
    return f"""// Mini Moop - circuit-simulation synthesizer
// Copyright (c) 2026 Thierry Fraudet
//
// SPDX-License-Identifier: MIT
// See the LICENSE file at the root of this repository.

// GENERATED by tools/re/generate.py. Do not edit: change the table there.
// The custom properties of motherboard_def.lua, in table order.

#pragma once

namespace mmre
{{

enum Prop : int
{{
{enum}
    propCount
}};

inline constexpr const char* propNames[propCount] = {{
{names}
}};

}} // namespace mmre
"""


# ---------------------------------------------------------------------------
# Placeholder GUI (Phase 2): stock parts from the SDK (copied by
# tools/re/build_gui.py) laid out in columns, one column group per panel
# section. Hovering a control shows its name in Reason.

W = 3770
FRONT_H = 1725  # 5 U
KNOB = ("Knob_20_63frames", 63, 110, 130)
BUTTON = ("Button_15_2frames", 2, 85, 70)
UPDOWN = ("UpDownButton_01_3frames", 3, 65, 125)
VALUE_BG = ("ValueDisplay", 1, 300, 90)       # generated
PATCH_NAME_BG = ("PatchNameDisplay", 1, 760, 110)  # generated
LAMP = ("Lamp_02_2frames", 2, 55, 30)
OVERLOAD_LAMP = ("Lamp_08_16frames", 16, 130, 135)
WHEEL = ("Mod_Wheel_04_64frames", 64, 85, 360)
TAPE_H = ("TapeHorz", 1, 400, 65)
TAPE_V = ("TapeVert", 1, 65, 400)
BROWSE = ("PatchBrowseGroup", 1, 290, 110)
JACK = ("SharedAudioJack", 3, 95, 105)

SECTIONS = [
    ["tune", "glide", "modMix", "oscMod", "filterMod"],
    ["osc1Range", "osc1Wave", "osc2Range", "osc2Freq", "osc2Wave"],
    ["osc3Range", "osc3Freq", "osc3Wave", "osc3Control"],
    ["osc1Vol", "osc1On", "osc2Vol", "osc2On", "osc3Vol", "osc3On"],
    ["extVol", "extOn", "noiseVol", "noiseOn", "noiseColor"],
    ["cutoff", "emphasis", "contourAmt", "kbd1", "kbd2"],
    ["fAttack", "fDecay", "fSustain", "lAttack", "lDecay", "lSustain"],
    ["volume", "mainOn", "a440"],
    SETTINGS,
]
TOP_STRIP = ["voiceMode", "voices", "quality", "modAmount", "feedback"]
LEFT = ["glideOn", "decayOn"]


def item_size(p):
    if p["kind"] in ("pot", "bipolar"):
        return KNOB[2], KNOB[3]
    if p["kind"] == "switch":
        return BUTTON[2], BUTTON[3]
    return VALUE_BG[2] + 15 + UPDOWN[2], UPDOWN[3]


class Panel:
    def __init__(self, name):
        self.name = name
        self.nodes = []    # (node, image, frames, x, y)
        self.widgets = []  # lua source

    def place(self, p, x, y):
        n = p["name"]
        path = "/custom_properties/" + n
        if p["kind"] in ("pot", "bipolar"):
            self.nodes.append(("knob_" + n, KNOB, x, y))
            self.widgets.append("jbox.analog_knob{ graphics = { node = \"knob_%s\" }, value = \"%s\" }" % (n, path))
        elif p["kind"] == "switch":
            self.nodes.append(("button_" + n, BUTTON, x, y))
            self.widgets.append("jbox.toggle_button{ graphics = { node = \"button_%s\" }, value = \"%s\" }" % (n, path))
        else:
            self.nodes.append(("display_" + n, VALUE_BG, x, y + 18))
            self.nodes.append(("updown_" + n, UPDOWN, x + VALUE_BG[2] + 15, y))
            self.widgets.append("jbox.value_display{ graphics = { node = \"display_%s\" }, value = \"%s\", "
                                "text_style = \"Bold LCD font\", text_color = { 255, 196, 0 } }" % (n, path))
            self.widgets.append("jbox.up_down_button{ graphics = { node = \"updown_%s\" }, value = \"%s\", "
                                "show_automation_rect = false }" % (n, path))

    def add(self, node, image, x, y, widget=None):
        self.nodes.append((node, image, x, y))
        if widget:
            self.widgets.append(widget % node)


def layout():
    front = Panel("front")
    front.add("tape", TAPE_H, 60, 60, "jbox.device_name{ graphics = { node = \"%s\" } }")
    front.add("browse", BROWSE, 520, 40, "jbox.patch_browse_group{ graphics = { node = \"%s\" } }")
    front.add("patch_name", PATCH_NAME_BG, 850, 40,
              "jbox.patch_name{ graphics = { node = \"%s\" }, fg_color = { 255, 196, 0 }, "
              "loader_alt_color = { 160, 160, 160 }, center = true, text_style = \"Bold LCD font\" }")
    front.add("lamp_noteOn", LAMP, 1680, 80,
              "jbox.sequence_meter{ graphics = { node = \"%s\" }, value = \"/custom_properties/noteOn\" }")
    front.add("lamp_overload", OVERLOAD_LAMP, 1780, 30,
              "jbox.sequence_meter{ graphics = { node = \"%s\" }, value = \"/custom_properties/overload\" }")
    x = 2000
    for n in TOP_STRIP:
        p = BY_NAME[n]
        w, h = item_size(p)
        front.place(p, x, 40 + (125 - h) // 2)
        x += w + 50
    assert x - 50 <= W - 25, "top strip too wide"

    # Left-hand controller: the wheels, then GLIDE and DECAY
    front.add("wheel_pitch", WHEEL, 80, 330,
              "jbox.pitch_wheel{ graphics = { node = \"%s\" }, value = \"/custom_properties/pitchBend\" }")
    front.add("wheel_mod", WHEEL, 220, 330,
              "jbox.analog_knob{ graphics = { node = \"%s\" }, value = \"/custom_properties/modWheel\" }")
    for i, n in enumerate(LEFT):
        front.place(BY_NAME[n], 80 + 140 * i, 800)

    x = 420
    for section in SECTIONS:
        y, width = 320, 0
        for n in section:
            p = BY_NAME[n]
            w, h = item_size(p)
            front.place(p, x, y)
            y += h + 70
            width = max(width, w)
        assert y - 70 <= FRONT_H - 40, "section too tall: %s" % section
        x += width + 70
    assert x - 70 <= W - 25, "front too wide (%d)" % x

    back = Panel("back")
    back.add("tape", TAPE_H, 60, 60, "jbox.device_name{ graphics = { node = \"%s\" } }")
    back.add("jack_left", JACK, 700, 300,
             "jbox.audio_output_socket{ graphics = { node = \"%s\" }, socket = \"/audio_outputs/left\" }")
    back.add("jack_right", JACK, 850, 300,
             "jbox.audio_output_socket{ graphics = { node = \"%s\" }, socket = \"/audio_outputs/right\" }")
    back.add("jack_ext", JACK, 1100, 300,
             "jbox.audio_input_socket{ graphics = { node = \"%s\" }, socket = \"/audio_inputs/ext\" }")

    folded_front = Panel("folded_front")
    folded_front.add("tape", TAPE_H, 60, 42, "jbox.device_name{ graphics = { node = \"%s\" } }")
    folded_front.add("browse", BROWSE, 520, 20, "jbox.patch_browse_group{ graphics = { node = \"%s\" } }")
    folded_front.add("lamp_noteOn", LAMP, 900, 60,
                     "jbox.sequence_meter{ graphics = { node = \"%s\" }, value = \"/custom_properties/noteOn\" }")

    folded_back = Panel("folded_back")
    folded_back.add("tape", TAPE_H, 60, 42, "jbox.device_name{ graphics = { node = \"%s\" } }")
    return [(front, "Panel_Front_5U"), (back, "Panel_Back_5U"),
            (folded_front, "Panel_Folded_Front"), (folded_back, "Panel_Folded_Back")]


def device_2d(panels):
    out = ["-- GENERATED by tools/re/generate.py (placeholder GUI, Phase 2). Do not edit.",
           "format_version = \"1.0\"", ""]
    for panel, backdrop in panels:
        out.append("%s = {" % panel.name)
        out.append("\tS_backdrop = {{ path = \"%s\" }}," % backdrop)
        if panel.name == "folded_back":
            out.append("\tS_cable_origin = { offset = { 1885, 75 } },")
        out.append("\t{")
        for node, (image, frames, w, h), x, y in panel.nodes:
            frames_lua = ", frames = %d" % frames if frames > 1 else ""
            out.append("\t\t%s = { offset = { %d, %d }, { path = \"%s\"%s } }," % (node, x, y, image, frames_lua))
        out.append("\t},")
        out.append("}")
        out.append("")
    return "\n".join(out)


def hdgui(panels):
    out = ["-- GENERATED by tools/re/generate.py (placeholder GUI, Phase 2). Do not edit.",
           "format_version = \"2.0\"", ""]
    for panel, _ in panels:
        out.append("%s = jbox.panel{" % panel.name)
        out.append("\tgraphics = { node = \"S_backdrop\" },")
        if panel.name == "folded_back":
            out.append("\tcable_origin = { node = \"S_cable_origin\" },")
        out.append("\twidgets = {")
        for w in panel.widgets:
            out.append("\t\t" + w + ",")
        out.append("\t},")
        out.append("}")
        out.append("")
    return "\n".join(out)


def images_used(panels):
    used = {}
    for panel, backdrop in panels:
        used[backdrop] = 1
        for _, (image, frames, w, h), _, _ in panel.nodes:
            used[image] = (frames, w, h)
    return used


def write(rel, text):
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("wrote", rel)


TAGS_FILE = os.path.join(HERE, "property_tags.json")


def check_tags(add):
    """Every recorded property keeps its name and tag; new ones are appended."""
    import json
    recorded = {}
    if os.path.exists(TAGS_FILE):
        with open(TAGS_FILE, encoding="utf-8") as f:
            recorded = json.load(f)
    current = {p["name"]: p["tag"] for p in PROPS}
    for name, tag in recorded.items():
        if current.get(name) != tag:
            sys.exit("property %s: tag %s recorded, %s in the table. Recorded properties "
                     "cannot be renamed, removed or moved." % (name, tag, current.get(name)))
    new = [n for n in current if n not in recorded]
    if new and not add:
        sys.exit("new properties %s: run with --add-tags to record them" % new)
    if new or not os.path.exists(TAGS_FILE):
        with open(TAGS_FILE, "w", encoding="utf-8", newline="\n") as f:
            json.dump(current, f, indent=1)
            f.write("\n")
        print("recorded tags of", new)


def main():
    check_tags("--add-tags" in sys.argv)
    write("re/motherboard_def.lua", motherboard())
    write("re/Resources/English/texts.lua", texts())
    write("re/src/ReProperties.h", header())
    panels = layout()
    write("re/GUI2D/device_2D.lua", device_2d(panels))
    write("re/GUI2D/hdgui_2D.lua", hdgui(panels))


if __name__ == "__main__":
    main()
