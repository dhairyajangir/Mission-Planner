# Helicopter suite barometer failure and recovery

Two historical helicopter suite runs reached the same sensor-configuration fault. In each, the estimator first reported active. The test made the simulated barometers unavailable, then both the aircraft message and the simulator console reported “Config Error: Baro: unable to calibrate”. After restoring the original sensor count and restarting, both barometers reported successful calibration. The firmware reported “ArduPilot Ready”, the estimator reported active again and the case passed. This establishes a startup recovery. The ready message alone does not establish permission to arm. [Selected source lines from both runs](case-lines.tsv) · [Pinned ConfigErrorLoop test](../ardupilot-source/ardupilot-master/Tools/autotest/vehicle_test_suite.py#L12914)

| Recorded run | ConfigErrorLoop inclusive raw lines | Suite outcome |
| --- | --- | --- |
| [Completed November 9 suite](../sitl-evidence/autotest-helicopter/Helicopter-rerun2.log.gz) | 2,128–2,402 | 36 passed, 1 failed, 37 distinct cases |
| [Earlier interrupted suite](../sitl-evidence/autotest-helicopter/Helicopter-killed-partial.log.gz) | 2,548–2,827 | 15 passed, 1 failed, 16 completed cases |
| [Overwritten restart](../sitl-evidence/autotest-helicopter/Helicopter-rerun1-clobbered.log.gz) | No completed case | 0 completed cases |

The 16 completed cases from the interrupted suite repeat names in the 37-case run. The one failure in both was `RotorRunup`. Four further unmodified single-case attempts also failed, for six historical failures of that case. One separate retry passed after a change to the test's timeout. The complete unmodified suite remains 36/37. [Eight run transcripts and hashes](runs.csv) · [Suite index](../sitl-evidence/autotest-helicopter/autotest-results.csv) · [Timeout evidence](../Copter-Frame-Types-Trace.md#rotorrunup-failure-explained-a-1-s-wall-clock-wait-against-an-11-s-simulator-time-runup)

Both suite transcripts identify `arducopter-heli` and report `ArduCopter V4.8.0-dev (15a10bb4)` elsewhere in the same run. The verifier separately checks the helicopter and shared test source files against their Git blobs at archive revision `72b238201f5ea3b556e3809b2ec704fcf701474a`. The logs identify the reported build revision and executable name. The historical executable's file hash remains unverified. This audit supplies fault evidence for `ledger:copter-helicopter-autotest` for this particular sensor-startup case. It covers archived SITL behavior only. [Source archive provenance](../ardupilot-source/archive-provenance.json) · [Helicopter suite](../ardupilot-source/ardupilot-master/Tools/autotest/helicopter.py#L23)

Run `python -B copter-heli-suite-outcomes/verify.py` to check the source blobs, raw line boundaries, sensor recovery, all eight transcript digests and the closed-case counts. [Verifier](verify.py)
