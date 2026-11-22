# Review of the 25 targets open at 20de60a8

The baseline contained 429 of 454 rows at their recorded evidence target. This review follows the same 25 row IDs. The [current gap register](gaps.md) follows later changes to the matrix. The [coverage rubric](README.md) defines the minimum evidence for each row.

Eight of the baseline gaps qualified at `b1748ba0`. Later observations from `d1a7cd7f` qualify three additional output workflows. Eleven of the original 25 now meet their criterion and 14 remain open. Connected observations in this review used the existing disarmed multicopter. The secondary-vehicle findings come from completed archives.

## Multicopter workflows

| Row | Criterion | Finding | Evidence and outstanding observation |
| --- | --- | --- | --- |
| `ledger:copter-zigzag-auto-flight` | L3+fault | Met | The ordinary recording completes three lines. The separate sensor-loss case records an active segment, an estimator warning, LAND and disarm. The fault notes and track share one observer. [Evidence](../copter-archived-protective-responses/README.md) |
| `ledger:copter-fence-backup-recovery` | L3+fault | Met | The archived recovery case includes an intentional sensor interruption and vehicle-reported protective modes. Several safety functions were active. The archive supports the combined response. [Evidence](../copter-archived-protective-responses/README.md) |
| `ledger:copter-fence-giveup-distance` | L3+fault | Met | Sensor loss and recovery were observed within this case. The final protective mode has more than one possible cause. Controller attribution remains open. [Evidence](../copter-archived-protective-responses/README.md) |
| `ledger:copter-fly-each-frame` | L3+fault | Open | The upstream FlyEachFrame case records named flights and explicit skips. A deliberate fault within that upstream case, or evidence tying a retained fault to that case, is still needed. Independent frame trials have their own row. [Evidence](../copter-frame-evidence-audit/README.md) |
| `ledger:copter-frame-variants-flown-logged` | L3+fault | Met | Completed named-frame trials retain deliberate in-flight simulated faults, vehicle responses and onboard logs. The evidence applies to the sampled frames. [Evidence](../archived-frame-and-vehicle-fault-review/README.md) |

## Stock pages

| Row | Criterion | Finding | Evidence and outstanding observation |
| --- | --- | --- | --- |
| `mp-page:ConfigFrameType` | L3+gui | Open | The pinned build opens the modern frame selector. The missing stock SETUP capture must identify the legacy ConfigFrameType on a connected pre-3.5 Copter. [Evidence](../copter-legacy-profile-applicability/README.md) |
| `mp-page:ConfigHWCompass` | L3+gui | Open | The current cache selects ConfigHWCompass2. The legacy page still needs a stock capture with an open connection and a complete cache lacking COMPASS_PRIO1_ID. [Evidence](../copter-legacy-profile-applicability/README.md) |
| `mp-page:ConfigOSD` | L3+gui | Open | The CONFIG Onboard OSD editor needs a stock non-Mono session with its OSD display enabled and an OSD parameter in the complete cache. Native Windows remains deferred by the owner. [Evidence](../gui-original-copter-osd/README.md) |
| `mp-page:ConfigTradHeli4` | L3+gui | Open | The multicopter identifies as a quadrotor. The missing stock SETUP capture requires a helicopter identity, complete parameters and the helicopter page selected. [Evidence](../copter-page-applicability-audit/README.md) |
| `mp-page:ConfigAntennaTracker` | L3+gui | Open | A stock capture must show the firmware-gated tracker configuration page. The optional tracker accessory page has a different type. [Evidence](../copter-page-applicability-audit/README.md) |
| `mp-page:ConfigArduplane` | L3+gui | Open | The missing capture is the stock ArduPlane Basic Tuning page with the intended vehicle and a complete parameter cache. [Evidence](../copter-page-applicability-audit/README.md) |
| `mp-page:ConfigArdurover` | L3+gui | Open | The missing capture is the stock ArduRover Basic Tuning page with the intended vehicle and a complete parameter cache. [Evidence](../copter-page-applicability-audit/README.md) |
| `mp-page:ConfigAteryx` | L3+gui | Open | A stock CONFIG capture must identify the tuning page on an active Ateryx connection. [Evidence](../copter-page-applicability-audit/README.md) |
| `mp-page:ConfigAteryxSensors` | L3+gui | Open | A stock CONFIG capture must identify the separate Zero Sensors page on an active Ateryx connection. [Evidence](../copter-page-applicability-audit/README.md) |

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
| `ledger:heli-frame-variants-flown` | L3+fault | Open | Seven helicopter frames have ordinary flight records. The separate variant fault captures exercised the models on the ground. A deliberate fault during a named variant flight, tied to its observed result, is still missing. [Evidence](../archived-frame-and-vehicle-fault-review/README.md) |
| `ledger:heli-logged-flight` | L3+fault | Met | An archived helicopter run records an intentional fault during a logged flight and a vehicle response. This qualifies the logged-flight workflow for that simulated model. [Evidence](../archived-frame-and-vehicle-fault-review/README.md) |
| `ledger:copter-tailsitter-reboot` | L3+fault | Met | On the ArduPlane tailsitter model, the archive contains normal initialization, an adverse configuration on a separate reboot, a reported configuration error and a restored reboot. This covers startup behavior only. [Evidence](../archived-frame-and-vehicle-fault-review/README.md) |
| `ledger:plane-airframe-variants-flown` | L3+fault | Met | For standard Plane and V-tail sessions the vehicle reported airborne airspeed failure and later re-enablement. The separate sampled health field stayed true. [Evidence](../archived-frame-and-vehicle-fault-review/README.md) |
| `ledger:plane-inflight-mode-entry` | L3+fault | Met | The mode-entry survey retains requests and vehicle-reported modes while a simulated GPS input was deliberately unavailable. This covers only the recorded entries. [Evidence](../archived-frame-and-vehicle-fault-review/README.md) |
