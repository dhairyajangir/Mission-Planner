# The original ADSB page rendered by the 90-second capture

The ADSB pane was still blank at 15 and 45 seconds. The [90-second framebuffer](screen-adsb-90.png) shows ADSB selected in green. Its panel contains Write Params, Refresh Params, Find, Flight Identification and Aircraft Registration with their Save controls. The hardware type and avoidance dropdowns both display Disabled. The stock application received three navigation clicks in total; ADSB was the last. The captures establish an interval for the first visible page, after 45 seconds and by 90 seconds in this run.

The [X-root capture](root-adsb-90.png) independently reads the same display buffer through the X server. Its page crop matches the direct framebuffer pixel for pixel. The 920 × 518 area had one color at [15 seconds](screen-adsb-15.png) and [45 seconds](screen-adsb-45.png), and 980 colors at 90 seconds. The verifier also checks the final selected menu color, nonuniform toolbar, hardware description and both dropdown rectangles, and their labels in the [window tree](windows-adsb-90.txt).

The [release trace](release.log) records ConfigADSB.Activate and BindParamList returning, followed by the outer page switch returning at line 2728. The first subsequent BackstageViewButton.OnPaint entry is at line 3273 on the same managed thread, 50.06926 s after entry into ConfigADSB.Activate and 37.84214 s after the outer switch returned. This event timestamps a navigation button paint. The first visible content has the wider framebuffer interval above. The trace records 32 navigation button paint entries following the ADSB switch.

| Sampling window | CPU time as a fraction of one core | Runnable samples |
| --- | ---: | ---: |
| Mandatory Hardware | 59.05% | 19/32 |
| After clicking ADSB | 95.73% | 30/32 |
| After the 15-second capture | 98.95% | 31/32 |
| After the 45-second capture | 99.54% | 32/32 |
| After the 90-second capture | 99.44% | 32/32 |

The same Linux process leader, named Base Thread, was busy even after the controls appeared. The [installed-path inventory](profiler-inventory.json) found mono and mono-sgen in the prepared guest; the searched paths contained no Mono profiling module or mprof-report. This run acquired scheduler timings and a targeted stock method trace. The code consuming the sampled CPU time remains unidentified.

The disposable guest had a loopback-only network namespace. Every one of the 1,317 original release files matched. The application added three log files. Replaying 11,107 complete MAVLink records found 145 disarmed vehicle heartbeats, including 15, 30 and 45 during the successive post-click intervals. All 22 command requests received acknowledgements. They were REQUEST_MESSAGE (16), REQUEST_AUTOPILOT_CAPABILITIES (1), DO_SEND_BANNER (2) and SET_MESSAGE_INTERVAL (3). Telemetry contains zero parameter writes, flight commands or injected ADSB_VEHICLE reports. This observation covers the rendered default page; editing, parameter writes and traffic reception were outside the test.

An earlier disposable launch timed out during startup. Its [release log](startup-timeout/release.log) reached “start AutoConnect”, and its [simulator log](startup-timeout/copter.log) ended waiting for a connection. No navigation click or timed observation occurred in that attempt. The successful retry used the same script and a fresh isolated profile.

Run `python -B gui-original-copter-adsb-thread-samples/long-window/verify.py` from the repository root. See [verification.json](verification.json) for measured CPU intervals, framebuffer color counts, trace lines, and every command and acknowledgement.
