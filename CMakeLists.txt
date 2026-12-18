# Mini Moop - circuit-simulation synthesizer
# Copyright (c) 2026 Thierry Fraudet
#
# SPDX-License-Identifier: MIT
# See the LICENSE file at the root of this repository.

cmake_minimum_required(VERSION 3.24)

# macOS: universal binaries (Apple Silicon + Intel), macOS 11 or later.
# Must be set before project(). Override with -DCMAKE_OSX_ARCHITECTURES=arm64
# for faster single-architecture development builds.
set(CMAKE_OSX_ARCHITECTURES "arm64;x86_64" CACHE STRING "Target architectures")
set(CMAKE_OSX_DEPLOYMENT_TARGET "11.0" CACHE STRING "Minimum macOS version")

project(MiniMoop VERSION 1.3.0 LANGUAGES C CXX)

string(TIMESTAMP MINIMOOP_BUILD_DATE "%Y-%m-%d")

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
    set(CMAKE_BUILD_TYPE Release CACHE STRING "" FORCE)
endif()

option(MINIMOOP_BUILD_PLUGIN "Build the JUCE plugin" ON)
option(MINIMOOP_BUILD_TESTS  "Build the unit tests" ON)
option(MINIMOOP_COPY_PLUGIN_AFTER_BUILD "Install plugins after building" ON)

