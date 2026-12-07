# What the archived Copter abort trial reported

The script deliberately introduced an adverse condition after observing entry into FLIP. Its local note and the subsequent heartbeat-derived return to ALT_HOLD both carry the displayed time 384.3 s. The heartbeat still indicated armed. The observer records decoded vehicle status text with a separate `vehicle:` prefix. The abort segment has no such line. The archive therefore supports a deliberately interrupted trial and a faster return to the previous mode. It does not establish that a vehicle-originated abort message reached an operator. [Recorded notes, lines 93–97](../sitl-evidence/copter-crash-and-modes-flip/flip-notes.txt#L93) · [Observer’s message handling](../research-tools/sitl-copter-flip-mode.py#L92)

| Archived comparison | Last attitude row labeled FLIP | First attitude row labeled ALT_HOLD | Reported time in FLIP |
|---|---:|---:|---:|
| Ordinary case | 69.872 s | 69.892 s | 1.14 s |
| Ordinary repeat | 85.942 s | 85.961 s | 1.12 s |
| Deliberate interruption | 384.257 s | 384.276 s | 0.48 s |

All three segments ended in armed ALT_HOLD. The track contains attitude samples tagged with the latest mode the client obtained from a heartbeat. It supplies a separate file check on the sequence but shares its mode source with the notes. Notes are rounded to tenths of a second; the track uses milliseconds on the same host elapsed-time clock. The 19 ms between the final two mode labels in the interrupted segment measures the spacing of the two attitude rows. It does not measure the aircraft’s response time to the deliberate input. The reported durations come from the driver’s polling loop. [Timestamped track](../sitl-evidence/copter-crash-and-modes-flip/flip-track.csv) · [Reported summaries](../sitl-evidence/copter-crash-and-modes-flip/flip-summary.json) · [Track tagging](../research-tools/sitl-copter-flip-mode.py#L103)

Pinned Copter source restores the preceding mode on both ordinary completion and protective abandonment. The ordinary path writes an onboard completion event. The protective path writes an onboard `FLIP_ABANDONED` error. The archive for this comparison retains no raw telemetry recording or onboard DataFlash log. Consequently the recorded mode name alone cannot prove which firmware branch executed, and the trajectory after the driver intervention cannot isolate its effect from the continued input. [Completion and protective branches](../ardupilot-source/ardupilot-master/ArduCopter/mode_flip.cpp#L217)

## Rejected entry and vehicle feedback

In a separate negative control the recorded channel monitor confirmed a valid control input deliberately chosen outside the range accepted for entry into this mode. At 264.4 s the vehicle reported “Mode change to Flip failed: init failed.” All 350 subsequent attitude samples in that case carried the preceding ALT_HOLD mode. The observer recorded no FLIP entry and still reported the vehicle armed at the end. In the two ordinary cases the same channel monitor confirmed centered inputs. Both recorded armed entry into FLIP and a return to ALT_HOLD. This separates an explicit vehicle-reported initialization failure from the harness-written abandonment note in the later trial. The error text itself does not name the specific initialization condition. [Rejected-entry record, lines 64–66](../sitl-evidence/copter-crash-and-modes-flip/flip-notes.txt#L64) · [Ordinary comparisons, lines 28–35](../sitl-evidence/copter-crash-and-modes-flip/flip-notes.txt#L28)

Run `python -B copter-mode-abort-notifications/verify.py` from the repository root. It checks the hashes of the observer, firmware source and records, separates test notes from vehicle text, and compares raw track transitions with each saved summary. [Verifier](verify.py)
