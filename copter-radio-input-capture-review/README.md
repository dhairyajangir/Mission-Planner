# Radio input on the stock Copter calibration page

Mission Planner displayed Radio Calibration for 20 seconds before the operator selected Servo Output. The screenshot shows Roll (rc1) and Yaw (rc4) at 1500. Radio 5 and 8 show 1800, Radio 6 and 7 show 1000, and Radio 9 through 16 show zero. All 14 readable values match every one of the 40 incoming RC_CHANNELS messages in that interval. The first arrived 0.304 seconds after the page selection and the last at 19.810 seconds. A specific packet cannot be assigned to the screenshot because the readings stayed constant. [Screen](../gui-original-copter-sensors/sensors-FjBlM50a/radio-input.png) · [Page selections](../gui-original-copter-sensors/sensors-FjBlM50a/observation.log) · [Telemetry](../gui-original-copter-sensors/sensors-FjBlM50a/2026-11-21%2019-08-17.tlog.gz)

Each message advertised eight RC channels. Fields 9 through 18 were zero, so the zeroes on bars 9 through 16 do not establish eight additional active inputs. The two vertical bars had no readable numeric labels. The earlier parameter download mapped pitch to channel 2 and throttle to channel 3. Their telemetry values were 1500 and 1000 respectively.

The **Calibrate Radio** button was visible. The 20 vehicle heartbeats reported disarmed. The GUI sent 20 heartbeats, two stream requests and two time-sync messages. The capture leaves calibration start, endpoint collection and saving unverified. [Window labels](../gui-original-copter-sensors/sensors-FjBlM50a/windows-radio-input.txt) · [Offline verifier](verify.py)

Run `python -B copter-radio-input-capture-review/verify.py` from the repository root.
