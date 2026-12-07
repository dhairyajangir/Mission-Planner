# Copter replay origin records with GPS input disabled

The archived Copter `ReplayOriginFrame` case counted two EKF2 origin records (`RSO2`) and one EKF3 origin record (`RSO3`). The suite's scanner counted zero of those records inside an open replay frame. This covers one recording behavior in `AP_DAL`, one of the 14 libraries in the [aerial library execution trace](../ArduPilot-Aerial-Library-Execution-Trace.md). The full list and the two modes in that trace are preserved in [observations.json](observations.json).

| Stage | Archived observation |
| --- | --- |
| Before the change | EKF3 IMU0 reported an origin at transcript line 189238. The suite read the original GPS type as 1 at line 189276. |
| GPS input unavailable | The suite disabled the primary GPS, enabled replay recording and restarted the simulator. After the test supplied an external origin, EKF2 and EKF3 each reported an origin at lines 189384 and 189386. |
| Replay record ordering | At line 189468 the suite printed its counts after reading the case's onboard log. Its scanner opens a frame at `RFRH` and closes it at `RFRF`. |
| Cleanup | Lines 189518 and 189522 show the original GPS and replay parameter values restored. The case passed at line 189601. The restored GPS fix was not measured. |

The archived source shows both EKF origin setters calling `AP_DAL`. Its EKF2 and EKF3 writers call `end_frame()` before writing their respective origin records. When a frame is pending, `end_frame()` writes the frame-end record and resets the frame flags. The external-origin input explains why this test exercises these writers while GPS is disabled. [AP_DAL writers](../ardupilot-source/ardupilot-master/libraries/AP_DAL/AP_DAL.cpp#L180) · [Original test and scanner](../ardupilot-source/ardupilot-master/Tools/autotest/arducopter.py#L17499)

The archive pins the inspected source to `72b238201f5ea3b556e3809b2ec704fcf701474a`. The run identifies itself as `ArduCopter V4.8.0-dev (15a10bb4)`. The original suite's count survives in its [compressed transcript](../sitl-evidence/autotest/Copter-rerun1.log.gz). The case-specific BIN could not be identified for an independent recount. The baseline supplies an origin-status comparison only. The case provides no comparison of normal GPS replay counts and no physical receiver measurements.

From the repository root, run `python -B copter-aerial-library-fault-attribution/verify.py`. The [verifier](verify.py) reads archived inputs and compares its result with the frozen observations.
