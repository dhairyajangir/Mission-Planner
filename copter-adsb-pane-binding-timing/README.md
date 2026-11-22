# What the ADS-B page’s UI thread did while the pane was blank

Mission Planner 1.3.83 spent 58.526 of the first 60 seconds after the page switch inside `FlightData.updateBindingSourceWork` on the thread that had just completed `ConfigADSB.Activate`. The observer read the entire page rectangle 565 times within that minute. Every read showed the same blank surface. This is elapsed time inside the method, including any work or waits in its callees. [Stock Mono trace](observed/release.log) · [Framebuffer samples](observed/samples.csv) · [Computed results](result.json)

The release took 14.824 seconds inside `SortParamList`. The parent `ActivatePage` returned another 0.279 seconds after the sort. The next UI-thread binding callback began 0.00045 seconds after the parent returned. Across the following minute, 217 paired calls intersected the observation window and occupied 97.54% of it. The remaining 1.474 seconds fall outside those calls. Neither of the two traced paint handlers, `BackstageViewButton.OnPaint` and `ValuesControl.OnPaint`, entered during that minute. The navigation-button paint filter registered calls before the switch. Other controls’ paint handlers were outside the trace. [Selected filters and navigation](observed/capture.sh)

## When pixels appeared

Two previously captured sessions did show the completed page without another operator action. The verifier reads the full root-window images and uses the begin and end of each screenshot group to bound when the framebuffer changed. The release’s `Sorted` marker supplies the time origin within each session. These are separate observations with different UI loads.

| Stock session | Last confirmed blank, seconds after sort (lower bound) | Full reference visible, seconds after sort (upper bound) |
| --- | ---: | ---: |
| Earlier untouched comparison 1 | 3.658 | 18.658 |
| Earlier untouched comparison 2 | 3.138 | 17.212 |
| New method trace and passive reader | 113.34 | No positive sample before observation ended |

The brackets describe the transition from the observed blank sample to the observed reference. Between acquisitions, the exact first painted frame is unknown. Both earlier root images already matched the same 920 × 518 reference before the first cover window appeared. Their retained observations do not trace binding-call durations. [Earlier session](../gui-original-copter-adsb-expose-comparison/observation.log) · [Second session](../gui-original-copter-adsb-expose-comparison/comparison/observation.log) · [Positive root image](../gui-original-copter-adsb-expose-comparison/comparison/root-before.png)

An earlier debugger run independently sampled the named UI thread during ADS-B activation, then twice after the sort. At 11:27:27 UTC the later stack included `CurrentState.get_yaw` under `FlightData.updateBindingSourceWork`. At 11:28:12 it included `HUD.set_airspeed` under the same worker. The one-minute trace here measures repeated calls during another blank session. Neither trace identifies the cause of the different render times in the successful sessions. [Prior debugger frames](../gui-original-copter-adsb-poststartup-connection/target-confirmed/client.tsv)

## Capture and replay

The private Ubuntu-E guest ran the pinned multicopter simulator and the unchanged release under Mono 6.8 in interpreter mode on Xvfb. The stock UI opened Mandatory Hardware before ADSB. After ADSB activation returned, the guest waited, captured the final window and ended. The host read Xvfb’s existing framebuffer file without connecting to X. It recorded UTC times before and after each read and hashed all RGB pixels in the pane. The first 21 hashes matched the preceding page. All 1,211 later hashes matched the blank pane. The final window tree recorded the ADS-B controls, including Aircraft Registration. [Preceding page](observed/sample-preclick.png) · [Blank pane](observed/sample-blank.png) · [Final window](observed/screen-final.png) · [Window tree](observed/windows-final.txt)

The verifier aligns Mono’s elapsed timeline to UTC using three stock log statements bracketed by traced method boundaries (`Disposed`, `Sorted`, `Activate Done`). Their common admissible origin interval is 1.18 ms wide. It counts only framebuffer reads wholly within the 60-second window under both origin bounds. The largest start-to-start gap between those 565 reads was 0.278 s rounded up. Xvfb exposes its framebuffer as a shared file, so a read can overlap painting. The method trace, passive reader and guest workload can affect timing. The historical brackets and this negative run supply no universal timeout.

All 1,317 files matched the portable archive. The only additions in the extraction were log files. The wire decoder found 12,880 telemetry records and 174 disarmed vehicle heartbeats. The stock client sent message/interval/version/banner requests under command IDs 511, 512, 520 and 42428. The file-transfer opcodes were 2, 4 and 15. The capture contains no parameter write or flight command. The guest listed loopback as its only network interface. [File comparison](observed/archive-comparison.json) · [Guest record](observed/observation.log) · [Telemetry](observed/vehicle.tlog.gz)

Run `python -B copter-adsb-pane-binding-timing/verify.py` from the research repository with its Pillow and MAVLink decoder dependencies. Replay reads the evidence from disk. The guest recorded its completion marker and final artifacts in its private result directory. Those files were collected separately after the host sampler finished. The guest launcher’s exit status was not retained. [Guest completion marker](observed/outcome.txt) · [Verifier](verify.py)
