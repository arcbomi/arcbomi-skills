---
name: pyvista
description: >-
  Publication-grade headless 3D FEA stress-contour, CFD velocity/pressure, mesh,
  and scientific visualization using PyVista 0.49.3 (VTK 9.7.2) + meshio 5.3.5 via
  `/home/dm/.local/bin/cad-python`. Use to render CalculiX (.frd/.vtk), Gmsh (.msh),
  or STL/OBJ 3D meshes with colormaps, streamlines, slices, deformed shapes, and
  scalar bars via true headless EGL (no X11/Xvfb required).
---

# PyVista 3D Visualization

GPU/EGL-accelerated offscreen 3D visualization for FEA stress contours, CFD fields, Gmsh meshes, and CAD geometry. Based on [`Soljourner/claude-engineering-skills`](https://github.com/Soljourner/claude-engineering-skills/tree/main/skills/packages/pyvista-visualization).

## Local Setup

- **Runner**: `/home/dm/.local/bin/cad-python` (`pyvista 0.49.3`, `vtk 9.7.2`, `meshio 5.3.5`)
- **True Headless EGL Command (no X11 / no Xvfb needed)**:
  ```bash
  VTK_DEFAULT_OPENGL_WINDOW=vtkEGLRenderWindow cad-python render_fea.py
  ```
- Always set `pv.OFF_SCREEN = True` and `pv.Plotter(off_screen=True, ...)` in headless scripts so rendering runs cleanly without `DISPLAY`.

### Headless 3D FEA Stress Contour Pattern

```python
import pyvista as pv
import numpy as np

pv.OFF_SCREEN = True
pl = pv.Plotter(off_screen=True, window_size=(1920, 1080))
pl.set_background("white")

# Load VTK/Gmsh/STL mesh (or build UnstructuredGrid from CalculiX .frd nodes/tets)
mesh = pv.read("model.vtk")  # or pv.from_meshio(meshio.read("mesh.msh"))
pl.add_mesh(
    mesh,
    scalars="von_mises_mpa",
    cmap="turbo",
    clim=[0, 172.5],
    smooth_shading=True,
    show_edges=False,
    scalar_bar_args={"title": "Von Mises Stress (MPa)", "vertical": True},
)
pl.camera_position = "iso"
pl.enable_anti_aliasing("ssaa")
pl.screenshot("fea_stress_3d.png")
pl.close()
```

---

## Core Capabilities for Engineering Visualization

### 3D Mesh Visualization

PyVista supports various mesh types essential for FEA and CFD:

- **Structured Grids**: Regular grids with curvilinear coordinates (`pv.StructuredGrid`)
- **Unstructured Grids**: Arbitrary cell types — tetrahedral, hexahedral, etc. (`pv.UnstructuredGrid`)
- **PolyData**: Surface meshes and point clouds (`pv.PolyData`)
- **Uniform Grids**: Regular Cartesian grids (`pv.ImageData`)

```python
import pyvista as pv
import numpy as np

pv.OFF_SCREEN = True
pv.set_plot_theme("document")

# Create structured grid
x = np.linspace(0, 1, 20)
y = np.linspace(0, 1, 15)
z = np.linspace(0, 0.5, 10)
X, Y, Z = np.meshgrid(x, y, z, indexing="ij")

grid = pv.StructuredGrid(X, Y, Z)
pl = pv.Plotter(off_screen=True)
pl.add_mesh(grid, show_edges=True)
pl.screenshot("grid.png")
pl.close()
```

### Scalar Field Visualization

Display stress, pressure, temperature, turbulence intensity, and other scalar quantities:

```python
pressure = 101325 + 50000 * np.exp(-((X - 0.5) ** 2 + (Y - 0.5) ** 2 + (Z - 0.25) ** 2) / 0.1)
grid["pressure"] = pressure.flatten(order="F")

plotter = pv.Plotter(off_screen=True)
plotter.add_mesh(
    grid.contour(isosurfaces=10, scalars="pressure"),
    cmap="coolwarm",
    show_scalar_bar=True,
    scalar_bar_args={"title": "Pressure [Pa]"},
)
plotter.screenshot("pressure_contours.png")
plotter.close()
```

### Vector Field Visualization (Glyphs)

Visualize velocity or displacement vectors using arrows:

```python
U = -0.5 * (Y - 0.5)
V = 0.5 * (X - 0.5)
W = 0.2 * np.sin(2 * np.pi * Z)

vectors = np.column_stack([U.flatten(order="F"), V.flatten(order="F"), W.flatten(order="F")])
grid["velocity"] = vectors

arrows = grid.glyph(orient="velocity", scale="velocity", factor=0.1)

plotter = pv.Plotter(off_screen=True)
plotter.add_mesh(
    arrows,
    cmap="viridis",
    show_scalar_bar=True,
    scalar_bar_args={"title": "Velocity [m/s]"},
)
plotter.screenshot("velocity_glyphs.png")
plotter.close()
```

### Streamlines

Trace flow pathlines through velocity fields:

```python
seed_points = pv.Disc(center=(0.5, 0.5, 0), inner=0.05, outer=0.3, normal=(0, 0, 1), r_res=6, c_res=12)

streamlines = grid.streamlines(
    vectors="velocity",
    source_center=(0.5, 0.5, 0),
    source_radius=0.3,
    n_points=50,
    max_time=10.0,
)

plotter = pv.Plotter(off_screen=True)
plotter.add_mesh(
    streamlines.tube(radius=0.005),
    cmap="jet",
    scalar_bar_args={"title": "Velocity Magnitude [m/s]"},
)
plotter.add_mesh(seed_points, color="red", point_size=10)
plotter.screenshot("streamlines.png")
plotter.close()
```

### Volume Rendering

Display 3D scalar fields with transparency:

```python
plotter = pv.Plotter(off_screen=True)
plotter.add_volume(
    grid,
    scalars="pressure",
    cmap="coolwarm",
    opacity="sigmoid",
    scalar_bar_args={"title": "Pressure [Pa]"},
)
plotter.screenshot("volume.png")
plotter.close()
```

### Slicing and Clipping

Extract 2D slices or clip regions from 3D domains:

```python
slices = grid.slice_orthogonal(x=0.5, y=0.5, z=0.25)

plotter = pv.Plotter(off_screen=True)
plotter.add_mesh(
    slices,
    scalars="pressure",
    cmap="RdBu_r",
    show_scalar_bar=True,
    scalar_bar_args={"title": "Pressure [Pa]"},
)
plotter.screenshot("slices.png")
plotter.close()

# Clip half of domain to see internal fields
clipped = grid.clip(normal="x", value=0.5)
```

### Deformed Shape Warping (FEA)

```python
warped = mesh.warp_by_vector("disp", factor=25.0)
```

## Camera Control & Multi-Viewport

```python
plotter = pv.Plotter(off_screen=True, shape=(1, 2), window_size=(1920, 960))

plotter.subplot(0, 0)
plotter.add_mesh(grid, scalars="speed", cmap="jet")
plotter.add_text("Velocity Magnitude", font_size=12)

plotter.subplot(0, 1)
plotter.add_mesh(grid, scalars="pressure", cmap="coolwarm")
plotter.add_text("Pressure", font_size=12)

plotter.link_views()
plotter.camera_position = "iso"  # or 'xy', 'xz', 'yz', [(pos), (focal), (up)]
plotter.screenshot("comparison.png")
plotter.close()
```

## Exporting & Saving

```python
# Save high-resolution static image
plotter.screenshot("figure.png", transparent_background=False, window_size=[1920, 1080])

# Save meshes with data
grid.save("results.vtk")
grid.save("results.vtu")  # VTK Unstructured Grid
grid.save("results.vtp")  # VTK PolyData
```

## Best Practices

1. **Always use EGL headless mode**: `VTK_DEFAULT_OPENGL_WINDOW=vtkEGLRenderWindow cad-python script.py` with `pv.OFF_SCREEN = True` and `off_screen=True`.
2. **Choose appropriate colormaps**: Stress/strain: `'turbo'` or `'viridis'`; Velocity: `'viridis'`, `'plasma'`, `'jet'`; Pressure/Temperature: `'coolwarm'`, `'RdBu_r'`; Turbulence: `'hot'`, `'inferno'`.
3. **Consistent scales**: Set `clim=[vmin, vmax]` when comparing multiple load cases.
4. **Publication quality**: Enable `plotter.enable_anti_aliasing("ssaa")` and `smooth_shading=True`.
5. **Optimize large datasets**: Use `mesh.decimate(0.5)` or `plotter.enable_eye_dome_lighting()`.

## References & Examples

- **[reference.md](reference.md)** — Complete PyVista objects, mesh types, plotting options, camera, colormaps, performance tuning
- **[examples.py](examples.py)** — Runnable CFD/3D visualization scripts
