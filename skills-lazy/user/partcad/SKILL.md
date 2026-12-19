---
name: partcad
description: >-
  PartCAD CLI (`pc` / `partcad`) — open-source CAD package manager for searching,
  importing, and exporting ready-made COTS 3D STEP/STL/OBJ/glTF/URDF/DXF parts and
  assemblies (fasteners, bearings, extrusions, electronics, connectors, robotics
  hardware) from public registries (`//pub/std`, `//pub/...`) without hand-coding
  standard parts from scratch. Backed by official upstream skills from partcad/partcad.
---

# PartCAD (`pc` / `partcad`) — COTS 3D Part Package Manager

Use PartCAD **first** whenever you need standard mechanical or electronic COTS 3D models (fasteners, bearings, rod ends, aluminum extrusions, motors, connectors, boards) instead of hand-coding them in FreeCAD/build123d.

## Local Setup

- **CLI**: `/home/dm/.local/bin/pc` and `/home/dm/.local/bin/partcad` (official standalone Linux x86_64 bundle, zero Python/venv conflicts).
- **Always pass `--no-ansi`** in scripts/agent commands and capture `2>&1` (logs go to stderr):
  ```bash
  pc --no-ansi version 2>&1
  ```

## Core Workflow (Reuse First)

### 1. Search Public Catalogs (`pc search`)
`pc search` matches a single case-insensitive keyword; run separate searches for concrete terms and union the results:
```bash
pc --no-ansi search parts -k "bearing" 2>&1
pc --no-ansi search parts -k "bolt" -P //pub/std 2>&1
pc --no-ansi search assemblies -k "motor" 2>&1
pc --no-ansi list packages //pub 2>&1
```

### 2. Inspect / Render Before Exporting
```bash
pc --no-ansi info -P <package> <name> 2>&1
mkdir -p /tmp/pc-render
pc --no-ansi render -t png -O /tmp/pc-render -P <package> <name> 2>&1
```

### 3. Export Ready-Made STEP / STL / OBJ / glTF / URDF / DXF
Export directly to any existing directory (`mkdir -p` first) without modifying `partcad.yaml`:
```bash
mkdir -p ./cots
pc --no-ansi export -t step -O ./cots -P //pub/std <part_name> 2>&1
pc --no-ansi export -t stl  -O ./cots -P //pub/std <part_name> -p length=30 2>&1
```
Supported formats: `step`, `brep`, `stl`, `3mf`, `obj`, `gltf`, `iges`, `urdf`, `svg`, `dxf`.

### 4. Initialize a Project Package & Import Parts
```bash
pc --no-ansi init 2>&1
pc --no-ansi add-dep <alias> <url_or_path> 2>&1
pc --no-ansi install 2>&1
```

## Official Upstream Reference Skills (`partcad/partcad`)

Full official upstream `SKILL.md` guides are bundled locally in `upstream/`:
- `upstream/sys-setup.md` — CLI installation & version pinning
- `upstream/sys-init.md` — Environment & package initialization
- `upstream/des-search.md` — Searching `//pub` catalogs & model sites
- `upstream/des-import.md` — Importing external STEP/STL/CAD files into a package
- `upstream/des-export.md` — Exporting STEP/STL/OBJ/glTF/URDF/DXF with parameters
- `upstream/ops-deps-add.md` — Managing package dependencies
