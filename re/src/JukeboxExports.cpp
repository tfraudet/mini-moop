// Mini Moop - circuit-simulation synthesizer
// Copyright (c) 2026 Thierry Fraudet
//
// SPDX-License-Identifier: MIT
// See the LICENSE file at the root of this repository.

// The two entry points Jukebox calls.

#include "Jukebox.h"
#include "ReDevice.h"

#include <cstring>

void* JBox_Export_CreateNativeObject (const char iOperation[], const TJBox_Value iParams[], TJBox_UInt32 iCount)
{
    // realtime_controller.lua: make_native_object_rw("Instance", { unit }).
    // The sample rate and the QUALITY are read in the first batch
    // (ReDevice::renderBatch): a binding may read only its own source.
    if (std::strcmp (iOperation, "Instance") == 0 && iCount == 1)
        return new mmre::ReDevice (44100.0,
                                   1 + int (JBox_GetNumber (iParams[0])), // UNIT step 0..998 -> unit 1..999
                                   1);
    JBOX_ASSERT_MESSAGE (false, "Unknown operation passed to CreateNativeObject");
    return nullptr;
}

void JBox_Export_RenderRealtime (void* privateState, const TJBox_PropertyDiff iPropertyDiffs[], TJBox_UInt32 iDiffCount)
{
    if (privateState == nullptr)
        return;
    static_cast<mmre::ReDevice*> (privateState)->renderBatch (iPropertyDiffs, iDiffCount);
}
