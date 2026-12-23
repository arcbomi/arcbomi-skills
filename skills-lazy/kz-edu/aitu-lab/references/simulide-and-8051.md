SimulIDE and 8051 Reference

Read this when building '.sim1' circuits, simulating 8051/MCU labs, capturing SimulIDE oscilloscope screenshots, or using 'mcu8051ide'.

1. SimulIDE circuit XML ('.sim1') rules
Use clean positive coordinates around 'x: 200..900', 'y: 80..500' so nothing clips off-screen.
Never attach two 'Connector' items to the same component pin (for example sharing 'Ground-2-Gnd'); SimulIDE drops the second wire with 'null endpin'. Always place a '<item itemtype="Node" .../>' junction.
'Battery' at 'rotation="90"' has '+' ('lPin') on top and '-' ('rPin') on bottom; verify polarity with a voltmeter.
'WaveGen' with 'Bipolar="true"' treats 'Semi_Ampli' as peak-to-peak (for 3V peak / 6Vpp set 'Semi_Ampli="6 V"').
Never draw synthetic matplotlib/SVG/cairo plots; always use SimulIDE's real 'Oscope' component and capture the expanded window.

2. SimulIDE 8051 ('I51Core' / 'MCS51') gotchas
Set 'Frequency="11.0592 MHz"' (not 'Mhz="..."'), 'Ext_Osc="false"', and 'Program="<path>.hex"'.
Wire 'EA' to '5V' (VCC) and 'RST' to 'GND' (0V); without both, the 8051 stays halted around '0.19%' Engine Load instead of running (~30%+).
SimulIDE's 'MCS51.mcu' executes at 6 clock cycles per instruction (2x faster than a 12-clock AT89S52). Keep textbook 12-clock math in calculations and note the 2x SimulIDE clock difference when comparing oscilloscope frequency.
For switch-controlled inputs, verify the switch ground node is a proper 'Node' junction and toggle via 'Norm_Close="false"' (OFF) vs 'Norm_Close="true"' (ON) in separate captures rather than moving the user's cursor.

3. Non-intrusive capture rules (NEVER use 'computer-use' or mouse/keyboard clicks)
Always close SimulIDE cleanly with 'pkill -TERM simulide' (or 'killall -TERM simulide') and delete '~/.local/share/simulide/backup.sim1' before launching so no recovery dialog blocks loading. Never 'SIGKILL' SimulIDE.
When launching SimulIDE from Python 'subprocess.Popen', always pass 'stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL' (unread 'PIPE' fills the 64KB buffer and deadlocks Qt/X11 repaint and 'xwd').
Launch with 'QT_ACCESSIBILITY=1 QT_QPA_PLATFORM=xcb DISPLAY=:0 simulide <file.sim1>' (or on 'DISPLAY=:99' if 'Xvfb' is installed for invisible background capture).
Reuse '/home/dm/Lab2_Report/capture_sim.py' (pure Python 'gi.repository.Atspi' invoking 'do_action(0)' on 'Zoom to fit', 'Start Simulation', and 'Expand', then 'xwininfo -root -tree' + 'xwd -id <wid> -silent' + 'ffmpeg'). Filter windows by size ('w > 1000' for main SimulIDE window, '600 <= w <= 800' for expanded 'Oscope') so 1x1 Qt helper windows are never selected.
Composite the expanded 'Oscope' screenshot onto the blank right half of the main SimulIDE capture so both the full circuit and large waveform scales are visible together.
For simulation videos (under Moodle's 40 MB limit), encode H.264 'yuv420p' ('-crf 24 -vf scale=1280:-2,fps=15') from the real OFF/ON SimulIDE captures with expanded oscilloscope visible.

4. 'mcu8051ide' (Linux Keil uVision equivalent)
Assemble via CLI: 'mcu8051ide --assemble source.asm' inside the file's directory; verify '0 errors, 0 warnings' and inspect the generated '.hex' and '.lst'.
Delete all '~' backup files ('*.hex~', '*.lst~', '*.bin~', '*.adf~') created by re-assembly before zipping deliverables.
For GUI debugger screenshots, create a valid '<tk_mcuide_project>' XML file (see '/usr/share/mcu8051ide/demo/Demo project.mcu8051ide'), launch with '--nosplash --open-project <proj>', start simulator, step into the active loop, switch the bottom notebook to the 'IO Ports' tab (not 'Simulator' RAM tab) so Port 1 and Port 2 pins are visible, and size the window so the assembly code is not clipped.
