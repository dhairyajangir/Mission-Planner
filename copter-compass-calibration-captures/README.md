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

### Three-compass test with assigned values

The separate `CompassReordering` test assigned 15 distinct fields per slot before reboot. Each profile contained the three-axis offset, diagonal, off-diagonal and motor-compensation values, plus scale, orientation and the external setting. The suite read all 45 values after each of four reboots. Each profile followed its associated priority ID. The initial ID order came from parameter reads. For the later orders the transcript records the priority parameter values returned before the reboot and the profile values read afterward. [Suite transcript](../sitl-evidence/autotest/Copter-rerun1.log.gz) · [Profile verifier](reorder_profiles.py)

| Readback after reboot | Priority IDs, slots 1 to 3 | X offsets, rounded to one decimal |
| --- | --- | --- |
| Initial | 97539, 131874, 263178 | 1.1, 2.1, 3.1 |
| First change | 131874, 263178, 97539 | 2.1, 3.1, 1.1 |
| Initial order restored | 97539, 131874, 263178 | 1.1, 2.1, 3.1 |
| Reversed | 263178, 131874, 97539 | 3.1, 2.1, 1.1 |

The suite deliberately chose those numbers to identify the three profiles. Following a value fitted by onboard calibration through a slot change would require a calibration report and subsequent reads for the same device in the same run. [Profile verifier](reorder_profiles.py)

In the separate `CompassLearnCopyFromSIM` test the suite read all nine offset components for three slots before and after the next reboot. Every value matched the value copied from the simulator. This test covered simulator offset copying. The saved fit from the onboard calibration still lacks a readback after a slot move. [Offset readback check](suite_readbacks.py)

The release page sets a result indicator to green for both successful and failed reports. Its text and reboot prompt use separate fields. [Compiled result-display logic and recorded status codes](report-display.md)

Across 43 compressed telemetry files under `gui-original*/` (distinct session count unknown), none of the 809,807 decoded records contained an onboard compass calibration start, accept or cancel command, progress update or result report. [Offline file inventory](stock_log_inventory.py)
