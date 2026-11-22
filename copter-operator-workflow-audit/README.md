# Copter operator workflow evidence

This audit follows the eleven operator rows in the [Copter scope report](../coverage/copter-scope.md#L149). Each row below identifies the runtime that produced the result. A second decoder can check packet contents, a separate client can read back simulator state, and the simulator’s onboard log can reveal events the client missed. These provide different kinds of confirmation. The report makes no physical-aircraft or end-to-end Windows GUI claim.

## Connect and display telemetry

- **Observed.** The original Linux/Mono application auto-connected to a disposable Copter over TCP, displayed the HUD and received 1,431 parameters. [Connected HUD](../gui-original-mono-evidence-20261122/connected/startup.png) · [Release log](../gui-original-mono-evidence-20261122/connected/release.log)
- **Fault.** In a separate released-library test, the TCP relay reset the first connection. The library still reported its port open before the harness closed it. The harness explicitly reopened it and read the parameter again. [Library output](../sitl-evidence/mavlink-reconnect-probe/probe.log)
- **Confirmation.** The relay recorded two distinct sessions, each with a request and vehicle reply for the same parameter. The GUI run also has a second-port vehicle recording. [Two-session decode](../sitl-evidence/mavlink-reconnect-probe/summary.json) · [Independent GUI-run observer](../gui-original-mono-evidence-20261122/connected/serial1-1.json)
- **Open.** Capture the stock GUI’s operator-visible status through link loss and reconnection. Automatic setup on first connection and an explicit library reopen answer different questions.

## Read and write a mission

- **Observed.** Ordinary PLAN Read and Write in the original Linux/Mono GUI transferred home and one waypoint on disarmed SITL. The vehicle accepted the upload. [PLAN screen](../gui-original-copter-plan-upload-readback/read.png) · [Primary telemetry](../gui-original-copter-plan-upload-readback/vehicle.tlog.gz)
- **Fault.** In a released-library test, the relay withheld the final accepted acknowledgement. The retry received an error acknowledgement. A subsequent read still returned the selected waypoint. [Library result](../sitl-evidence/archive-mission-ack-loss/library.log) · [Decoded acknowledgements and readback](../sitl-evidence/archive-mission-ack-loss/stream-verification.json)
- **Confirmation.** A separate receiver in the stock GUI run retrieved both original items field for field. The transmitted home altitude differed by one float32 step, while the independently read home matched its pre-write value. [Second receiver](../gui-original-copter-plan-upload-readback/independent.bin) · [Validated comparison](../gui-original-copter-plan-upload-readback/verify.py)
- **Open.** The stock GUI’s response to a lost acknowledgement, Write Fast and MAVFTP are outside this ordinary-write record.

## Pause and resume a mission

- **Observed.** A standalone client recorded a resumed Copter SITL mission. During the pause, 52 onboard relative-altitude samples lay between 4.961 m and 5.069 m. [Successful client report](../sitl-evidence/archive-copter-mission-resume-2/results.json)
- **Fault.** A same-build run recorded a rejected resume. The first and last of 53 onboard samples were 5.064 m and −0.033 m. Ground contact preceded the rejection by 2.425 s. [Rejected client report](../sitl-evidence/archive-copter-mission-resume/results.json) · [Onboard measurements](../copter-mission-pause-log-review/observations.json)
- **Confirmation.** Independent decoding of each simulator’s onboard log corroborates its client outcome. The comparison recovers altitude omitted from the first client’s report. [Log replay and input hashes](../copter-mission-pause-log-review/verify.py)
- **Open.** The first run’s descent has no isolated cause here. The scope row still has an unclaimed fault field. Neither case exercised the stock GUI’s pause/resume controls.

## Read and restore parameters

- **Observed.** In the original Linux/Mono Full Parameter List, the operator changed LED brightness from 3 to 2, reopened the page, and restored 3. [Reviewed change](../gui-original-copter-led-readback/review-two.png) · [Stock application log](../gui-original-copter-led-readback/release.log)
- **Fault.** A different disarmed stock run held the parameter set at 12 of 1,431. Retry Now started a foreground list request. Releasing the held traffic allowed the list to complete and SETUP to reopen. [Before retry](../gui-original-copter-param-retry/connected/first-entry.png) · [Relay and GUI replay](../gui-original-copter-param-retry/verify.py)
- **Confirmation.** Second-port reads returned 2 after reopening and 3 after restoration. The original wire capture contains both writes and echoes. [Reopen reads](../gui-original-copter-led-readback/led-filter-reopened.bin) · [Restore reads](../gui-original-copter-led-readback/led-filter-restored.bin) · [Wire checks](../gui-original-copter-led-readback/verify.py)
- **Open.** The partial-download case covers a read interruption. It leaves the original GUI’s handling of a lost write acknowledgement unresolved.

## Calibrate simulated accelerometers

- **Observed.** The original library and a disarmed Copter calibration model completed the six-position sequence. The vehicle reported “Calibration successful”. [Library output](../sitl-evidence/command-ack-calibration_full/probe.log) · [Decoded completion](../sitl-evidence/command-ack-calibration_full/summary.json)
- **Fault.** In the separate armed-state simulator case, the vehicle returned a failed calibration acknowledgement and “Disarm to allow calibration”. The client method returned before that acknowledgement. [Rejection and client timing](../sitl-evidence/command-ack-calibration_armed_observed/summary.json)
- **Confirmation.** A separate client read 14 calibration parameter values after rebooting a copy of the successful run’s simulator storage. [Reboot readback](../sitl-evidence/accel-calibration-reboot/summary.json)
- **Open.** Complete calibration and its error feedback through the original GUI remain unobserved. Physical orientation, sensor accuracy and device persistence require peripheral evidence.

## Request and observe a mode change

- **Observed.** In the disarmed released-library run, the vehicle’s reported mode changed from STABILIZE to GUIDED. [Library output](../sitl-evidence/flight-mode-normal/probe.log) · [Heartbeat result](../sitl-evidence/flight-mode-normal/summary.json)
- **Fault.** With all three mode-request frames withheld, the same library call returned and the vehicle stayed in STABILIZE for the seven-second observation. [Controlled-loss case](../sitl-evidence/flight-mode-drop_all/summary.json)
- **Confirmation.** Independent decoding separates delivered requests from subsequent vehicle heartbeats. In a distinct original GUI session, changing an inactive switch assignment left the active mode at STABILIZE. [Normal packet decode](../sitl-evidence/flight-mode-normal/summary.json) · [Stock GUI secondary receiver](../gui-original-mono-flight-modes-save-restore-20261122/serial1-4.json)
- **Open.** The original GUI row includes a switch-configuration capture. A stock GUI command followed by a confirmed live mode change and rejection feedback remains a separate test.

## Save six switch assignments

- **Observed.** A Windows component harness on the data-redirected copy changed and restored all six assignments plus Simple and Super Simple. In the stock Linux/Mono GUI, the operator changed slot 1 from Circle to Land, reopened it and restored Circle. Slots 2–6 stayed as configured. [Six-slot component study](../Setup-Page-Actions-Trace.md) · [Stock GUI study](../gui-original-mono-flight-modes-save-restore-20261122/README.md)
- **Fault.** On a closed transport, the released component displayed Complete after both an unchanged save and a changed save. The changed case also reported a parameter-setting error; it made no writes. [Side-by-side control and fault](../copter-flightmode-save-lost-link/observations.json)
- **Confirmation.** The second-port observer tracked values across draft, save and restore. Slot 1 was inactive throughout the GUI run. [Independent readbacks](../gui-original-mono-flight-modes-save-restore-20261122/verify.py) · [Last secondary capture](../gui-original-mono-flight-modes-save-restore-20261122/serial1-4.bin)
- **Open.** A one-slot stock GUI test and a six-slot component test do not establish a six-slot stock GUI save under interruption.

## Read and write a fence

- **Observed.** The released library wrote and read a typed four-item fence in disarmed Copter SITL. A standalone client later recovered the four fence items after rebooting copied simulator storage. [Original transfer](../sitl-evidence/command-ack-fence_roundtrip_stable/summary.json) · [Separate reboot reader](../sitl-evidence/fence-mission-reboot-stable/summary.json)
- **Fault.** A different run withheld all 30 MAVFTP write requests during a replacement. Four returned fence items retained the baseline values for the ten compared fields, including the final radius of 15 m. The attempted replacement used 25 m. [Failure capture and field list](../sitl-evidence/command-ack-fence_mavftp_drop_writes/summary.json)
- **Confirmation.** The first comparison used a separate client and copied storage. The loss case compared captured transfer inputs with a subsequent readback. [Probe output](../sitl-evidence/command-ack-fence_mavftp_drop_writes/probe.log) · [Reboot provenance](../sitl-evidence/fence-mission-reboot-stable/summary.json)
- **Open.** A displayed fence configuration page does not establish original GUI fence upload, independent readback or visible failure handling.

## Interpret vehicle state and failsafes

- **Observed.** In the same-build nominal Copter SITL recording, neither estimator core reported the tested GPS bad-fix flag. [Nominal client record](../sitl-evidence/archive-copter-flight-3/results.json) · [Per-core comparison](../copter-vehicle-health-reporting/observations.json)
- **Fault.** During brief and extended GPS outages, each core reported the flag in 30 and 252 samples respectively. The internal filter-fault field stayed zero. The extended case included a landing. [Archived outage comparison](../copter-vehicle-health-reporting/README.md)
- **Confirmation.** The log replay compares per-core onboard fields with client records for the same firmware binary. The nominal flight had different timing and trajectory. [Input hashes and independent decoder](../copter-vehicle-health-reporting/verify.py)
- **Open.** A source-based interpretation of those fields does not establish which warning or health indicator an operator saw in the stock GUI during the outage.

## Retrieve and review flight logs

- **Observed.** The released library downloaded a 5,660,672-byte Copter DataFlash log. In a separate stock Linux/Mono GUI session, Review a Log graphed the retained file’s GPS altitude against time. [Download comparison](../sitl-evidence/nonempty-log-probe/download-verification.json) · [Stock graph](../gui-original-copter-log-browser/clean-time-graph.png)
- **Fault.** A released telemetry-log playback fixture with a corrupt first record recovered at the next valid record. This was a TLOG reader case, not an interrupted DataFlash download. [Fixture identities](../sitl-evidence/tlog-recovery-probe/fixtures.json) · [Reader output](../sitl-evidence/tlog-recovery-probe/probe.log)
- **Confirmation.** The downloaded binary and the simulator file had the same SHA-256. Direct decoding matched 391 component graph samples on each axis. The stock screenshot establishes the rendered graph, not every point’s internal numerical value. [Download bytes](../sitl-evidence/nonempty-log-probe/downloaded.bin) · [Component points](../sitl-evidence/copter-log-gps-graph/points.csv)
- **Open.** The download, rendered graph and damaged TLOG reader used different entry points. Recovery during an original GUI download and operator-visible treatment of damaged input remain open.

## Configure ground-station warnings

- **Observed.** The stock Linux/Mono SETUP → Advanced route opened a readable Warning Manager with + and Save controls and an empty rules area. A separate Windows release-DLL test saved a compound rule and loaded it in a fresh process. [Original dialog](../gui-original-advanced-warnings-route/recovered/client-opened.png) · [Saved rule](../warnings-persistence-evidence/warnings.xml) · [Fresh-process result](../warnings-persistence-evidence/load.txt)
- **Fault.** In the release-library comparison fixture, a NaN input produced false for equality and true for inequality at the same threshold. The earlier disconnected Ctrl+F route exposed the manager’s controls in the window tree but retained a black dialog image. [Numeric results](../coverage/golden/warnings-threshold.csv) · [Earlier GUI capture](../gui-original-warnings-help/README.md)
- **Confirmation.** The original Advanced-route screenshot, root capture and X window tree show the manager was readable. The persisted rule’s fresh-process evaluation used synthetic fields. Neither record demonstrates a user-edited rule surviving a stock application restart or producing speech. [Matching views and window ownership](../gui-original-advanced-warnings-route/verify.py) · [Independent window tree](../gui-original-advanced-warnings-route/recovered/windows-opened.txt)
- **Open.** The audited `custom-warnings` row listed no GUI claim. The Advanced capture supplies the missing link for opening and viewing the manager. Editing, saving, restarting, triggering and hearing that rule in the stock GUI remain unresolved.

Per the [feature plan](../feature-plan.md), T13 covers physical peripheral evidence. Physical serial-link behavior, actual accelerometer orientation and calibration, and sensor accuracy remain outside these local results.

Run `python -B copter-operator-workflow-audit/verify.py` from the repository root to check the mapping against the eleven scope rows, resolve the references, and compare recorded outcomes with their controls. All evidence here predates the audit. No new vehicle session was used.
