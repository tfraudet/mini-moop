# Mini Moop - circuit-simulation synthesizer
# Copyright (c) 2026 Thierry Fraudet
#
# SPDX-License-Identifier: MIT
# See the LICENSE file at the root of this repository.

"""Builds the Rack Extension GUI into re/GUI/Output:

1. MiniMoopReArt (tools/re_art) draws the panels and control film strips into
   re/GUI2D, with layout.json.
2. generate.py writes device_2D.lua and hdgui_2D.lua from layout.json.
3. Reason's own parts (device-name tape, patch browse group, sockets, power cord) are
   copied from the local SDK. They are Reason Studios' artwork: never commit
   them (re/GUI2D/*.png is ignored).
4. RE2DRender renders the GUI, at 1/5 scale and in high resolution (Output/HD):
   without the latter Reason enlarges the 754 px panel and the legends blur.

Usage: python3 tools/re/build_gui.py
Environment:
  MINIMOOP_RE_ART  MiniMoopReArt binary (default: the build/release one; build
                   it with cmake --build build/release --target MiniMoopReArt)
  JUKEBOX_SDK_DIR  default ../Reason/SDK next to the repository
  RE2D_RENDER      default ../Reason/RE2DRender/RE2DRender-2.0.11/RE2DRender
"""

import glob
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import generate  # noqa: E402

ROOT = generate.ROOT
WORKSPACE = os.path.dirname(ROOT)
SDK = os.environ.get("JUKEBOX_SDK_DIR", os.path.join(WORKSPACE, "Reason", "SDK"))
RENDER = os.environ.get("RE2D_RENDER", os.path.join(WORKSPACE, "Reason", "RE2DRender", "RE2DRender-2.0.11", "RE2DRender"))
STOCK = os.path.join(SDK, "RE2D_Stock_Graphics_1_1")
GUI2D = os.path.join(ROOT, "re", "GUI2D")


def art_binary():
    path = os.environ.get("MINIMOOP_RE_ART")
    if path:
        return path
    found = glob.glob(os.path.join(ROOT, "build", "release", "MiniMoopReArt_artefacts", "*", "MiniMoopReArt"))
    if not found:
        sys.exit("MiniMoopReArt not built: cmake --build build/release --target MiniMoopReArt (or set MINIMOOP_RE_ART)")
    return found[0]


def find_stock(name):
    for dirpath, _, files in os.walk(STOCK):
        if name + ".png" in files:
            return os.path.join(dirpath, name + ".png")
    sys.exit("stock image not found in %s: %s" % (STOCK, name))


def main():
    if not os.path.isdir(STOCK):
        sys.exit("Jukebox SDK stock graphics not found: %s (set JUKEBOX_SDK_DIR)" % STOCK)
    for old in glob.glob(os.path.join(GUI2D, "*.png")):
        os.remove(old)
    subprocess.check_call([art_binary(), GUI2D])
    generate.main()
    for image in generate.REASON_PARTS:
        target = os.path.join(GUI2D, image + ".png")
        if image in generate.STOCK_CROPS:
            source, width = generate.STOCK_CROPS[image]
            gm = os.path.join(os.path.dirname(RENDER), "GraphicsMagick", "Mac" if sys.platform == "darwin" else "Win", "gm")
            subprocess.check_call([gm, "convert", find_stock(source), "-crop", "%dx100000+0+0" % width, "+repage", target])
        else:
            shutil.copyfile(find_stock(image), target)
    out = os.path.join(ROOT, "re", "GUI")
    shutil.rmtree(out, ignore_errors=True)
    subprocess.check_call([RENDER, GUI2D, out, "hi-res"], stdout=subprocess.DEVNULL)
    print("GUI rendered into", os.path.relpath(os.path.join(out, "Output"), ROOT))


if __name__ == "__main__":
    main()