include(FetchContent)
set(FETCHCONTENT_QUIET OFF)
# Use local clones in deps/ when present (avoids re-downloading on each fresh build dir).
if(NOT FETCHCONTENT_SOURCE_DIR_JUCE AND EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/deps/JUCE/CMakeLists.txt")
    set(FETCHCONTENT_SOURCE_DIR_JUCE "${CMAKE_CURRENT_SOURCE_DIR}/deps/JUCE")
endif()
if(NOT FETCHCONTENT_SOURCE_DIR_CATCH2 AND EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/deps/Catch2/CMakeLists.txt")
    set(FETCHCONTENT_SOURCE_DIR_CATCH2 "${CMAKE_CURRENT_SOURCE_DIR}/deps/Catch2")
endif()

# ---------------------------------------------------------------------------
# Circuit simulation + synth engine: pure C++, no JUCE dependency.
# ---------------------------------------------------------------------------
add_library(minimoop_dsp STATIC
    src/engine/Voice.cpp
    src/engine/SynthEngine.cpp
)
target_include_directories(minimoop_dsp PUBLIC src)
if(MSVC)
    target_compile_definitions(minimoop_dsp PUBLIC _USE_MATH_DEFINES)
    target_compile_options(minimoop_dsp PRIVATE /W4 /wd4100 $<$<CONFIG:Release>:/O2>)
else()
    target_compile_options(minimoop_dsp PRIVATE -Wall -Wextra -Wno-unused-parameter)
    if(CMAKE_BUILD_TYPE STREQUAL "Release")
        target_compile_options(minimoop_dsp PRIVATE -O3 -ffp-contract=fast)
    endif()
endif()
# C++17: the engine must also build with the Reason Rack Extension toolchain
# (Jukebox SDK 4.6.0, clang 15, -std=c++17); the rest of the project is C++20.
set_target_properties(minimoop_dsp PROPERTIES POSITION_INDEPENDENT_CODE ON CXX_STANDARD 17 CXX_STANDARD_REQUIRED ON)

# Generator of src/circuit/components/BlepTablesData.h (run by hand after
# changing BlepDesign.h; see tools/blep/make_blep_tables.cpp).
add_executable(minimoop_blep_tables EXCLUDE_FROM_ALL tools/blep/make_blep_tables.cpp)
target_include_directories(minimoop_blep_tables PRIVATE src)
# Same floating-point flags as minimoop_dsp, where the tables used to be
# computed at run time: the data stays identical to the bit.
if(NOT MSVC)
    target_compile_options(minimoop_blep_tables PRIVATE -O3 -ffp-contract=fast)
endif()

# ---------------------------------------------------------------------------
# Plugin
# ---------------------------------------------------------------------------
if(MINIMOOP_BUILD_PLUGIN)
    FetchContent_Declare(JUCE
        GIT_REPOSITORY https://github.com/juce-framework/JUCE.git
        GIT_TAG        9.0.5
        GIT_SHALLOW    TRUE)
    FetchContent_MakeAvailable(JUCE)

    # Panel assets (wood texture) and the built-in Factory sound bank
    juce_add_binary_data(MiniMoopAssets
        HEADER_NAME MiniMoopAssets.h
        NAMESPACE MiniMoopAssets
        SOURCES resources/wood.jpg resources/leather.jpg resources/brushed.jpg presets/Factory.json)
    set_target_properties(MiniMoopAssets PROPERTIES POSITION_INDEPENDENT_CODE ON)

    juce_add_plugin(MiniMoop
        COMPANY_NAME              "Zazart"
        BUNDLE_ID                 "com.zazart.minimoop"
        PLUGIN_MANUFACTURER_CODE  Zzrt
        PLUGIN_CODE               MMop
        FORMATS                   VST3 AU Standalone
        PRODUCT_NAME              "Mini Moop"
        ICON_BIG                  resources/icon.png        # 1024 x 1024, rendered from drawLogo by MiniMoopSnapshot
        ICON_SMALL                resources/icon_small.png  # 256 x 256
        IS_SYNTH                  TRUE
        NEEDS_MIDI_INPUT          TRUE
        NEEDS_MIDI_OUTPUT         FALSE
        IS_MIDI_EFFECT            FALSE
        EDITOR_WANTS_KEYBOARD_FOCUS FALSE
        COPY_PLUGIN_AFTER_BUILD   ${MINIMOOP_COPY_PLUGIN_AFTER_BUILD}
        VST3_CATEGORIES           Instrument Synth
        AU_MAIN_TYPE              kAudioUnitType_MusicDevice)

    target_sources(MiniMoop PRIVATE
        src/PluginProcessor.cpp
        src/PluginEditor.cpp
        src/Parameters.cpp
        src/SoundBank.cpp
        src/ui/PanelLookAndFeel.cpp
        src/ui/Panel.cpp
        src/ui/PanelTextures.cpp
        src/ui/AboutBox.cpp
        src/ui/BankManager.cpp
        src/ui/SettingsBox.cpp)

    target_compile_definitions(MiniMoop PUBLIC
        MINIMOOP_VERSION_STRING="${PROJECT_VERSION}"
        MINIMOOP_BUILD_DATE="${MINIMOOP_BUILD_DATE}"
        JUCE_WEB_BROWSER=0
        JUCE_USE_CURL=0
        JUCE_VST3_CAN_REPLACE_VST2=0)

    target_link_libraries(MiniMoop
        PRIVATE
            minimoop_dsp
            MiniMoopAssets
            juce::juce_audio_utils
            juce::juce_dsp
        PUBLIC
            juce::juce_recommended_config_flags
            juce::juce_recommended_lto_flags
            juce::juce_recommended_warning_flags)

    # Headless UI snapshot tool (renders the editor to a PNG)
    juce_add_console_app(MiniMoopSnapshot PRODUCT_NAME "MiniMoopSnapshot")
    target_sources(MiniMoopSnapshot PRIVATE
        tools/snapshot/Snapshot.cpp
        src/PluginProcessor.cpp
        src/PluginEditor.cpp
        src/Parameters.cpp
        src/SoundBank.cpp
        src/ui/PanelLookAndFeel.cpp
        src/ui/Panel.cpp
        src/ui/PanelTextures.cpp
        src/ui/AboutBox.cpp
        src/ui/BankManager.cpp
        src/ui/SettingsBox.cpp)
    target_compile_definitions(MiniMoopSnapshot PRIVATE
        MINIMOOP_VERSION_STRING="${PROJECT_VERSION}"
        MINIMOOP_BUILD_DATE="${MINIMOOP_BUILD_DATE}"
        JUCE_WEB_BROWSER=0 JUCE_USE_CURL=0)
    target_link_libraries(MiniMoopSnapshot PRIVATE
        minimoop_dsp MiniMoopAssets juce::juce_audio_utils juce::juce_dsp
        juce::juce_recommended_config_flags juce::juce_recommended_warning_flags)

    # Rack Extension panel artwork (re/GUI2D), drawn with the plug-in's panel code
    juce_add_console_app(MiniMoopReArt PRODUCT_NAME "MiniMoopReArt")
    target_sources(MiniMoopReArt PRIVATE
        tools/re_art/ReArt.cpp
        src/PluginProcessor.cpp
        src/PluginEditor.cpp
        src/Parameters.cpp
        src/SoundBank.cpp
        src/ui/PanelLookAndFeel.cpp
        src/ui/Panel.cpp
        src/ui/PanelTextures.cpp
        src/ui/AboutBox.cpp
        src/ui/BankManager.cpp
        src/ui/SettingsBox.cpp)
    target_compile_definitions(MiniMoopReArt PRIVATE
        MINIMOOP_VERSION_STRING="${PROJECT_VERSION}"
        MINIMOOP_BUILD_DATE="${MINIMOOP_BUILD_DATE}"
        JUCE_WEB_BROWSER=0 JUCE_USE_CURL=0)
    target_link_libraries(MiniMoopReArt PRIVATE
        minimoop_dsp MiniMoopAssets juce::juce_audio_utils juce::juce_dsp
        juce::juce_recommended_config_flags juce::juce_recommended_warning_flags)

    # Headless audio renderer (one note of a patch to a WAV, for tools/compare)
    juce_add_console_app(MiniMoopRender PRODUCT_NAME "MiniMoopRender")
    target_sources(MiniMoopRender PRIVATE
        tools/render/Render.cpp
        src/PluginProcessor.cpp
        src/PluginEditor.cpp
        src/Parameters.cpp
        src/SoundBank.cpp
        src/ui/PanelLookAndFeel.cpp
        src/ui/Panel.cpp
        src/ui/PanelTextures.cpp
        src/ui/AboutBox.cpp
        src/ui/BankManager.cpp
        src/ui/SettingsBox.cpp)
    target_compile_definitions(MiniMoopRender PRIVATE
        MINIMOOP_VERSION_STRING="${PROJECT_VERSION}"
        MINIMOOP_BUILD_DATE="${MINIMOOP_BUILD_DATE}"
        JUCE_WEB_BROWSER=0 JUCE_USE_CURL=0)
    target_link_libraries(MiniMoopRender PRIVATE
        minimoop_dsp MiniMoopAssets juce::juce_audio_utils juce::juce_dsp
        juce::juce_recommended_config_flags juce::juce_recommended_warning_flags)
endif()

# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------
if(MINIMOOP_BUILD_TESTS)
    FetchContent_Declare(Catch2
        GIT_REPOSITORY https://github.com/catchorg/Catch2.git
        GIT_TAG        v3.16.1
        GIT_SHALLOW    TRUE)
    FetchContent_MakeAvailable(Catch2)

    add_executable(minimoop_tests
        tests/test_solver.cpp
        tests/test_spice_validation.cpp
        tests/test_ladder.cpp
        tests/test_vco.cpp
        tests/test_voice.cpp
        tests/test_extpreamp.cpp
        tests/test_contour.cpp
        tests/test_vca.cpp
        tests/test_filter_output.cpp
        tests/test_service_manual.cpp
        tests/test_noise_a440.cpp
        tests/test_portability.cpp)
    target_link_libraries(minimoop_tests PRIVATE minimoop_dsp Catch2::Catch2WithMain)
    target_compile_definitions(minimoop_tests PRIVATE
        MINIMOOP_SPICE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/tools/spice")
    if(MSVC)
        target_compile_options(minimoop_tests PRIVATE $<$<CONFIG:Release>:/O2>)
    elseif(CMAKE_BUILD_TYPE STREQUAL "Release")
        target_compile_options(minimoop_tests PRIVATE -O2)
    endif()

    enable_testing()
    include(CTest)
    list(APPEND CMAKE_MODULE_PATH ${catch2_SOURCE_DIR}/extras)
    include(Catch)
    catch_discover_tests(minimoop_tests)

    # Sound bank model (needs JUCE core, so only with the plugin)
    if(MINIMOOP_BUILD_PLUGIN)
        juce_add_console_app(minimoop_bank_tests PRODUCT_NAME "minimoop_bank_tests")
        target_sources(minimoop_bank_tests PRIVATE tests/test_soundbank.cpp src/SoundBank.cpp)
        target_include_directories(minimoop_bank_tests PRIVATE src)
        target_compile_definitions(minimoop_bank_tests PRIVATE
            JUCE_WEB_BROWSER=0 JUCE_USE_CURL=0 JUCE_STANDALONE_APPLICATION=1)
        target_link_libraries(minimoop_bank_tests PRIVATE
            MiniMoopAssets juce::juce_core juce::juce_data_structures Catch2::Catch2WithMain
            juce::juce_recommended_config_flags)
        catch_discover_tests(minimoop_bank_tests)
    endif()
endif()
