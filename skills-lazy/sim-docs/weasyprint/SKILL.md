---
name: weasyprint
description: >-
  Compile HTML + CSS + inline SVG (and embedded PNGs) into 100% vector,
  Ctrl+F-searchable, publication-grade engineering PDFs, invoices, proposals,
  reports, and spec sheets (A3/A4 landscape or portrait) using WeasyPrint 70.0.
  Includes Jinja2 render scripts, templates, font guidance, and PDF QA checks
  from slapash/weasyprint-pdf-skill.
---

# WeasyPrint PDF Creation

Compiles standards-compliant HTML5 + CSS Paged Media (`@page`) + inline SVG into crisp vector PDFs (`%PDF-1.7`). Enhanced with templates, render/QA scripts, and checklists from [`slapash/weasyprint-pdf-skill`](https://github.com/slapash/weasyprint-pdf-skill).

## Local Setup

- **Binary**: `/home/dm/.local/bin/weasyprint` (`WeasyPrint 70.0`, installed via `uv tool install weasyprint`, backed by Ubuntu system Pango/Cairo/HarfBuzz/Fontconfig)
- **Core CLI commands**:
  ```bash
  # Compile HTML + CSS + SVG to vector PDF
  weasyprint report.html output.pdf

  # Check version & system graphics libraries
  weasyprint --version
  weasyprint --info
  ```
- **Engineering Pack Quick Tips**:
  - Use CSS Grid / Flexbox for multi-panel engineering pages (`size: A3 landscape; margin: 12mm 14mm 14mm 14mm;`) — never hardcode pixel coordinates.
  - Embed **WireViz `.svg`**, **LibreCAD `dxf2svg`**, and **matplotlib `.svg`** inline or via `<img src="...svg">` so diagrams stay 100% vector at infinite zoom.
  - Embed high-resolution **Blender** or **PyVista** `.png` renders alongside vector tables and KPI cards.
  - For Chinese + English bilingual packs, declare `font-family: "Noto Sans CJK SC", "DejaVu Sans", sans-serif;`.

---

## Overview

The core workflow for designed PDFs you own:

```text
HTML template + print CSS + data → WeasyPrint → PDF → QA → publish/share
```

This is for **new PDFs you own**: engineering packages, spec sheets, BOMs, invoices, reports, proposals, briefs, statements, one-page docs, and printable guides.

## Decision Table

| Need | Tool |
|---|---|
| New designed invoice/report/engineering doc from template | WeasyPrint |
| Existing PDF text edit | nano-pdf / PyMuPDF |
| JS-heavy webpage or dashboard to PDF | Playwright/Chromium |
| Extract/OCR a PDF | OCR/document tools |
| Low-level PDF surgery/merge/split | pikepdf / PyMuPDF |

## Bundled Skill Assets

- `templates/` — `invoice.html`, `report.html`, `proposal.html`, `one-page-brief.html`, `receipt.html`, `statement.html`
- `data/` — Sample JSON payloads (`sample-invoice.json`, `sample-report.json`, etc.)
- `scripts/render_pdf.py` — Jinja2 + JSON + WeasyPrint CLI renderer (`--template`, `--data`, `--out`, `--html-out`)
- `scripts/qa_pdf.py` — Automated page count, `pdfinfo` page-size check, and `pdftotext` smoke verification
- `docs/template-rules.md` — Print CSS layout rules & typography guidance
- `docs/pdf-qa.md` — Full PDF QA checklist

## Template Rules

### CSS

Use `@page` and print media deliberately:

```css
@page { size: A4; margin: 0; }
@media print {
  body { background: white; }
  .page { width: 210mm; height: 297mm; overflow: hidden; }
  .no-print { display: none; }
}
```

Prefer:

- `mm` for page canvas and key print spacing
- CSS grid/table for stable document layout
- `font-variant-numeric: tabular-nums` for numbers, money, and IDs
- explicit column widths for tables
- reserved space for stamps/badges/decorative elements
- wrapping rules for long strings like IBANs, emails, IDs:
  ```css
  .long-value { overflow-wrap: anywhere; }
  .amount { white-space: nowrap; text-align: right; }
  ```

Avoid or verify carefully:

- absolute positioning near content
- unsupported browser-only CSS (`box-shadow`, `filter`, `mix-blend-mode`, `calc()` in some contexts)
- JS-only chart/render flows
- content that fits only because sample text is short

## Render Script Pattern

```python
from pathlib import Path
import argparse, json
from jinja2 import Environment, FileSystemLoader, select_autoescape
from weasyprint import HTML

parser = argparse.ArgumentParser()
parser.add_argument("--template", required=True)
parser.add_argument("--data", required=True)
parser.add_argument("--out", required=True)
args = parser.parse_args()

template_path = Path(args.template)
data = json.loads(Path(args.data).read_text())

env = Environment(
    loader=FileSystemLoader(str(template_path.parent)),
    autoescape=select_autoescape(["html", "xml"]),
)
html = env.get_template(template_path.name).render(**data)
Path(args.out).parent.mkdir(parents=True, exist_ok=True)
HTML(string=html, base_url=str(template_path.parent.resolve())).write_pdf(args.out)
```

## QA Checklist

1. **WeasyPrint warning check** (warnings often reveal unsupported CSS or broken assets):
   ```bash
   weasyprint report.html output.pdf 2> weasyprint.log
   test ! -s weasyprint.log
   ```
2. **PDF metadata/page check**:
   ```bash
   pdfinfo output.pdf | grep -E 'Pages|Page size|PDF version'
   ```
3. **Text extraction smoke test** (catches invisible text or blank pages):
   ```bash
   pdftotext output.pdf - | grep -E 'Total|Revision|Summary'
   ```
4. **Visual/overlap check**: Inspect totals/KPI columns, long IDs/emails, footers, page breaks, and table rows at page boundaries.

## Common Pitfalls

1. **Treating browser CSS support as WeasyPrint CSS support.** Generate once early and read stderr warnings.
2. **Decorative absolute positioning over real content.** Reserve explicit layout space so badges/stamps never overlap data.
3. **Long values in single-line fields.** Use `overflow-wrap: anywhere`.
4. **Accidental extra blank pages.** Fixed `min-height: 297mm` plus padding/content can overflow; use `height: 297mm` and inspect page count with `pdfinfo`.
5. **Omitting `base_url` on `HTML(string=...)`.** Relative images/SVGs/fonts fail silently without `base_url`.

## Verification Checklist

- [ ] WeasyPrint version & system fonts verified
- [ ] Render command is repeatable
- [ ] Render log has zero unexpected warnings
- [ ] `pdfinfo` page count/size matches expected A3/A4 dimensions
- [ ] `pdftotext` finds key text (100% searchable vector PDF)
- [ ] Visual QA checks tables/footers/page breaks/embedded SVGs
