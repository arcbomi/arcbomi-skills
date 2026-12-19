---
name: freecad
description: >-
  Headless CLI execution and Python CAD scripting for FreeCAD 26.3.0+. Covers running
  scripts via `freecadcmd` and `freecad -c`, Part B-Rep modeling, PartDesign parametric
  Body/Sketch/Pad/Pocket workflows (`AttachmentSupport`, Datum Planes), exporting
  STEP/STL/DXF/SVG/FCStd, `FeaturePython` scripted objects, and TNP-safe modeling practices.
  Use when creating, modifying, inspecting, or converting CAD models in FreeCAD via Python/CLI.
---

# FreeCAD Headless & Python Scripting

Use FreeCAD in headless console mode with Python scripts—no GUI or external server required.

## Local CLI Setup (FreeCAD 26.3.0)

- **Headless runner (recommended)**: `/home/dm/.local/bin/freecadcmd` (wrapper around `/home/dm/.local/bin/freecad` -> FreeCAD 26.3.0 AppImage)
  ```bash
  freecadcmd script.py < /dev/null
  ```
- **Console mode**: launches Python REPL after running `script.py`; always close stdin (`< /dev/null`) so it exits on EOF instead of hanging:
  ```bash
  freecad -c script.py < /dev/null
  ```
- **Passing script arguments**: place custom arguments after `--`:
  ```bash
  freecadcmd build.py < /dev/null -- --width 80 --out model.step
  ```
  ```python
  import sys
  args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
  ```

> **Note**: Do NOT pass inline Python code to `freecadcmd -c "..."`—FreeCAD treats `-c` as console mode (expecting a file path), not Python's `-c`. Always write a `.py` file and run `freecadcmd script.py < /dev/null`.

## Headless Python Rules

1. **Units**: Internal coordinates are **millimeters (mm)** and angles are **degrees**.
2. **Never assume GUI**: Only import `FreeCADGui` / access `.ViewObject` inside `if App.GuiUp:`.
3. **Recompute**: Always call `doc.recompute()` after creating or modifying features before reading `.Shape`, `.Volume`, or exporting.
4. **Validate geometry**: Check `shape.isValid()` after booleans/fillets; oversize fillets or coplanar boolean faces are the most common failure causes (extend cutting cylinders slightly past faces, e.g. `-2` to `thickness + 2`).
5. **FreeCAD 1.0+ / 26.3+ API**: Use `sketch.AttachmentSupport = [(plane, "")]` (the legacy `.Support` attribute was removed).

## Example 1: `Part` B-Rep Solid + Fillets + Booleans

Fastest approach for CSG primitives, programmatic holes, and direct shapes:

```python
import FreeCAD as App
import Part

doc = App.newDocument("Plate")
length, width, thickness, r_hole, margin = 120.0, 80.0, 10.0, 4.0, 12.0

base = Part.makeBox(length, width, thickness)

# Fillet the 4 vertical edges
z_axis = App.Vector(0, 0, 1)
v_edges = [
    e for e in base.Edges
    if hasattr(e.Curve, "Direction") and abs(e.Curve.Direction.dot(z_axis)) > 0.999
]
plate = base.makeFillet(margin * 0.8, v_edges)

# Cut 4 corner mounting holes (extend Z beyond faces to avoid coplanar artifacts)
centers = [(margin, margin), (length - margin, margin),
           (length - margin, width - margin), (margin, width - margin)]
holes = [Part.makeCylinder(r_hole, thickness + 4.0, App.Vector(x, y, -2.0), z_axis)
         for x, y in centers]
fused_holes = holes[0].fuse(holes[1:]) if len(holes) > 1 else holes[0]
plate = plate.cut(fused_holes)

obj = doc.addObject("Part::Feature", "MountingPlate")
obj.Shape = plate
doc.recompute()
assert obj.Shape.isValid()
```

## Example 2: TNP-Safe `PartDesign` Parametric Body

Use `PartDesign::Body` with Sketches attached to base/datum planes (never to generated faces):

