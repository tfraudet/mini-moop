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
  re/GUI2D/device_2D.lua           the panels, from re/GUI2D/layout.json
  re/GUI2D/hdgui_2D.lua            (written by tools/re_art, MiniMoopReArt)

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


# Bump version_number in re/info.lua (1.0.0d4 or 1.0.1...) whenever the patches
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


def switch(name, label, short, shortest, default, options=OFF_ON, remote=None):
    # remote: the Remote internal name when it differs from the label. It
    # must never change once published (Remote maps refer to it).
    d = dict(name=name, kind="switch", label=label, short=short, shortest=shortest,
             default=1 if default else 0, options=options)
    if remote:
        d["remote"] = remote
    return d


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
    dict(pot("glide", "Glide Time", "Glide", "Gld", 0.0), remote="Glide"),  # "Glide" is the switch
    pot("modMix", "Modulation Mix", "Mod Mix", "MMix", 0.0),
    switch("oscMod", "Oscillator Modulation", "Osc Mod", "OMod", False),
    switch("filterMod", "Filter Modulation", "Filt Mod", "FMod", False),
    switch("osc3Control", "Osc 3 Control", "Osc3 Ctl", "O3Ct", True),
    # Oscillator bank
    choice("osc1Range", "Osc 1 Range", "O1 Range", "O1Rg", RANGES, 3),
    choice("osc1Wave", "Osc 1 Waveform", "O1 Wave", "O1Wv", WAVES12, 2),
    pot("osc1Vol", "Osc 1 Volume", "O1 Vol", "O1Vl", 10.0),
    switch("osc1On", "Osc 1", "O1 On", "O1On", True, remote="Osc 1 On"),
    choice("osc2Range", "Osc 2 Range", "O2 Range", "O2Rg", RANGES, 3),
    choice("osc2Wave", "Osc 2 Waveform", "O2 Wave", "O2Wv", WAVES12, 2),
    bipolar("osc2Freq", "Osc 2 Frequency", "O2 Freq", "O2Fq", 7.0),
    pot("osc2Vol", "Osc 2 Volume", "O2 Vol", "O2Vl", 6.0),
    switch("osc2On", "Osc 2", "O2 On", "O2On", False, remote="Osc 2 On"),
    choice("osc3Range", "Osc 3 Range", "O3 Range", "O3Rg", RANGES, 3),
    choice("osc3Wave", "Osc 3 Waveform", "O3 Wave", "O3Wv", WAVES3, 0),
    bipolar("osc3Freq", "Osc 3 Frequency", "O3 Freq", "O3Fq", 7.0),
    pot("osc3Vol", "Osc 3 Volume", "O3 Vol", "O3Vl", 6.0),
    switch("osc3On", "Osc 3", "O3 On", "O3On", False, remote="Osc 3 On"),
    # Mixer
    pot("extVol", "External Input Volume", "Ext Vol", "ExtV", 0.0),
    switch("extOn", "External Input", "Ext On", "ExtO", False, remote="External Input On"),
    pot("noiseVol", "Noise Volume", "Noise Vl", "NsVl", 0.0),
    switch("noiseOn", "Noise", "Noise On", "NsOn", False, remote="Noise On"),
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
    switch("mainOn", "Main Output", "Main On", "Main", True, remote="Main Output On"),
    switch("a440", "A-440", "A-440", "A440", False),
    switch("glideOn", "Glide", "Glide On", "GlOn", False, remote="Glide On"),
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

# Instrument settings, on the back panel. Reason requires every automatable
# (Remote) property to have a front-panel control, and the acceptance checklist
# wants back-panel settings not automatable: they get no Remote item.
SETTINGS = ["quality", "fbLowPass", "drift", "unitSeed", "bendRange"]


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


# CV sockets (back panel). Never remove or reorder them once released.
# Inputs: name, English name, trim knob (the parameter inputs).
CV_INPUTS = [
    ("gate", "Gate CV", False),
    ("note", "Note CV", False),
    ("pitch", "Pitch Wheel CV", True),
    ("mod", "Mod Wheel CV", True),
    ("cutoff", "Cutoff CV", True),
    ("volume", "Volume CV", True),
]
CV_OUTPUTS = [
    ("gate", "Gate Out"),
    ("note", "Note Out"),
]

