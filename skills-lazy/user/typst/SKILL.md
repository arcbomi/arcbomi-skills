---
name: typst
description: >-
  Compile declarative `.typ` markup, JSON data (`json("report.json")`), native
  SVGs, and high-res PNGs into 100% vector, Ctrl+F-searchable A3/A4 engineering
  PDF packs, BOM tables, and technical reports using Typst 0.15.1 CLI. Adapted
  from lucifer1004/claude-skill-typst.
---

# Typst (Vector Engineering PDFs & Reports)

Declarative `.typ` + `report.json` + vector `.svg` / `.png` → fast, deterministic vector PDF via headless `typst compile`. Adapted from [`lucifer1004/claude-skill-typst`](https://github.com/lucifer1004/claude-skill-typst) for **Typst 0.15.1**.

## Local Setup

- **Binary**: `/home/dm/.local/bin/typst` (`typst 0.15.1 (9dfd3a08)`)
- **Fonts verified**: `"Noto Sans"`, `"Noto Sans CJK SC"`, `"DejaVu Sans"`, `"DejaVu Sans Mono"`, `"Liberation Sans"`, `"Libertinus Serif"` (`typst fonts` to list all)

## Headless CLI Commands

```bash
# Compile .typ to vector PDF (output defaults to <input>.pdf)
typst compile report.typ output.pdf

# Set project root (for /assets/... imports) and pass JSON path via sys.inputs
typst compile src/main.typ build/pack.pdf --root . --input data=report.json

# Export pages to PNG for visual QA ({p} or {0p} required for multi-page)
typst compile report.typ page-{0p}.png -f png --ppi 150

# Deterministic / archival PDF builds
typst compile report.typ out.pdf --pdf-standard a-4 --creation-timestamp "$SOURCE_DATE_EPOCH"

# Introspect document headings / metadata & verify extracted text
typst eval --in report.typ 'query(heading).len()'
typst compile report.typ out.pdf && pdftotext out.pdf -
```

## A3 / A4 Engineering Pack Layout

```typst
#set page(
  paper: "a3",        // or "a4"
  flipped: true,      // true = landscape
  margin: (top: 18mm, bottom: 14mm, x: 14mm),
  header: context [
    #set text(size: 8pt, fill: luma(100))
    *ENG-PACK-01* · Rev A #h(1fr) Sheet #counter(page).display("1 / 1", both: true)
    #v(-4pt)
    #line(length: 100%, stroke: 0.4pt + luma(180))
  ],
  footer: context [
    #set text(size: 8pt, fill: luma(100))
    CONFIDENTIAL #h(1fr) Generated with Typst #sys.version
  ],
)
#set text(font: ("Noto Sans", "Noto Sans CJK SC", "DejaVu Sans"), size: 9.5pt, lang: "en")
#set heading(numbering: "1.1")
#show raw: set text(font: "DejaVu Sans Mono", size: 8.5pt)
```

Use `grid(...)` (borderless) for multi-panel engineering sheets (e.g. schematic + KPI cards + isometric render):

```typst
#grid(
  columns: (1.4fr, 1fr),
  gutter: 10mm,
  figure(image("harness.svg", width: 100%), caption: [Wiring Harness (Vector SVG)]),
  [
    #figure(image("assembly.png", width: 100%), caption: [3D CAD Render])
    #v(4mm)
    // Summary table or KPI block here
  ],
)
```

## Native SVG & Image Embedding

- **File SVG (100% vector at infinite zoom)**: `image("diagram.svg", width: 100%)` — ideal for WireViz, LibreCAD `dxf2svg`, and matplotlib SVGs.
- **In-memory SVG string (Typst 0.15+)**: `image(bytes(svg_str), format: "svg", width: 100%)`.
- **High-DPI raster**: `image("render.png", width: 100%)` — ideal for Blender/PyVista renders.
- **Sizing**: Prefer relative widths (`100%`, `1fr` inside `grid`) or physical units (`120mm`). Use `fit: "contain"` inside fixed-height boxes (`box(height: 80mm, image("fig.svg", height: 100%, fit: "contain"))`).

## JSON Data Loading (`json("report.json")`)

`json(...)` reads a JSON file relative to the `.typ` file (or `--root` if leading `/`) and returns native Typst dictionaries/arrays with preserved numbers and booleans. Use `str(...)` when passing numbers into table cells.

```typst
#let data-path = sys.inputs.at("data", default: "report.json")
#let report = json(data-path)

= #report.title (#report.rev)

Status: *#report.summary.status* · Mass: *#report.summary.mass_kg kg*

#table(
  columns: (auto, 1fr, auto, auto),
  align: (left, left, right, right),
  inset: (x: 6pt, y: 4pt),
  stroke: (x: none, y: 0.4pt + luma(200)),
  fill: (_, y) => if y == 0 { rgb("#1e293b") } else if calc.odd(y) { luma(246) },
  table.header(
    ..("Part ID", "Description", "Qty", "Mass (kg)").map(h => text(fill: white, weight: "bold", h)),
  ),
  ..report.bom.map(item => (
    raw(item.id),
    item.desc,
    str(item.qty),
    str(item.mass_kg),
  )).flatten(),
)
```

## Tables Quick Reference

- **Repeating header/footer across page breaks**: wrap header rows in `table.header(...)` and footer rows in `table.footer(...)`.
- **Cell spanning**: `table.cell(colspan: 2, align: right)[*Total*]` or `table.cell(rowspan: 2)[Group]`.
- **Booktabs / engineering rules**: set `stroke: none` and insert `table.hline(stroke: 1.2pt)` / `table.hline(stroke: 0.5pt)` explicitly.
- **Keep figure + caption together**: wrap large tables in `#figure(table(...), caption: [...], kind: table) <tbl-bom>` and cross-reference via `@tbl-bom`.

## Typst 0.15+ Rules & Gotchas

| Removed / Avoid (≤ 0.14) | Use in Typst 0.15+ |
|---|---|
| `image.decode(str)` / `json.decode(str)` | `image(bytes(str))` / `json(bytes(str))` |
| `path(...)` drawing primitive | `curve(...)` (`path` is now a filesystem type) |
| `pattern(...)` | `tiling(...)` |
| `pdf.embed(...)` | `pdf.attach(...)` |
| `typst query doc.typ "<sel>"` | `typst eval --in doc.typ 'query(<sel>)'` |
| Backslashes in paths | Forward slashes `/` only |
| Unescaped `@` or `#` in text | `\@` / `\#` (or `raw(...)` for IDs/emails) |
