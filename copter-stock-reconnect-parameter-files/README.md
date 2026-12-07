# The two parameter files in the stock Copter reconnection capture

Mission Planner received one complete packed parameter file before the recorded link interruption and a second complete file after the operator reconnected. Each file decodes to 1,431 distinct names in the same order, with the same 1,431 default values. The new client session requested the file from offset zero. This run therefore leaves resumption of a partially received parameter file open. [Link events](../gui-original-copter-link-recovery/visible-hud/link.log) · [GUI observation](../gui-original-copter-link-recovery/README.md)

| Recorded result | Before interruption | After reconnect |
|---|---:|---:|
| Bytes estimated in open reply | 17,172 | 17,172 |
| Consecutive burst data replies | 146 | 146 |
| Bytes received at EOF | 15,968 | 15,972 |
| Distinct names decoded from records | 1,431 | 1,431 |
| Records carrying an explicit default | 50 | 52 |
| Alignment padding bytes | 32 | 30 |

In each uplink, the stock client reset FTP sessions, opened `@PARAM/param.pck?withdefaults=1` for reading and requested a burst from offset zero. The downlink contains a reset acknowledgment, an open acknowledgment, every data offset through the final byte, and a protocol EOF at the exact ending offset. Both exchanges used FTP session zero. MAVLink addressed the vehicle as 1/1 and the ground station as 255/190. The separate PARAM_VALUE notifications carried index 65,535. Their advertised totals do not enumerate the list. Four parameter notifications and zero FTP replies appear in the withheld interval. [First request](../gui-original-copter-link-recovery/visible-hud/up-1.bin.gz) · [First reply stream](../gui-original-copter-link-recovery/visible-hud/down-1.bin.gz) · [Withheld stream](../gui-original-copter-link-recovery/visible-hud/during-1.bin.gz) · [Second request](../gui-original-copter-link-recovery/visible-hud/up-2.bin.gz) · [Second reply stream](../gui-original-copter-link-recovery/visible-hud/down-2.bin.gz)

The relay recorded downlink bytes after sending the entire buffer to the GUI socket. The full stock log adds client-side confirmation. Its lines 1790–1791 and 2596–2597 record the two byte counts and corresponding EOFs. The filtered excerpt retains only the first completion. The healthy framebuffer shows a partly drawn window over the map with no legible parameter count. The restored framebuffer shows the map. Neither frame enumerates the GUI parameter cache. [Relay](../gui-original-copter-link-recovery/relay.c) · [Full stock log, gzip](../gui-original-copter-link-recovery/visible-hud/full-release.log.gz) · [Healthy frame](../gui-original-copter-link-recovery/visible-hud/healthy.png) · [Restored frame](../gui-original-copter-link-recovery/visible-hud/restored.png)

The application log names `2026-11-22 18-57-01.tlog` at line 1135 and `2026-11-22 18-57-48.tlog` at line 1938. Neither file is in the retained capture. On Mono the release places its default telemetry logs and parameter cache under the user data directory. The cache writer serializes the parameter list to `param.json` when a vehicle identifier is available. [Application log](../gui-original-copter-link-recovery/visible-hud/full-release.log.gz) · [Mono storage paths](../mission-planner-1.3.83-source/ExtLibs/Utilities/Settings.cs#L325) · [Cache writer](../mission-planner-1.3.83-source/ExtLibs/ArduPilot/Mavlink/MAVState.cs#L69)

The launcher kept the application and evidence directories on disk but mounted the guest home on a temporary filesystem. The capture copied the initial profile configuration. Its archive comparison lists only application log files added to the release directory. No saved parameter cache or post-reconnect parameter-list screen was retained. [Guest mounts](../research-tools/observe-original-copter-sensors.sh#L29) · [Profile copy](../gui-original-copter-link-recovery/visible-hud/capture.sh#L44) · [Release directory comparison](../gui-original-copter-link-recovery/visible-hud/archive-comparison.json)

## Stock edits and session boundaries

| Parameter | Stock edit and restore in a separate run | Current / default before reconnect | Current / default after reconnect |
| --- | --- | --- | --- |
| `NTF_LED_BRIGHT` | Edited from 3 to 2. The reopened grid displayed 2, and a second simulator connection returned 2. After the GUI restored 3, two independent reads returned 3. [Edit capture](../gui-original-copter-led-readback/README.md) | 3 / 3 | 3 / 3 |
| `FLTMODE1` | Saved from Circle (7) to Land (9), then restored to Circle. A second simulator connection confirmed each save, and the stock page showed each selection after reopening. [Slot capture](../gui-original-mono-flight-modes-save-restore-20261122/README.md) | 7 / 7 | 7 / 7 |

Each edit and restoration occurred within one Mission Planner process and one running simulator. The LED observer reused its secondary socket across checkpoints, and the flight-mode observer sampled the second connection four times. The two packed reads in this reconnection study came from a third run. Both uplinks contained zero `PARAM_SET` messages. [LED read requests](../gui-original-copter-led-readback/capture.sh#L46) · [Flight-mode readbacks](../gui-original-mono-flight-modes-save-restore-20261122/verify.py) · [Reconnect wire verifier](verify.py)

To establish persistence of a non-default edit across reconnect, one capture must link the stock GUI write and vehicle acknowledgement to a fresh read of the same non-default value from the same simulator after reconnect, before any new write. Persistence across a simulator restart also requires evidence of that process restart with the same stored settings. Both observations remain open.

## Why the lengths differ

ArduPilot's virtual parameter file reports an estimated size of twelve bytes per parameter when queried through `stat` (line 482). Its FTP open reply copies that size, giving 17,172 bytes for 1,431 parameters. When the read exhausts the parameter iterator, the virtual file records the actual packed length (lines 425–436). [Virtual file implementation](../ardupilot-source/ardupilot-master/libraries/AP_Filesystem/AP_Filesystem_Param.cpp) · [FTP open reply, lines 469–488](../ardupilot-source/ardupilot-master/libraries/GCS_MAVLink/GCS_FTP.cpp)

| Name | First value | Second value | Extra bytes for the default |
|---|---:|---:|---:|
| BARO1_GND_PRESS | 94,502.828125 | 101,325.0625 | 0 |
| BARO2_GND_PRESS | 94,502.4765625 | 101,324.9453125 | 0 |
| MIS_TOTAL | 0 | 1 | 2 |
| STAT_RUNTIME | 0 | 30 | 4 |

All other values matched. The format stores the default explicitly when the current value differs from it. Both pressure records already carried their zero defaults. MIS_TOTAL and STAT_RUNTIME began carrying theirs on the second read, adding six bytes. The virtual file also pads records to keep multi-byte fields within a read block (lines 219–241). Two fewer padding bytes gave the second file its four-byte net increase. The records establish which values differed. They do not identify why each value changed. [Record packing](../ardupilot-source/ardupilot-master/libraries/AP_Filesystem/AP_Filesystem_Param.cpp)

Run `python -B copter-stock-reconnect-parameter-files/verify.py` from the repository root. The check reconstructs the two files from the retained packets in memory, checks their SHA-256 digests, and compares all parameter values and defaults using the existing project decoder and the bundled pymavlink decoder. [Verifier](verify.py) · [Project decoder](../research-tools/verify-copter-parameter-views.py) · [pymavlink decoder](../sitl-evidence/python/pymavlink/mavftp.py)
