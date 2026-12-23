---
name: uni-lab
description: >-
  End-to-end workflow for completing university electrical, electronics, and
  8051 microcontroller lab assignments on Linux using SimulIDE and mcu8051ide,
  capturing non-intrusive AT-SPI/X11 screenshots and oscilloscope waveforms,
  and building audited plain-text pycairo PDF reports (pulling student name
  and group from KeePassXC). Use whenever asked to do a university engineering
  lab, SimulIDE circuit, 8051 lab, or lab report.
---

University Lab Workflow

Follow these steps for any university electrical/engineering lab or homework PDF (circuit analysis, power electronics, or 8051 microcontroller labs).

1. Read the worksheet PDF first (usually in '~/Downloads/') using 'read_file' with 'page_text' and 'page_image'. Extract every component value, MCU/pin requirement, calculation, required screenshot/video, and zip deliverable.
2. Build and simulate circuits in '/usr/bin/simulide' (Linux alternative to NI Multisim) and assemble/debug 8051 code with '/usr/bin/mcu8051ide' (Linux alternative to Keil uVision). Never use 'computer-use' or move/click the user's mouse; use pure AT-SPI + 'xwd' + 'ffmpeg' (or 'Xvfb' on ':99' when installed) and always pass 'DEVNULL' for 'Popen' stdout/stderr. Read [SimulIDE and 8051 reference](references/simulide-and-8051.md) for '.sim1' XML gotchas ('Node' junctions, 8051 'EA'/'RST'/'Frequency', 'Oscope' expansion, 'capture_sim.py', and 'mcu8051ide' 'IO Ports' captures).
3. Write the plain-text report ('Lab_<N>_Report.txt') in exact casual student style ('Lab <N>' and '<Student Name> <Group>' header only — always retrieve student name and group from the password manager via the 'keepassxc' skill instead of hardcoding them; no intro/apparatus, no Markdown/bold/captions, minimal lazy commas, no trailing zeros, short casual code comments). Never paste raw code into the report; always embed clean syntax-highlighted IDE screenshots of each source file. Read [Report style and audit reference](references/report-style.md) before drafting.
4. Render directly to A4 PDF via Python 'pycairo' (never HTML-to-PDF), package any required Moodle/LMS '.zip' (excluding '~' backup files), and run a read-only 'research' subagent to visually audit every PDF page and deliverable against the worksheet rubric before opening the final PDF in Firefox.
