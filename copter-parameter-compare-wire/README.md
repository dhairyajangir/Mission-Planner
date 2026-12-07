# Comparing a recorded Copter parameter list with an archived backup

Mission Planner 1.3.83 marked 103 rows in its offscreen ParamCompare grid. One parameter differed at wire precision. The recorded Copter value for `STAT_RUNTIME` was 0 and the backup contained 154. The prototype's `params.diff` returned this same change. The other 102 checked rows each contained two decimal strings for the same float32 value. For example, the current and proposed values for `AHRS_COMP_BETA` were `0.100000001490116` and `0.100000001`. [Grid rows and hashes](rows.json)

The archived MAVLink downlink and backup came from separate simulator runs. The decoder recovered every parameter index from 0 through 1,430, plus 36 unindexed messages from vehicle 1/component 1. For the form's current dictionary, it took the last value received for each of the 1,431 names. Three names changed between their indexed entries and their final readings.

| Parameter | Indexed value | Last value |
| --- | ---: | ---: |
| BARO1_GND_PRESS | 94502.828125 | 101325.0625 |
| BARO2_GND_PRESS | 94502.4765625 | 101324.9453125 |
| MIS_TOTAL | 0 | 1 |

All 1,431 names were also present in the backup text. The released file loader retained 1,425 and omitted `BARO1_GND_PRESS`, `BARO2_GND_PRESS`, `BARO3_GND_PRESS`, `BARO_GND_TEMP`, `FENCE_TOTAL` and `FORMAT_VERSION`. The six omitted names were absent from the comparison grid. [Wire fixture](../sitl-evidence/archive-param-repeat-loss/to_client_output.bin) · [Backup](../sitl-evidence/custom-gcs-functions/params-baseline.param)

## Replay

`python -B copter-parameter-compare-wire/replay.py` decodes the archived wire traffic, checks both fixture hashes and the four loaded release modules, and compares the retained rows with the prototype. On Windows with .NET Framework, `python -B copter-parameter-compare-wire/replay.py --replay` also recompiles the temporary harness and rereads the original form's grid. It passes all decoded current values as exact float32 bits and uses the original release file loader for the backup. The form runs offscreen with invariant culture. The probe ends before Continue and makes no connection or parameter writes. [Replay script](replay.py) · [Existing harness](../copter-parameter-compare/CompareRows.cs)
