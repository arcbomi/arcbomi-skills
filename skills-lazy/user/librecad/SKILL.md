---
name: librecad
description: "Use for 2D CAD / DXF / DWG workflows without GUI manual clicking: batch exporting DXF to PDF, PNG, or SVG with the local LibreCAD v2.2.1.6 CLI (`librecad dxf2pdf`, `dxf2png`, `dxf2svg`), generating or modifying DXF drawings programmatically with Python `ezdxf`, converting DWG via external tools, or troubleshooting LibreCAD headless X11/Qt display, CJK fonts, dimensions, and hatching."
license: MIT
metadata:
  category: cad
  tags: "2d, cad, dxf, dwg, ezdxf, cli, pdf, svg, png"
---

# LibreCAD (CLI & `ezdxf` Workflows)

Open-source 2D CAD (`libdxfrw` DXF engine). LibreCAD has **no built-in scripting engine** (do not invent `--script`): use the `librecad` CLI subcommands for rendering/export and Python `ezdxf` for programmatic DXF creation or editing.

## Local Setup & Display Caveat

- **Binary**: `/home/dm/.local/bin/librecad` (`LibreCAD v2.2.1.6` AppImage)
- **Supported CLI subcommands**: `dxf2pdf`, `dxf2png`, `dxf2svg` (no `dwg2*` subcommands in this build)
- **Top-level flags**: `-h`/`--help`, `-d`/`--debug <0-6>` (`-v`/`--version` belongs on subcommands, e.g. `librecad dxf2pdf -v`; passing `-v` at top level launches the GUI)

> **CRITICAL — X11 Required (`xcb` only, no `offscreen`)**:
> This AppImage bundles only the `xcb` Qt platform plugin (`QT_QPA_PLATFORM=offscreen` fails).
> - Run with an active display: `DISPLAY=:0 librecad dxf2pdf ...`
> - Or wrap headless runs with Xvfb: `xvfb-run -a librecad dxf2pdf ...`
> - For purely headless DXF creation, inspection, or geometry transformation without X11, use Python `ezdxf`.

---

## CLI Export Commands

### 1. DXF → PDF (`dxf2pdf`)

```bash
DISPLAY=:0 librecad dxf2pdf [options] <dxf_files>
```

| Option | Purpose |
|---|---|
| `-a, --fit` | Auto-fit and center drawing to page |
| `-c, --center` | Auto-center drawing on page |
| `-k, --grayscale` | Print grayscale |
| `-m, --monochrome` | Print monochrome (black/white) |
| `-p, --paper <WxH>` | Paper size in mm (Width x Height, e.g. `297x210`) |
| `-r, --resolution` | Output resolution (DPI) |
| `-s, --scale <double>` | Output scale (e.g. `0.01` for 1:100) |
| `-f, --margins <L,T,R,B>` | Paper margins in mm (int or float) |
| `-z, --pages <HxV>` | Tile across multiple pages (Horiz. x Vert.) |
| `-o, --outfile <outfile>` | Single output PDF (merges multiple input DXFs) |
| `-t, --directory <path>` | Target output directory (cannot combine with `-o`) |

```bash
# Fit drawing to A4 landscape, monochrome, 300 DPI
DISPLAY=:0 librecad dxf2pdf -a -m -p 297x210 -r 300 -o plan.pdf plan.dxf

# Merge multiple DXFs into one PDF
DISPLAY=:0 librecad dxf2pdf -a -o packet.pdf sheet1.dxf sheet2.dxf

# Batch convert directory sequentially (do not run parallel instances on same target dir)
mkdir -p out
DISPLAY=:0 librecad dxf2pdf -a -t out drawings/*.dxf
```

### 2. DXF → PNG / SVG (`dxf2png`, `dxf2svg`)

```bash
# Raster PNG with explicit pixel dimensions (-r WxH)
DISPLAY=:0 librecad dxf2png -r 1920x1080 -o out.png in.dxf

# Vector SVG
DISPLAY=:0 librecad dxf2svg -o out.svg in.dxf
```

Both accept `-h`/`--help`, `-v`/`--version`, `-o`/`--outfile <file>`, and `-r`/`--resolution <WxH>`. Without `-o`, output is written alongside the input file with the new extension.

---

## Programmatic DXF with Python (`ezdxf`)

Use `ezdxf` (install in a project venv if absent: `pip install ezdxf`) to generate, inspect, or bulk-edit DXF files headlessly without X11:

```python
import ezdxf

doc = ezdxf.new("R2010")  # R12/R2000/R2004/R2007/R2010/R2013/R2018
doc.units = ezdxf.units.MM
msp = doc.modelspace()

doc.layers.add("WALLS", color=7)
msp.add_lwpolyline([(0, 0), (5000, 0), (5000, 3000), (0, 3000)], close=True,
                   dxfattribs={"layer": "WALLS"})
msp.add_line((0, 1500), (5000, 1500))
msp.add_circle((2500, 1500), radius=300)
msp.add_text("ROOM 101", height=150, dxfattribs={"insert": (200, 200)})

doc.saveas("out.dxf")
```

**Typical pipeline**: generate/modify DXF with `ezdxf` → export PDF/PNG/SVG via `DISPLAY=:0 librecad dxf2pdf -a -o out.pdf out.dxf`.

---

## DWG Interop & GUI Quick Reference

- **DWG files**: This AppImage lacks `dwg2dxf`. Convert DWG → DXF first with LibreDWG (`dwg2dxf -y input.dwg`) or ODA File Converter (`ODAFileConverter input.dwg . ACAD2010 DXF 1 0`), then process the DXF.
- **DXF version preference**: Prefer `R2007` or `R2010` over `R12` when preserving layers, Unicode text, and modern entities.
- **GUI command bar** (press `:`): `li` line, `ci` circle, `re` rectangle, `pl` polyline, `tr` trim, `mi` mirror, `co`/`cp` copy, `mv` move, `ro` rotate, `sc` scale, `os` osnap, `di` distance, `pu` purge.
- **Coordinates**: `100,50` (absolute), `@100,50` (relative Cartesian), `@100<30` (relative polar).

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Qt platform plugin error / headless failure | AppImage has `xcb` only (no `offscreen`) | Set `DISPLAY=:0` or prefix with `xvfb-run -a`; use `ezdxf` when X11 is unavailable |
| CJK or special text renders as boxes | Missing SHX font or non-CJK font | Switch text style to a system TTF font (e.g. `Noto Sans CJK SC`), or add `.shx` to LibreCAD `fonts/` |
| White entities disappear in PDF | White strokes on white paper | Use `-m` (monochrome) or `-k` (grayscale), or change layer color to dark before export |
| Dimensions invisible or tiny | Scale/text height mismatched to drawing units | Adjust `Drawing Preferences → Dimensions → General Scale`, then run `Tools → Recalculate Dimensions` |
| Hatch fails | Unclosed boundary or wrong island order | Close polylines end-to-end and verify outer vs. inner hole loops |
| Startup crash | Corrupt user config | Reset `~/.config/LibreCAD/LibreCAD.conf` |
