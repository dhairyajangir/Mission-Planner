# ArduPilot organization repositories: execution and fault trace

Scope: the 86 repositories in `ArduPilot-Organization-Inventory.md` (capture `mission-planner-binary-evidence/ardupilot-org-repos-2026-11-05.json`). This pass picked the repositories that sit on the ground-station/flight-stack wire path and are already present in this archive, ran their own tests where possible, ran bounded harnesses with fault injection, and classified every other repository. Everything ran locally on Windows 11 (Python 3.10.11 venv, MinGW gcc 6.3.0; `org-repos-evidence/venv-freeze.txt`). No SITL, aircraft, radio or live link was used; nothing was cloned from GitHub (`org-repos-src/` was not needed). Code was run from scratch copies of the archive's sources, so the archive itself was not modified.

## Provenance

| Repository | Local path | Pinned identity | Note |
| --- | --- | --- | --- |
| ArduPilot/pymavlink | `ardupilot-source/ardupilot-master/modules/mavlink/pymavlink` | gitlink `eb88edf2f802d012be9d566800d74d5ca9f7fb89` (`ardupilot-source/extracted-submodules.json`), package version 2.4.50 | Installed into the venv from a copy with `PYMAVLINK_FAST_INDEX=0` (`org-repos-evidence/pymavlink/pip-install.log`); the first install attempt failed on missing Cython (log overwritten by the successful one; recorded here). |
| ArduPilot/mavlink (fork) | `ardupilot-source/ardupilot-master/modules/mavlink` | gitlink `e03dad40efb3a4009ad6d78de5e55997139ac2f3` | Message definitions plus generator entry point; the generator code itself lives in pymavlink. |
| ArduPilot/MAVProxy | `ardupilot-mavproxy-source` | commit `8258c223d8da58f2db71a1c2eabb6834f35e8d8c`, version 1.8.75 (from `MAVProxy-Architecture-Trace.md`) | Run from a copy with the snapshot pymavlink above. |
| DroneCAN/libcanard, DroneCAN/pydronecan, DroneCAN/DSDL | `ardupilot-source/ardupilot-master/modules/DroneCAN/` | `601ed35467e0ac38819df17cd7c918de19f62d58`, `08cda37aaf2958657399606653b99ceb5a6beae0`, `04e0e818b06c180eb1720fcdf16484d0f12895ee` | These are **DroneCAN-organization** repositories pinned as ArduPilot submodules, not repositories in the ArduPilot org capture. The org's own `archived-libcanard`, `archived-pyuavcan` and `archived-uavcan` are older forks and were not run. |

## Architecture notes (source reading, not execution)

- **pymavlink**: `generator/mavgen*.py` turns XML into per-dialect Python modules (`dialects/v10`, `v20`); each module has a `MAVLink` class whose `parse_char`/`parse_buffer` run a byte-stream parser (`__parse_char_legacy`) with `robust_parsing` deciding whether framing/CRC/signature errors raise `MAVError` or come back as `MAVLink_bad_data`. `mavutil.py` wraps transports (serial, UDP, TCP, file logs) around that class; `mavftp.py`, `mavwp.py`, `mavparm.py` are protocol helpers used by MAVProxy. Signing state is `MAVLink.signing` (key, link id, timestamp, `allow_unsigned_callback`).
- **mavlink**: XML definitions (`message_definitions/v1.0`, `ardupilotmega.xml` includes `common.xml` and others) and the schema used for validation; generated C is header-only (`mavlink_helpers.h` holds the framing state machine `mavlink_frame_char_buffer`).
- **MAVProxy**: see `MAVProxy-Architecture-Trace.md` (module loader, link routing, param and waypoint modules); its own tests are mostly module- and GUI-level.
- **libcanard**: single C file; `canardBroadcast` splits a transfer into CAN frames with a tail byte (start/end/toggle/transfer id) and a transfer CRC seeded by the data type signature for multi-frame transfers only; `canardHandleRxFrame` reassembles per (data type, source, destination) state and returns negative error codes.
- **pydronecan**: pure-Python counterpart (`transport.Transfer.to_frames/from_frames`, `TransferManager`), DSDL parsed at import from `../../DSDL`.

## What ran

