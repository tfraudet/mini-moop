format_version = "1.0"

-- Changing this file requires a Reason/Recon restart.

long_name = "Mini Moop Monosynth"  -- max 40 characters; a descriptive suffix (checklist)
medium_name = "Mini Moop"     -- max 20
short_name = "MiniMoop"       -- max 10

-- Permanent: identifies the device in songs and the Shop.
product_id = "com.zazart.MiniMoop"
manufacturer = "Zazart"
version_number = "1.0.0d3"  -- bump the dN after changing the patches (Reason indexes them per version)

device_type = "instrument"
device_categories = { "Synth" }
supports_patches = true
default_patch = "/Public/Basic/Init.repatch"
accepts_notes = true
auto_create_track = true
auto_create_note_lane = true
supports_performance_automation = true
device_height_ru = 5
automation_highlight_color = { r = 255, g = 196, b = 0 }
