# Stock Copter accelerometer calibration after a denied start

Mission Planner 1.3.83 showed **Calibrate Accel** before the click and **Click when Done** four seconds afterward. The stock window did not show a refusal dialog or an orientation prompt in that sample. The test did not click again. [Before](accel-idle.png) · [After](refusal.png) · [Click log](observation.log)

A private loopback relay intercepted the single full-calibration request and withheld it from the disposable disarmed Copter simulator. The relay inserted a valid `COMMAND_ACK` for command 241 with result 2 (`DENIED`), addressed to the stock client's system 255 and component 190. The stock TLOG contains the same ACK. The four byte streams show that the request and reply were the only changes to the traffic through the relay. Startup plugins were disabled and all 1,317 files from the release ZIP matched. [Events](relay-events.jsonl) · [Stock TLOG](vehicle-1.tlog.gz) · [Release comparison](archive-comparison.json)

The source comparison identifies a separate early return for full accelerometer calibration in `doCommand`. It sends the request and returns true without waiting for an ACK. The GUI capture supplies runtime evidence of the button state after a synthetic refusal. There was no calibration session on the simulator. [Accelerometer trace](../Accelerometer-Calibration-Trace.md)

Run `python -B copter-stock-accel-refusal/verify.py` at the repository root. It verifies the inserted and removed frames, the retained ACK, the disarmed heartbeats and the two screen hashes. Reading the captions requires viewing the screenshots.
