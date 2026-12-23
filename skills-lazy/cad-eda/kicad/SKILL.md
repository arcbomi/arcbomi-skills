---
name: kicad
description: >-
  KiCad 10 CLI automation, schematic/PCB/Gerber static analysis, ERC/DRC/DFM
  verification, BOM/CPL fabrication prep, and hardware design review. Uses
  local kicad-cli (10.0.9) and stdlib Python S-expression analyzers (supports
  KiCad 5-10). Trigger for .kicad_sch, .kicad_pcb, .kicad_pro, .kicad_sym,
  .pretty, .kicad_jobset, ERC, DRC, Gerber/drill/STEP/BOM/CPL export, DFM
  checks, fab readiness, net tracing, or circuit/layout review.
---

# KiCad 10 Engineering, CLI & Analysis Skill

CLI-first and pure-Python S-expression workflow for KiCad 5–10 (validated on KiCad 10.0.9). Zero external Python packages required (`stdlib` Python 3.10+).

## Local Toolchain (Verified)

- **`kicad-cli`**: `/home/dm/.local/bin/kicad-cli` → KiCad `10.0.9` AppImage (`kicad-cli --version` → `10.0.9`).
- **Verified subcommands**:
  - `sch`: `erc`, `export` (`bom`, `dxf`, `hpgl`, `netlist`, `pdf`, `ps`, `python-bom`, `svg`), `upgrade`
  - `pcb`: `drc`, `export` (`gerbers`, `drill`, `pos`, `step`, `stpz`, `pdf`, `svg`, `dxf`, `odb`, `ipc2581`, `ipcd356`, `stats`, `3dpdf`, `glb`, `stl`, `vrml`, ...), `render`, `import`, `upgrade` *(Note: `pcb export hpgl` was removed in KiCad 10.0)*
  - `fp`: `export svg`, `upgrade`
  - `sym`: `export svg`, `upgrade`
  - `jobset`: `run`

See [references/kicad-cli-reference.md](references/kicad-cli-reference.md) for exact flags.

## 1. Deterministic `kicad-cli` Quality Gates & Exports

Always run native ERC and DRC after edits (`--exit-code-violations` returns nonzero on violations):

```bash
# Schematic ERC (JSON)
kicad-cli sch erc --format json --severity-all --exit-code-violations \
  -o erc_report.json <root.kicad_sch>

# PCB DRC with schematic parity + zone refill (JSON)
kicad-cli pcb drc --format json --schematic-parity --refill-zones \
  --severity-all --exit-code-violations -o drc_report.json <board.kicad_pcb>
```

Common exports and visual inspection renders:

```bash
# Schematic PDF / SVG / Netlist / BOM
kicad-cli sch export pdf -o schematic.pdf <root.kicad_sch>
kicad-cli sch export svg -o ./sch_svg/ <root.kicad_sch>
kicad-cli sch export netlist --format kicadsexpr -o netlist.net <root.kicad_sch>
kicad-cli sch export bom --exclude-dnp -o bom.csv <root.kicad_sch>

# Fabrication: Gerbers + Excellon Drill + Pick-and-Place (mm) + STEP
kicad-cli pcb export gerbers --output ./gerbers/ --subtract-soldermask --check-zones \
  --layers F.Cu,B.Cu,In1.Cu,In2.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts \
  <board.kicad_pcb>
kicad-cli pcb export drill --output ./gerbers/ --format excellon \
  --excellon-units mm --excellon-separate-th --generate-map --map-format pdf <board.kicad_pcb>
kicad-cli pcb export pos --format csv --units mm --side both --exclude-dnp -o cpl.csv <board.kicad_pcb>
kicad-cli pcb export step --subst-models --no-dnp -o board.step <board.kicad_pcb>

# Visual inspection (3D raytrace + 2D vector SVG)
kicad-cli pcb render --side top --quality high -w 2048 -h 1536 -o top.png <board.kicad_pcb>
kicad-cli pcb render --side bottom --quality high -w 2048 -h 1536 -o bottom.png <board.kicad_pcb>
kicad-cli pcb export svg --layers F.Cu,B.Cu,F.SilkS,Edge.Cuts --fit-page-to-board --mode-single -o board.svg <board.kicad_pcb>

# Footprint / Symbol SVG & Jobsets
kicad-cli fp export svg -o ./fp_svg/ [--fp NAME] <Lib.pretty>
kicad-cli sym export svg -o ./sym_svg/ [-s NAME] <Lib.kicad_sym>
kicad-cli jobset run --stop-on-error [-f release.kicad_jobset] <project.kicad_pro>
```

