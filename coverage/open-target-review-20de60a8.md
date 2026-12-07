# Review of the 25 targets open at 20de60a8

The baseline contained 429 of 454 rows at their recorded evidence target. This review follows the same 25 row IDs. The [current gap register](gaps.md) follows later changes to the matrix. The [coverage rubric](README.md) defines the minimum evidence for each row.

Eight of the baseline gaps qualified at `b1748ba0`, three output workflows at `d1a7cd7f` and two frame workflows after the archives in `79c761ff` were reviewed. Later page verdicts below use saved stock application screens, release comparisons and connection records. Each page identifies its data source.

At `f57937b5`, 14 row IDs were open. At `e888251d`, the two flight workflows met their criteria and nine pages and three modules remained open. The table verdicts below are checked against the [current matrix](matrix.csv) on each full verification run.

The archived profile sessions displayed the two legacy Copter SETUP pages and both Ateryx CONFIG pages. A separate archived Plane session displayed Basic Tuning. These observations establish what the release rendered with each connection. The legacy Copter and Ateryx captures used scripted peers.

## Multicopter workflows

| Row | Criterion | Finding | Evidence and outstanding observation |
| --- | --- | --- | --- |
| `ledger:copter-zigzag-auto-flight` | L3+fault | Met | The ordinary recording completes three lines. The separate sensor-loss case records an active segment, an estimator warning, LAND and disarm. The fault notes and track share one observer. [Evidence](../copter-archived-protective-responses/README.md) |
| `ledger:copter-fence-backup-recovery` | L3+fault | Met | The archived recovery case includes an intentional sensor interruption and vehicle-reported protective modes. Several safety functions were active. The archive supports the combined response. [Evidence](../copter-archived-protective-responses/README.md) |
| `ledger:copter-fence-giveup-distance` | L3+fault | Met | Sensor loss and recovery were observed within this case. The final protective mode has more than one possible cause. Controller attribution remains open. [Evidence](../copter-archived-protective-responses/README.md) |
| `ledger:copter-fly-each-frame` | L3+fault | Met | The instrumented run exercised the named upstream test. Its 31 airborne records match the 31 flown names in the ordinary suite. The test completed its remaining steps and reported PASS. Thirteen skipped frames fall outside that result. [Transcript](../sitl-evidence/fly-each-frame-fault/autotest.log) and [offline check](verify-frame-row-reconciliation.py). |
| `ledger:copter-frame-variants-flown-logged` | L3+fault | Met | Completed named-frame trials retain deliberate in-flight simulated faults, vehicle responses and onboard logs. The evidence applies to the sampled frames. [Evidence](../archived-frame-and-vehicle-fault-review/README.md) |

## Stock pages

| Row | Criterion | Finding | Evidence and outstanding observation |
| --- | --- | --- | --- |
| `mp-page:ConfigFrameType` | L3+gui | Met | The unmodified SETUP opened ConfigFrameType on a scripted connection using the archived 491-parameter Copter 3.4-dev profile. Frame Type shows the legacy frame diagrams and Default Settings. [Screen](../gui-original-scripted-ConfigFrameType/session/frame-type.png) and [offline check](verify-profile-page-displays.py). |
| `mp-page:ConfigHWCompass` | L3+gui | Met | The unmodified SETUP opened ConfigHWCompass on a scripted connection using the archived 491-parameter Copter 3.4-dev profile. Compass shows General Compass Settings and three numbered compass groups. [Screen](../gui-original-scripted-ConfigFrameType/session/compass.png) and [offline check](verify-profile-page-displays.py). |
| `mp-page:ConfigOSD` | L3+gui | Open | The CONFIG Onboard OSD editor needs a connected stock non-Mono session with its OSD display enabled and an OSD parameter in the complete cache. Native Windows remains deferred by the owner. [Evidence](../gui-original-copter-osd/README.md) |
| `mp-page:ConfigTradHeli4` | L3+gui | Open | The multicopter identifies as a quadrotor. The missing stock SETUP capture requires a helicopter heartbeat, frame display enabled, complete parameters and the helicopter page selected. [Evidence](../copter-page-applicability-audit/README.md) The [completed capture](../gui-original-heli-setup/connected/startup.png) ended at the [startup stage](../gui-original-heli-setup/connected/stages.txt). |
| `mp-page:ConfigAntennaTracker` | L3+gui | Open | A stock capture must show the ArduTracker configuration page in SETUP with tracker display enabled or in CONFIG with a complete cache. The saved Maestro accessory page is Antenna.TrackerUI. [Evidence](../copter-page-applicability-audit/README.md) The [completed capture](../gui-original-tracker-config/connected/startup.png) ended at the [startup stage](../gui-original-tracker-config/connected/stages.txt). |
| `mp-page:ConfigArduplane` | L3+gui | Met | The original CONFIG view selected Basic Tuning when it opened. The screenshot shows the Plane controls and the app log identifies ConfigArduplane after a complete 1,462-parameter read. [Screen](../gui-original-plane-basic-tuning/connected/basic-tuning.png) and [offline check](verify-plane-basic-tuning-display.py). |
| `mp-page:ConfigArdurover` | L3+gui | Open | The missing capture is the stock ArduRover Basic Tuning page with the intended vehicle and a complete parameter cache. [Evidence](../copter-page-applicability-audit/README.md) The [completed capture](../gui-original-rover-basic-tuning/connected/startup.png) ended at the [startup stage](../gui-original-rover-basic-tuning/connected/stages.txt). |
| `mp-page:ConfigAteryx` | L3+gui | Met | The stock CONFIG view displayed Ateryx Pids with its roll and pitch controls. The connection used a scripted Ateryx identity. [Screen](../gui-original-scripted-ConfigAteryx/session/pids-select.png) and [offline check](verify-profile-page-displays.py). |
| `mp-page:ConfigAteryxSensors` | L3+gui | Met | The selected Ateryx Zero Sensors page shows its HUD, Zero Attitude and Zero Pressure controls. The peer supplied the Ateryx profile. [Screen](../gui-original-scripted-ConfigAteryx/session/ateryx-sensors.png) and [offline check](verify-profile-page-displays.py). |

