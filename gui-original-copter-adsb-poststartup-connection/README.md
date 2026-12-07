# Stock ADS-B UI thread after manual simulator connection

The ADS-B page's UI thread was inside parameter-metadata lookup during its first timed sample. The complete managed stack runs from `ConfigADSB.Activate` through `BindParamList` and `SortParamList` to `ParameterMetaDataRepositoryAPM.GetParameterMetaData`. This identifies work during that sample. At the two later samples the same thread was updating Flight Data bindings, while the captured ADS-B content pane was still blank. [Managed transcript](target-confirmed/client.tsv#L184) · [All frame names and pixel digests](observed.json)

## Four samples from one UI thread

| Stage | Frames | Innermost sampled method | Content pane |
| --- | ---: | --- | --- |
| [Mandatory Hardware](target-confirmed/screen-mandatory.png) | 40 | `MAVLinkParamList.ContainsKey`, called by `CurrentState.get_crit_AOA` during a Flight Data binding update | 198 distinct colors |
| [ADS-B, 15 s schedule](target-confirmed/screen-adsb-15.png) | 23 | `ParameterMetaDataRepositoryAPM.GetParameterMetaData` | Uniform dark gray |
| [ADS-B, 45 s schedule](target-confirmed/screen-adsb-45.png) | 37 | `CurrentState.get_yaw` during a Flight Data binding update | Uniform dark gray |
| [ADS-B, 90 s schedule](target-confirmed/screen-adsb-90.png) | 41 | `HUD.set_airspeed` during a Flight Data binding update | Uniform dark gray |

All four stacks came from the thread named `Base Thread`, ID 138427782775088. The intervals from entering the debugger's suspend call to returning from resume were 321.5, 54.9, 35.7 and 44.1 ms respectively. Frame names were resolved after resume. The shell scheduled the three ADS-B captures from its navigation marker at 11:26:42.798 UTC. It resolved the target window before physically issuing the click. That click fell between the window measurement at 11:26:44.187 and the observed ADS-B opening at 11:26:45.821. The capture markers were 11:26:57.038, 11:27:27.223 and 11:28:12.055. These are three discrete samples; the intervals between them were unobserved by the debugger. [Action timestamps and target geometry](target-confirmed/observation.log) · [Reader breadcrumbs](target-confirmed/client.tsv)

The 920 × 518 content region contained 476,560 pixels of RGB (38, 39, 40) at every ADS-B sample. All three X window trees contained Flight Identification, Aircraft Registration and Write Params controls. The ADSB Type label also appeared in the later two trees. In the earlier run without the managed debugger, the corresponding pane was blank at the 15 s and 45 s captures and visibly populated at 90 s. This run ended after its scheduled 90 s observation. [15 s tree](target-confirmed/windows-adsb-15.txt) · [45 s tree](target-confirmed/windows-adsb-45.txt) · [90 s tree](target-confirmed/windows-adsb-90.txt) · [Earlier visible page](../gui-original-copter-adsb-thread-samples/long-window/screen-adsb-90.png)

## Time spent building the parameter list

Within `BindParamList`, the released source writes `Disposed ss.fff` before calling `SortParamList` and `Sorted ss.fff` on return. That method looks up display-name and user metadata for cached parameter keys, builds a dictionary and orders it by display name. The timestamps below cross one minute boundary in each case. The enclosing monotonic method traces are under 60 seconds and bound both markers. [Source](../mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigADSB.cs#L324)

| Capture | Disposed → Sorted | Elapsed between markers | BindParamList | Activate |
| --- | --- | ---: | ---: | ---: |
| [With debugger](target-confirmed/release.log#L2637) | 45.858 → 00.987 | 15.129 s | 15.353 s | 15.355 s |
| [Earlier ordinary run](../gui-original-copter-adsb-thread-samples/long-window/release.log#L2586) | 57.130 → 09.062 | 11.932 s | 12.213 s | 12.216 s |

The first ADS-B sample at 11:26:57 UTC falls inside the 11:26:45.858–11:27:00.987 interval. Both the sort and activation had returned by the later samples. A single pair of runs cannot attribute the timing difference to the debugger, and the captures leave the delay in painting the pane unresolved.

## Two stock connection attempts

Both disposable profiles contained an empty AutoConnect list and preselected TCP. Both original applications reached `appload time` before the manual Connect action, accepted the private loopback endpoint through their normal dialogs and reported 1,431 received of 1,431 parameters. Both readers resumed VMStart before waiting for the target, and only the second reader took stack samples. Each independent extraction matched all 1,317 release files. The two or three additional files in the respective comparisons were generated application logs. The Linux/Mono guest exposed only a loopback network interface. [Profile](target-confirmed/initial-user-config.xml) · [First archive check](archive-comparison.json) · [Second archive check](target-confirmed/archive-comparison.json)

The first attempt reached SETUP. Its framebuffer shows the Mandatory Hardware menu still collapsed after a coordinate click; the release log contains no page activation. In the second attempt the observer waited for the complete SETUP parameter cache and resolved the visible menu control's window ID before clicking it. Both Mandatory Hardware and ADS-B then opened. [First capture](screen-no-mandatory.png) · [First reader output](client.tsv) · [Second menu](target-confirmed/screen-setup-menu.png) · [Second release log](target-confirmed/release.log)

The first telemetry log contained 5,882 valid records, including 70 disarmed vehicle heartbeats. The second contained 10,059 records, including 132 disarmed vehicle heartbeats. The only outgoing command IDs were 511, 512, 520 and 42428, used by the original GCS for message intervals, requests, capabilities and the banner. The outbound file-transfer opcodes were 2, 4 and 15. Both captures contained zero outbound parameter writes and no flight commands. [First telemetry](vehicle.tlog.gz) · [Second telemetry](target-confirmed/vehicle.tlog.gz) · [Message counts](observed.json)

Run `python -B gui-original-copter-adsb-poststartup-connection/verify.py` to verify the archived captures, control stacks, source markers and telemetry. The check reads retained files without launching a guest. [Verifier](verify.py)