## 2. Python Static Analyzers (`scripts/`)

Run these pure-Python analyzers for deep circuit, layout, thermal, Gerber, and cross-domain checks. Use `--analysis-dir analysis/` so runs share a timestamped folder tracked in `analysis/manifest.json` (or `--output file.json` for one-off runs; pass `--text` for human-readable output, `--schema` to print JSON schemas).

```bash
# 1. Schematic analysis (BOM, nets, regulators, dividers, RC/LC, crystals, buses, PDN, ERC audits)
python3 <skill-path>/scripts/analyze_schematic.py <root.kicad_sch> --analysis-dir analysis/ [--variant NAME]

# 2. PCB layout analysis (--full adds track/via coords, Z0, connectivity_graph, return paths)
python3 <skill-path>/scripts/analyze_pcb.py <board.kicad_pcb> --full \
  --schematic analysis/<run_id>/schematic.json --analysis-dir analysis/ [--proximity]

# 3. Cross-domain checks (CC-001 current, EG-001 ESD, DA-001 decoupling, XV-001..004 sch/pcb sync)
python3 <skill-path>/scripts/cross_analysis.py \
  --schematic analysis/<run_id>/schematic.json \
  --pcb analysis/<run_id>/pcb.json --analysis-dir analysis/

# 4. Thermal hotspot estimation (Tj = Ta + P * Rth_JA with via/copper correction)
python3 <skill-path>/scripts/analyze_thermal.py \
  -s analysis/<run_id>/schematic.json -p analysis/<run_id>/pcb.json --analysis-dir analysis/

# 5. Gerber & drill completeness/alignment check
python3 <skill-path>/scripts/analyze_gerbers.py ./gerbers/ --analysis-dir analysis/

# 6. Pre-fab release gate & findings summary
python3 <skill-path>/scripts/fab_release_gate.py \
  -s analysis/<run_id>/schematic.json -p analysis/<run_id>/pcb.json [-g analysis/<run_id>/gerber.json] --text [--strict]
python3 <skill-path>/scripts/summarize_findings.py analysis/ --top 20 [--severity error]
```

Revision comparison and parameter sweeps:
```bash
python3 <skill-path>/scripts/diff_analysis.py base.json head.json --text [--threshold 2.0]
python3 <skill-path>/scripts/what_if.py schematic.json R5=4.7k --text
python3 <skill-path>/scripts/what_if.py schematic.json --fix 'voltage_dividers[0]' --target 0.66 --text
```

### Analyzer JSON Pitfalls
- Inspect schema before ad-hoc scripts: `python3 <skill-path>/scripts/analyze_schematic.py --schema` (or `analyze_pcb.py --schema`).
- `nets[<name>].pins[]` uses `.component / .pin_number / .pin_name / .pin_type` (not `ref`/`pin`).
- `ic_pin_analysis[]` covers ICs/connectors/crystals/oscillators; transistors are in `transistor_pin_analysis[]`.
- Detected circuits live in `findings[]` (filter by `detector`/`rule_id`), NOT `subcircuits[]` (IC-neighborhood groups).
- `pcb.zones[].net` is an `int` net ID; read `zones[].layers` (list), not singular `.layer`.
- `pcb.footprints[].x/.y` are top-level; pad nets are in `pad_nets{pad: {net, pin}}` (no `pads[]`).
- `pcb.tracks` is a summary dict unless `--full` is passed (which populates `tracks.segments[]` and `connectivity_graph[<net_name>]`).

## 3. Design Review & Verification Rules

