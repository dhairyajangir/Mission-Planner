# Where the ADS-B page switch returned

The original Mission Planner 1.3.83 release completed the ADSB page switch on the same thread that had activated Mandatory Hardware. Mono tracing recorded the return from the parameter binding, the return from page activation, entry to and return from the selected-button setter with `true`, and return from the outer `ActivatePage` call. The visible pane was still blank ten seconds after the observer saw `Activate Done`. [Release trace](release.log#L2414) · [Observed desktop](screen-adsb.png)

| Method on thread `0x79d532dc0bc0` | Enter, trace seconds | Leave, trace seconds |
| --- | ---: | ---: |
| BackstageView.ActivatePage | 10.89022 | 21.56757 |
| ConfigADSB.Activate | 11.23703 | 21.56514 |
| ConfigADSB.BindParamList | 11.23914 | 21.56497 |
| BackstageViewButton.IsSelected setter, true | 21.56522 | 21.56529 |

The preceding Mandatory Hardware pane painted and contained 198 colors. Between opening that page and opening ADSB, Mono recorded 21 calls to the Backstage menu button's `OnPaint`. After opening ADSB it recorded zero further entries to that particular handler. These counts cover menu-button painting, not all WinForms rendering. [Reference page](screen-mandatory.png) · [Selection and paint implementation](../mission-planner-1.3.83-source/ExtLibs/Controls/BackstageView/BackstageViewButton.cs#L38)

The observer subsequently clicked Mandatory Hardware again. The log has no further page-open record, and the next desktop capture still had a one-color pane. The Mono thread dump requested after this click listed 22 unsymbolized frames for the Base Thread despite debug mode. The trace proves that activation and selection returned. It does not establish the cause of the missing repaint, whether the last mouse event reached application code, or the method represented by a sampled unknown frame. [Operator timing](observation.log) · [Later desktop](screen-after.png) · [Thread dump](release.log#L2915)

The disposable Ubuntu-E guest launched the original release with `mono --interp --debug` and a narrow method filter, using an isolated loopback Copter simulator. No release code was instrumented or modified. Timing includes trace overhead and applies only to this run. All 1,317 original archive members matched after exit. The recording contained 6,060 MAVLink messages and 71 disarmed Copter heartbeats, with zero GCS parameter writes or ADSB_VEHICLE reports. [Launch command](capture.sh) · [Archive check](archive-comparison.json) · [Telemetry](vehicle.tlog.gz)

Run `python -B gui-original-copter-adsb-runtime-trace/verify.py` from the repository root to replay the checks. The retained result includes the line number and relative timestamp of every event in the table. [Measurements](verification.json) · [Verifier](verify.py)
