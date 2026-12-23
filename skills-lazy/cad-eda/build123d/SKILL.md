---
name: build123d
description: >-
  Modern Pythonic B-Rep 3D CAD modeling using build123d 0.14.0 (OpenCASCADE 8.0.1)
  plus ezdxf 1.4.5 via `/home/dm/.local/bin/cad-python`. Use for parametric mechanical
  parts, assemblies, sheet metal, frames, fillets/chamfers, B-Rep interference checks,
  gears, fasteners, and exporting STEP/STL/GLB/3MF/DXF/SVG without FreeCAD GUI
  overhead. Backed by references and 34 runnable examples from rawwerks/VibeCAD.
---

# build123d CAD Modeling

Clean, concise Pythonic B-Rep CAD powered by OpenCASCADE 8.0.1 (`cadquery-ocp`), bundled with `ezdxf`, `numpy`, `meshio`, and `pyvista`. Enhanced with references, examples, and inspection harness from [`rawwerks/VibeCAD`](https://github.com/rawwerks/VibeCAD/tree/main/plugins/build123d/skills/build123d).

## Local Setup

- **Runner**: `/home/dm/.local/bin/cad-python` (CPython 3.12.16, `/home/dm/.local/share/cad-cli/.venv`)
- **Pre-installed packages**: `build123d 0.14.0`, `ezdxf 1.4.5`, `meshio 5.3.5`, `pyvista 0.49.3`, `numpy 2.5.5`, `matplotlib 3.11.2`, `pillow 13.0.0`
- **Run any local script directly** (no `uvx` download overhead):
  ```bash
  cad-python script.py
  ```
- *(Optional extras)* Only if you need `bd_warehouse` or `gggears` without installing into the local venv:
  `uvx --from build123d --with bd_warehouse python script.py`
- **Units & Validation**: Units are **mm** and **degrees**. Always verify `part.is_valid` and `part.volume > 0` before export, and check exact B-Rep interference with `inter = part_a & part_b`.

---

## Critical: Imports

All exports are in the **main module**:

```python
from build123d import Sphere, Box, Cylinder, export_gltf, export_step, export_stl
```

**NEVER** use `from build123d.exporters import ...` — this module does not exist.

## Quick Start Examples

### Algebra Mode

```python
#!/usr/bin/env python3
from build123d import Sphere, Box, export_gltf, export_step, Pos

sphere = Sphere(radius=20)
box = Pos(15, 0, 0) * Box(10, 10, 10)
result = sphere + box

assert result.is_valid and result.volume > 0
export_step(result, "./model.step")
export_gltf(result, "./model.glb", binary=True)
```

### Builder Mode & Interference Check

```python
from build123d import *

with BuildPart() as bracket:
    Box(120, 80, 10)
    fillet(bracket.edges().filter_by(Axis.Z), radius=8)
    with Locations((-45, -25), (45, -25), (45, 25), (-45, 25)):
        Hole(radius=4.5)

assert bracket.part.is_valid
export_step(bracket.part, "bracket.step")
export_stl(bracket.part, "bracket.stl", tolerance=0.05)

# Assemblies & exact B-Rep clash detection
asm = Compound(label="Assembly", children=[part_a, part_b])
inter = part_a & part_b
clash_vol_mm3 = inter.volume if inter else 0.0
```

## Geometry Inspection

```python
def inspect(shape):
    bbox = shape.bounding_box()
    print(f"Size: {bbox.max.X - bbox.min.X:.1f} x {bbox.max.Y - bbox.min.Y:.1f} x {bbox.max.Z - bbox.min.Z:.1f}")
    print(f"Volume: {shape.volume:.1f}")
    print(f"Faces: {len(shape.faces())}, Edges: {len(shape.edges())}")
```

A full inspection harness is available in `scripts/harness.py`.

## Quick Reference

### Shapes
```python
Box(length, width, height)
Sphere(radius=20)
Cylinder(radius=10, height=25)
Cone(bottom_radius=15, top_radius=5, height=20)
Torus(major_radius=20, minor_radius=5)
```

### Boolean Operations
```python
union = shape1 + shape2           # Fuse
difference = shape1 - shape2      # Cut
intersection = shape1 & shape2    # Common volume
```

### Positioning
```python
from build123d import Pos, Rot
moved = Pos(x, y, z) * shape      # Translate
rotated = Rot(rx, ry, rz) * shape # Rotate (degrees)
```

### Export
```python
export_gltf(shape, "./out.glb", binary=True)  # GLB for web
export_step(shape, "./out.step")              # CAD interchange
export_stl(shape, "./out.stl")                # 3D printing / Blender
```

## Bundled References & Examples (`rawwerks/VibeCAD`)

- `references/quick-reference.md` — Core shapes, booleans, transforms, exports
- `references/advanced-patterns.md` — Builder mode, edge filtering, loft, sweep, revolve
- `references/bd-warehouse-reference.md` — Threads, fasteners, pipes, flanges, bearings
- `references/gggears-reference.md` — Spur, helical, bevel, planetary, cycloid gears & racks
- `references/examples/` — 34 runnable examples (`01_simple_shapes.py`–`27_profile_vs_primitives.py`, `loft.py`, `vase.py`, `tea_cup.py`, `roller_coaster.py`, `packed_boxes.py`, `toy_truck.py`, `dual_color_3mf.py`)
- `scripts/harness.py` — Geometry inspection & GLB export harness

## Local Pipeline Pairing
- Pair with **Blender** (`blender --background --python`) for photorealistic studio renders of exported `.stl`/`.obj` meshes.
- Pair with **LibreCAD** (`librecad dxf2pdf` / `ezdxf`) for 1:1 laser-cut DXF verification.
