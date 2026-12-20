# Blender Lambo

A Lamborghini-inspired supercar modelled in Blender 5.2, an autumn forest road
based on a reference photo, and a 13-second cinematic driving film with sound.
The car is an original design; it is not a copy of a real model.

## Files

| Path | What it is |
|---|---|
| `Lambo.blend` | Main scene: the smooth supercar on the forest road, with a photo-style camera. Saved at 22:32 on 16 Dec 2026. |
| `blender_prj/Lambo.blend` | An earlier save of the main scene, from 21:22 on 16 Dec 2026. |
| `blender_prj/lambo_scene.blend` | The scene copy the film was built from. |
| `blender_prj/lambo_cinematic.blend` | The film project: the long road, driving animation and four shot cameras. |
| `lambo_cinematic.mp4` | The film without sound. |
| `lambo_cinematic_sound.mp4` | The film with engine, road and wind sounds and a cinematic score. |
| `lambo_cinematic_engine_only.mp4` | The film with car and environment sounds only, no score. |
| `ref/`, `images/` | Reference photos. |
| `scripts/` | Python scripts that built the forest, the film and the soundtrack. |

Hidden collections in the main scene keep the earlier designs: a simple red
car (`Car`), a low-detail supercar (`Supercar`) and a studio setup (`Studio HD`).

## Scripts

- `scripts/forest_road.py` builds the forest road, fallen leaves, trees, daylight
  and photo camera in the open Blender scene. Run it from Blender's Text Editor.
- `scripts/cine_build.py` turns a saved scene into the film project:

  ```
  blender -b blender_prj/lambo_scene.blend -P scripts/cine_build.py -- blender_prj/lambo_cinematic.blend
  ```

- `scripts/cine_render.py` renders the film frames on the graphics card (OptiX,
  else CUDA, else the processor). Arguments: output folder, resolution percent,
  samples, and either `all` or a comma-separated list of frames:

  ```
  blender -b blender_prj/lambo_cinematic.blend -P scripts/cine_render.py -- frames 100 80 all
  ```

  Then join the frames into a video with ffmpeg, at 24 frames per second.
- `scripts/sound.py` creates the soundtrack (`mix_full.wav` and `mix_engine.wav`)
  with NumPy and SciPy: `python scripts/sound.py <output folder>`.

## The film

13 seconds at 24 fps, 1920 x 804 inside a 1920 x 1080 frame, rendered with Cycles.

1. Fly-by: a low roadside camera as the car rushes past (0-3 s)
2. Side tracking shot along the car (3-6 s)
3. Front chase (6-9.5 s)
4. Rising rear shot as the car drives away (9.5-13 s)

## Git

Large files (`.blend`, video, audio and images) are stored with Git LFS.
Blender backup files (`*.blend1`) and rendered frame folders are ignored.
