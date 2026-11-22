# GPS field units in a recorded Copter DataFlash log

Mission Planner 1.3.83 plotted `GPS.GMS` as milliseconds without a unit suffix, although the recorded field metadata specifies seconds with a multiplier of approximately 0.001. The altitude curve preserved meter-scale values and also lacked a unit suffix. Removing the single GPS field-to-unit mapping changed the released parser's return values. All 391 Y values and both curve labels stayed identical.

| Field | Unit and multiplier stored in BIN | Released GetUnit with GPS mapping | Released GetUnit without GPS mapping | First → last plotted Y |
| --- | --- | --- | --- | --- |
| GPS.GMS | s, ≈0.001 | null, 0 | empty string, 1 | 278555600 → 278633600 |
| GPS.Alt | m, ≈0.01 | null, 1 | empty string, 1 | 578.12 → 584.09 |

The downloaded BIN contains 198 FMTU records for 195 message types, 39 UNIT records, 15 MULT records and 391 GPS records, all for receiver 0. Only the 44-byte GPS FMTU record at offset 70,665 was omitted from the comparison copy. All GPS samples and unit and multiplier definitions were preserved byte for byte. Both inputs retain the source log's final partial MAG record. [Copter BIN](../sitl-evidence/nonempty-log-probe/downloaded.bin) · [Input hashes, release hashes and four curve measurements](observation.json)

## From the firmware fields to the plotted values

The firmware defines the GPS columns, unit identifiers and multiplier identifiers in AP_GPS. AP_Logger writes the format-to-unit mapping and the separate unit and multiplier definitions. A direct decode of the BIN maps GMS to identifiers `s/C` and Alt to `m/B`. [GPS record definition](../ardupilot-source/ardupilot-master/libraries/AP_GPS/LogStructure.h) · [Firmware metadata writer](../ardupilot-source/ardupilot-master/libraries/AP_Logger/LogFile.cpp)

The released DFLogBuffer contained 195 FMTU dictionary entries on the original input and 194 on the comparison copy. Its Unit and Mult dictionaries were empty in both runs. In the pinned source, both dictionaries start empty. The loops that populate them at lines 269 and 281 run only if their respective dictionary already has entries. BuildUnitMultiList leaves the unit unresolved and the numeric parse produces zero for GMS. For altitude's `e` binary format, the format decoder supplies the scaled value and the table builder explicitly sets the additional multiplier to one. With the GPS mapping absent, GetUnit returns its empty-string/one default. [DFLogBuffer](../mission-planner-1.3.83-source/ExtLibs/Utilities/DFLogBuffer.cs)

LogBrowse.GraphItem_AddCurve appends a unit suffix only when it has a nonempty string. It multiplies Y values only for multipliers other than zero and one. The actual curve labels were `GPS.GMS` and `GPS.Alt` on both inputs. [Release graph path](../mission-planner-1.3.83-source/Log/LogBrowse.cs)

## Replay

Run `python -B copter-log-field-units/replay.py` from the research repository. It independently decodes the two GPS fields from the BIN and checks the ordered hash of all 391 plotted Y coordinates for each curve. On Windows with .NET Framework, add `--replay` to regenerate both inputs' original-release results in a temporary directory. The probe calls DFLogBuffer.GetUnit and the original LogBrowse graph method offscreen with the map cache in offline mode. This study covers one simulator log, two fields and line-number X coordinates. [Replay](replay.py) · [Existing offscreen graph probe](../research-tools/CopterLogGraphProbe.cs) · [Earlier interactive altitude capture](../gui-original-copter-log-browser/README.md)

A [firmware-side check in two recordings](../copter-firmware-gps-log-metadata/README.md) ties the GPS unit declarations to ArduCopter revision 72b23820 in both runs.
