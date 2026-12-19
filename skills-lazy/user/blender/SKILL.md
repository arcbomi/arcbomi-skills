---
name: blender
description: >-
  Headless 3D photorealistic studio rendering, PBR shading, CAD mesh (.stl/.obj/.glb)
  visualization, cutaways, and exploded-view animations using Blender 5.2.6 LTS
  (`/home/dm/.local/bin/blender --background --python`), backed by 95 specialist
  skills from arjun988/blender-skills (rendering, lighting, materials, cinematography,
  hard-surface, compositing, export-pipeline, and lookdev).
---

# Blender 5.2.6 LTS + Blender Skills Pack

Headless Python studio rendering for CAD/engineering assets paired with specialist workflows from [`arjun988/blender-skills`](https://github.com/arjun988/blender-skills).

## Local Setup

- **Binary**: `/home/dm/.local/bin/blender` → `/home/dm/.local/opt/blender/blender` (`Blender 5.2.6 LTS`)
- **Headless runner**:
  ```bash
  blender --background --python render_script.py
  # Pass custom script args after --
  blender --background --python render_script.py -- --in model.obj --out hero.png
  ```
- **Verified Render Engines & Hardware Acceleration (Blender 5.2.6 LTS on this host: NVIDIA GeForce MX350 2 GiB + Intel i5-10210U)**:
  - **EEVEE (`BLENDER_EEVEE`) on NVIDIA MX350 via PRIME Offload (Fastest — ~5–8 s @ 1080p warm)**:
    Requires `DISPLAY=:0` + PRIME offload env vars (Blender 5.2 engine ID is `'BLENDER_EEVEE'`, NOT `'BLENDER_EEVEE_NEXT'`):
    ```bash
    DISPLAY=:0 __NV_PRIME_RENDER_OFFLOAD=1 __GLX_VENDOR_LIBRARY_NAME=nvidia \
      /home/dm/.local/bin/blender --background --python render_script.py
    ```
    *Headless fallback (no `DISPLAY`)*: `BLENDER_EEVEE` still works completely headless via Mesa EGL on Intel UHD Graphics (~21 s @ 1080p warm). Do **not** set `__EGL_VENDOR_LIBRARY_FILENAMES=.../10_nvidia.json` without `DISPLAY` (segfaults in headless EGL init). Note: first run compiles & caches GLSL shaders (~60 s cold, ~8 s warm thereafter); Cycles `obj.is_shadow_catcher = True` is ignored in EEVEE (hide or blend floor into backdrop for EEVEE previews).
  - **Cycles `CUDA` GPU (`NVIDIA GeForce MX350` + OpenImageDenoise — Recommended for Photorealistic Studio Finals, 2.17× faster than CPU)**:
    Use `CUDA` rather than `OPTIX` on MX350 (Pascal GP107 has no RT cores; CUDA is faster and avoids OptiX overhead). Always fetch `cycles.preferences` **after** `bpy.ops.wm.read_factory_settings(...)` and call `prefs.get_devices()`:
    ```python
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "CUDA"
    prefs.get_devices()
    for dev in prefs.devices:
        dev.use = (dev.type == "CUDA")
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    scene.cycles.samples = 24  # fast studio final; 48–64 for hero close-ups
    ```
  - **Cycles `CPU` (Fallback only — ~2.2× slower than CUDA)**:
    `scene.render.engine = 'CYCLES'`, `scene.cycles.device = 'CPU'`.
  - **Verified 1920×1080 CAD Studio Benchmarks (`sonalytulpar_v33_neutral.obj`, 24 PBR materials, 4 studio lights, AgX + bloom)**:
    - `BLENDER_EEVEE` (NVIDIA MX350 PRIME, 16 / 32 samples, warm cache): **5.28 s / 7.76 s** render
    - `BLENDER_EEVEE` (headless Intel UHD EGL, 32 samples, warm cache): **20.66 s** render
    - `CYCLES` `CUDA` (NVIDIA MX350, 24 samples + OIDN): **71.28 s** render
    - `CYCLES` `OPTIX` (NVIDIA MX350, 24 samples + OIDN): **75.37 s** render
    - `CYCLES` `CPU` (i5-10210U, 24 samples + OIDN): **154.51 s** render
- **Native C++ Importers (Blender 4+/5+)**:
  Use `bpy.ops.wm.obj_import(filepath="model.obj")` and `bpy.ops.wm.stl_import(filepath="model.stl")` (legacy `import_scene.obj` / `import_mesh.stl` were removed).

## Minimal Headless CAD-to-Studio Render Script

```python
import bpy

# Clear default scene FIRST (resets addon preferences!)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# Enable Cycles CUDA GPU (NVIDIA GeForce MX350) + OpenImageDenoise
scene.render.engine = "CYCLES"
scene.cycles.device = "GPU"
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "CUDA"
prefs.get_devices()
for dev in prefs.devices:
    dev.use = (dev.type == "CUDA")

scene.cycles.samples = 24
scene.cycles.use_denoising = True
scene.cycles.denoiser = "OPENIMAGEDENOISE"
scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080
scene.render.image_settings.file_format = "PNG"

# Import CAD OBJ/STL (Blender 5.2 native C++ importers)
bpy.ops.wm.obj_import(filepath="model.obj")  # or bpy.ops.wm.stl_import(filepath="model.stl")

# Camera + key studio area light
cam_data = bpy.data.cameras.new("Camera")
cam = bpy.data.objects.new("Camera", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
cam.location = (3.0, -3.0, 2.2)

light_data = bpy.data.lights.new("KeyLight", type="AREA")
light_data.energy = 800
light_data.size = 2.5
light = bpy.data.objects.new("KeyLight", light_data)
scene.collection.objects.link(light)
light.location = (4.0, -2.5, 4.5)

scene.render.filepath = "studio_hero.png"
bpy.ops.render.render(write_still=True)
```

## Specialist Skills Index (`arjun988/blender-skills`)

All 95 specialist skills and shared pipeline references are installed locally under `skills/`. Consult `SKILLS_GUIDE.md` for the full decision tree, or load the relevant specialist directly:

### Core Studio, Lookdev & Export
- `skills/blender-director/SKILL.md` — Pipeline planning, skill routing, production briefs
- `skills/rendering/SKILL.md` — Cycles/EEVEE sampling, denoising, render passes, AgX color management
- `skills/lighting/SKILL.md` — Three-point studio lighting, Kelvin color temp, HDRI, volumetrics
- `skills/materials/SKILL.md` — Principled BSDF PBR value ranges (metal, plastic, rubber, glass), procedural wear/dirt
- `skills/camera-cinematography/SKILL.md` — Lens focal lengths, framing, DoF, turntables
- `skills/compositing/SKILL.md` — Beauty passes, glare, color grading
- `skills/lookdev/SKILL.md` — Shading & lighting validation loops
- `skills/archviz/SKILL.md` — Architectural & industrial visualization

### Modeling & Pipeline
- `skills/blender-modeler/SKILL.md` — Scene collections, modifiers, cleanup
- `skills/hard-surface/SKILL.md` — Mechanical/industrial bevels, panel lines, booleans
- `skills/prop-artist/SKILL.md` · `skills/vehicle-artist/SKILL.md` · `skills/environment-artist/SKILL.md`
- `skills/geometry-nodes/SKILL.md` · `skills/procedural-modeling/SKILL.md`
- `skills/uv-workflow/SKILL.md` · `skills/texture-workflow/SKILL.md`
- `skills/asset-optimization/SKILL.md` · `skills/export-pipeline/SKILL.md` · `skills/qa-review/SKILL.md`

### Shared References
- `skills/references/asset-pipeline.md`
- `skills/references/naming-conventions.md`
- `skills/references/polycount-budgets.md`
- `skills/references/validation-checklist.md`
- `skills/references/reference-image-match.md`

## Headless CAD Best Practices
- Export `.obj` + `.mtl` from FreeCAD or `build123d` to preserve part-level material slots (brushed aluminum, matte black, emissive LEDs, solar blue).
- Use `BLENDER_EEVEE` (`DISPLAY=:0 __NV_PRIME_RENDER_OFFLOAD=1 __GLX_VENDOR_LIBRARY_NAME=nvidia`) for rapid framing/lookdev iteration (~5–8 s @ 1080p warm), and `CYCLES` on `CUDA` GPU with `scene.view_settings.view_transform = "AgX"` and `scene.cycles.use_denoising = True` (`OPENIMAGEDENOISE`) so 24–48 GPU samples produce crisp, noise-free studio renders in ~70–130 s.
- When adapting recipes from `skills/*/SKILL.md` (which target interactive/MCP sessions), translate scene operations into headless `bpy` Python scripts executed via `blender --background --python`.
