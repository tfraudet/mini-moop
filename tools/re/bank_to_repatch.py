# Mini Moop - circuit-simulation synthesizer
# Copyright (c) 2026 Thierry Fraudet
#
# SPDX-License-Identifier: MIT
# See the LICENSE file at the root of this repository.

"""Converts a Mini Moop sound bank (presets/Factory.json by default) into the
Rack Extension's patches: one .repatch per program, in one folder per
category under re/Resources/Public/, plus copies of a few examples
(ROOT_PATCHES) at its root.

    python3 tools/re/bank_to_repatch.py [bank.json]

A program sets every parameter it names. The others take their default
value, as when the plug-in loads a program. The instrument settings
(persistence "song" in the RE: FB LOW-PASS, QUALITY, DRIFT, UNIT,
BEND RANGE) are not stored in patches.

Values in the bank are in the plug-in's units (pots 0..10, TUNE in
semitones, FREQUENCY in dial marks, choice indexes, voice counts). They are
converted here to the RE's property data with the table of generate.py.
"""

import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import generate as g  # noqa: E402

PUBLIC = os.path.join(g.RE, "Resources", "Public")

# Reason's acceptance checklist wants 5 to 20 example patches at the root of
# the bank. These are copies: the category folders stay complete.
ROOT_PATCHES = [
    ("Bass", "Fat Bass"),
    ("Bass", "Sub Bass"),
    ("Bass", "Kraft Bass"),
    ("Lead", "Classic Stanley"),
    ("Lead", "Solo Lead"),
    ("Lead", "Sync-Strike"),
    ("Lead", "TR The Moog Sound"),
    ("Poly", "Poly Brass"),
    ("Keys", "TR Electric Piano"),
    ("Orchestra", "TR Flute"),
    ("FX", "Abandoned Planet"),
    ("Drums", "Tri Kick"),
]


def to_data(p, value):
    """A plug-in parameter value to the RE property's data."""
    kind = p["kind"]
    if kind == "pot":
        return min(max(value / 10.0, 0.0), 1.0)
    if kind == "bipolar":
        return min(max(0.5 + value / (2.0 * p["span"]), 0.0), 1.0)
    if kind in ("switch", "choice"):
        return min(max(int(round(value)), 0), len(p["options"]) - 1)
    # int: displayed value -> step index
    return min(max(int(round((value - p["lo"]) / p["scale"])), 0), p["steps"] - 1)


def fmt(x):
    if isinstance(x, int):
        return str(x)
    s = "%.10g" % x
    return s


def file_name(name):
    """A program name as a file name valid on macOS and Windows."""
    s = re.sub(r'[\\/:*?"<>|]', "-", name).strip().rstrip(".")
    return s or "Untitled"


def patch_xml(values):
    rows = "\n".join(
        "            <Value property=\"%s\"  type=\"number\" >\n                %s\n            </Value>"
        % (name, fmt(v)) for name, v in values)
    return f"""<?xml version="1.0"?>
<JukeboxPatch version="1.0" >
    <DeviceNameInEnglish>
        {g.DEVICE_NAME}
    </DeviceNameInEnglish>
    <Properties deviceProductID="{g.PRODUCT_ID}"  deviceVersion="{g.VERSION}" >
        <Object name="custom_properties" >
{rows}
        </Object>
    </Properties>
</JukeboxPatch>
"""


def patch_values(program):
    given = program.get("values", {})
    unknown = sorted(set(given) - set(g.BY_NAME))
    if unknown:
        sys.exit("program %r: unknown parameters %s" % (program.get("name"), unknown))
    out = []
    for p in g.PROPS:
        if p.get("persistence"):
            continue
        name = p["name"]
        out.append((name, to_data(p, given[name]) if name in given else g.default_data(p)))
    return out


def main():
    bank_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(g.ROOT, "presets", "Factory.json")
    with open(bank_path, encoding="utf-8") as f:
        bank = json.load(f)
    if bank.get("format") != "MiniMoopBank":
        sys.exit("%s: not a Mini Moop bank" % bank_path)

    # Rewrite the patch folders from scratch (and only them: Public may hold
    # other files later).
    os.makedirs(PUBLIC, exist_ok=True)
    for entry in os.listdir(PUBLIC):
        path = os.path.join(PUBLIC, entry)
        if os.path.isdir(path):
            shutil.rmtree(path)
        elif entry.endswith(".repatch"):
            os.remove(path)

    count = 0
    for category in bank["categories"]:
        folder = os.path.join(PUBLIC, file_name(category["name"]))
        os.makedirs(folder, exist_ok=True)
        for program in category["presets"]:
            path = os.path.join(folder, file_name(program["name"]) + ".repatch")
            if os.path.exists(path):
                sys.exit("two programs named %r in %s" % (program["name"], category["name"]))
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(patch_xml(patch_values(program)))
            count += 1

    for category, name in ROOT_PATCHES:
        source = os.path.join(PUBLIC, file_name(category), file_name(name) + ".repatch")
        if not os.path.exists(source):
            sys.exit("root patch %r not found in %s" % (name, category))
        shutil.copyfile(source, os.path.join(PUBLIC, os.path.basename(source)))
    print("wrote %d patches in %d folders under %s" % (count, len(bank["categories"]), os.path.relpath(PUBLIC, g.ROOT)))


if __name__ == "__main__":
    main()
