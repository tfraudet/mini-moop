format_version = "1.0"

-- The engine (the native object) is made again only when the UNIT changes:
-- drawing and calibrating the units takes a moment and happens at creation.
-- Each binding fires once when the device is created, so every extra source
-- here would build the units again: the sample rate and the QUALITY are
-- applied by the device itself, in RenderRealtime (no allocation needed).

rtc_bindings = {
	{ source = "/custom_properties/unitSeed", dest = "/global_rtc/new_instance" },
}

global_rtc = {
	new_instance = function(source_property_path, new_value)
		-- (Jukebox lets a binding read only its own source: the device reads
		-- the sample rate and the QUALITY in RenderRealtime.)
		local instance = jbox.make_native_object_rw("Instance", { new_value })
		jbox.store_property("/custom_properties/instance", instance)
	end,
}

rt_input_setup = {
	notify = {
		"/note_states/*",
		"/custom_properties/*",
		"/environment/master_tune",
		"/transport/request_reset_audio",
	}
}

sample_rate_setup = {
	native = {
		22050,
		44100,
		48000,
		88200,
		96000,
		192000,
	},
}
