# GPS loss and recovery on the stock telemetry playback HUD

In disconnected Mission Planner 1.3.83, the DATA HUD changed from **GPS: rtk Fixed** to a red **GPS: No Fix** and back to **GPS: rtk Fixed** during playback of an unchanged Copter telemetry log. The stock Telemetry Logs tab showed `archive.tlog`, 6.63% progress, 1× speed and a Pause button. The toolbar showed CONNECT. [Player](player.png) · [Stock file-open log](release-excerpt.log) · [Archived telemetry](../sitl-evidence/copter-fault-batch-b/um-drift-gps/mavlink.tlog)

| HUD time (UTC) | Visible GPS label | Other visible HUD text | Archived vehicle GPS fix |
| --- | --- | --- | --- |
| [18:07:36](before.png) | GPS: rtk Fixed | Drift | 6 |
| [18:07:53](during.png) | GPS: No Fix | FAILSAFE, EKF Failsafe: changed to Land Mode, Land | 1 |
| [18:08:06](after.png) | GPS: rtk Fixed | EKF Failsafe Cleared, Land | 6 |

Each displayed second contains two checksum-verified `GPS_RAW_INT` records from vehicle 1, component 1. Both agree with the label in the corresponding frame. After initialization, the recording contains 131 fixed-status samples, 50 no-fix samples and 52 fixed-status samples. The first no-fix sample in that interval arrived at 18:07:39.993480 UTC and the first restored fix at 18:08:05.004180. The vehicle sent the two displayed failsafe messages at 18:07:47.296304 and 18:08:05.493424 respectively. They remained visible on the later sampled frames. The first no-fix record precedes the failsafe message by 7.303 seconds. [Wire decoder and comparisons](verify.py) · [Selected frame identities and capture times](frames.json)

The stock Linux/Mono executable opened the file read-only inside a private display and network namespace. All 1,317 release files matched the portable ZIP after playback. The application added two log files. This is retrospective operator-visible evidence. The HUD clock has one-second resolution, and the screenshots cannot identify the packet that triggered a given repaint. Live link loss, physical receiver behavior and native Windows rendering remain separate questions. [Guest record](observation.log) · [Archive comparison](archive-comparison.json) · [HUD fix display logic](../mission-planner-1.3.83-source/ExtLibs/Controls/HUD.cs#L2901)

The Telemetry Logs panel displayed 1× before the observer switched to the HUD. Between the three retained HUD frames the displayed clock advanced 17 seconds and then 13 seconds. The corresponding framebuffer copies began 16.883 and 13.175 seconds apart. Across both intervals the HUD advanced 30 whole seconds in 30.057 seconds of capture time, consistent with 1× playback over that interval. The clock shows whole seconds, and the capture timestamps precede the framebuffer copies. These observations leave per-packet timing and the effect of selecting a different speed unmeasured. [Playback panel](player.png) · [Capture timestamps](frames.json) · [Sampling script](../copter-stock-warning-display/playback/panel.sh#L42)

Run `python -B copter-stock-gps-status-playback/verify.py` from the repository root to validate the source frames, message checksums, image hashes and release identity offline. The private capture used the existing stock telemetry player and supplied no custom warning rule. [Capture](run.py) · [Lossless retention](retain.py)
