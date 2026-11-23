# Compass calibration controls in the stock Copter capture

The original Compass page showed six devices in priority order. The simulator had reported the same six device IDs before the operator opened the page. Its three priority parameters matched the first three rows. The remaining device slots, seven and eight, both reported ID zero. [Stock screenshot](../gui-original-copter-sensors/sensors-FjBlM50a/compass.png) · [Session telemetry](../gui-original-copter-sensors/sensors-FjBlM50a/2026-11-21%2019-08-17.tlog.gz)

| Displayed priority | Device ID | Bus shown | Device type shown |
| --- | ---: | --- | --- |
| 1 | 97539 | UAVCAN | SENSOR_ID#1 |
| 2 | 131874 | SPI | LSM303D |
| 3 | 263178 | SPI | AK8963 |
| 4 | 97283 | UAVCAN | SENSOR_ID#1 |
| 5 | 97795 | UAVCAN | SENSOR_ID#1 |
| 6 | 98051 | UAVCAN | SENSOR_ID#1 |

All three **Use Compass** boxes were checked. Among the first three devices, only the first was marked external. Automatic offset learning was unchecked. The corresponding seven vehicle parameter values matched those settings. In the onboard calibration panel, Start was visible, Accept and Cancel were dimmed, all three progress bars were empty and the status area was blank. [Window tree](../gui-original-copter-sensors/sensors-FjBlM50a/windows-compass.txt) · [Application log](../gui-original-copter-sensors/sensors-FjBlM50a/release.log)

The interval from the Compass menu selection to Radio Calibration lasted 20 seconds. The simulator sent 20 disarmed heartbeats. Mission Planner sent 20 heartbeats, two time-sync messages, two data-stream requests and four requests for messages or their intervals. Across the full recording there was no onboard magnetometer calibration start, accept or cancel command, and no progress or result report for any compass. This session establishes the starting configuration. A visible per-compass result, acceptance and a fresh readback of any resulting offsets are unverified in this stock GUI recording. [Navigation times](../gui-original-copter-sensors/sensors-FjBlM50a/observation.log) · [Offline packet and screenshot check](verify.py)

The disconnected log tool displayed “Log does not contain enough data” after extracting zero magnetometer points from its input. A separate synthetic study exercised the compiled ground-station sphere fitter. Each observation covers a different calibration path. [Log tool](../copter-offline-magcalib-display/README.md) · [Synthetic fitter](../copter-compass-orientation-study/README.md) · [Official simulator suite readback check](suite_readbacks.py)

## Simulator suite readbacks

In four calibration cases the suite recorded nine successful sensor reports with autosave off. Before acceptance, parameter reads still returned zero offsets and the test value 42 for diagonal and off-diagonal components. After acceptance, the suite read all nine fitted components per report. All 81 values matched. These reads came from the suite client. [Calibration transcript](../sitl-evidence/autotest/Copter-rerun1.log.gz) · [Readback verifier](suite_readbacks.py)

In a separate reordering test, the suite read all six `COMPASS_DEV_ID` slots three times. The same six IDs appeared each time. The table gives the values returned in slot order. [Reordering transcript](../sitl-evidence/autotest/Copter.log.gz)

| Suite readback | Slot 1 | Slot 2 | Slot 3 | Slot 4 | Slot 5 | Slot 6 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Initial order | 97539 | 131874 | 263178 | 97283 | 97795 | 98051 |
| After changing discovery order and third priority | 97539 | 131874 | 97283 | 263178 | 97795 | 98051 |
| After giving the last three devices priority | 97283 | 97795 | 98051 | 97539 | 263178 | 131874 |

After each priority change and reboot, the vehicle reported “PreArm: Compass not calibrated” before the suite read the six slots. The reordering transcript contains no reads of offset, diagonal or off-diagonal components, so whether those values followed a device into its new slot remains unverified. [Reordering transcript](../sitl-evidence/autotest/Copter.log.gz) · [Slot and warning checks](suite_readbacks.py)
