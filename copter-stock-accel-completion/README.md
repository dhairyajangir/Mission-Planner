# Stock accelerometer calibration page with recorded SITL feedback

Mission Planner 1.3.83 under Mono changed **Calibrate Accel** to **Click when Done**, then displayed the six recorded orientation prompts in order. Each click sent one confirmation for the position on screen. After the recorded success message, the page showed **Calibration successful** and dimmed the **Done** button. Clicking the dimmed button left the screen unchanged and sent no further calibration command. [Idle screen](accel-idle.png) · [Success](success.png) · [After clicking Done](done-click.png)

| Position | Stock capture |
| --- | --- |
| 1 | [LEVEL](prompt-level.png) |
| 2 | [LEFT](prompt-left.png) |
| 3 | [RIGHT](prompt-right.png) |
| 4 | [NOSEDOWN](prompt-nose-down.png) |
| 5 | [NOSEUP](prompt-nose-up.png) |
| 6 | [BACK](prompt-back.png) |

The relay withheld the start and all six confirmation commands from the live, disarmed simulator. It replayed eight unmodified frames from the archived successful calibration, comprising an accepted start acknowledgment, one prompt for each position and the final success text. All eight frames appeared in the stock TLOG. The two uplink streams differed only by the seven withheld commands. The two downlink streams differed only by the eight recorded frames. The live simulator produced 174 disarmed heartbeats. Its sensors were never calibrated during this replay. Calibration accuracy, live persistence and native Windows rendering remain unverified for this GUI workflow. [Relay events](relay-events.jsonl) · [Stock TLOG](vehicle-1.tlog.gz) · [Original calibration evidence](../Accelerometer-Calibration-Trace.md)

All 1,317 release files matched the archive after shutdown. The first launch stopped at the read-only mount before the app ran. The second mounted the fixture read-only under the private guest temporary filesystem. [Release comparison](archive-comparison.json) · [First launch result](run1-fixture-bind/result.txt)

Run `python -B copter-stock-accel-completion/verify.py` from the repository root to compare the four streams, the original SITL archive, the stock TLOG, the operator actions and the framebuffer hashes. [Verifier](verify.py)
