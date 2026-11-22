# Copter scope and remaining evidence

Saved screenshots and control trees identify the intended page after all 33 named menu selections in a modified Mission Planner 1.3.83 window on Windows. The current matrix marks 33 of those 33 page types at an original-GUI target. The pinned ArduCopter directory contributes 28 mode source files. 28 meet the matrix’s execution target. A mode request refused by the simulator can qualify as execution evidence. Successful entry and behavior require separate observations. [Coverage definitions](README.md) · [Matrix](matrix.csv)

## Application windows by runtime

The matrix’s original-GUI target accepts a recorded window of the unmodified release. The table lists the runtime identified by each original-GUI claim. A Linux/Mono observation establishes behavior on that runtime; native Windows requires its own capture. The Windows menu sweep used a modified copy. A harness exercising the release’s original WinForms controls provides component evidence. A page can have evidence of more than one kind. [Current claims](claims.csv)

| Original application runtime | Matrix rows with an explicit claim |
| --- | --- |
| Linux/Mono | `ledger:connection-telemetry`, `ledger:custom-warnings`, `ledger:firmware-loading`, `ledger:flight-mode`, `ledger:live-gui-script-driven`, `ledger:logs`, `ledger:mission-file`, `ledger:mission-transfer`, `ledger:motor-test-page-frames`, `ledger:motor-test-page-layout`, `ledger:parameters-calibration`, `ledger:photo-geotagging`, `ledger:plugins-scripts`, `ledger:screen-catalogue`, `ledger:setup-page-action-flightmodes`, `ledger:setup-page-frame-class`, `ledger:setup-page-state-copter`, `ledger:simulation-variants`, `mp-module:Antenna`, `mp-module:Controls`, `mp-module:FlightData`, `mp-module:FlightPlanner`, `mp-module:GeoRef`, `mp-module:Grid`, `mp-module:Help`, `mp-module:InitialSetup`, `mp-module:Joystick`, `mp-module:Log`, `mp-module:MagCalib`, `mp-module:MainV2`, `mp-module:NoFly`, `mp-module:Plugin`, `mp-module:Plugins`, `mp-module:Radio`, `mp-module:SITL`, `mp-module:Scripts`, `mp-module:SoftwareConfig`, `mp-module:Swarm`, `mp-module:Utilities`, `mp-module:Warnings`, `mp-page:Antenna.TrackerUI`, `mp-page:ConfigAC_Fence`, `mp-page:ConfigADSB`, `mp-page:ConfigAccelerometerCalibration`, `mp-page:ConfigAdvanced`, `mp-page:ConfigArducopter`, `mp-page:ConfigBatteryMonitoring`, `mp-page:ConfigBatteryMonitoring2`, `mp-page:ConfigCompassMot`, `mp-page:ConfigCubeID`, `mp-page:ConfigDroneCAN`, `mp-page:ConfigESCCalibration`, `mp-page:ConfigFFT`, `mp-page:ConfigFailSafe`, `mp-page:ConfigFirmware`, `mp-page:ConfigFirmwareDisabled`, `mp-page:ConfigFirmwareManifest`, `mp-page:ConfigFlightModes`, `mp-page:ConfigFrameClassType`, `mp-page:ConfigFriendlyParams`, `mp-page:ConfigFriendlyParamsAdv`, `mp-page:ConfigGPSOrder`, `mp-page:ConfigHWAirspeed`, `mp-page:ConfigHWBT`, `mp-page:ConfigHWCompass2`, `mp-page:ConfigHWESP8266`, `mp-page:ConfigHWIDs`, `mp-page:ConfigHWOSD`, `mp-page:ConfigHWOptFlow`, `mp-page:ConfigHWPX4Flow`, `mp-page:ConfigHWParachute`, `mp-page:ConfigHWRangeFinder`, `mp-page:ConfigInitialParams`, `mp-page:ConfigMandatory`, `mp-page:ConfigMotorTest`, `mp-page:ConfigMount`, `mp-page:ConfigOptional`, `mp-page:ConfigParamLoading`, `mp-page:ConfigPlanner`, `mp-page:ConfigREPL`, `mp-page:ConfigRadioInput`, `mp-page:ConfigRadioOutput`, `mp-page:ConfigRawParams`, `mp-page:ConfigSecureAP`, `mp-page:ConfigSerial`, `mp-page:ConfigSerialInjectGPS`, `mp-page:ConfigSimplePids`, `mp-page:ConfigTerminal`, `mp-page:ConfigUserDefined`, `mp-page:Joystick.JoystickSetup`, `mp-page:MavFTPUI`, `mp-page:Sikradio` |
| Windows | None recorded |