# Parameter groups for Reason's menus (automation, Combinator): every
# automatable property, in groups of more than one.
UI_GROUPS = [
    ("controllers", "Controllers", ["tune", "glide", "modMix", "oscMod", "filterMod", "glideOn", "decayOn", "modAmount"]),
    ("osc1", "Oscillator 1", ["osc1Range", "osc1Wave", "osc1Vol", "osc1On"]),
    ("osc2", "Oscillator 2", ["osc2Range", "osc2Wave", "osc2Freq", "osc2Vol", "osc2On"]),
    ("osc3", "Oscillator 3", ["osc3Range", "osc3Wave", "osc3Freq", "osc3Vol", "osc3On", "osc3Control"]),
    ("mixer", "Mixer", ["extVol", "extOn", "noiseVol", "noiseOn", "noiseColor", "feedback"]),
    ("filter", "Filter", ["cutoff", "emphasis", "contourAmt", "kbd1", "kbd2", "fAttack", "fDecay", "fSustain"]),
    ("loudness", "Loudness Contour", ["lAttack", "lDecay", "lSustain"]),
    ("output", "Output", ["volume", "mainOn", "a440"]),
    ("voices", "Voices", ["voiceMode", "voices"]),
]


def check_groups():
    grouped = [n for _, _, names in UI_GROUPS for n in names]
    automatable = [p["name"] for p in PROPS if p["name"] not in SETTINGS]
    assert sorted(grouped) == sorted(automatable), set(grouped) ^ set(automatable)
    assert all(len(names) > 1 for _, _, names in UI_GROUPS)


def motherboard():
    check_groups()
    props = "\n".join(lua_property(p) for p in PROPS)
    groups = "\n".join(
        "\t{ ui_name = jbox.ui_text(\"group %s\"), properties = { %s } }," % (
            key, ", ".join("\"/custom_properties/%s\"" % n for n in names))
        for key, _, names in UI_GROUPS)
    cv_in = "\n".join("\t%s = jbox.cv_input{ ui_name = jbox.ui_text(\"cv in %s\") }," % (n, n) for n, _, _ in CV_INPUTS)
    cv_out = "\n".join("\t%s = jbox.cv_output{ ui_name = jbox.ui_text(\"cv out %s\") }," % (n, n) for n, _ in CV_OUTPUTS)
    remote = "\n".join(
        "\t[\"/custom_properties/%s\"] = { internal_name = \"%s\", short_ui_name = jbox.ui_text(\"%s\"), "
        "shortest_ui_name = jbox.ui_text(\"%s\") }," % (p["name"], p.get("remote", p["label"]), text_key(p, "short"), text_key(p, "shortest"))
        for p in PROPS if p["name"] not in SETTINGS)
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
		[65] = "/custom_properties/glideOn",
		[71] = "/custom_properties/emphasis",
		[73] = "/custom_properties/lAttack",
		[74] = "/custom_properties/cutoff",
		[75] = "/custom_properties/lDecay",
	}}
}}

remote_implementation_chart = {{
{remote}
}}

ui_groups = {{
{groups}
}}

cv_inputs = {{
{cv_in}
}}

cv_outputs = {{
{cv_out}
}}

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

-- A Matrix or RPG-8 created under the device plugs into these.
jbox.add_cv_routing_target{{
	signal_type = "gate",
	path = "/cv_inputs/gate",
	auto_route_enable = true,
}}

