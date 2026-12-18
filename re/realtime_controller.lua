format_version = "1.0"

-- The engine (the native object) is made again when the sample rate, the
-- UNIT or the QUALITY changes: drawing and calibrating the units and choosing
-- the oversampling happen at creation, the only time Jukebox allows them.

rtc_bindings = {
	{ source = "/environment/system_sample_rate", dest = "/global_rtc/new_instance" },
	{ source = "/custom_properties/unitSeed", dest = "/global_rtc/new_instance" },
	{ source = "/custom_properties/quality", dest = "/global_rtc/new_instance" },
}

global_rtc = {
	new_instance = function(source_property_path, new_value)
		local sample_rate = jbox.load_property("/environment/system_sample_rate")
		local unit = jbox.load_property("/custom_properties/unitSeed")
		local quality = jbox.load_property("/custom_properties/quality")
		local instance = jbox.make_native_object_rw("Instance", { sample_rate, unit, quality })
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
