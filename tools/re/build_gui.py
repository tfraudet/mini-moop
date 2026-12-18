# Mini Moop - circuit-simulation synthesizer
# Copyright (c) 2026 Thierry Fraudet
#
# SPDX-License-Identifier: MIT
# See the LICENSE file at the root of this repository.

"""Prepares re/GUI2D and renders the GUI with RE2DRender into re/GUI/Output.

1. Copies the Reason stock graphics the panels use from the local SDK
   (RE2D_Stock_Graphics_1_1). They are Reason Studios' artwork: never commit
   them (re/GUI2D/*.png is ignored).
2. Writes the plain backgrounds of the value and patch-name displays.
3. Runs RE2DRender.

Usage: python3 tools/re/build_gui.py
Environment: JUKEBOX_SDK_DIR (default ../Reason/SDK next to the repository),
RE2D_RENDER (default ../Reason/RE2DRender/RE2DRender-2.0.11/RE2DRender).
"""

import os
import shutil
import struct
import subprocess
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import generate  # noqa: E402

ROOT = generate.ROOT
WORKSPACE = os.path.dirname(ROOT)
SDK = os.environ.get("JUKEBOX_SDK_DIR", os.path.join(WORKSPACE, "Reason", "SDK"))
RENDER = os.environ.get("RE2D_RENDER", os.path.join(WORKSPACE, "Reason", "RE2DRender", "RE2DRender-2.0.11", "RE2DRender"))
STOCK = os.path.join(SDK, "RE2D_Stock_Graphics_1_1")
GUI2D = os.path.join(ROOT, "re", "GUI2D")
GENERATED = {"ValueDisplay", "PatchNameDisplay"}


def png(path, w, h, fill, border):
    """A filled rectangle with a 3 px border, RGBA."""
    rows = []
    for y in range(h):
        row = bytearray(b"\x00")
        for x in range(w):
            edge = x < 3 or y < 3 or x >= w - 3 or y >= h - 3
            row += bytes(border if edge else fill)
        rows.append(bytes(row))

    def chunk(kind, data):
        c = kind + data
        return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)))
        f.write(chunk(b"IDAT", zlib.compress(b"".join(rows), 9)))
        f.write(chunk(b"IEND", b""))


def find_stock(name):
    for dirpath, _, files in os.walk(STOCK):
        if name + ".png" in files:
            return os.path.join(dirpath, name + ".png")
    sys.exit("stock image not found in %s: %s" % (STOCK, name))


def main():
    if not os.path.isdir(STOCK):
        sys.exit("Jukebox SDK stock graphics not found: %s (set JUKEBOX_SDK_DIR)" % STOCK)
    panels = generate.layout()
    for image, info in generate.images_used(panels).items():
        target = os.path.join(GUI2D, image + ".png")
        if image in GENERATED:
            _, w, h = info
            png(target, w, h, (24, 20, 16, 255), (90, 84, 76, 255))
        else:
            shutil.copyfile(find_stock(image), target)
    out = os.path.join(ROOT, "re", "GUI")
    shutil.rmtree(out, ignore_errors=True)
    subprocess.check_call([RENDER, GUI2D, out])


if __name__ == "__main__":
    main()
