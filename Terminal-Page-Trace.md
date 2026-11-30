# Terminal page trace

Scope: bounded offline execution of the original Mission Planner 1.3.83 `ConfigTerminal` page on 16 November 2026. `research-tools/PageTerminalProbe.cs` constructs two page instances on an STA thread, shows each in an off-screen 1100 by 760 WinForms host, pumps events and calls selected original methods by reflection. The first instance observes Load with no application shell; the second uses `CommsInjection` as an in-memory transport for text, receive, command, history and closing handlers. No connect, serial-open, reboot, SSH or log action is invoked. No vehicle or SITL is attached.

## Provenance and reproduction

`research-tools/run-terminal-probe.ps1` compiles the harness with the .NET Framework compiler. It refuses existing evidence directories. A 45-second watchdog records a timeout and exits instead of leaving a hung probe.

The executed sibling `mission-planner-isolated/MissionPlanner.exe` has SHA-256 `a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a`, matching the portable executable. Its assembly version is `1.3.9384.38250`; the archive identifies the release as 1.3.83. The isolated Utilities dependency has redirected data paths, so this remains `gui_kind=modified-copy`. Full executable, Utilities, Comms and Controls hashes are retained in `gui-terminal-evidence-run2-richtext-state/binary-provenance.json`.

The existing REA main-executable index identifies `ConfigTerminal` as type token `0x020002A3`. Runtime method tokens match the indexed entries: receive `0x06001220`, `addText` `0x06001221`, KeyDown `0x06001223`, closing `0x06001224` and KeyPress `0x06001225`. `rea-methods.json` retains declared methods and IL hashes for comparison with the original index. These are original binary methods, not source-built replacements.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File research-tools/run-terminal-probe.ps1 `
  -Isolated '..\mission-planner-isolated' `
  -Output '.\gui-terminal-evidence-run3-repeat'
```

Pass an explicit isolated directory when using a linked worktree under another parent.

## Load without the normal application shell

The runtime log records `MainV2.instanceNull=True` and `connectionControlNull=True`. The terminal transport initially is null. Showing the first page runs its Load handler and raises one `Invalid BaudRate` message box; the hook logs it and answers Cancel. The created `MissionPlanner.Comms.SerialPort` wrapper remains closed. The page then renders instead of blocking on a dialog. The fixture never opens this wrapper.

The source's `setcomport` creates a wrapper, sets its name, then reads `MainV2._connectionControl.CMB_baudrate.Text` inside a catch that shows `InvalidBaudRate`. The missing connection control is a concrete harness limitation. This observation is consistent with a modal wait in earlier face-probe timeouts, but those historical processes were not instrumented here; it does not prove the cause of every prior timeout or an application startup defect.

For the second page the harness installs an already-open **in-memory** `CommsInjection` before showing it. Load sees a non-null transport and produces no further warning. `Activate` and `Deactivate` are not called: both reference the missing `MainV2.instance` menu. The closing handler is tested directly instead.

## Text and wire observations

| Fixture/action | Direct result |
|---|---|
| Pending draft `typed`; `addText` receives `boot`, NUL, ESC `[K`, `ready`, trailing CR | Backing text becomes `bootreadytyped`; input boundary is 9. NUL, ESC `[K` and trailing CR are removed; draft retained. |
| Add `\nnext\n` | Output inserts before the draft; boundary advances to 15. |
| Memory RX contains `sensor`, NUL, ESC `[K`, CR and LF | Receive handler drains the fixture, leaving backing text `bootready\nnext\nsensor\ntyped`; boundary is 22 and RX count is zero. |
| Direct `addText("\bdiscard")` | Backspace marker and all following inserted text are removed; previous prefix and draft remain. This is direct method input: the tested serial receive filter excludes backspace. |
| Backspace or Left with empty draft at boundary | KeyDown sets `Handled=True`. |
| Submit `status`, `status`, `help`, `+++`, empty command | Five captured memory writes: `status\r`, `status\r`, `help\r`, raw `+++`, `\r`. |
| Inspect command history | Exactly `status`, `help`, `+++`: consecutive duplicate and empty entries are excluded, despite their captured writes. |
| Draft `draft`, Up, further Up at oldest, then Down at newest | Up replaces the draft with history. Oldest remains `status`; Down beyond newest retains `+++` instead of restoring the draft or producing an empty entry. |
| Closing handler with synthetic `threadrun=True` | Flag resets to false and memory transport closes. No actual reader thread was started. |

The Enter fixtures explicitly include one newline in `RichTextBox.Text` before calling KeyPress, because the non-MONO source branch subtracts one character when extracting a command. This checks that branch with a specified state; it does **not** prove the ordering of actual Windows keyboard events or that a physical Enter key yields the same text state. `tx.csv` records byte-for-byte writes independently of command-history assertions. `states.csv` records backing text as UTF-8 base64 plus input/history indexes.

## Retained runs and rendering limit

- `gui-terminal-evidence-run1-bitmap-text-omitted/`: first run, exit 0, 18 PASS assertions, one message box and five writes. Exact harness source is retained. PNG inspection showed an empty console area even though backing-text assertions passed.
- `gui-terminal-evidence-run2-richtext-state/`: repeat with additional visibility/handle logging and raw RTF; exit 0, 19 PASS assertions, one message box and five writes. Runtime reports the RichTextBox visible, handle created, bounds `(0,60,1101,699)` and text length 27 at the output/draft snapshot.

The PNGs capture page chrome and console borders, **not the console text**. Microsoft documents that [Control.DrawToBitmap does not fully render RichTextBox contents](https://learn.microsoft.com/dotnet/api/system.windows.forms.control.drawtobitmap). The empty console bitmap is consistent with that capture limitation; raw text states and `output-and-draft.rtf` are the evidence for text content. Neither run is evidence of a visible human-operated terminal. No probe assertion failed in these two runs; earlier L2 timeout evidence remains referenced by the unchanged prior claim row.

## Source correspondence and limits

In `mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigTerminal.cs`, receive filtering is at lines 65–106, output/draft handling at 109–149, history/boundary handling at 161–200, closing at 202–218, command extraction and write branching at 220–279, and Load/transport setup at 326–347. Source comparison explains the observed paths but does not establish a reproducible source-to-release build.

Limits: no native keyboard injection, actual serial device, normal MainV2 startup, Activate/Deactivate menu behavior, real connection, background reader lifecycle, alternate terminal/SSH modes, log download, physical reboot, packet loss or real-aircraft behavior. These are partial L3 instrumented observations in a modified copy. The original-GUI coverage target remains open.
