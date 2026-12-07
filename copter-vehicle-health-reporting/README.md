# Copter GPS quality reporting during two archived outages

The two EKF3 cores set bit 9 of the DataFlash GPS quality mask when the simulated receiver lost its 3D fix. Both cleared the bit after the receiver regained its fix. The internal filter fault mask stayed zero in every decoded sample, including those taken after the longer outage triggered a landing.

All three recordings identify ArduCopter V4.8.0-dev (`72b23820`). Each client report identifies the same simulator binary SHA-256. The nominal recording provides a same-build GUIDED flight with a commanded landing. Its timing and trajectory differ from the two outage runs. Within each outage recording, the vehicle's parameter log, GPS receiver log and two estimator-core logs provide a common boot clock. The external client's confirmations and GPS messages provide a second observation on the client's own clock. No new flight was run for this analysis.

| Archived recording | GPS receiver samples at fix type 1 / total | Samples with XKF4.GPS = 512 / total per core | LAND reason in DataFlash |
| --- | ---: | ---: | --- |
| [Nominal](../sitl-evidence/archive-copter-flight-3/results.json) | 0 / 182 | 0 / 365 | 2, GCS command |
| [Brief outage](../sitl-evidence/archive-copter-gps-short-loss/results.json) | 15 / 193 | 30 / 385 | 2, GCS command |
| [Extended outage](../sitl-evidence/archive-copter-gps-loss/results.json) | 126 / 247 | 252 / 495 | 6, EKF failsafe |

Each outage trace follows GPS instance 0 in its own run. In each, valid GPS samples reported fix type 6 with ten satellites. During the interruption the receiver reported fix type 1 with three satellites. Both cores recorded the same sequence of GPS masks, 0 → 512 → 0, at identical sample timestamps within each recording. The nominal receiver kept fix type 6 and both cores kept a zero GPS mask.

## Event order on the vehicle's boot clock

Times below are seconds since boot, rounded to milliseconds. Each time identifies the first recorded sample of that change. The [observations](observations.json) preserve the integer microseconds, both core traces, input hashes, counts and disarm records.

| Recorded transition | Brief outage | Extended outage |
| --- | ---: | ---: |
| Vehicle armed | 42.420 | 42.397 |
| GPS simulation parameter changed to off | 48.415 | 48.395 |
| GPS fix type changed to 1 | 48.810 | 48.810 |
| Both cores recorded GPS mask 512 | 48.850 | 48.850 |
| GPS simulation parameter changed to on | 51.422 | 73.650 |
| GPS fix type returned to 6 | 51.809 | 74.010 |
| Both cores recorded GPS mask 0 again | 51.849 | 74.050 |

The brief run remained armed in GUIDED through fix recovery. Its GCS-commanded LAND began at 52.042 s. The extended run entered LAND at 56.549 s with reason 6 and recorded disarm at 73.094 s. GPS recovered afterward. The long run therefore supports recovery of the receiver and the estimator quality indication after disarm. Its last logged mode was LAND.

## Meaning of the fields

The pinned EKF3 code defines `bad_fix` as the tenth bitfield in its private GPS check mask. A GPS report below a 3D fix sets the bit and updates a pre-arm diagnostic string. An acceptable fix clears the bit. The logger writes this GPS mask to `XKF4.GPS` and separately writes internal filter faults to `XKF4.FS` and solution status to `XKF4.SS`. Both observed GPS interruptions began after arming, and the bit transitions alone do not establish any pre-arm rejection. [Field declaration](../ardupilot-source/ardupilot-master/libraries/AP_NavEKF3/AP_NavEKF3_core.h#L1582) · [Fix check](../ardupilot-source/ardupilot-master/libraries/AP_NavEKF3/AP_NavEKF3_Measurements.cpp#L572) · [Logger](../ardupilot-source/ardupilot-master/libraries/AP_NavEKF3/AP_NavEKF3_Logging.cpp#L178) · [Mode reasons](../ardupilot-source/ardupilot-master/libraries/AP_Vehicle/ModeReason.h)

The external client recorded GPS_RAW_INT fix loss and recovery in each outage. Its EKF_STATUS_REPORT flags included 37 on 32 samples in the extended run and on zero samples in the brief run. The nominal client report has no per-message event series for comparison. The archived client event lists omit SYS_STATUS, so these runs do not establish its onboard sensor-health bits. The comparison is limited to these two outages and one nominal flight on this simulator build. It does not determine a general failsafe threshold or hardware behavior.

## Replay

Run `python -B copter-vehicle-health-reporting/verify.py` from the archive root. It reads the three existing DataFlash logs and client reports, checks the source fields and ordering, and compares the result with the retained snapshot.
