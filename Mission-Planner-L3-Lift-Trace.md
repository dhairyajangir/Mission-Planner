# Mission Planner L3 lift trace (22 November 2026)

Scope: bounded runs of original Mission Planner 1.3.83 code for rows that were below L3. No vehicle, simulator, hardware or live link was used. ArduPilot SITL was neither started nor stopped.

## How it ran

- Harness: `research-tools/mp-lift-probe.cs`, a single reflection harness built with the .NET Framework `csc` compiler. It loads `MissionPlanner.exe` (SHA-256 `a49e30e2…`, identical to the portable release) and its DLLs from `mission-planner-isolated`. That is the data-redirected copy: `MissionPlanner.Utilities.dll` has two data-directory methods rewritten (see `Mission-Planner-Investigation.md`), so none of this is an unmodified installation. The harness uses the application's own `MissionPlanner.exe.config` binding redirects.
- Runner: `research-tools/mp-lift-run.ps1` regenerates fixtures with `research-tools/mp-lift-make-fixtures.py`, compiles the harness and runs each subcommand. Output goes to `mission-planner-binary-evidence/lift-l3/<subcommand>/` (`console.txt`, `result.txt`, `http-requests.log`, plus extra files where noted).
- Network: `WebRequest.DefaultWebProxy` is set to a proxy inside the harness. The proxy serves local fixtures from memory and refuses every `CONNECT` and every absolute URL to another host. Each `http-requests.log` lists every request Mission Planner made and the verdict. The refused hosts were firmware.ardupilot.org, raw.githubusercontent.com, autotest.ardupilot.org, ssl.google-analytics.com and maps.google.com. Nothing was downloaded from them.
- GUI types were constructed on an STA thread without `Show()` and, unless stated, without `Activate()`. A background closer was armed for Mission Planner message boxes; none appeared in these runs. This is a modified copy and a headless harness, never the original GUI.

## Results

**ConfigFirmwareManifest / `APFirmware`** (`lift-l3/manifest/`)
- The static constructor's background `GetList()` went to firmware.ardupilot.org and was refused; `Manifest` stayed null.
- `GetList(<local gz fixture>, force)` loaded 11 entries. The `CubePilot` append request was refused.
- `GetRelease(OFFICIAL)` returned 8 entries, the highest version per MAV type, with three Copter formats at 4.5.7. 4.5.6 was dropped. `BETA` and `DEV` returned 1 entry each.
- `GetBoardID`: `CubeOrange` and `CubeOrange-BL` returned 140, and the USB VID/PID `2DAE/1016` returned 140. An unknown VID/PID, or no hardware id, returned null.
- Faults: malformed JSON, a non-`System.Version` `mav-firmware-version`, a non-gzip body and a 404 each left the previously loaded manifest in place (errors are only logged). With no earlier manifest, malformed JSON left `Manifest` null, and a later `GetRelease` threw `NullReferenceException`.
- An earlier attempt whose "good" fixture contained `4.6.0-beta2` in that field also left `Manifest` null. That run was overwritten; the bad-version case is kept as a fault fixture.

**ConfigFirmware / `Utilities/Firmware.cs`** (`lift-l3/fwlist/`)
- `getFWList` parsed a local `firmware2.xml` fixture with 3 entries.
- `getAPMVersion` sent `HEAD` to the fmuv3 URL, then read `git-version.txt`. The Copter entry was renamed to `ArduCopter V9.9.9-fixture`, with the old name moved to `desc`. The Plane entry's file had no `APMVERSION:` line, so its name was unchanged. The entry with no URLs was untouched.
- Faults: malformed XML threw `InvalidOperationException` to the caller. A 404 mirror followed by a refused external mirror threw `HttpRequestException`. `getUrl` was also checked.

**ConfigDroneCAN / `DroneCAN.dll`** (`lift-l3/dronecan/`)
- A sender instance (node 10) produced SLCAN text for NodeStatus (1 frame) and a debug LogMessage (9 frames, transfer CRC).
- A receiver decoded both through `ReadMessageSLCAN`, and the LogMessage also through the byte-wise `ReadSLCAN`. All fields matched.
- Faults:
  - A flipped payload nibble caused 1 `FrameError` (CRC) and no message.
  - A dropped middle frame caused 1 `FrameError` (toggle).
  - A last frame on its own, a truncated line, an oversized DLC and an unknown type id were each silently ignored.
  - A non-hex identifier threw `FormatException` out of `ReadMessageSLCAN`, which does not catch it.
- The page (`ConfigDroneCAN`) itself was only constructed, in 4.5 s with 35 controls (`lift-l3/construct/`). Its MAVLink-CAN connect path was not run.

**ConfigTerminal** (`lift-l3/terminal/`)
- An in-memory `ICommsSerial` was placed in the page's static `comPort` before the handle was created, so `Terminal_Load` kept it. Earlier headless attempts timed out here, most likely because `setcomport()` reaches `MainV2._connectionControl` and then a message box.
- `comPort_DataReceived` appended lines to `TXT_terminal`. The page's own help text appeared after the first line.
- Faults:
  - NUL, 0xFF, BEL and `ESC[K` were filtered: `AB` was kept from that input.
  - In `abc\bdef`, the backspace was dropped and `abcdef` shown.
  - A 300-character line was split at the 256-byte buffer.
  - A `ReadByte` IOException with `threadrun=true` printed `Error reading com port`.