## Display and workflow evidence

1. Capture the original release on native Windows when an isolated Windows guest is available. The [host inspection](../native-windows-gui-feasibility/README.md) records the current account's visibility and the disabled Windows Sandbox feature. The Linux/Mono captures document connected Copter DATA, SETUP and CONFIG, including the [parameter list and its tree selection](../Copter-Original-Parameter-Views-Trace.md).
2. The [first-paint comparison](../copter-adsb-first-paint/README.md) identifies the selected navigation button paint and sampled pane contents. In the earlier timed run, the [stock ADS-B page](../gui-original-copter-adsb-thread-samples/long-window/screen-adsb-90.png) rendered by the 90-second capture after selection. Both the 15- and 45-second captures were blank. [Timed observation](../gui-original-copter-adsb-thread-samples/long-window/README.md). Earlier [short captures](../gui-original-copter-adsb-display/README.md) and the [pop-out test](../gui-original-copter-adsb-drawables/README.md) explain why a window tree alone was insufficient. The [component comparison](../copter-adsb-mono-page-paint/README.md) records the distinct standalone behavior. The [heading pixel comparison](../copter-adsb-rendered-headings/README.md) found that both parameter headings remained blank after the descriptions appeared on Linux/Mono. The exact delay on native Windows, live traffic and control writes have separate evidence requirements.
3. Use the workflow table to distinguish page display from completed operations. The [Flight Modes save and restore](../gui-original-mono-flight-modes-save-restore-20261122/README.md) and the [raw-grid LED edit](../gui-original-copter-led-readback/README.md) both include independent simulator readback and a reopened page. The disconnected PLAN import/export establishes local file handling. A [connected PLAN download](../gui-original-copter-plan-download/README.md) matched two records returned to an independent client. The [ordinary PLAN Write](../gui-original-copter-plan-upload-readback/README.md) received an accepted acknowledgement. A separate client read back home and the waypoint with every returned field unchanged.
4. The [page-applicability audit](../copter-page-applicability-audit/README.md) traces 13 release registrations for the 12 stock page targets that were open at commit `67aebd36`. It identifies which pages depend on the connected profile, operating system, firmware, airframe or parameter schema. Stock [Script REPL](../gui-original-copter-script-repl-display/README.md) and [both friendly parameter pages](../gui-original-copter-custom-friendly-pages/README.md) have since rendered on a disarmed Copter. The [two friendly parameter pages](../gui-original-copter-friendly-params/README.md) were absent from the default Copter profile. The [Onboard OSD editor](../gui-original-copter-osd/README.md) has a compiled Mono gate separate from the SETUP hardware OSD page. The [Loading page](../gui-original-copter-param-loading/README.md) appeared while Mission Planner had received 12 of 1,431 parameters. In a [separate Retry Now run](../gui-original-copter-param-retry/README.md), a foreground request followed the click and SETUP reopened automatically at 1,431 of 1,431. Both [disconnected firmware pages](../gui-original-firmware-page-faces/README.md) displayed without a device. In the [disconnected Advanced menu](../copter-advanced-menu-registration/README.md), the [initial Terminal page](../gui-original-offline-terminal-page/README.md) rendered before a port was opened. Script REPL required an open stream. Prioritize quadcopter pages before helicopter-only pages.

## Remaining evidence by vehicle and environment

