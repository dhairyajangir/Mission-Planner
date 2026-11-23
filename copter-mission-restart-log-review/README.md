# Mission restart in the Copter onboard log

After the recorded interruption, the restart-enabled simulator logged a second start of item 1. The next item started 2.499 ms later. The client's first sampled current item was already 2, although it also received a reached notification for item 1. The onboard `MISE` record is written on entry to the firmware's mission-item start handler. It provides a vehicle-clock timestamp for the start of each item. [Restart onboard log](../sitl-evidence/archive-copter-mission-restart/logs/00000001.BIN) · [Client events](../sitl-evidence/archive-copter-mission-restart/results.json) · [Pinned log writer](../ardupilot-source/ardupilot-master/libraries/AP_Mission/AP_Mission.cpp#L405)

| Retained run | Onboard restart setting | Records after the interruption |
| --- | ---: | --- |
| Restart enabled | 1 | Relative to the onboard return to AUTO, item 1 started at +2.499 ms and item 2 at +4.998 ms. |
| [Same pause mode, resume enabled](../sitl-evidence/archive-copter-mission-resume-2/logs/00000001.BIN) | 0 | Item 2 started at +2.499 ms. The next start was item 3. |
| [Successful LOITER pause](../sitl-evidence/archive-copter-mission-loiter-centered/logs/00000001.BIN) | 0 | Item 2 started after return to AUTO, followed by item 3 before disarm. |
| [Earlier rejected return](../sitl-evidence/archive-copter-mission-resume/logs/00000001.BIN) | 0 | A different pause mode preceded the refusal. The log contains the refusal message and no subsequent AUTO entry or item start. |

The four client manifests identify the same firmware binary. Each onboard log reports the same firmware revision and contains identical fields for all four stored mission items before the pause. Times above use each log's own clock. The archived restart case was an ordinary accepted re-entry. Neither the earlier refusal with restart disabled nor the separate aborted pause trial establishes a deliberately faulted restart. In the latter, the saved result ends with an exception and contains no restart outcome. The comparison measures firmware item starts and client reports in simulation. [Existing execution trace](../Mission-Execution-Trace.md) · [Restart test intent](../sitl-evidence/copter-mission-restart-probe.py#L1) · [Aborted pause trial record](../sitl-evidence/copter-fault-batch-a/archive-mission-pause-run1-nan-aborted-simulator/mission-pause-faults-result.json)

## Mission item identity across the interruption

All four onboard logs contain one stored mission snapshot. Each has four `CMD` records, all before the pause. Across the three successful returns, all ten later item-start records (`MISE`) match their respective stored item in the eleven fields both records carry: total count, sequence number, command, four parameters, latitude, longitude, altitude and frame. After AUTO returned, the [LOITER resume](../sitl-evidence/archive-copter-mission-loiter-centered/logs/00000001.BIN) and BRAKE resume each started items 2 and 3 before disarm. The BRAKE restart started 1, 2 and 3 before disarm. Each logged one more start of item 1 exactly 2.499 ms after disarm on its own clock. The rejected run had no return to AUTO and no item start after the pause. These records establish the identity of the items that started. A complete independent download of the mission after each return remains unverified.

Run `python -B copter-mission-restart-log-review/verify.py` from the repository root to check the archive hashes, stored mission identity, settings, onboard item starts and client sampling. [Offline verifier](verify.py)
