"""usage: blender -b film.blend -P cine_render.py -- outdir percent samples frames|all"""
import bpy, sys, os, time
out, pct, smp, frames = sys.argv[sys.argv.index("--")+1:][:4]
s = bpy.context.scene; pr = bpy.context.preferences.addons["cycles"].preferences
for kind in ("OPTIX", "CUDA"):          # chosen for this background process only
    try: pr.compute_device_type = kind
    except TypeError: continue
    pr.get_devices(); use = [d for d in pr.devices if d.type == kind]
    if use:
        for d in pr.devices: d.use = d.type == kind
        s.cycles.device = 'GPU'
        s.cycles.denoiser = 'OPTIX' if kind == "OPTIX" else 'OPENIMAGEDENOISE'; print("DEVICE", kind, [d.name for d in use]); break
else: print("DEVICE CPU")
s.render.resolution_percentage = int(pct); s.cycles.samples = int(smp); s.render.image_settings.file_format = 'PNG'
marks = sorted(s.timeline_markers, key=lambda m: m.frame)
todo = range(s.frame_start, s.frame_end+1) if frames == "all" else [int(f) for f in frames.split(",")]
for f in todo:
    p = os.path.join(out, f"f_{f:04d}.png")
    if os.path.exists(p): continue
    t = time.time(); s.frame_set(f); s.camera = [m for m in marks if m.frame <= f][-1].camera
    s.render.filepath = p; bpy.ops.render.render(write_still=True); print("FRAME", f, round(time.time()-t, 1), flush=True)