| Repository | Run | Result (observed) |
| --- | --- | --- |
| pymavlink | own `pytest` suite, `--import-mode=importlib` (`org-repos-evidence/pymavlink/pytest.txt`) | 421 passed, 11 failed, 29 skipped in 12 min. Failures: 3 `socket.AF_UNIX` missing on Windows (platform); 4 C sysid32 getter tests hit an internal compiler error in MinGW gcc 6.3 (environment); Java/C++ extension tests failed on `WinError 206` path too long (environment); 2 `mavftp` tests raised `ZeroDivisionError` inside the library at `mavftp.py` `rate = (ofs / dt)` where `dt = time.time() - self.op_start` (inferred: a fast in-memory transfer completing within the Windows clock tick; not confirmed on another OS). |
| pymavlink | `research-tools/org-pymavlink-harness.py` (`harness.json`) | v2 round trip of HEARTBEAT, PARAM_SET, COMMAND_LONG, MISSION_ITEM_INT, GPS_RAW_INT, STATUSTEXT and v1 round trip of the first four: every field matched. COMMAND_LONG with zero trailing fields went out with a 32-byte payload instead of 33 (v2 zero-byte truncation) and decoded with all fields. |
| mavlink | `research-tools/org-mavlink-mavgen.py` (`mavgen.json`) | Snapshot `ardupilotmega.xml` validated and generated to Python3 and C (rc 0). |
| mavlink | `research-tools/org-mavlink-c-roundtrip.c` built on the generated C (`c-roundtrip.txt`) | HEARTBEAT packed to 21 bytes (magic 0xFD) and decoded with the same type, autopilot, system and component. |
| MAVProxy | own `pytest` suite minus `test_srtm.py` (network download) and `test_mavproxy_siyi_sitl.py` (needs SITL) (`mavproxy/pytest.txt`) | 339 passed, 18 failed, 229 skipped, 17 collection errors. Collection errors and most failures are missing optional GUI/video modules (`wx`, `cv2`, `PIL`, `prompt_toolkit`, not installed); 2 failures are `UnicodeEncodeError` on the Windows `charmap` console; 1 is an assertion `1 != 2` in `test_mavproxy_ftp.py::TestConcurrentFTP::test_server_session_exhaustion_waits_and_retries` (not diagnosed; possibly timing). |
| pydronecan | own `pytest` (`dronecan/pydronecan-pytest.txt`) | 58 passed. |
| pydronecan | `research-tools/org-pydronecan-harness.py` (`pydronecan-harness.json`) | NodeStatus (1 frame), LogMessage (8 frames) and esc.RawCommand round-tripped. |
| libcanard | `research-tools/org-libcanard-harness.c` compiled with the snapshot `canard.c` (`dronecan/libcanard-harness.txt`) | 5-byte single-frame and 40-byte (6-frame) broadcast reassembled with the original payload. The library's own gtest suite was not built (no gtest/cmake on Windows; WSL avoided to stay off the shared SITL environment). |

## Fault injection (observed)

pymavlink (`harness.json`, `inflated-length-drain.txt`):
- Bad CRC or a payload bit flip: strict mode raises `MAVError("invalid MAVLink CRC ...")`; robust mode returns one `BAD_DATA`.
- Garbage before a valid frame: strict raises on the first byte and returns nothing; robust returns `BAD_DATA` then the valid HEARTBEAT.
- Half a frame: returns nothing (buffered). The same frame split over two calls decodes on the second call.
- **A truncated 8-byte frame followed by a complete valid frame: the valid frame is lost.** Robust mode returned an `UNKNOWN_654592` message built from the truncated header plus the valid frame's bytes, then `BAD_DATA`; strict raised.
- **Length byte changed to 200 followed by 12 valid HEARTBEATs: only 2 were ever returned** (robust, also after 30 drain calls); strict raised a CRC error.
- Unknown message id: returned as an `UNKNOWN_<id>` message in both modes (no CRC check possible). Unknown incompat flag 0x80: strict raises, robust `BAD_DATA`.
- Signing: wrong key, flipped signature byte, replay of the same frame and a receiver timestamp far ahead all raise `MAVError("Invalid signature")` (robust: `BAD_DATA`); unsigned frame to a keyed receiver is rejected unless `allow_unsigned_callback` returns true. **A receiver with no key accepts a signed frame** (signature not checked).
- Out-of-range encode: uint8 300 or -1, int32 2^31 and a float for an int field raise `struct.error`; NaN and Inf floats, enum values outside the enum (250) encode and decode unchanged; a 17-character `param_id` is silently cut to 16 and a 60-character `statustext` to 50.

