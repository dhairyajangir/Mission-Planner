# Pause and resume handler feedback

The pinned Copter handler distinguishes a mode declining a supported request from an unsupported selector. A declined pause or resume returned `MAV_RESULT_FAILED` and emitted one informational text. Integer selector 2 returned `MAV_RESULT_DENIED` before either mode callback ran. The same fixture also measured both successful callbacks. [Recorded output](observations.csv)

| Selector and fixture response | Returned result | Pause / resume calls | Status text emitted by handler |
|---|---|---:|---|
| 0, pause accepted | MAV_RESULT_ACCEPTED (0) | 1 / 0 | None |
| 0, pause declined | MAV_RESULT_FAILED (4) | 1 / 0 | INFO (6), “Failed to pause” |
| 1, resume accepted | MAV_RESULT_ACCEPTED (0) | 0 / 1 | None |
| 1, resume declined | MAV_RESULT_FAILED (4) | 0 / 1 | INFO (6), “Failed to resume” |
| 2, unsupported integer | MAV_RESULT_DENIED (2) | 0 / 0 | None |

The verifier checks the SHA-256 of the full Copter source file and copies lines 815–835 directly into the temporary build. It also checks the pinned MAVLink XML and generates the result and severity constants from its enum entries. The XML defines the selector as 0 or 1 and declares the underlying field as a float. The fixture uses exactly representable integer values 0, 1 and 2. The archived dispatcher names this handler for command 193. [Dispatcher](../ardupilot-source/ardupilot-master/ArduCopter/GCS_MAVLink_Copter.cpp#L484) · [Handler](../ardupilot-source/ardupilot-master/ArduCopter/GCS_MAVLink_Copter.cpp#L815) · [Selector definition](../ardupilot-source/ardupilot-master/modules/mavlink/message_definitions/v1.0/common.xml#L1541) · [Result definitions](../ardupilot-source/ardupilot-master/modules/mavlink/message_definitions/v1.0/common.xml#L2823) · [INFO severity](../ardupilot-source/ardupilot-master/modules/mavlink/message_definitions/v1.0/common.xml#L2919)

A fresh fixture for each call supplies a mode double with fixed Boolean responses, a local argument struct and a status-text recorder. The CSV's severity value −1 is the recorder's initial value when no text was emitted. The measured result is a C++ return value. No packets, link, real mode implementation, vehicle controller, simulator or operator display participated. The test establishes the handler’s feedback for these five inputs only. [Fixture](probe.cpp)

Run `python -B copter-pause-handler-feedback/verify.py` from the repository root with a C++11 compiler. It builds in a temporary directory, runs all five cases, and compares their output with the saved CSV and expected results. [Verifier](verify.py)