The [matrix](matrix.csv) has 27 open targets across all vehicles. The groups below retain each row's original target. The connected display checks use the existing disarmed multicopter build.

- **Helicopter page (1)**. `mp-page:ConfigTradHeli4`. The menu needs a helicopter identity and a complete parameter cache.
- **Legacy Copter pages (2)**. `mp-page:ConfigFrameType`, `mp-page:ConfigHWCompass`. Frame Type needs connected Copter below 3.5. Legacy Compass needs a complete cache without COMPASS_PRIO1_ID. The archived 491-key profile plays back with the transport closed.
- **Other firmware pages (5)**. `mp-page:ConfigAntennaTracker`, `mp-page:ConfigArduplane`, `mp-page:ConfigArdurover`, `mp-page:ConfigAteryx`, `mp-page:ConfigAteryxSensors`. The stock menu checks the Tracker, Plane, Rover or Ateryx firmware identity.
- **Onboard OSD page (1)**. `mp-page:ConfigOSD`. Registration needs a non-Mono runtime, an open connection, a complete cache containing OSD parameters, and the OSD display setting.
- **Shared Mission Planner modules (4)**. `mp-module:Drivers`, `mp-module:LogAnalyzer`, `mp-module:SikRadio`, `mp-module:Updater`.
  - Drivers. The Tools entry starts driver cleanup. The inspected installer tables show no driver-specific confirmation. [Installer audit](../copter-driver-entry-attribution/README.md)
  - LogAnalyzer. The release defines a report form. The portable archive omits its runner. The [official external runner and release reader](../copter-official-log-analyzer/README.md) were exercised separately. [Report entry and error](../copter-offline-full-log-analyzer/README.md)
  - SikRadio. The embedded radio page rendered. Both release packages lack the standalone form assembly. [Distribution audit](../copter-sikradio-distribution-audit/README.md)
  - Updater. The helper is a console executable. All 33 window samples were empty. Mission Planner owns the host progress window. [Process observations](../copter-offline-updater-display/README.md)
- **Multicopter workflows (6)**. `ledger:copter-fence-backup-recovery`, `ledger:copter-fence-giveup-distance`, `ledger:copter-fly-each-frame`, `ledger:copter-frame-motor-sweep`, `ledger:copter-frame-variants-flown-logged`, `ledger:copter-zigzag-auto-flight`.
- **Sub workflows (1)**. `ledger:sub-frame-motor-sweep`.
- **Rover workflows (1)**. `ledger:rover-frame-motor-sweep`.
- **Blimp workflows (1)**. `ledger:blimp-frame-outputs`.
- **Plane and QuadPlane workflows (3)**. `ledger:copter-tailsitter-reboot`, `ledger:plane-airframe-variants-flown`, `ledger:plane-inflight-mode-entry`.
- **Helicopter workflows (2)**. `ledger:heli-frame-variants-flown`, `ledger:heli-logged-flight`.

Page conditions come from the [release registration audit](../copter-page-applicability-audit/README.md) and the [legacy profile comparison](../copter-legacy-profile-applicability/README.md). The [tailsitter collector](../research-tools/sitl-plane-variants.py) ran ArduPlane for the reboot study despite its Copter ledger prefix.

## Setup and configuration pages

Each source link identifies an explicit registration. Each menu link opens its saved screenshot. The review checked visible controls inside the page pane, excluding the navigation bar. All but HW ID had identifying control text. Its screenshot shows a device table with BARO1_DEVID 65540 and BARO2_DEVID 65796. CAN GPS Order showed a title and hint. FailSafe showed its controls after a warning dialog was dismissed. The two battery pages showed different controls. This establishes the page face in each capture; loading data and changing settings require their own evidence. [Per-page review and capture hashes](copter-menu-capture-review.csv) The component column records a separate harness run on Copter SITL. The harness can construct a type which the menu gates out. An enabled root control can still contain disabled children. The final column gives the current matrix level and original-GUI target status for the page across all research.
[Window capture](../sitl-evidence/live-gui-pages/pages-summary.csv) · [Component activation](../sitl-evidence/page-state/page-state.csv) · [Harness exception follow-up](../sitl-evidence/page-state-exceptions/page-state.csv)

