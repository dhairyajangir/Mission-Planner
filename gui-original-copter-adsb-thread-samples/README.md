# ADS-B page and GUI thread samples

On 22 November 2026, the unmodified Mission Planner 1.3.83 release connected to ArduCopter SITL on TCP 127.0.0.1:5760 in a private Ubuntu-E guest. The three navigation clicks opened SETUP, Mandatory Hardware and ADSB. The test selected no fields. The observer copied the Xvfb framebuffer directly and used XGetImage through xwd for a second view of each pane.

| Page or phase | Samples | Elapsed | Thread scheduler execution | Runnable samples |
| --- | ---: | ---: | ---: | ---: |
| Mandatory Hardware, instructions visible | 32 | 5.30 s | 3.205 s (60.48% of one CPU) | 17 |
| Immediately after the ADSB click | 32 | 5.71 s | 5.426 s (95.03%) | 30 |
| ADSB, settled observation | 32 | 5.63 s | 5.385 s (95.64%) | 32 |

Linux identifies the process leader and TID 30 as `Base Thread` in [thread-identity.txt](thread-identity.txt). The stock startup code gives the main thread that name and runs the WinForms message loop at [Program.cs, lines 469–471](../mission-planner-1.3.83-source/Program.cs#L469). Each sample reads that task's state, wait channel and scheduler counters. Percentages divide its scheduler execution time by elapsed guest uptime. The separate reads within one sample can straddle a state change. This guest lacked getconf, so the calculations use scheduler nanoseconds directly. The GUI ran under the same Mono interpreter and method trace during all three phases.

The [positive control](screen-mandatory.png) shows instructions beside the green Mandatory Hardware menu item. After the [ADSB click](screen-adsb.png) and in the [later capture](screen-late.png), that item stays green while the 920 Ã— 518 content area is uniformly RGB (38, 39, 40). The corresponding X-root crops match the framebuffer pixel for pixel. X lists Flight Identification and Aircraft Registration. The method trace records returns from ConfigADSB.BindParamList, ConfigADSB.Activate, the selection setter and ActivatePage. It records 21 BackstageViewButton.OnPaint entries between Mandatory activation and the ADSB switch and zero after the switch. This trace covered the navigation buttons specifically. The CPU samples identify sustained execution during the blank interval. They contain no managed instruction pointer or call stack to locate that execution.

All 1,317 files distributed in the release match the archive. Two release-generated log files were added to the disposable extraction. The private network namespace listed only loopback. Mission Planner's telemetry log contains 6,798 complete, CRC-checked records. All 82 vehicle heartbeats reported disarmed. The 16 outbound command messages requested telemetry or information: REQUEST_MESSAGE (11), REQUEST_AUTOPILOT_CAPABILITIES (1), DO_SEND_BANNER (2) and SET_MESSAGE_INTERVAL (2). The three FTP requests reset sessions, opened a file read-only and requested a burst read. The recorded traffic contains zero parameter writes, flight commands or ADSB_VEHICLE reports.

Run `python -B gui-original-copter-adsb-thread-samples/verify.py` from the repository root. [Verification results](verification.json), [guest transcript](observation.log), [executed script](capture.sh), [Mandatory samples](samples-mandatory.tsv), [transition samples](samples-transition.tsv) and [settled samples](samples-adsb.tsv) preserve the measurements. The guest launcher requires the existing Ubuntu-E runtime fixture.
