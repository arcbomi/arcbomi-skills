# DFM, Fabrication & Assembly Prep Reference

## 1. Fab Capabilities (JLCPCB & PCBWay Baselines)

### JLCPCB Standard Rules
| Parameter | 1–2 Layer | 4+ Layer |
|---|---|---|
| Min trace / space | 0.127 mm (5 mil) | 0.09 mm (3.5 mil) |
| Min via diameter / drill | 0.45 mm / 0.20 mm | 0.25 mm / 0.15 mm |
| Annular ring | >= 0.125 mm | >= 0.125 mm |
| Board thickness | 0.4–2.4 mm (default 1.6 mm) | 0.6–2.4 mm |
| Copper-to-edge clearance | >= 0.30 mm (0.50 mm recommended) | >= 0.30 mm |
| Silkscreen minimum | 0.80 mm height, 0.15 mm line width | 0.80 mm / 0.15 mm |

### JLCPCB Assembly Constraints
- **Economic** (top-side SMD only): >= 0201 passives, >= 0.5 mm QFP/BGA pitch, min 5 boards.
- **Standard** (top + bottom SMD + THT): >= 01005 passives, >= 0.4 mm pitch.
- **Basic vs Extended**: Basic parts have $0 feeder fee; Extended parts incur ~$3/unique part fee (verify current catalog on JLCPCB/LCSC).

### Common JLCPCB CPL Rotation Offsets
KiCad footprints and JLCPCB pick-and-place conventions often differ by 90° or 180°:
- `SOT-23` / `SOT-23-5` / `SOT-23-6` / `SOT-223`: typically `+180°`
- `SMA` / `SMB` / `SMC` diodes: typically `+180°`
- `SOIC-8` / `SOIC-16`: typically `+90°` or `+270°`
- `QFN` (all sizes): typically `+90°`
- Connectors (USB-C, headers): verify Pin-1 in JLCPCB 3D placement preview before paying.

## 2. 3-Step BOM & CPL Parity Workflow (PCBA Upload Prep)

`kicad-cli pcb export pos` outputs inches unless `--units mm` is passed, and includes mounting holes, fiducials, and test points unless marked `exclude_from_pos_files` — which causes PCBA upload rejections when CPL designators are absent from the BOM.

1. **Export BOM & CPL from KiCad 10**:
   ```bash
   kicad-cli sch export bom --exclude-dnp -o raw_bom.csv <root.kicad_sch>
   kicad-cli pcb export pos --format csv --units mm --side both --exclude-dnp -o raw_cpl.csv <board.kicad_pcb>
   ```
2. **Translate BOM to JLCPCB format** (expands ranges like `R1-R4`, drops DNP):
   ```bash
   python3 <skill-path>/scripts/translate_bom_pnp.py bom raw_bom.csv -o jlc_bom.csv
   ```
3. **Translate & filter CPL against BOM** (drops orphan mechanicals/fiducials, reports `filtered_orphans`):
   ```bash
   python3 <skill-path>/scripts/translate_bom_pnp.py pnp raw_cpl.csv -o jlc_cpl.csv --units mm --bom jlc_bom.csv
   ```
Inspect `filtered_orphan_samples` in output — fiducials/mounting holes/test points are expected; unexpected components indicate schematic/PCB/BOM mismatch.

## 3. Physical, Mechanical & Thermal DFM Rules

- **Mounting holes**: M3 >= 6.0 mm dia keepout (`r >= 3.0 mm`); M2.5 >= 5.0 mm (`r >= 2.5–2.75 mm`). Zero SMD pads, vias, or traces under screw heads/standoffs.
- **Bottom-layer (`B.Cu`) connector flip math**: Flipping a footprint across X mirrors local Y. A right-edge connector oriented `+90°` on `F.Cu` points **inward** if flipped blindly to `B.Cu`; rotate to `270°` (`-90°`) to face outward. Always inspect `kicad-cli pcb render --side top/bottom`.
- **Cable overmold & ergonomics**: Leave >= 12.5 mm center pitch between adjacent USB/HDMI ports; >= 12 mm pinch corridor + 2 mm inward push-eject stroke clearance for push-push MicroSD; >= 6x6 mm finger envelope on tactile switches.
- **Thermal pad paste gridding**: Exposed ground pads (> 3x3 mm) must NOT have 100% paste flood (causes IC floating/tombstoning/open perimeter pins). Split `F.Paste` into a 2x2 or 3x3 grid targeting **50%–65% paste coverage** with a 0.3 mm drill / 0.6 mm pad via grid on 1.0–1.2 mm pitch.
- **Cross-layer THT vs opposite-layer SMT**: Keep opposite-layer SMT pads >= 1.5 mm clear of THT pins/shields.
- **Silkscreen**: Never overlap exposed pads, test points, or mounting-hole rings; orient text consistently (bottom/right readable).
- **Fiducials**: >= 3 global fiducials (1.0 mm bare copper pad + 2.0 mm mask opening, asymmetric placement) per SMD assembly side.

## 4. High-Current & High-Speed Layout Quick Rules

- **Copper sizing (IPC-2152, ΔT = 10°C, 1 oz / 2 oz)**:
  - `3 A`: >= 1.2 mm (1 oz) / 0.65 mm (2 oz)
  - `5 A`: >= 2.1 mm (1 oz) / 1.15 mm (2 oz)
  - `10 A`: >= 5.2 mm polygon (1 oz) / 2.8 mm (2 oz)
  - `>= 10 A`: Use copper pours across multiple layers stitched with via arrays (~1.5–2.0 A per 0.3 mm/0.7 mm via). Avoid PPTC polyfuses on >5 A continuous rails.
- **Buck converters**: Minimize `CIN -> SW -> L -> COUT -> GND` loop area; route `VFB` as a dedicated Kelvin trace from `COUT` away from `SW`.
- **High-speed / RF**: Keep adjacent reference ground plane (`In1.Cu` on 4-layer) unbroken under high-speed traces and diff pairs (USB 2.0 `90 Ω`, Ethernet `100 Ω`, single-ended `50 Ω`); place ground stitching vias within 1 mm when changing signal layers; maintain >= `3H` clearance from via antipads; keep all copper layers voided under PCB/chip antennas with explicit rule keepout zones.
