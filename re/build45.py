# Mini Moop - circuit-simulation synthesizer
# Copyright (c) 2026 Thierry Fraudet
#
# SPDX-License-Identifier: MIT
# See the LICENSE file at the root of this repository.

# Build configuration of the Rack Extension, for the Jukebox SDK 4.6.0 build
# scripts (not included: set JUKEBOX_SDK_DIR, default ../../Reason/SDK).
#
#   python3 build45.py local45 Testing      install into Recon's dev folder
#   python3 build45.py local45 Deployment   optimised (-O2): measure CPU here
#   python3 build45.py universal45          the .u45 to upload
#
# Python 3.10 or later (e.g. python3.12 on macOS, whose python3 is 3.9).

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

# The device glue and the shared engine (C++17, no JUCE).
SOURCE_FILES = [
    "src/*.cpp",
    "../src/engine/SynthEngine.cpp",
    "../src/engine/Voice.cpp",
]

INCLUDE_DIRS = [
    "src",
    "../src",
]

JUKEBOX_SDK_DIR = os.environ.get("JUKEBOX_SDK_DIR", os.path.join(HERE, "..", "..", "Reason", "SDK"))

OTHER_COMPILER_FLAGS = "-Wall"

# --- end of configuration ---

importPath = os.path.abspath(os.path.join(JUKEBOX_SDK_DIR, "Tools", "Build"))
if not os.path.isdir(importPath):
    sys.exit("Jukebox SDK not found at %s: set JUKEBOX_SDK_DIR" % JUKEBOX_SDK_DIR)
sys.path.append(importPath)

import buildconfig  # noqa: E402

buildconfig.SOURCE_FILES = SOURCE_FILES
buildconfig.JUKEBOX_SDK_DIR = os.path.normpath(JUKEBOX_SDK_DIR)
buildconfig.INCLUDE_DIRS = INCLUDE_DIRS
buildconfig.OTHER_COMPILER_FLAGS = OTHER_COMPILER_FLAGS
# The static analyser takes minutes on the engine; turn it on for a check.
buildconfig.STATIC_ANALYSIS = False

import build  # noqa: E402

build.doBuild(sys.argv)
