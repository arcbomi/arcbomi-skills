# KiCad 10.0.9 CLI Reference (`kicad-cli`)

Local wrapper: `/home/dm/.local/bin/kicad-cli` -> KiCad `10.0.9` AppImage (`kicad-cli --version` -> `10.0.9`).
Top-level subcommands: `fp`, `jobset`, `pcb`, `sch`, `sym`, `version`.

> Note: In KiCad 10.0, `pcb export hpgl` is no longer supported (`sch export hpgl` remains).

## 1. Schematic (`kicad-cli sch`)

Subcommands: `erc`, `export`, `upgrade`.

### ERC (`kicad-cli sch erc`)
```bash
kicad-cli sch erc --format json --severity-all --exit-code-violations \
  -o erc_report.json <schematic.kicad_sch>
```
Key flags:
- `--format {json,report}` (default `report`)
- `--units {in,mm,mils}` (default `mm`)
- `--severity-all` / `--severity-error` / `--severity-warning` / `--severity-exclusions`
- `--exit-code-violations` (nonzero exit if violations exist)
- `-D, --define-var KEY=VALUE` (repeatable)

### Schematic Exports (`kicad-cli sch export`)
Subcommands: `bom`, `dxf`, `hpgl`, `netlist`, `pdf`, `ps`, `python-bom`, `svg`.

```bash
# BOM (CSV with custom fields & DNP exclusion)
kicad-cli sch export bom \
  --fields 'Reference,Value,Footprint,MPN,LCSC,QUANTITY,DNP' \
  --labels 'Designator,Comment,Footprint,MPN,LCSC Part #,Qty,DNP' \
  --group-by 'Value,Footprint,MPN' \
  --exclude-dnp \
  -o bom.csv <root.kicad_sch>

# Netlist (kicadsexpr | kicadxml | cadstar | orcadpcb2 | spice | spicemodel | pads | allegro)
kicad-cli sch export netlist --format kicadsexpr -o netlist.net <root.kicad_sch>

# PDF (supports --variant, --black-and-white, --pages 1,2, --draw-hop-over)
kicad-cli sch export pdf -o schematic.pdf <root.kicad_sch>

# SVG (output is a directory; creates one SVG per sheet)
kicad-cli sch export svg -o ./sch_svg/ <root.kicad_sch>
```

## 2. PCB (`kicad-cli pcb`)

Subcommands: `drc`, `export`, `import`, `render`, `upgrade`.

### DRC (`kicad-cli pcb drc`)
```bash
kicad-cli pcb drc --format json --schematic-parity --refill-zones \
  --severity-all --exit-code-violations -o drc_report.json <board.kicad_pcb>
```
Key flags:
- `--format {json,report}`, `--units {in,mm,mils}`
- `--schematic-parity` (verify PCB matches schematic netlist/footprints)
- `--refill-zones` (refill copper pours before checking; add `--save-board` to persist fills)
- `--all-track-errors`, `--severity-all`, `--exit-code-violations`

### Fabrication & Assembly Exports (`kicad-cli pcb export`)
Available formats: `3dpdf`, `brep`, `drill`, `dxf`, `gencad`, `gerbers`, `glb`, `ipc2581`, `ipcd356`, `odb`, `pdf`, `ply`, `pos`, `ps`, `stats`, `step`, `stl`, `stpz`, `svg`, `u3d`, `vrml`, `xao`.

```bash
# Gerbers (directory output; --check-zones refills zones if stale)
kicad-cli pcb export gerbers \
  --output ./gerbers/ \
  --layers F.Cu,B.Cu,In1.Cu,In2.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts \
  --subtract-soldermask --check-zones --no-x2 <board.kicad_pcb>
# Omit --no-x2 when extended Gerber X2 attributes are desired; add --board-plot-params to reuse PCB plot settings.

# Excellon Drill (output directory; separate PTH and NPTH)
kicad-cli pcb export drill \
  --output ./gerbers/ \
  --format excellon --excellon-units mm --excellon-separate-th \
  --generate-map --map-format pdf --generate-report <board.kicad_pcb>

# Component Position / CPL (CSV, mm; default units is inches!)
kicad-cli pcb export pos \
  --output cpl.csv --format csv --units mm --side both --exclude-dnp <board.kicad_pcb>

# STEP 3D Model
kicad-cli pcb export step --output board.step --subst-models --no-dnp <board.kicad_pcb>

# PCB PDF / SVG (layers comma-separated; --mode-single or --mode-multipage for PDF)
kicad-cli pcb export pdf --layers F.Cu,F.SilkS,Edge.Cuts --mode-single -o top.pdf <board.kicad_pcb>
kicad-cli pcb export svg --layers F.Cu,B.Cu,F.SilkS,Edge.Cuts --fit-page-to-board --mode-single -o board.svg <board.kicad_pcb>

# Board Statistics & IPC-D-356 Netlist
kicad-cli pcb export stats -o stats.json <board.kicad_pcb>
kicad-cli pcb export ipcd356 -o board.d356 <board.kicad_pcb>
```

### 3D Render (`kicad-cli pcb render`)
```bash
kicad-cli pcb render --side top --quality high -w 2048 -h 1536 -o top.png <board.kicad_pcb>
kicad-cli pcb render --side bottom --quality high -w 2048 -h 1536 -o bottom.png <board.kicad_pcb>
kicad-cli pcb render --perspective --rotate -45,0,45 --quality high --floor -o iso.png <board.kicad_pcb>
```
Options: `--side {top,bottom,left,right,front,back}`, `--quality {basic,high,user,job_settings}`, `--background {default,transparent,opaque}`, `--use-board-stackup-colors`, `--variant NAME`.

## 3. Footprints (`kicad-cli fp`) & Symbols (`kicad-cli sym`)

```bash
# Export footprint(s) from .pretty directory to SVG
kicad-cli fp export svg -o ./fp_svg/ [--fp FOOTPRINT_NAME] [-l F.Cu,F.SilkS,F.CrtYd] <Lib.pretty>
kicad-cli fp upgrade <Lib.pretty>

# Export symbol(s) from .kicad_sym library to SVG
kicad-cli sym export svg -o ./sym_svg/ [-s SYMBOL_NAME] [--include-hidden-pins] <Lib.kicad_sym>
kicad-cli sym upgrade <Lib.kicad_sym>
```

## 4. Jobsets (`kicad-cli jobset`)

```bash
kicad-cli jobset run --stop-on-error [-f release.kicad_jobset] [--output OUT_DIR] <project.kicad_pro>
```
