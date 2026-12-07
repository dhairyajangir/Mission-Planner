# Frame selector and calibration pages on connected Copter

Mission Planner 1.3.83 displayed **ESC Calibration** under Mandatory Hardware and **Compass/Motor Calib** under Optional Hardware. The original release ran under Mono’s interpreter in an isolated Ubuntu-E guest connected to simulated ArduCopter 4.8.0-dev over loopback. The operator opened each page and left its action controls untouched. [Application log](release.log) · [Navigation record](observation.log)

| Menu selection | Original page | Visible content |
| --- | --- | --- |
| ESC Calibration | `ConfigESCCalibration` | The heading reads “ESC Calibration (AC3.3+)”. The page showed the Calibrate ESCs button, ESC type, output PWM bounds and spin settings. [Screenshot](esc.png) · [Tree](windows-esc.txt) |
| Frame Type | `ConfigFrameClassType` | The Frame Class panel contained eight tiles. The Plus radio option was selected. This repeats the selector seen in the [prior connected run](../gui-original-mono-evidence-20261122/connected/release.log). [Screenshot](frame.png) · [Tree](windows-frame.txt) |
| Compass/Motor Calib | `ConfigCompassMot` | The first image still showed Optional Hardware. A settled capture showed Start, the Compass Motor Calibration heading and an empty interference/current graph against throttle. The later screenshot followed a click on the empty desktop 178 seconds after the menu selection. [First capture](compass-mot.png) · [Settled screenshot](compass-settled.png) · [Tree](windows-compass-settled.txt) |

The Mandatory Hardware menu had one Frame Type row. Both frame selectors use that caption in source. The legacy `ConfigFrameType` registration requires connected Copter, a complete parameter list and a version below 3.5. The modern `ConfigFrameClassType` registration accepts a `FRAME_CLASS` parameter or connected Copter 3.5+ with a complete parameter list. The application log records the modern page in this run. The legacy page remains unobserved here. [Mandatory menu](mandatory.png) · [Registration gates](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L188)

All 657 captured vehicle heartbeats were disarmed. In the first six seconds after each page click, the ground station sent six heartbeats. ESC Calibration and Frame Type also had one time-sync message each. The whole capture contains no outbound parameter writes or calibration command. All 1,317 archived release files matched their extracted copies after the session. [Replay results](verification.json) · [Telemetry](vehicle.tlog.gz) · [Archive comparison](archive-comparison.json)

Run `python -B gui-original-copter-frame-calibration/verify.py --check` from the repository root for offline replay. The [guest launcher](../gui-original-copter-peripheral-views/observe-interpreted.py) starts the same disposable configuration under Ubuntu-E. The [review helper](observe.py) captures selections listed in the navigation record.
