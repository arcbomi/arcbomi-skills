---
name: wireviz
description: >-
  Generate color-coded vector vehicle/robotics wire harness diagrams (SVG/PNG/HTML)
  and automatic pinout/wire cut-list BOMs (.bom.tsv) from declarative YAML files
  using WireViz 0.4.1 + rootless Graphviz dot 14.1.2. Use for automotive, UGV,
  drone, or industrial control-panel wiring harnesses (Deutsch DT, XT90-S, GX16,
  marine fuse boxes).
---

# WireViz (Vector Wire Harness & BOM CLI)

Declarative YAML → auto-routed vector wiring diagram (`.svg`, `.png`, `.html`) + wire cut-list & connector BOM (`.bom.tsv`).

## Local Setup

- **WireViz**: `/home/dm/.local/bin/wireviz` (`WireViz 0.4.1`, installed via `uv tool install wireviz`)
- **Graphviz `dot`**: `/home/dm/.local/bin/dot` (`14.1.2`, rootless wrapper over `/home/dm/.local/opt/graphviz`)

## Core CLI Commands

```bash
# Generate SVG, PNG, HTML, and .bom.tsv alongside input.yml
wireviz harness.yml

# Specify output directory and specific formats (s=SVG, p=PNG, h=HTML, t=TSV BOM)
wireviz -f spht -o out/harness harness.yml
```

## Minimal Vehicle Harness YAML Pattern

```yaml
connectors:
  X_BAT:
    type: XT90-S
    subtype: female
    pinlabels: [48V+, GND]
  X_ROOF:
    type: Deutsch DT-4P
    subtype: male
    pinlabels: [12V+, GND, CAN_H, CAN_L]

cables:
  W_PWR:
    gauge: 6 AWG
    length: 1.8
    color_code: DIN
    colors: [RD, BK]
    notes: -60C Silicone (Zero PVC)
  W_SIG:
    gauge: 18 AWG
    length: 2.2
    colors: [RD, BK, YE, GN]
    shield: true
    notes: -60C Silicone Twisted Pair in PA12 Conduit

connections:
  - - X_BAT: [1-2]
    - W_PWR: [1-2]
  - - X_ROOF: [1-4]
    - W_SIG: [1-4]
```

## Best Practices
- Always specify `gauge`, `length` (in meters), and `colors` (standard codes: `RD`, `BK`, `BU`, `YE`, `GN`, `OG`, `WH`, `BN`, `GY`) so `.bom.tsv` outputs accurate cut lengths.
- Embed the generated `.svg` directly into WeasyPrint HTML reports for 100% vector wiring pages.