```python
import FreeCAD as App
import Part
import Sketcher

doc = App.newDocument("Bracket")
body = doc.addObject("PartDesign::Body", "Body")

# 1. Base sketch on XY_Plane
sk1 = body.newObject("Sketcher::SketchObject", "BaseSketch")
sk1.AttachmentSupport = [(doc.XY_Plane, "")]
sk1.MapMode = "FlatFace"

pts = [App.Vector(-30, -20, 0), App.Vector(30, -20, 0),
       App.Vector(30, 20, 0), App.Vector(-30, 20, 0)]
for i in range(4):
    sk1.addGeometry(Part.LineSegment(pts[i], pts[(i + 1) % 4]), False)
# Add Coincident constraints AFTER all segments exist
for i in range(4):
    sk1.addConstraint(Sketcher.Constraint("Coincident", i, 2, (i + 1) % 4, 1))
sk1.addConstraint(Sketcher.Constraint("Horizontal", 0))
sk1.addConstraint(Sketcher.Constraint("Horizontal", 2))
sk1.addConstraint(Sketcher.Constraint("Vertical", 1))
sk1.addConstraint(Sketcher.Constraint("Vertical", 3))
sk1.addConstraint(Sketcher.Constraint("DistanceX", 0, 1, 0, 2, 60.0))
sk1.addConstraint(Sketcher.Constraint("DistanceY", 1, 1, 1, 2, 40.0))
sk1.addConstraint(Sketcher.Constraint("Symmetric", 0, 1, 1, 2, -1, 1))

pad = body.newObject("PartDesign::Pad", "BasePad")
pad.Profile = sk1
pad.Length = 10.0

# 2. TNP-safe Datum Plane offset from XY_Plane (not mapped to Pad face)
datum = body.newObject("PartDesign::Plane", "TopDatum")
datum.AttachmentSupport = [(doc.XY_Plane, "")]
datum.MapMode = "FlatFace"
datum.AttachmentOffset = App.Placement(App.Vector(0, 0, 10.0), App.Rotation())

# 3. Pocket sketch on Datum Plane
sk2 = body.newObject("Sketcher::SketchObject", "HoleSketch")
sk2.AttachmentSupport = [(datum, "")]
sk2.MapMode = "FlatFace"
sk2.addGeometry(Part.Circle(App.Vector(0, 0, 0), App.Vector(0, 0, 1), 8.0), False)
sk2.addConstraint(Sketcher.Constraint("Coincident", 0, 3, -1, 1))
sk2.addConstraint(Sketcher.Constraint("Radius", 0, 8.0))

pocket = body.newObject("PartDesign::Pocket", "CenterHole")
pocket.Profile = sk2
pocket.Type = "ThroughAll"

doc.recompute()
assert sk1.solve() == 0 and sk2.solve() == 0  # 0 DoF = fully constrained
assert body.Shape.isValid()
```

## Exporting (STEP, STL, DXF, SVG, FCStd)

Always call `doc.recompute()` first. Export the `Body` or final `Part::Feature` (not intermediate features):

```python
import Import
import MeshPart
import importDXF
import importSVG

# Native FreeCAD project
doc.saveAs("model.FCStd")

# STEP (exact B-Rep solid for CAD/CAM)
Import.export([body], "model.step")

# STL (high-resolution mesh for 3D printing; tune LinearDeflection in mm)
mesh = MeshPart.meshFromShape(Shape=body.Shape, LinearDeflection=0.02, AngularDeflection=0.1)
mesh.write("model.stl")

# 2D DXF / SVG (from Sketches, Draft objects, or 2D Shape2DView projections)
importDXF.export([sk1], "profile.dxf")
importSVG.export([sk1], "profile.svg")
```

To project a 3D solid onto a 2D plane before DXF/SVG export, use `Draft.make_shape2dview(body, App.Vector(0, 0, 1))` + `doc.recompute()` and export the resulting `Shape2DView` object.

## TNP-Safe & Parametric Best Practices

1. **Attach to Origin or Datum Planes**: Attach sketches to `XY_Plane`/`XZ_Plane`/`YZ_Plane` or `PartDesign::Plane` (`Datum`) offsets—never directly to generated faces (`Face6`).
2. **Cross-body references**: Use `PartDesign::SubShapeBinder` instead of direct face links across bodies.
3. **One solid per Body**: A `PartDesign::Body` must form a single contiguous solid; use multiple Bodies or `Part` booleans for multi-part models.
4. **Fully constrain sketches**: Verify `sketch.solve() == 0` (0 degrees of freedom).
5. **Dress-ups last**: Apply `PartDesign::Fillet` and `PartDesign::Chamfer` at the end of the feature tree.

## References

- [topological_scripting.md](./references/topological_scripting.md) — OpenCASCADE B-Rep hierarchy, `Part` primitives, booleans, wires/faces, sub-element inspection
- [python_api_reference.md](./references/python_api_reference.md) — Document management, Vectors/Placements/Rotations, dynamic properties, units
- [scripted_objects.md](./references/scripted_objects.md) — Custom parametric `FeaturePython` classes and serialization
- [modeling_best_practices.md](./references/modeling_best_practices.md) — TNP mitigation hierarchy and 10 parametric modeling rules
- [file_formats_interop.md](./references/file_formats_interop.md) — `.FCStd` structure, STEP/IGES/DXF/SVG/STL/3MF workflows
