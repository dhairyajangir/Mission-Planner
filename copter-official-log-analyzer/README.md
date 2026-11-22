# Official Windows LogAnalyzer on a retained Copter log

The Windows runner selected by Mission Planner 1.3.83 produced an XML report on the same 140,847-line Copter log previously selected in the original Auto Analysis file picker. The process exited with code 0, wrote 2,280 bytes to standard output and left standard error empty. A second invocation on a fresh temporary copy produced the same XML elements, attributes and values after accounting for the temporary input directory. [Runner XML](observed/report.xml) · [Console output](observed/stdout.txt) · [Archived picker observation](../gui-original-log-analyzer/README.md)

| | Official Windows runner | Earlier Python 3 adaptation |
|---|---:|---:|
| Reported text lines | 140,847 | 322,218 |
| Skipped lines | 0 | 11 |
| Duration in header | 0:01:17 | 0:03:03.799784 |
| GOOD / FAIL / UNKNOWN / NA | 6 / 5 / 5 / 1 | 4 / 2 / 10 / 1 |
| Final XML result | Vibration, UNKNOWN | VCC, UNKNOWN |

Both reports name ArduCopter V4.8.0-dev and firmware hash `72b23820`. They cover the same 17 test names on different recordings. The earlier analysis used the project's Python 3 changes and a separate binary-to-text converter. The difference in results cannot be attributed to the analyzer alone. The grades are the analyzer's interpretation of simulator data. [Earlier XML](../sitl-evidence/loganalyzer-run/analysis.xml) · [Earlier edits and input](../sitl-evidence/loganalyzer-run/EDITS.md)

A subsequent comparison used the same input for both analyzers. Five of 17 statuses changed, with identical values for all 1,431 parameters. [Matched-input reports](matched-input/README.md)

The official XML header matches the archived text's byte size, line count and firmware identity. Its 1,431 parameter names and numeric values match the last recorded value for every name across 1,436 PARM lines. Mission Planner produced this text from a 5,660,672-byte BIN. The earlier conversion audit found one more MAG and one fewer UNIT record in its text than in the independent binary decode. The current checks use the retained conversion as the analyzer input. [Input text](../sitl-evidence/nonempty-log-probe/converted.log) · [Conversion check](../sitl-evidence/nonempty-log-probe/conversion-verification.json) · [BIN identity](../sitl-evidence/nonempty-log-probe/download-verification.json)

## What the release reader returned

The original `MissionPlanner.Utilities.LogAnalyzer.Results(string)` method returned the first 16 names and statuses in the official XML. The list ends with VCC, UNKNOWN. The 17th XML entry, Vibration, UNKNOWN, was absent. The returned object's public fields contain the 10 header fields and the result list. It exposes no parameter collection. The source advances from the header to the results section, then appends a pending result only on reaching the next result's opening tag. The probe called the released reader directly on Windows. A full-application report window was outside this run. [Captured field and row list](observed/reader.json) · [Probe](ReadRelease.cs) · [Pinned reader source](../mission-planner-1.3.83-source/Utilities/LogAnalyzer.cs)

## Provenance and repeatability

The 64-bit-OS branch in `Utilities/LogAnalyzer.cs`, lines 40–44, selects the official ZIP. The included `runner.exe` has an x86 PE machine code of 0x014c. Its ZIP timestamp is 2017-09-28. The helper's working directory and arguments at lines 81–85 were preserved. The retained local download was checked by digest, the ZIP names and sizes were inspected, and the archive was extracted under a fresh temporary directory. Only a copy of the known text log was supplied. The run used the Windows sandbox with no GUI or installation. [Official archive location](https://firmware.ardupilot.org/Tools/MissionPlanner/LogAnalyzer/LogAnalyzer64.zip) · [Release instructions](../copter-offline-log-report-audit/release-il.txt) · [Replay](replay.py)

| Artifact | SHA-256 |
|---|---|
| LogAnalyzer64.zip, 1,110 entries including directories | `90af7b084947ccc4d2d231f9abdeca83956a87434a887ef58f906b1bc32d5ca5` |
| runner.exe | `7c42fd81ed2d5794d0e719195ed99203cbac635a3363c9eb27fc25f6f1ca8a72` |
| Input text | `2a09825386071ec0a636c61edbf6296d10e189fe440835ef253c21063b1d7576` |
| Original runner XML | `d41bf8881256f7f70967c8aefd20614935ac64424c298b7f0496d7a743aa789b` |
| Release MissionPlanner.exe | `a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a` |

From the repository root, run `python -B copter-official-log-analyzer/verify.py` to check the input and both XML reports against the reader record. The following commands repeat the analyzer in a fresh output directory and execute the original reader separately on Windows. The ZIP path points to the previously downloaded archive. The replay performs no download.

```powershell
python -B copter-official-log-analyzer/replay.py "<local ZIP path>" "<new output directory>"
python -B copter-official-log-analyzer/verify.py --zip "<local ZIP path>" --replayed "<new output directory>/report.xml"
python -B copter-official-log-analyzer/reader.py
```