## Shared modules

| Row | Criterion | Finding | Evidence and outstanding observation |
| --- | --- | --- | --- |
| `mp-module:Updater` | L3+gui | Open | The release helper runs as a console process. The stock progress dialog is owned by Mission Planner. A visible result attributable to the helper itself is still missing under the recorded GUI criterion. [Evidence](../copter-offline-updater-display/README.md) |
| `mp-module:SikRadio` | L3+gui | Open | The original embedded radio page was captured. The standalone form is absent from the two inspected distributions. The missing evidence is a window attributable to that release module. [Evidence](../copter-sikradio-distribution-audit/README.md) |
| `mp-module:Drivers` | L3+gui | Open | Both shipped helpers document their help switch. Each Wine invocation exited 91 and produced a black final framebuffer. Neither run identified a helper-owned window. A visible original helper display is still missing. [x64 evidence](../copter-driver-helper-help/README.md) and [x86 evidence](../copter-driver-helper-help-x86/README.md) |

## Secondary workflows

| Row | Criterion | Finding | Evidence and outstanding observation |
| --- | --- | --- | --- |
| `ledger:rover-frame-motor-sweep` | L3+fault | Met | A separate motor-test comparison records an ordinary output response and an intentionally refused selection with neutral output. This qualifies the sampled motor-test case. [Archived comparison](../archived-surface-output-fault-review/README.md) |
| `ledger:sub-frame-motor-sweep` | L3+fault | Met | The archived comparison exercised the same motor-test entry under ordinary and deliberately unavailable conditions. The vehicle reported the refusal. The recorded configurations also distinguish the sixth output from the five that remained available. [Archived comparison](../archived-surface-output-fault-review/README.md) |
| `ledger:blimp-frame-outputs` | L3+fault | Met | A deliberate disturbance during the motor-frame mixer observation had a measured simulated response. A separate fin-frame comparison retained the reference output before and after restoration. Evidence covers the sampled conditions. [Archived comparison](../archived-surface-output-fault-review/README.md) |
| `ledger:heli-frame-variants-flown` | L3+fault | Met | The seven archived simulator runs cover the base helicopter and six named variants. Each records the event while airborne and a later disarm. For one variant the disarm appears after the last sampled CSV row. [Archive summary](../sitl-evidence/heli-variant-inflight-fault/summary.csv), [final event record](../sitl-evidence/heli-variant-inflight-fault/heli-ddvptail/events.json) and [offline check](verify-frame-row-reconciliation.py). |
| `ledger:heli-logged-flight` | L3+fault | Met | An archived helicopter run records an intentional fault during a logged flight and a vehicle response. This qualifies the logged-flight workflow for that simulated model. [Evidence](../archived-frame-and-vehicle-fault-review/README.md) |
| `ledger:copter-tailsitter-reboot` | L3+fault | Met | On the ArduPlane tailsitter model, the archive contains normal initialization, an adverse configuration on a separate reboot, a reported configuration error and a restored reboot. This covers startup behavior only. [Evidence](../archived-frame-and-vehicle-fault-review/README.md) |
| `ledger:plane-airframe-variants-flown` | L3+fault | Met | For standard Plane and V-tail sessions the vehicle reported airborne airspeed failure and later re-enablement. The separate sampled health field stayed true. [Evidence](../archived-frame-and-vehicle-fault-review/README.md) |
| `ledger:plane-inflight-mode-entry` | L3+fault | Met | The mode-entry survey retains requests and vehicle-reported modes while a simulated GPS input was deliberately unavailable. This covers only the recorded entries. [Evidence](../archived-frame-and-vehicle-fault-review/README.md) |
