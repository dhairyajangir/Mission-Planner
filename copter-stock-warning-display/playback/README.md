# Altitude warning during stock telemetry-log playback

Mission Planner 1.3.83 turned the first Quick tile gold as recorded altitude rose above 10 m. The tile returned to gray as altitude fell below 10 m. The disconnected Linux/Mono application read the unchanged Copter TLOG from a read-only mount. Telemetry Logs showed `archive.tlog`, 6.04% progress, 1× speed and a Pause button. The subsequent DATA Quick frames show the replayed HUD clock and altitude. [Active playback](telemetry-playing.png) · [Rule](warnings.xml) · [Source recording](../../sitl-evidence/copter-fault-batch-b/mf-X/mavlink.tlog)

| Frame | Replayed HUD time UTC | HUD altitude | Altitude records in that same second | Quick tile |
|---|---|---:|---:|---|
| [18](frame-18.png) | 13:52:22 | 8 m | 7.090 to 9.068 m | Gray |
| [19](frame-19.png) | 13:52:24 | 13 m | 12.052 to 14.046 m | Gold |
| [23](frame-23.png) | 13:52:32 | 30 m | 29.826 to 30.006 m | Gold |
| [26](frame-26.png) | 13:52:38 | 14 m | 14.891 to 23.366 m | Gold |
| [27](frame-27.png) | 13:52:41 | 0 m | −0.133 to −0.100 m | Gray |

The source file contains 926 CRC-checked `GLOBAL_POSITION_INT` messages from vehicle 1/component 1. Relative altitude crossed from 9.564 to 10.062 m between 13:52:23.269752 and 13:52:23.396756 UTC. It crossed back from 10.017 to 7.463 m between 13:52:39.200984 and 13:52:39.401892. The stock `CurrentState` handler converts relative altitude from millimeters to meters. Each frame in the table matches the side of the threshold occupied by all source records during its HUD second. A screenshot every two seconds bounds when the color became visible. It cannot establish the event time for an individual packet. [Source reader](log_values.py) · [CurrentState](../../mission-planner-1.3.83-source/ExtLibs/ArduPilot/CurrentState.cs)

All 10,125 pixels of the tile were gold in samples 19 through 26. All were gray in the other 44 samples. The numbers in the table come from the HUD and the log. The Quick tile itself contained only its background color in these frames. No audio was recorded. [Pixel counts with capture timestamps](frame-samples.csv) · [Playback controls](windows-started.txt)

The stock application accepted the TLOG as a file argument and passed it to its DATA log player. The observer waited until the Quick panel painted, opened Telemetry Logs, confirmed playback was already running, and returned to Quick. The guest exposed only loopback. No simulator, aircraft or live link was used. All 1,317 release files matched the original archive. [Guest observations](observation.log) · [Stock file-open log](release-excerpt.log) · [Archive check](archive-comparison.json)

Two preliminary attempts explain the capture timing. The shortcut attempt yielded a HUD clock of 13:51:34 in the retained frame and only two distinct full-frame hashes across 52 samples. It provided no visible crossing. The next attempt clicked tabs while most of the application window was still black and found no playback button. The final run waited for the Quick background to paint and verified the named Telemetry Logs controls before sampling. [Stationary frame](attempts/shortcut/screen.png) · [Early navigation](attempts/early-navigation/screen.png)

Run `python -B copter-stock-warning-display/playback/verify.py` from the repository root to verify the retained result. For a fresh GUI capture, `run.py --panel` uses the existing Ubuntu-E isolated GUI root. `retain.py` reads the resulting private scratch directory. Its frame choices and the verifier’s timestamps refer to this retained run. [Verifier](verify.py) · [Capture](run.py) · [Retention](retain.py)
