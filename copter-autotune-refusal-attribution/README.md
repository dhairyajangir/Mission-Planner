# AutoTune entry refusals in the archived Copter study

The completed simulator study deliberately changed one pilot-input channel before two AutoTune requests. In each case the vehicle's reported input agreed with the collector's selected value. The ordinary comparison from the same starting mode returned acknowledgment 0 and `AutoTune: Started`. Both negative cases returned acknowledgment 4 and `Mode change to Autotune failed: init failed`. The vehicle was reported armed and airborne before all four requests and was still armed at the end of each request window. [Test design](../research-tools/sitl-copter-autotune-entry.py#L218) · [Recorded requests and results](../sitl-evidence/copter-crash-and-modes-autotune/autotune-summary.json)

| Reported starting mode | Relative altitude before ordinary / negative request | Reported mode after ordinary / negative request | Samples retaining prior mode after negative request |
| --- | --- | --- | --- |
| ALT_HOLD | 25.001 / 24.293 m | AUTOTUNE / ALT_HOLD | 100 over 1.981 s |
| LOITER | 25.649 / 22.868 m | AUTOTUNE / LOITER | 100 over 1.980 s |

The summary records a pilot-input readback from `RC_CHANNELS`, status text and acknowledgments filtered for the mode-change command. In the track CSV each attitude sample carries the last received heartbeat mode and landed-state value. The 100 rows per negative case therefore show what the collector reported through its observation window. They do not establish receipt of 100 independent heartbeats. Both requests were part of one simulator session. The internal firmware flag used by the entry check was not directly measured. [Collector](../research-tools/sitl-copter-autotune-entry.py#L65) · [Timed track](../sitl-evidence/copter-crash-and-modes-autotune/autotune-track.csv)

The earlier attempt skipped nine ordinary airborne comparisons after the unsuccessful takeoff. It still recorded four further requests bearing airborne labels, including both negative cases and two re-entry checks. All four had a reported relative altitude of −0.006 m and acknowledgment 4. They cannot establish an independent airborne replication. [Earlier notes](../sitl-evidence/copter-crash-and-modes-autotune-run1-ground-1100-accepted-then-disarmed/autotune-notes.txt) · [Earlier results](../sitl-evidence/copter-crash-and-modes-autotune-run1-ground-1100-accepted-then-disarmed/autotune-summary.json)

Run `python -B copter-autotune-refusal-attribution/verify.py` from the repository root. The [verifier](verify.py) checks both pairs against the test design, summary, notes and timed samples, then checks which earlier requests actually ran.
