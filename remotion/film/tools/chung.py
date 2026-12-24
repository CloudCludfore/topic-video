"""Thiết lập Cycles + AgX chung cho mọi bối cảnh "film" (ảnh nướng và LUT màu phải cùng một bộ thiết lập)."""
import bpy


def settings(samples=64):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    p = bpy.context.preferences.addons["cycles"].preferences
    c = sc.cycles
    c.device = "CPU"
    for kind in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):  # phiên chạy nền không nhớ thiết bị: phải chọn lại
        try:
            p.compute_device_type = kind
        except TypeError:
            continue
        p.get_devices()
        if any(d.type == kind for d in p.devices):
            for d in p.devices:
                d.use = d.type == kind
            c.device = "GPU"
            break
    print("## thiết bị nướng:", c.device, [d.name for d in p.devices if d.use], flush=True)
    c.samples = samples
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces = 8, 4, 4, 6
    c.transparent_max_bounces, c.volume_bounces = 16, 0
    c.sample_clamp_indirect, c.sample_clamp_direct = 4, 0
    c.caustics_reflective = c.caustics_refractive = False
    c.blur_glossy = 0.5
    sc.render.use_persistent_data = True
    sc.render.resolution_percentage = 100
    v = sc.view_settings
    v.view_transform = "AgX"
    v.exposure = 0.45
    v.look = "AgX - Medium High Contrast"