**SITL page** (`lift-l3/sitl/`)
- The page was constructed. `sitldirectory` was redirected to the evidence folder; the default directory under isolated-data already existed.
- With every download refused and an empty directory, `GetDefaultConfig(quad)` returned an empty string.
- With local copies of the ArduPilot snapshot's `vehicleinfo.json` (saved as `vehicleinfo.py`, the JSON shape Mission Planner downloads) and its parameter files, `cleanupJson` rewrote the file. quad, plane, rover and heli then resolved to `copter.parm`, `models/plane.parm`, `rover.parm` and `copter-heli.parm`. An unknown frame returned an empty string.
- Fault: a truncated `vehicleinfo.py` returned an empty string. The error was logged, not thrown.

**NoFly** (`lift-l3/nofly/`)
- `NoFly.LoadNoFly` on a synthetic KML gave 5 polygons and 1 route. The two MultiGeometry polygons were each added twice, because the parser's element event and the MultiGeometry recursion both handle them.
- The KML extracted from the shipped `SouthAfricaNoRPASOutlined.kmz` added 265 polygons and 121 routes.
- Faults:
  - Truncated KML threw `XmlException`, as did non-XML input.
  - A polygon without an outer boundary threw `NullReferenceException`.
  - Non-numeric coordinates were accepted as a polygon.
- All exceptions reach the caller. `Scan()` was not run because its HK/EU loaders download from the network.

**Scripts / `Script` host** (`lift-l3/script/`)
- `new Script(true)` ran its built-in prints (`hello world from python`, `cs.roll` = 0.0) with no `MainV2` instance.
- `runScript` produced `lift hello 42`, and read `cs` (`roll=0.0 mode=Unknown`) and `Script.Sleep`.
- A syntax error and a ZeroDivisionError were formatted to the `OutputWriter`. `CustomMessageBox.Show` then threw `ShowEvent Not Set` out of `runScript`, because no UI hook is registered in a harness.
- The shipped `Scripts/datetime.py` failed with `SyntaxError` at its Python 2 `print st`. The other shipped scripts were not run: most loop on a live vehicle.

**Utilities** (`lift-l3/utilities/`)
- `POI.LoadFile` added 2 good lines, skipped lines with fewer than 3 fields and then stopped with `FormatException` on a bad latitude. Its private `loading` flag stayed `true` after that, which suppresses later autosaves.
- `POI.SaveFile` wrote the 4 points. The autosave path was redirected into the evidence folder first.
- `XmlColor` round-tripped ARGB, and an invalid `Web` colour became Black.
- `Firmware.getUrl` was covered in the fwlist run.

**Plugins** (`lift-l3/plugins/`)
- `CodeGenRoslyn.BuildCode` was run with a fresh temporary cache on all 32 loose plugin sources from the shipped plugin directory (`plugins-disabled-for-test`), plus one broken fixture.
- All 32 shipped files compiled. Seven of them (`example2`–`example8.cs`) are empty files with the same MD5, so every one after `example2` was served from the cache as the `example2` assembly. The broken fixture returned null with 7 error lines in `lasterror`.
- `PluginLoader.InitPlugin`: `example.cs` (`Init` returns false) was not queued. `example3-fencedist.cs` (`Init` true) joined `LoadingPlugins` as FenceDist 0.10.
- `Loaded`/`Loop`/`Exit` and the five plugin projects were not run.

**Screen catalogue** (`lift-l3/construct/construct.csv`)
- All 67 screens in `coverage/page-catalogue.csv` were constructed headlessly without errors. That includes `InitialSetup` and `ConfigTerminal`, which timed out in the earlier shown-off-screen runs.
- Constructor network attempts (autotest.ardupilot.org, analytics, maps) were refused.
- Construction only: no Show, no Activate and no vehicle.

**Motor test page layout** (`lift-l3/motorlayout/page-lookup.csv`)
- The private `ConfigMotorTest.lookup_frame_layout` read the shipped `APMotorLayout.json` for all 78 (class, type) pairs in `sitl-evidence/motor-layout-compare/layout-vs-source.csv`.
- All 56 "agree" pairs returned layouts with the source motor count, and all 19 JSON-only pairs returned layouts. The 3 source-only pairs (1/19, 4/20, 4/21) found nothing.
- Invalid input (1/99, 99/0, -1/-1) after a valid lookup left the previous Quad X layout in place, because `motor_layout` is a struct that is not reset. A page reused across frame changes could therefore show a stale layout. That was not observed in a GUI.

## Not lifted

- **Drivers**: running the bundled DPInst/devcon installers would change system driver state, so it was not done.
- **SikRadio**: the standalone SikRadio app is not in the portable distribution. The `Radio.Sikradio` page constructed, but that is the separate `Radio` row.
- **setup-page-parameters**: no page parameter behaviour was executed here.
- **InitialSetup, MainV2 and Controls**: already lifted by other commits; not re-claimed.
