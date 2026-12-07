# The 53 downlink “Bad prefix” records

The retained 3,744-byte downlink contains 106 MAVLink frames spanning 3,691 bytes. All 53 other bytes occur in four runs. They form a serial startup sequence and two lines of simulator console output. The original decoder fed the stream one byte at a time, so each byte outside a frame produced a separate “Bad prefix” record. [Raw downlink](../sitl-evidence/missionplanner-nonfinite-capture/downlink.bin) · [Original decode and offsets](../sitl-evidence/missionplanner-nonfinite-capture/decoded.json) · [Original decoder](../research-tools/decode-nonfinite-capture.py)

| Zero-based byte offsets, inclusive | Count | Bytes, with LF shown as `\n` |
|---|---:|---|
| 0–40 | 41 | `0 0 0 AP_Logger_File: buffer size=204800\n` |
| 694–702 | 9 | `Init Gyro` |
| 925 | 1 | `*` |
| 1101–1102 | 2 | `*\n` |

The first six bytes are three repetitions of hexadecimal `30 20`. In the pinned startup source, `GCS_MAVLINK::init` writes that pair three times as a compatibility measure for SiK radio bootloaders. The recorded simulator executable has SHA-256 `646e5b5a2d294a200dfeee25558963ca50141b6dc5c08c1dd6880607e0c35a57`, matching the passive relay record. Its named initialization routine contains the three-iteration loop, both byte constants and the two indirect calls. This identifies a matching startup path in the actual binary. The run used a simulated serial endpoint. [Startup source](../ardupilot-source/ardupilot-master/libraries/GCS_MAVLink/GCS_Common.cpp#L204) · [Executable](../sitl-evidence/archive-built/arducopter) · [Relay record](../sitl-evidence/missionplanner-nonfinite-capture/proxy-result.json)

The logger prints its allocated buffer size. Gyroscope initialization emits `Init Gyro`, progress stars and a final line feed. Both format strings occur in the recorded executable. The simulator maps the diagnostic console to serial port zero, the port named in the simulator log. The same-run library transcript independently shows the whole logger line and reassembles `Init Gyro**` despite the MAVLink frames between its pieces. These observations support startup output as the origin. The archive contains no timestamped trace of individual writes. [Logger](../ardupilot-source/ardupilot-master/libraries/AP_Logger/AP_Logger_File.cpp#L95) · [Gyroscope initialization](../ardupilot-source/ardupilot-master/libraries/AP_InertialSensor/AP_InertialSensor.cpp#L1732) · [Console mapping](../ardupilot-source/ardupilot-master/libraries/AP_HAL_SITL/HAL_SITL_Class.cpp#L111) · [Library transcript](../sitl-evidence/missionplanner-nonfinite-capture/probe.log) · [Simulator log](../sitl-evidence/missionplanner-nonfinite-capture/sitl.log)

In the bundled parser, one error spans all consecutive non-prefix bytes currently available. Reading the unchanged capture in chunks of 1, 16, 256 and 3,744 bytes yielded **53, 6, 4 and 4** error records. In every comparison the parser returned the same 106 frames, byte for byte at identical offsets, and the same remainder. The captured uplink contained no rejected bytes. The stream records data in order but does not timestamp individual bytes or preserve transport packet boundaries. [Parser](../sitl-evidence/python/pymavlink/dialects/v20/ardupilotmega.py#L22712) · [Relay and stream hashes](../sitl-evidence/missionplanner-nonfinite-capture/proxy-result.json)

Run `python -B copter-downlink-prefix-attribution/verify.py` to check the archived bytes, results and source matches. It reads the files locally and does not transmit data. [Verifier](verify.py)
