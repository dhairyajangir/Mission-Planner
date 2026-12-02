# Live GPS loss and recovery in the stock DATA HUD

The original Mission Planner 1.3.83 DATA HUD connected to a disarmed Copter quad in a private loopback guest. A separate controller used the simulator's secondary port to read `SIM_GPS1_ENABLE=1`, disable the virtual GPS fix, and restore the original setting. Its uplink contains exactly those two writes. The stock client sent no parameter write. [Controller events](gps-controller.jsonl) · [Controller uplink](gps-controller-up.bin) · [Stock telemetry](vehicle-1.tlog.gz)

| Capture | Stock HUD | Matching fix type | Satellites reported in the bracketing stock packets |
| --- | --- | ---: | ---: |
| [Baseline](baseline.png) | GPS: rtk Fixed | 6 | 10 |
| [GPS disabled](loss.png) | GPS: No Fix | 1 | 3 |
| [GPS restored](recovery.png) | GPS: rtk Fixed | 6 | 10 |

For each capture the closest preceding stock GPS report arrived within 0.5 seconds. The closest following report had the same fix type and satellite count. The controller recorded about 4 seconds between its first no-fix report and its first recovered fix. All 75 stock-link vehicle heartbeats were disarmed and reported Stabilize. There was no disconnect between the samples. [Frame timestamps](frame-times.txt) · [Controller downlink](gps-controller-down.bin) · [Stock release log](release.log)

The guest used the original archive under Mono with startup plugins disabled. Its archive comparison matched all 1,317 files after the session. This disarmed case measured the live status indicator. An earlier airborne Copter test recorded an EKF failsafe and Land during a longer GPS outage. [Archive comparison](archive-comparison.json) · [Archived airborne result](../sitl-evidence/archive-copter-gps-loss/results.json)

Run `python -B copter-live-gps-hud/verify.py` to verify the retained packet and screenshot evidence. The launcher requires the prepared private Ubuntu-E guest and the pinned Copter binary.
