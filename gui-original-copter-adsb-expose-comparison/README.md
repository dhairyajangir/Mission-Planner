# ADS-B pane before and after uncovering the stock window

The ADS-B pane was already visible before the cover window opened. During a 13.235-second interval with no mouse or keyboard input, the 920 × 518 pane went from a uniform gray field to a rendered page with 980 colors. Covering and uncovering the page preserved every measured pixel. This comparison establishes retention of a rendered page. Whether exposure can recover a still-blank page remains open. [Start of the untouched interval](comparison/screen-untouched-start.png) · [Immediately before covering](comparison/screen-before.png) · [Immediately after uncovering](comparison/screen-after.png)

| Start of capture, UTC on November 22, 2026 | Observation | Pane |
| --- | --- | --- |
| 11:40:46.976 | First capture after the ADS-B activation method returned | Uniform RGB (38, 39, 40) |
| 11:41:00.211 | End of untouched interval | Matches the earlier rendered reference pixel for pixel |
| 11:41:07.203 | First capture after the foreground cover was removed | Identical to pre-cover pane |
| 11:41:20.209 | Second uncovered capture | Identical |
| 11:41:51.776 | Final uncovered capture | Identical |

The x86-64 Linux/Mono application ran with the ordinary method trace and no managed debugger. The trace bracketed the parameter-list sort within a 9.084-second interval and recorded the return from `ConfigADSB.Activate` before the first measurement. In the earlier ordinary run, the same pane was blank at the 15- and 45-second observations and rendered by 90 seconds. The current last four pane images match that earlier 90-second pane byte for byte in decoded RGB. [Release trace](comparison/release.log) · [Observation times](comparison/observation.log) · [Earlier rendered reference](../gui-original-copter-adsb-thread-samples/long-window/screen-adsb-90.png) · [RGB digests](observed.json)

## The cover and the two read paths

The observer raised a separate local X window measuring 1,278 × 798 at (0, 0), which covered the entire Mission Planner window. All five sampled framebuffer positions returned its background color, #52b99a. The observer terminated only that cover process. Its title was absent from every measured application window tree. The cover was logged visible at 11:41:04.697 UTC and its dismissal began at 11:41:06.768. Direct Xvfb framebuffer captures and X-root reads agreed on all 476,560 pane pixels at each of the five uncovered observations. [Cover geometry](comparison/geometry-cover.txt) · [Covered pixel sample](comparison/covered-pixels.tsv) · [First uncovered X tree](comparison/windows-after.txt) · [Final X-root capture](comparison/root-after-42.png)

Flight Identification kept XID `0x200c15` and Aircraft Registration kept XID `0x200c1b` across all five measurements. The first pair of whole-screen reads still showed a blank pane, while the child-window reads taken later in that capture sequence already contained multiple colors. Once the pane rendered, the Flight Identification client pixels matched its framebuffer region exactly. The Registration client and its framebuffer region each had 228 colors and remained stable, with different pixel hashes. The client reads and root reads were sequential. [Child-window geometry](comparison/geometry-registration-before.txt) · [Flight Identification client](comparison/client-id-before.png) · [Registration client](comparison/client-registration-before.png) · [Per-window digests](observed.json)

## Run bounds

The first attempt also went from a blank pane to the rendered reference during its pre-cover observation. Its in-guest pixel decoder could not start because the guest lacked Python. It ended after raising the cover, with no post-uncover image or retained telemetry. The completed attempt used the existing host interpreter to read the five covered pixel values. [First attempt log](observation.log) · [First pre-cover frame](screen-before.png) · [First exit status](guest-status.json) · [Completed capture script](comparison/capture.sh)

Both extractions matched all 1,317 original release files. The completed run used the stock post-startup TCP connection to the private loopback Copter simulator and received 1,431 of 1,431 parameters. All 105 vehicle heartbeats in 8,244 captured MAVLink records were disarmed. The outgoing command IDs were 511, 512, 520 and 42428, and the file-transfer opcodes were 2, 4 and 15. The capture contains no parameter write or flight command. [Archive comparison](comparison/archive-comparison.json) · [Connection profile](comparison/initial-user-config.xml) · [Telemetry](comparison/vehicle.tlog.gz)

Run `python -B gui-original-copter-adsb-expose-comparison/verify.py` to check the retained images, earlier reference, source-generated scripts, window geometry and IDs, observer timestamps and telemetry. [Verifier](verify.py)
