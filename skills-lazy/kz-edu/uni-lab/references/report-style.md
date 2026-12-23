Report Style, PDF Rendering, and Audit Reference

Read this when writing the plain-text lab report, rendering the PDF, or auditing the final deliverables.

1. Strict student report format ('Lab_<N>_Report.txt')
Line 1: 'Lab <N>' only. Line 2: '<Student Name> <Group>' only (always retrieve student name and group from the password manager — KeePassXC via the 'keepassxc' skill — whenever needed for report headers, filenames, or submission metadata, instead of hardcoding them). Never write 'Name:', 'Group:', 'Date:', or formal titles like 'LABORATORY WORK No. 1'.
No filler sections: never add 'introduction', theory background, or 'tools and measurement apparatus' lists even if the worksheet mentions them.
Combine analysis and conclusion into one short 'conclusion' section at the end. Do not repeat table rows in a separate step-by-step evaluation block.
Pure plain text only: no '#' headings, no '**bold**', no '---' dividers, no Markdown tables or bordered boxes, and no photo captions ('Photo 1:...').

2. Natural lazy student voice (MUST match user's style)
Keep repeated labels and units consistent ('P1.0', 'P2.7', 'R1', 'R2', 'LED1', 'S1', 'XSC1', 'Node 1'-'Node 5', 'DC', 'AC').
Keep sentences and lowercase headings ('exercise 1', 'exercise 2', 'homework 2', 'conclusion') short, direct, and casual with occasional light natural typos ('circut', 'resister', 'mesured', 'paralel', 'osciloscope', 'resistence') while keeping every number, formula, and concept 100% accurate.
Minimal lazy commas: never write ', and' and skip formal intro commas or commas before 'while'/'but'/'which'.
No robotic trailing zeros: write '0V', '5V', '8V', '0.4mA', '4.95V' (never '0.000V', '5.000V').
Write indirect calculations out step-by-step directly in the text without writing the phrase 'by hand'.

3. Code screenshots rule (NEVER paste raw code into the report)
Never copy/paste raw code text blocks into the report.
Always render or capture a clean syntax-highlighted IDE screenshot of each source file (white background, line number gutter, filename tab, crisp monospace font) and embed '[IMAGE: ..._code.png |]'.
Keep comments inside '.asm' or source files short, minimal, and casual (like a tired student, e.g. '; led off', '; +1 person', '; 256 + 44 = 300') rather than verbose AI line-by-line explanations.

4. Direct PDF rendering (NO HTML-to-PDF)
Never convert HTML to PDF or use browser print-to-PDF.
Render directly with Python 'pycairo' ('cairo.PDFSurface', A4 '595.28 x 841.89', regular 'Sans 10.5', zero bold, full screenshots fitted to content width, higher 'max_h' around '560' for tall code screenshots, '[PAGEBREAK]' before major sections so calculations or headings never orphan, minimal bottom-right page numbers). Reuse '<lab_dir>/render_pdf.py' (e.g. from a prior '<CourseCode>_Lab_Report/render_pdf.py').

5. Mandatory independent audit before finishing
Before delivering, run a read-only 'research' subagent to visually inspect every page of the generated PDF ('read_file' with 'page_image') and grade every item against the original worksheet PDFs and 'SKILL.md' (checking port tabs in debug shots, expanded oscilloscope panes, voltage/frequency consistency with prose, zip contents with zero '~' backups, and zero clipping/orphan headings).
Fix every FAIL/WARN item, re-render, re-verify, and open the finished PDF in Firefox: 'setsid -f firefox --new-tab "file:///absolute/path/to/Report.pdf" >/dev/null 2>&1'.