mavlink generator and generated C (`mavgen.json`, `c-roundtrip.txt`):
- Duplicate message id, duplicate field name: refused with and without `--no-validate`. Unknown type `uint7_t`: refused by the XML schema, and by the parser with validation off. Message id above 24 bits: refused by the schema, **generated without validation**. Malformed XML: refused.
- **A message whose fields total 300 bytes (over the 255-byte MAVLink payload limit) was generated without complaint, with and without validation**; packing it then raised `struct.error` (length byte cannot hold 300), so the fault shows up only at run time.
- Generated C parser: bad CRC and payload flip report `MAVLINK_FRAMING_BAD_CRC` once and no frame; **truncated-then-valid loses the valid frame** (one BAD_CRC); **inflated length swallowed both following valid frames** and was still mid-frame (state 11) at the end; unknown incompat flag is dropped with no counter or return code.

libcanard (`libcanard-harness.txt`):
- Payload bit flip, transfer-CRC flip, wrong data type signature on the receiver (multi-frame): last frame returns `-17` BAD_CRC, no callback.
- Dropped middle frame: `-14` WRONG_TOGGLE then `-17`, no callback. Missing start frame: every frame `-13`. Flipped toggle bit: `-14`. Zero-length or 11-bit frame: `-10`. Unwanted data type: `-12`.
- **Duplicated middle frame: `-14` for the duplicate, then the transfer completes with the correct payload.** Whole transfer replayed: duplicates rejected (`-15`, `-14`), one callback only.
- **Single-frame transfer with the wrong data type signature is accepted** (single frames carry no transfer CRC; this follows the DroneCAN transport design rather than being a library defect).

pydronecan (`pydronecan-harness.json`):
- Multi-frame payload or CRC flip: `TransferError("CRC mismatch ...")`. Dropped middle, duplicated middle or flipped toggle: `TransferError("Toggle bit ... incorrect")` (unlike libcanard, the duplicate is not tolerated). Dropped last frame: never completes, transfer stays pending.
- **Single-frame bit flip decoded silently as a different value** (uptime 1234 became 1235). Tail-byte-only frame: `ValueError("Not enough bits ...")`, not a `TransferError`. Unknown data type id: `TransferError`.
- **Out-of-range encode: `esc.RawCommand` value 99999 for an int14 field was saturated to 8191 without error.**

## Classification of all 86 repositories

`research-tools/org-classify-repos.py` writes `org-repos-evidence/classification.csv` and fails if a repository in the capture is unclassified or a listed local path is missing. Counts: executed 3 (pymavlink, mavlink, MAVProxy), reviewed elsewhere 3 (ardupilot, MissionPlanner, SupportProxy), relevant but not reviewed 48, irrelevant 32. "Relevant" and "irrelevant" are my judgement from the name, description and local presence, not from reading each repository. Relevant-not-reviewed includes the alternative ground stations (apm_planner, OMC, MethodicConfigurator, WebTools, UAVLogViewer), radio and companion firmware (SiK, mavesp8266, ArduRemoteID, AP_CameraGimbal), simulator integrations (ardupilot_gazebo, ardupilot_gz, SITL_Models, jsbsim), the MAVLink bindings node-mavlink, and the snapshot's other submodules (ChibiOS, waf, littlefs, lwip, Micro-CDR, Micro-XRCE-DDS-Client, gSOAP). Irrelevant: documentation and website repositories, archived PX4 forks, packaging and editor tooling, generic library forks; each has a one-line reason in the CSV.

## Limits

- Library-level only: no SITL, vehicle or link. The harness faults are single bytes or frames chosen by me; they are not a fuzzing campaign.
- One platform (Windows, Python 3.10, gcc 6.3). Several test failures are platform or toolchain effects and are labelled as such; the `mavftp` division by zero cause is inferred.
- MAVProxy's GUI modules were not tested (optional dependencies absent). The MAVProxy SITL behaviour remains as recorded in `MAVProxy-Architecture-Trace.md`.
- libcanard's own gtest suite was not run; pydronecan's was.
- 48 relevant repositories remain unreviewed.
