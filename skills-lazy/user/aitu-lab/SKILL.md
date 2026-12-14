---
name: aitu-lab
description: >-
  End-to-end workflow for completing AITU electrical/engineering lab assignments
  on Linux using SimulIDE (alternative to NI Multisim), capturing full evidence
  screenshots and real SimulIDE oscilloscope waveforms via computer-use, and
  building a pure plain-text PDF report in the student's natural style for
  MUKHAT DAUREN EE2509. Use whenever the user asks to do an AITU lab, build a
  lab circuit in SimulIDE, or write a lab report.
---

# AITU Lab Workflow (`aitu-lab`)

Follow this procedure whenever completing an AITU lab worksheet (PDF) and generating the lab report.

## 1. Read the Lab Worksheet First
- Read the user's lab PDF (often in `/home/dm/Downloads/`) using `read_file`.
- Extract every required component value, source setting, measurement point, indirect calculation formula, control question, and grading rubric item.

## 2. Build & Simulate in SimulIDE
NI Multisim is not installed on this Linux machine; use `/usr/bin/simulide`.

- Write `.sim1` XML circuit files directly (clean, centered positive coordinates around `x: 400..900`, `y: 80..450` so nothing is clipped off-screen).
- **Critical SimulIDE gotchas:**
  - `Battery` at `rotation="90"` has `+` (`lPin`) on TOP and `-` (`rPin`) on BOTTOM. Always verify polarity by running the simulation and checking the voltmeter sign.
  - `WaveGen` with `Bipolar="true"` treats `Semi_Ampli` as peak-to-peak amplitude (e.g., `3 V` peak / `6 Vpp` requires `Semi_Ampli="6 V"`). Always verify peak voltage on the SimulIDE oscilloscope.
  - **Never crash or SIGKILL SimulIDE.** Always close cleanly with `pkill -TERM simulide` and remove any stale `~/.local/share/simulide/backup.sim1` before relaunching so the recovery modal never blocks loading.
- **Waveforms / changing signals:**
  - **NEVER draw synthetic graphs or charts yourself** (no matplotlib/SVG/cairo plots).
  - Always use SimulIDE's real built-in **`Oscope`** component (connect channels to the target nodes, run the simulation, click `Expand`, and screenshot the real oscilloscope window).

## 3. Capture Full Evidence Screenshots (Fast AT-SPI + X11, No `computer-use` Needed)
- Launch SimulIDE under XWayland with accessibility enabled:
  `QT_ACCESSIBILITY=1 QT_QPA_PLATFORM=xcb DISPLAY=:0 simulide <circuit.sim1>`
- Use Python `gi.repository.Atspi` to invoke `do_action(0)` on the toolbar buttons by description/name (`"Zoom to fit"` and `"Start Simulation"`), wait ~2 seconds for capacitors/meters to settle, and verify live readings visually.
- Capture **full window screenshots** (do not crop down to tiny cutouts) via `xwininfo -root -tree` (pick the inner SimulIDE client window ID) + `xwd -id <wid> -silent -out /tmp/sim.xwd` + `ffmpeg -y -i /tmp/sim.xwd out.png`, then close cleanly with `SIGTERM` and remove `~/.local/share/simulide/backup.sim1`.
- Capture every simulation step (e.g., each circuit/part, different input voltages, live AC+DC measurements, expanded SimulIDE `Oscope` window, series ammeters).

## 4. Write the Report in Pure Plain Text (Exact Student Style)
Save the plain-text source as `Lab_<N>_Report.txt` (e.g., in `/home/dm/Lab<N>_Report/`).

**Strict formatting rules:**
- **Header:** Write only `Lab <N>` on line 1 and `MUKHAT DAUREN EE2509` on line 2. Never write `Name:`, `Group:`, `Date:`, or formal titles like `LABORATORY WORK No. 1`.
- **No filler sections:** NEVER add an `introduction` / theory-background section or a `tools and measurement apparatus` list, even if the lab worksheet mentions them in its report structure. Go straight from the 2-line header (`Lab <N>` + `MUKHAT DAUREN EE2509`) into the actual lab work (parts/tasks with screenshots, measurements, calculations, control questions if any, and a single combined `conclusion`).
- **Keep results & conclusion concise:**
  - Do NOT write a separate `step-by-step evaluations` block that repeats every row of a table — state the formula once and put the numbers in the table.
  - Combine analysis of results and conclusion into ONE concise `conclusion` section (never split into separate `analysis of results` and `conclusion` sections).
- **Pure plain text ONLY:**
  - No `#` headings
  - No `**bold**` text (use regular font weight everywhere)
  - No `---` divider lines
  - No Markdown tables or bordered boxes
  - No photo captions (never write `Photo 1: Full screenshot of...`)
- **Human, natural, casual style:**
  - Keep repeated/similar labels and units **consistent** (`Node 1`–`Node 5`, `DC`, `AC`, `R1`–`R4`, `C1`–`C2`, `Task 1`–`Task 4`) — never randomly toggle capitalization across similar items.
  - Keep normal sentences and non-numbered headings (`aim`, `control questions`, `conclusion`) short, direct, and casual lowercase, with occasional light natural spelling mistakes (e.g., `circut`, `mesured`, `paralel`, `osciloscope`, `resistence`) while keeping every number, formula, and concept 100% accurate.
  - **Minimal/lazy commas:** NEVER use `, and` (Oxford comma or comma before `and`), and avoid extra/formal commas (e.g. skip commas after intro phrases like `in Part 1`, `however`, `since ...`, and before `while`/`but`/`which`). Humans are lazy with punctuation; only use commas where genuinely needed to separate list items or values.
  - **No robotic trailing zeros:** write `0V`, `8V`, `4V`, `0.4mA`, `0mA`, `2.12V`, `1.07V` (never `0.000V`, `8.000V`, `0.000mA`).
  - **Manual calculations:** Write all indirect calculations out step-by-step directly in the text without using Python to calculate lab answers, and **do not** write the phrase `"by hand"` in the report.

## 5. Render Directly to PDF (No HTML) & Verify
- **NEVER convert HTML to PDF** (no Chromium/browser print-to-PDF and no `file:///...html` footers).
- Render `Lab_<N>_Report.txt` directly to `Lab_<N>_Report.pdf` using Python `pycairo` (`cairo.PDFSurface`, A4 `595.28 x 841.89`, regular `Sans 10.5` font, zero bold, full screenshots fitted cleanly to content width, clean page breaks before major tasks so calculations don't split across pages, minimal page number in bottom-right).
- Visually inspect every page of the generated PDF with `read_file` and check all measurements, calculations, control questions, and conclusion against the original lab worksheet rubric.
- Open the finished PDF in Firefox:
  ```bash
  setsid -f firefox --new-tab "file:///absolute/path/to/Lab_N_Report.pdf" >/dev/null 2>&1
  ```
