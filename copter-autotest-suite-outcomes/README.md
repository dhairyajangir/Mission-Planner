# Copter suite results and a sensor-health fault case

The five archived Copter autotest transcripts contain **430 terminal results for 424 distinct test names**. Taking each name’s last result gives 421 passed and three failed. One of those 421, `ScriptingOSD`, explicitly skipped its feature check because SFML was unavailable. [Recorded outcomes and input hashes](observations.json) · [Suite result collector](../research-tools/summarise-autotest.py)

## SensorErrorFlags

The `SensorErrorFlags` case in the second transcript starts at line 214736 and passes at line 215031. The harness recorded each simulator input’s previous value, confirmed its changed value and inspected the onboard log after each of the four stages. The paired inputs correspond to two simulated barometers and three simulated magnetometers. [Original transcript](../sitl-evidence/autotest/Copter-rerun1.log.gz) · [Pinned test body](../ardupilot-source/ardupilot-master/Tools/autotest/arducopter.py#L16584)

| Stage | Confirmed simulated input | Onboard-log inspection line | ERR pair required by the test (subsystem, error code) |
| --- | --- | ---: | --- |
| Barometers unavailable | Both changed from 0 to 1 | 214822 | (18, 4) |
| Barometers restored | Both returned to 0 | 214845 | (18, 0) |
| Magnetometers unavailable | All three changed from 0 to 1 | 214872 | (3, 4) |
| Magnetometers restored | All three returned to 0 | 214901 | (3, 0) |

The test searches `ERR` entries for each required pair and raises an exception on timeout. The archived transcript contains the readbacks, log-file lists and overall pass. It does not print the four matching records or their timestamps. The code searches the current onboard log afresh for each pair, so these materials do not establish the time of an individual transition. The recorded simulator identifies as ArduCopter 4.8.0-dev (`15a10bb4`). The source comparison uses the separately pinned tree `72b238201f5ea3b556e3809b2ec704fcf701474a`. [Source provenance](../ardupilot-source/archive-provenance.json)

## Retries and incomplete checks

| Archived run | Passed records | Failed records |
| --- | ---: | ---: |
| First run, speedup 8 | 199 | 0 |
| Remaining 225 names, speedup 8 | 221 | 4 |
| Second retry, speedup 1 | 0 | 2 |
| Third retry, speedup 1 | 0 | 1 |
| Fourth retry, non-debug build, speedup 1 | 1 | 2 |

The first run ended with an alarm after about 90 minutes. Its `ArmSwitchAfterReboot` case opened without a terminal result and later passed in the named 225-case run. Three tests have multiple *completed* outcomes. `FlyMissionTwice` and `SMART_RTL_Repeat` each failed three times. `SMART_RTL_EnterLeave` failed twice and passed on the final run. The other final failure, `PeriphMultiUARTTunnel`, stopped at its required AP_Periph build before it could exercise the peripheral scenario. [First-run timing](../sitl-evidence/autotest/Copter.progress) · [Named rerun](../sitl-evidence/autotest/Copter-rerun1.progress) · [Per-run records](../sitl-evidence/autotest/autotest-results.csv)

The pinned suite lists seven names under `disabled_tests()`. The targeted 225-case run reported an outcome for all seven, with five final passes and two final failures across the full series. In particular, the `ScriptingOSD` transcript reports the missing SFML prerequisite at line 214454 and a pass at line 214572. The headline pass count measures final harness statuses. This audit does not assume that every other pass completed every feature assertion. [Disabled names](../ardupilot-source/ardupilot-master/Tools/autotest/arducopter.py#L24253) · [OSD early return](../ardupilot-source/ardupilot-master/Tools/autotest/arducopter.py#L22247) · [Final results](../sitl-evidence/autotest/autotest-final.csv)

Run `python -B copter-autotest-suite-outcomes/verify.py` from the archive root. It re-parses the five compressed transcripts, compares every terminal result to its per-run row and every final result to the latest recorded attempt, and checks the selected sensor case against the pinned test body. It runs no simulator or vehicle. [Verifier](verify.py)
