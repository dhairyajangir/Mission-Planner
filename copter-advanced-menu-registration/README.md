# Terminal and Script REPL in the Advanced setup menu

The original Mission Planner 1.3.83 capture shows **Terminal** below the expanded **Advanced** row while the vehicle link was closed. The screenshot shows the Terminal label, and the X window tree places it at (86, 299) with a size of 172 × 30. The same expanded menu has no Script REPL row. The selected page was ConfigAdvanced. [Original screenshot](../gui-original-advanced-warnings-route/recovered/screen-advanced.png) / [Window tree](../gui-original-advanced-warnings-route/recovered/windows-advanced.txt) / [Capture conditions](../gui-original-advanced-warnings-route/README.md)

Both page types and both registration branches are present in the portable release. In InitialSetup.HardwareConfig_Load the two entries share the Advanced parent. The registration helper adds a page only when its enabled argument is true.

| Entry | Conditions for stock registration |
| --- | --- |
| Terminal | The display configuration has both isAdvancedMode and displayTerminal enabled. The page registration then receives literal true, so a closed link still permits the row. |
| Script REPL | The display configuration has both isAdvancedMode and displayREPL enabled, and the current base stream is open. |

The compiled REPL branch makes no additional check for vehicle family, parameter count or onboard scripting availability. Its gate describes whether Mission Planner registers the menu row. The compiled Basic preset sets isAdvancedMode false, displayTerminal false and displayREPL true, so the outer gate suppresses both entries. The Advanced preset sets all three flags true. A custom display configuration can specify different flags. [Release instructions and presets](release-il.txt) / [Pinned registration](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs) / [Display profiles](../mission-planner-1.3.83-source/ExtLibs/Utilities/DisplayView.cs)

The prior modified-copy probe constructed the REPL component directly. Its page face and control-state observations do not show a user opening it through the connected original menu. The retained Terminal screenshot establishes the visible menu entry only. Neither page was opened during this audit, and neither tool was used against a vehicle. [Earlier component results](../mission-planner-gui-faces/connected/faces-index.csv)

From the archive root, run `python -B copter-advanced-menu-registration/verify.py` to check the retained instructions and capture. Add `--replay` on Windows to read the original assemblies again with Mono.Cecil and compare the result. The inspector reads metadata without loading the application or instantiating either page. [Verifier](verify.py) / [Metadata reader](Registration.cs)