1. **Raw-file & datasheet verification over circular checks**: Matching schematic ↔ PCB ↔ KiCad symbol proves internal consistency, *not* physical correctness. Always verify IC pinouts, SOT-23 transistor pin orders (BCE/BEC/GDS/etc.), regulator feedback dividers, and crystal load caps against manufacturer datasheets. State explicitly when datasheets are unavailable (`DS-001`).
2. **Zone fill freshness**: `analyze_pcb.py` reads stored filled polygons. Run `kicad-cli pcb drc --refill-zones --save-board` (or KiCad `B`) after layout edits so copper presence and `connectivity_graph` are current.
3. **Spot-check analyzer output**: Confirm schematic symbol count, PCB footprint count, board dimensions, and critical IC pin-to-net / pad-to-net mappings against raw `.kicad_sch` / `.kicad_pcb` (via `scripts/kicad_core/sexp.py`).
4. **Triage before reporting**: Separate genuine blockers (`error`, unrouted nets, swapped pins, missing bulk/decoupling caps, thermal/current violations) from expected artifacts (e.g., `CP-001` info under bypass caps).

## 4. DFM, BOM/CPL Parity & Fabrication Prep

Before ordering bare PCBs or PCBA (JLCPCB / PCBWay):
1. Run `kicad-cli sch erc` and `kicad-cli pcb drc --schematic-parity --refill-zones` → **0 errors / 0 unconnected / 0 parity issues**.
2. Export Gerbers (`--subtract-soldermask --check-zones`), Excellon PTH+NPTH drills (`--excellon-units mm --excellon-separate-th`), and BOM/CPL (`--units mm --exclude-dnp`).
3. Normalize BOM & strip orphan CPL designators (mounting holes, fiducials, test points) to prevent fab upload rejection:
   ```bash
   python3 <skill-path>/scripts/translate_bom_pnp.py bom bom.csv -o jlc_bom.csv
   python3 <skill-path>/scripts/translate_bom_pnp.py pnp cpl.csv -o jlc_cpl.csv --units mm --bom jlc_bom.csv
   ```
4. Inspect `analyze_gerbers.py`, `fab_release_gate.py`, and 3D renders (`top.png`, `bottom.png`) for outward connector orientation (`B.Cu` X-flip math!), M3/M2.5 mounting-hole keepouts, paste-grid coverage on thermal pads (50–65%), and silkscreen-on-pad collisions.

See [references/dfm-fab-prep.md](references/dfm-fab-prep.md) for fab capabilities, rotation offsets, and layout DFM rules.

## Reference Index

| Reference | Scope |
|---|---|
| [references/kicad-cli-reference.md](references/kicad-cli-reference.md) | Verified KiCad 10.0.9 CLI commands & flags (`sch`, `pcb`, `fp`, `sym`, `jobset`) |
| [references/dfm-fab-prep.md](references/dfm-fab-prep.md) | JLCPCB/PCBWay rules, BOM/CPL parity, rotation offsets, paste grids, mechanical keepouts |
| [references/file-formats.md](references/file-formats.md) | `.kicad_sch`, `.kicad_pcb`, `.kicad_pro`, `.kicad_sym`, `.kicad_mod`, `.kicad_dru` formats |
| [references/output-schema.md](references/output-schema.md) | Full JSON schema & Python extraction patterns for analyzer outputs |
| [references/schematic-analysis.md](references/schematic-analysis.md) | Deep schematic review, datasheet checks, error taxonomy, power/bus audits |
| [references/pcb-layout-analysis.md](references/pcb-layout-analysis.md) | Stackup, impedance, diff pairs, return paths, copper-sensitive keepouts |
| [references/standards-compliance.md](references/standards-compliance.md) | IPC-2221A / IPC-2152 / IEC 60664-1 / IPC-4761 spacing, current, creepage tables |
| [references/gerber-parsing.md](references/gerber-parsing.md) | Gerber RS-274X / X2 attributes & Excellon drill verification |
| [references/report-generation.md](references/report-generation.md) | Structured design-review report template & triage rules |
| [references/diff-analysis.md](references/diff-analysis.md) | Revision comparison (`diff_analysis.py`) |
| [references/what-if.md](references/what-if.md) | Parameter sweep & inverse E-series solver (`what_if.py`) |
| [references/config-reference.md](references/config-reference.md) | `.kicad-happy.json` project config schema |