| Page | Source registration | Quad scope or modified Windows capture | SITL component harness | Matrix GUI evidence | Level / matrix target |
| --- | --- | --- | --- | --- | --- |
| Antenna.TrackerUI | [InitialSetup L333](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L333) | [Antenna Tracker](../sitl-evidence/live-gui-pages/033-Antenna-Tracker.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigAC_Fence | [SoftwareConfig L156](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L156) | Conditional or shared registration | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigADSB | [InitialSetup L263](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L263) | [ADSB](../sitl-evidence/live-gui-pages/013-ADSB.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigAccelerometerCalibration | [InitialSetup L196](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L196) | [Accel Calibration](../sitl-evidence/live-gui-pages/003-Accel-Calibration.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigAdvanced | [InitialSetup L342](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L342) | Conditional or shared registration | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigAntennaTracker | [InitialSetup L313](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L313), [SoftwareConfig L193](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L193) | Other firmware gate | Disabled | Modified copy | L3 / L3+gui open |
| ConfigArducopter | [SoftwareConfig L169](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L169), [SoftwareConfig L182](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L182) | Conditional or shared registration | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigArduplane | [SoftwareConfig L177](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L177) | Other firmware gate | Disabled | Modified copy | L3 / L3+gui open |
| ConfigArdurover | [SoftwareConfig L188](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L188) | Other firmware gate | Disabled | Modified copy | L3 / L3+gui open |
| ConfigAteryx | [SoftwareConfig L237](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L237) | Other firmware gate | Disabled | Modified copy | L3 / L3+gui open |
| ConfigAteryxSensors | [SoftwareConfig L236](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L236) | Other firmware gate | Disabled | Modified copy | L3 / L3+gui open |
| ConfigBatteryMonitoring | [InitialSetup L270](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L270) | [Battery Monitor](../sitl-evidence/live-gui-pages/018-Battery-Monitor.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigBatteryMonitoring2 | [InitialSetup L271](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L271) | [Battery Monitor 2](../sitl-evidence/live-gui-pages/019-Battery-Monitor-2.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigCompassMot | [InitialSetup L285](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L285) | [Compass-Motor Calibration](../sitl-evidence/live-gui-pages/022-Compass-Motor-Calibration.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigCubeID | [InitialSetup L254](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L254) | [CubeID Update](../sitl-evidence/live-gui-pages/015-CubeID-Update.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigDroneCAN | [InitialSetup L276](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L276) | [DroneCAN-UAVCAN](../sitl-evidence/live-gui-pages/020-DroneCAN-UAVCAN.jpg) | No run in this capture | Original, Linux/Mono | L3 / L3+gui met |
| ConfigESCCalibration | [InitialSetup L224](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L224) | [ESC Calibration](../sitl-evidence/live-gui-pages/008-ESC-Calibration.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigFFT | [InitialSetup L337](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L337) | [FFT Setup](../sitl-evidence/live-gui-pages/034-FFT-Setup.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigFailSafe | [InitialSetup L232](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L232) | [FailSafe](../sitl-evidence/live-gui-pages/010-FailSafe.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigFirmware | [InitialSetup L173](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L173) | [Disconnected Install Firmware Legacy entry](../gui-original-copter-firmware-menu/README.md) | No run in this capture | Original, Linux/Mono | L3 / L3+gui met |
| ConfigFirmwareDisabled | [InitialSetup L169](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L169) | [Connected firmware disconnect notice](../gui-original-copter-firmware-menu/firmware.png) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigFirmwareManifest | [InitialSetup L171](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L171) | [Disconnected Install Firmware entry](../gui-original-copter-firmware-menu/README.md) | No run in this capture | Original, Linux/Mono | L3 / L3+gui met |
| ConfigFlightModes | [InitialSetup L228](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L228), [SoftwareConfig L235](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L235) | [Flight Modes](../sitl-evidence/live-gui-pages/009-Flight-Modes.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigFrameClassType | [InitialSetup L189](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L189) | [Frame Type](../sitl-evidence/live-gui-pages/002-Frame-Type.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigFrameType | [InitialSetup L188](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L188) | [Legacy selector, Copter below 3.5](../gui-original-copter-frame-calibration/README.md) | Disabled | Modified copy | L3 / L3+gui open |
| ConfigFriendlyParams | [SoftwareConfig L198](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L198) | Conditional or shared registration | No run in this capture | Original, Linux/Mono | L3 / L3+gui met |
| ConfigFriendlyParamsAdv | [SoftwareConfig L203](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L203) | Conditional or shared registration | No run in this capture | Original, Linux/Mono | L3 / L3+gui met |
| ConfigGPSOrder | [InitialSetup L266](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L266) | [CAN GPS Order](../sitl-evidence/live-gui-pages/017-CAN-GPS-Order.jpg) | exception | Original, Linux/Mono | L3 / L3+gui met |
| ConfigHWAirspeed | [InitialSetup L293](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L293) | [Airspeed](../sitl-evidence/live-gui-pages/024-Airspeed.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigHWBT | [InitialSetup L321](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L321) | [Bluetooth Setup](../sitl-evidence/live-gui-pages/030-Bluetooth-Setup.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigHWCompass | [InitialSetup L206](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L206) | Alternate compass parameter set | Enabled | Modified copy | L3 / L3+gui open |
| ConfigHWCompass2 | [InitialSetup L203](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L203) | [Compass](../sitl-evidence/live-gui-pages/004-Compass.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigHWESP8266 | [InitialSetup L329](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L329) | [ESP8266 Setup](../sitl-evidence/live-gui-pages/032-ESP8266-Setup.jpg) | Disabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigHWIDs | [InitialSetup L241](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L241) | [HW ID](../sitl-evidence/live-gui-pages/012-HW-ID.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigHWOSD | [InitialSetup L305](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L305) | [OSD](../sitl-evidence/live-gui-pages/027-OSD.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigHWOptFlow | [InitialSetup L301](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L301) | [Optical Flow](../sitl-evidence/live-gui-pages/026-Optical-Flow.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigHWPX4Flow | [InitialSetup L297](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L297) | [PX4Flow](../sitl-evidence/live-gui-pages/025-PX4Flow.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigHWParachute | [InitialSetup L325](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L325) | [Parachute](../sitl-evidence/live-gui-pages/031-Parachute.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigHWRangeFinder | [InitialSetup L289](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L289) | [Range Finder](../sitl-evidence/live-gui-pages/023-Range-Finder.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigInitialParams | [InitialSetup L237](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L237) | [Initial Tune Parameters](../sitl-evidence/live-gui-pages/011-Initial-Tune-Parameters.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigMandatory | [InitialSetup L182](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L182) | Conditional or shared registration | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigMotorTest | [InitialSetup L317](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L317) | [Motor Test](../sitl-evidence/live-gui-pages/029-Motor-Test.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigMount | [InitialSetup L309](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L309) | [Camera Gimbal](../sitl-evidence/live-gui-pages/028-Camera-Gimbal.jpg) | Disabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigOSD | [SoftwareConfig L208](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L208) | Non-Mono Onboard OSD editor with connected OSD parameters | Enabled | Modified copy | L3 / L3+gui open |
| ConfigOptional | [InitialSetup L243](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L243) | Conditional or shared registration | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigParamLoading | [InitialSetup L162](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L162), [SoftwareConfig L243](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L243), [SoftwareConfig L245](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L245) | Parameter download in progress | No run in this capture | Original, Linux/Mono | L3 / L3+gui met |
| ConfigPlanner | [SoftwareConfig L250](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L250), [SoftwareConfig L257](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L257) | Conditional or shared registration | exception | Original, Linux/Mono | L3 / L3+gui met |
| ConfigREPL | [InitialSetup L351](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L351) | Conditional or shared registration | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigRadioInput | [InitialSetup L211](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L211) | [Radio Calibration](../sitl-evidence/live-gui-pages/005-Radio-Calibration.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigRadioOutput | [InitialSetup L215](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L215) | [Servo Output](../sitl-evidence/live-gui-pages/006-Servo-Output.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigRawParams | [SoftwareConfig L229](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L229) | Conditional or shared registration | timeout | Original, Linux/Mono | L3 / L3+gui met |
| ConfigSecureAP | [InitialSetup L178](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L178) | Disconnected setup | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| ConfigSerial | [InitialSetup L220](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L220) | [Serial Ports](../sitl-evidence/live-gui-pages/007-Serial-Ports.jpg) | exception | Original, Linux/Mono | L3 / L3+gui met |
| ConfigSerialInjectGPS | [InitialSetup L251](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L251) | [RTK-GPS Inject](../sitl-evidence/live-gui-pages/014-RTK-GPS-Inject.jpg) | exception | Original, Linux/Mono | L3 / L3+gui met |
| ConfigSimplePids | [SoftwareConfig L164](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L164) | Conditional or shared registration | exception | Original, Linux/Mono | L3 / L3+gui met |
| ConfigTerminal | [InitialSetup L346](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L346) | Conditional or shared registration | No run in this capture | Original, Linux/Mono | L3 / L3+gui met |
| ConfigTradHeli4 | [InitialSetup L187](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L187) | Helicopter only | Enabled | Modified copy | L3 / L3+gui open |
| ConfigUserDefined | [SoftwareConfig L221](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L221) | Conditional or shared registration | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| Joystick.JoystickSetup | [InitialSetup L280](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L280) | [Joystick](../sitl-evidence/live-gui-pages/021-Joystick.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| MavFTPUI | [SoftwareConfig L215](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L215) | Conditional or shared registration | Enabled | Original, Linux/Mono | L3 / L3+gui met |
| Sikradio | [InitialSetup L259](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L259) | [Sik Radio](../sitl-evidence/live-gui-pages/016-Sik-Radio.jpg) | Enabled | Original, Linux/Mono | L3 / L3+gui met |

The two compass registrations depend on the presence of `COMPASS_PRIO1_ID`. The saved Copter parameter list contains it. Frame Type showed a frame-class selector. Antenna Tracker in this menu is the optional tracker UI; the firmware-gated tracker configuration page is a different type. The menu run covered the Mandatory and Optional groups. Advanced, disconnected and software-configuration pages require separate observations. Plugin-added pages are outside the explicit registration inventory. [Copter parameters](../sitl-evidence/setup-page-disabled-reasons/copter-all-parameters.csv)

## Copter mode numbers observed in the simulator

The table follows the firmware enum, including AUTO_RTL, which reports an AUTO landing sequence. The ground sweep requested modes while disarmed. A matching vehicle heartbeat establishes an active state. STABILIZE was already active at the start. A refusal below required both a rejected request and a different reported state. [Firmware enum](../ardupilot-source/ardupilot-master/ArduCopter/mode.h) · [Ground sweep](../sitl-evidence/mode-sweep/mode-sweep.csv)

The focused column uses selected airborne quad, helicopter and ground-recheck captures. A dash means that this selection supplies no further result for that mode. [Airborne quad sweep](../sitl-evidence/copter-air-modes/copter-air-modes.csv) · [Instrumented quad](../sitl-evidence/copter-untested-modes/modes-results.json) · [Turtle recheck](../sitl-evidence/copter-turtle-entry-recheck/turtle-entry.csv) · [Helicopter baseline](../sitl-evidence/heli-flight/heli-results.json) · [Configured helicopter](../sitl-evidence/heli-autorotate/heli-results.json)

The suite column gives the first matching line in each decompressed transcript. Both upstream test helpers that print `Got mode` check the vehicle-reported mode first. Those lines prove the mode was reported during the test; some tests request a mode that is already active. The line by itself gives no airborne or armed-state guarantee. [C Copter.log.gz](../sitl-evidence/autotest/Copter.log.gz) · [R Copter-rerun1.log.gz](../sitl-evidence/autotest/Copter-rerun1.log.gz) · [H Helicopter-rerun2.log.gz](../sitl-evidence/autotest-helicopter/Helicopter-rerun2.log.gz) · [Upstream heartbeat checks](../ardupilot-source/ardupilot-master/Tools/autotest/vehicle_test_suite.py)

| ID | Mode | Disarmed quad sweep | Focused captures | Suite lines |
| ---: | --- | --- | --- | --- |
| 0 | STABILIZE | Already active | heli baseline entered from AUTO | C 514, R 360, H 129 |
| 1 | ACRO | Reported active | quad entered from AUTO, heli baseline entered from AUTO | C 1641, H 1056 |
| 2 | ALT_HOLD | Reported active | quad airborne, heli baseline entered from AUTO | C 1661, R 649, H 1076 |
| 3 | AUTO | Reported active | — | C 1681, R 6316, H 1096 |
| 4 | GUIDED | Reported active | — | C 1698, R 399, H 1112 |
| 5 | LOITER | Reported active | quad airborne, heli baseline entered from AUTO | C 1772, R 888, H 1186 |
| 6 | RTL | Reported active | — | C 1840, R 1625, H 1253 |
| 7 | CIRCLE | Reported active | quad airborne | C 1851, R 24734, H 1264 |
| 9 | LAND | Reported active | — | C 1865, R 484, H 1278 |
| 11 | DRIFT | Reported active | quad airborne, quad entered from AUTO | C 1884, H 1297 |
| 13 | SPORT | Reported active | quad airborne, quad entered from AUTO | — |
| 14 | FLIP | Refused | — | R 27441 |
| 15 | AUTOTUNE | Refused | — | R 9607, H 14319 |
| 16 | POSHOLD | Reported active | quad airborne | C 2079, R 162355, H 1491 |
| 17 | BRAKE | Reported active | quad airborne | C 2148, R 16663, H 1559 |
| 18 | THROW | Reported active | — | C 2164, R 229391 |
| 19 | AVOID_ADSB | Reported active | — | C 2232, H 1573 |
| 20 | GUIDED_NOGPS | Reported active | quad entered from AUTO | C 2243, H 1584 |
| 21 | SMART_RTL | Reported active | quad airborne | C 2263, R 20178, H 1604 |
| 22 | FLOWHOLD | Refused | — | C 86398 |
| 23 | FOLLOW | Refused | — | C 2286, H 1627 |
| 24 | ZIGZAG | Reported active | — | C 185868 |
| 25 | SYSTEMID | Refused | quad entered from STABILIZE | — |
| 26 | AUTOROTATE | Refused | heli baseline refused, heli configured entered from AUTO | H 7432 |
| 27 | AUTO_RTL | Refused | — | R 7982 |
| 28 | TURTLE | Refused | quad refused, quad ground recheck active | — |

Of 26 pinned enum values, 26 were reported active in at least one of these simulator contexts. This count includes helicopter mode 26 and the reported AUTO_RTL state. Individual refusals still stand for their own configurations. Successful mode reporting alone establishes neither a completed maneuver nor the behavior of a physical aircraft.

The helicopter suite explicitly records `Got mode AUTOROTATE` at decompressed line 7432. The same passage records the numeric request for 26, the entry phase and the subsequent glide phase. The separate baseline helicopter capture shows an in-air refusal; the configured helicopter capture shows an armed transition from AUTO. These are distinct runs. A manual rotor-interlock event or a passing pre-arm test alone cannot establish a transition into mode 26.

## Modules and workflows

These modules own the principal Copter operator tasks. The remaining modules in the repository inventory span shared services, optional features and other workflows. This selection does not establish their vehicle applicability.

| Operator task | Owning module | Matrix level | GUI evidence | Target |
| --- | --- | --- | --- | --- |
| Connection and top-level navigation | [MainV2](../mission-planner-1.3.83-source/MainV2.cs) | L3 | Original, Linux/Mono | L3+gui met |
| Hardware setup page registration | [InitialSetup](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs) | L3 | Original, Linux/Mono | L3+gui met |
| Software configuration page registration | [SoftwareConfig](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs) | L3 | Original, Linux/Mono | L3+gui met |
| HUD and telemetry | [FlightData](../mission-planner-1.3.83-source/GCSViews/FlightData.cs) | L3 | Original, Linux/Mono | L3+gui met |
| Mission read and write | [FlightPlanner](../mission-planner-1.3.83-source/GCSViews/FlightPlanner.cs) | L3 | Original, Linux/Mono | L3+gui met |
| Offline log browsing | [Log](../mission-planner-1.3.83-source/Log) | L3 | Original, Linux/Mono | L3+gui met |
| Telemetry warning rules | [Warnings](../mission-planner-1.3.83-source/Warnings) | L3 | Original, Linux/Mono | L3+gui met |

The workflow rows below use the ledger’s own targets, typically executed behavior with a fault case. A met workflow target can coexist with an open original-GUI target for the owning module.

| Operator workflow | Ledger row | Fault case recorded | GUI evidence | Ledger target |
| --- | --- | --- | --- | --- |
| Connect and display telemetry | [connection-telemetry](../Connection-Telemetry-Trace.md) | yes | Original, Linux/Mono | L3+fault met |
| Read and write a mission | [mission-transfer](../Mission-Transfer-Trace.md) | yes | Original, Linux/Mono | L3+fault met |
| Pause and resume a mission | [mission-pause-restart](../Mission-Execution-Trace.md) | yes | No GUI claim | L3+fault met |
| Read and restore parameters | [parameters-calibration](../Parameter-Workflow-Trace.md) | yes | Original, Linux/Mono | L3+fault met |
| Calibrate simulated accelerometers | [accelerometer-calibration](../Accelerometer-Calibration-Trace.md) | yes | No GUI claim | L3+fault met |
| Request and observe a mode change | [flight-mode](../Flight-Mode-Workflow-Trace.md) | yes | Original, Linux/Mono | L3+fault met |
| Save six switch assignments | [setup-page-action-flightmodes](../Setup-Page-Actions-Trace.md) | yes | Original, Linux/Mono | L3+fault met |
| Read and write a fence | [fence-workflow](../Fence-Workflow-Trace.md) | yes | No GUI claim | L3+fault met |
| Interpret vehicle state and failsafes | [vehicle-internals](../Vehicle-Mode-Failsafe-Trace.md) | yes | No GUI claim | L3+fault met |
| Retrieve and review flight logs | [logs](../Log-Workflow-Trace.md) | yes | Original, Linux/Mono | L3+fault met |
| Configure ground-station warnings | [custom-warnings](../Warnings-Engine-Trace.md) | yes | Original, Linux/Mono | L3+fault met |

The [eleven-workflow audit](../copter-operator-workflow-audit/README.md) links each operator action to its comparison and remaining work. The [mode evidence table](../copter-mode-evidence-audit/mode-audit.csv) distinguishes scenario outcomes, short measured windows and entry or execution. The [frame audit](../copter-frame-evidence-audit/README.md) identifies the 38 simulator frame names with matched flights and the six without one. Frame-specific and firmware evidence also lives in the [Copter frame trace](../Copter-Frame-Types-Trace.md) and [aerial execution trace](../ArduPilot-Aerial-Library-Execution-Trace.md). The mode-file count includes helicopter implementations and custom-mode support. It counts source files once and does not measure branch coverage, flight quality or aircraft behavior.

Regenerate from the repository root with `python research-tools/build-copter-scope.py` after rebuilding the coverage matrix. Use `--check` to compare the checked-in report with current inputs.
