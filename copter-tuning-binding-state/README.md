# Copter tuning field after an interrupted write

The released ConfigArducopter page staged a change to the accelerometer filter field from 20 to 21. When the in-memory link closed before Write Params, the page requested an Error dialog reading `You are not connected`. The field still showed 21 in green, the pending-edit table contained 21, and the parameter cache stayed at 20. Reopening the memory link and activating the same page cleared the pending edit and showed 20. The field's background remained green.

| Case | Effect of Write Params | On reactivation |
| --- | --- | --- |
| Cached 20, staged 21, matching synthetic reply | One decoded PARAM_SET for INS_ACCEL_FILTER=21. The stock receiver consumed the synthetic PARAM_VALUE, updated the cache to 21 and cleared the pending edit. | Displayed 21 with no pending edit. |
| Cached 20, staged 21, link closed just before Write Params | No output bytes. Cache stayed at 20. The page kept the pending edit and requested the connection error. | Displayed 20, still green, with no pending edit. |
| Parameter missing from the start | The fresh control was visible, disabled and displayed zero. Pressing Write Params with no pending edit produced no output or dialog. | Control remained disabled. |

The earlier connected SITL trace exercised the same `INS_ACCEL_FILTER` control on the modified-copy tuning page. Before the page write, the independent readback was 20. It then read back 21 and, after restoration, 20. This study exercised the archived release page without a vehicle connection. Its positive response came from a byte-array fixture and establishes the release receiver's local cache update. [Original readback trace](../sitl-evidence/page-controls/page-controls.csv) / [Offline observations and packet bytes](observations.json)

The stock page binds the field in Activate and sends its numeric ValueUpdated event to the page's pending-edit table. Write Params checks that the stream is open before calling setParam. On a later activation, the page clears the pending table and binds the control from its current cache. [Release page source](../mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigArduCopter.cs) / [Numeric control source](../mission-planner-1.3.83-source/Controls/MavlinkNumericUpDown.cs)

## Reproduce

Run `python -B copter-tuning-binding-state/replay.py` at the repository root to check the captured results, decode both packet fixtures, verify release hashes and check the original trace row. Add `--replay` on Windows to compile the harness against the archived assemblies and rerun all three cases.

Each case starts a fresh process with a temporary settings directory, an in-memory byte stream and locally cached parameter metadata from the release. After normal page activation the harness updates the actual numeric control and raises the stock button's Click event. It intercepts message-box requests and returns OK. The captures measure the field's value and background properties, the pending-edit table, the parameter cache and the bytes written. They do not capture a foreground window or establish physical-device acceptance. [Harness](TuningBinding.cs) / [Verifier](replay.py)