jbox.add_cv_routing_target{{
	signal_type = "pitch",
	path = "/cv_inputs/note",
	auto_route_enable = true,
}}
"""


# ---------------------------------------------------------------------------
# texts.lua (English)

def text_rows():
    """Every text key and its English text, in file order."""
    rows = []

    def add(key, value):
        rows.append((key, value))

    for p in PROPS:
        add(text_key(p, "name"), p["label"])
        if p["name"] not in SETTINGS:  # Remote names
            add(text_key(p, "short"), p["short"])
            add(text_key(p, "shortest"), p["shortest"])
        if p["kind"] == "choice":
            for i, o in enumerate(p["options"]):
                add(option_key(p, i), o)
    for o in OFF_ON:
        add("option " + o, o)
    add("unit st", "^0 st")
    add("tooltip name value", "^1: ^0")  # ^0 is the value, ^1 the name
    add("name noteOn", "Note On")
    add("name overload", "Overload")
    add("socket left", "Audio Output Left")
    add("socket right", "Audio Output Right")
    add("socket ext", "External Input")
    for n, label, _ in CV_INPUTS:
        add("cv in " + n, label)
    for n, label in CV_OUTPUTS:
        add("cv out " + n, label)
    for key, label, _ in UI_GROUPS:
        add("group " + key, label)
    return rows


def texts(language="English"):
    rows = text_rows()
    if language != "English":
        sys.path.insert(0, HERE)
        import texts_fr
        table = texts_fr.TEXTS
        missing = [k for k, _ in rows if k not in table]
        extra = [k for k in table if k not in dict(rows)]
        if missing or extra:
            sys.exit("%s texts: missing %s, unknown %s" % (language, missing, extra))
        for k, _ in rows:
            limit = 8 if k.startswith("short ") else 4 if k.startswith("shortest ") else None
            if limit and len(table[k]) > limit:
                sys.exit("%s text too long (max %d): %s = %s" % (language, limit, k, table[k]))
        rows = [(k, table[k]) for k, _ in rows]
    body = "\n".join("\t[\"%s\"] = \"%s\"," % (k, v.replace("\"", "\\\"")) for k, v in rows)
    return ("-- GENERATED by tools/re/generate.py. Do not edit: change the table there"
            + (" (and in tools/re/texts_fr.py)" if language != "English" else "") + ".\n"
            "format_version = \"1.0\"\n\ntexts = {\n" + body + "\n}\n")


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
# GUI: device_2D.lua and hdgui_2D.lua from re/GUI2D/layout.json, which
# tools/re_art (MiniMoopReArt) writes along with the panel images.

LAYOUT = os.path.join(RE, "GUI2D", "layout.json")
PANELS = ["front", "back", "folded_front", "folded_back"]
# Reason's own parts (images copied from the SDK by build_gui.py), and their size
REASON_PARTS = {"TapeHorz": (400, 65), "PatchBrowseGroup": (290, 110), "SharedAudioJack": (95, 105),
                "PowercordOut": (545, 550), "SharedCVJack": (80, 90), "TrimKnob": (100, 100)}
# Stock images cut at build time: name -> (stock image, width kept from the left).
# PowercordOut: the cord runs off the device's right edge, its tips cut away.
STOCK_CROPS = {"PowercordOut": ("Powercord_14_1frames", 545)}

CABLE_ORIGIN = (1885, 75)  # folded back


def load_layout():
    import json
    with open(LAYOUT, encoding="utf-8") as f:
        return json.load(f)


def lua_value(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return lua_num(v)
    if isinstance(v, list):
        return "{ " + ", ".join(lua_value(x) for x in v) + " }"
    return "\"%s\"" % v


def device_2d(layout):
    out = ["-- GENERATED by tools/re/generate.py from GUI2D/layout.json. Do not edit.",
           "format_version = \"1.0\"", ""]
    for name in PANELS:
        p = layout[name]
        out.append("%s = {" % name)
        out.append("\tS_backdrop = {{ path = \"%s\" }}," % p["backdrop"])
        if name == "folded_back":
            out.append("\tS_cable_origin = { offset = { %d, %d } }," % CABLE_ORIGIN)
        out.append("\t{")
        for n in p["nodes"]:
            frames = ", frames = %d" % n["frames"] if n["frames"] > 1 else ""
            out.append("\t\t%s = { offset = { %d, %d }, { path = \"%s\"%s } }," % (n["node"], n["x"], n["y"], n["image"], frames))
        out.append("\t},")
        out.append("}")
        out.append("")
    return "\n".join(out)


def hdgui(layout):
    out = ["-- GENERATED by tools/re/generate.py from GUI2D/layout.json. Do not edit.",
           "format_version = \"2.0\"", ""]
    for name in PANELS:
        out.append("%s = jbox.panel{" % name)
        out.append("\tgraphics = { node = \"S_backdrop\" },")
        if name == "folded_back":
            out.append("\tcable_origin = { node = \"S_cable_origin\" },")
        out.append("\twidgets = {")
        for w in layout[name]["widgets"]:
            fields = ["graphics = { node = \"%s\" }" % w["node"]]
            fields += ["%s = %s" % (k, lua_value(v)) for k, v in w.items() if k not in ("type", "node")]
            if w["type"] == "toggle_button":
                # Reason's tooltip may show a switch's name alone: ask for "Name: State".
                fields.append("tooltip_template = jbox.ui_text(\"tooltip name value\")")
            out.append("\t\tjbox.%s{ %s }," % (w["type"], ", ".join(fields)))
        out.append("\t},")
        out.append("}")
        out.append("")
    return "\n".join(out)


def png_size(path):
    import struct
    with open(path, "rb") as f:
        head = f.read(24)
    return struct.unpack(">II", head[16:24])


def check_layout(layout):
    """Reason's rules this layout can break: every automatable property needs
    a front-panel control (the settings are on the back), and (SDK 4.6)
    widgets must not overlap."""
    def on(panel):
        return {w.get("value", "").rsplit("/", 1)[-1] for w in layout[panel]["widgets"]}
    front, back = on("front"), on("back")
    missing = [p["name"] for p in PROPS if p["name"] not in SETTINGS and p["name"] not in front]
    missing += [s + " (back)" for s in SETTINGS if s not in back]
    sockets = {w.get("socket") for w in layout["back"]["widgets"]}
    trims = {w.get("socket") for w in layout["back"]["widgets"] if w["type"] == "cv_trim_knob"}
    missing += ["/cv_inputs/" + n for n, _, _ in CV_INPUTS if "/cv_inputs/" + n not in sockets]
    missing += ["/cv_outputs/" + n for n, _ in CV_OUTPUTS if "/cv_outputs/" + n not in sockets]
    missing += ["trim /cv_inputs/" + n for n, _, t in CV_INPUTS if t and "/cv_inputs/" + n not in trims]
    if missing:
        sys.exit("no panel control for %s" % missing)
    gui2d = os.path.join(RE, "GUI2D")
    for name in PANELS:
        rects = []
        for n in layout[name]["nodes"]:
            if n["image"] in REASON_PARTS:
                w, h = REASON_PARTS[n["image"]]
            else:
                path = os.path.join(gui2d, n["image"] + ".png")
                if not os.path.exists(path):
                    continue  # images not rendered yet: sizes unknown
                w, h = png_size(path)
                h //= n["frames"]
            rects.append((n["node"], n["x"], n["y"], n["x"] + w, n["y"] + h))
        width = 3770
        for node, x0, y0, x1, y1 in rects:
            if x0 < 25 or x1 > width - 25:
                sys.exit("%s/%s is within 25 px of the panel edge" % (name, node))
        for i, a in enumerate(rects):
            for b in rects[i + 1:]:
                if a[1] < b[3] and b[1] < a[3] and a[2] < b[4] and b[2] < a[4]:
                    sys.exit("%s: %s and %s overlap" % (name, a[0], b[0]))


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
    write("re/Resources/French/texts.lua", texts("French"))
    write("re/src/ReProperties.h", header())
    if os.path.exists(LAYOUT):
        layout = load_layout()
        check_layout(layout)
        write("re/GUI2D/device_2D.lua", device_2d(layout))
        write("re/GUI2D/hdgui_2D.lua", hdgui(layout))
    else:
        print("no %s: run tools/re/build_gui.py (MiniMoopReArt) for the GUI" % os.path.relpath(LAYOUT, ROOT))


if __name__ == "__main__":
    main()
