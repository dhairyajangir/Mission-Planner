# Registration conditions for twelve page targets

At integration commit `67aebd36` on 22 November 2026, 49 of the 61 page rows in the matrix had reached the original-GUI target. The 33 named Copter captures are a reviewed subset of those 49. The twelve pages below remained open. Reading the portable assembly identified 13 registration sites for these twelve types. ConfigAntennaTracker has one site in SETUP and another in CONFIG. [Coverage matrix](../coverage/matrix.csv) · [Named capture roster](../coverage/copter-menu-capture-review.csv) · [Release instructions](release-il.txt)

One page, Script REPL, has a normal registration path on the pinned modern Copter with the Advanced display profile. Two friendly parameter pages require an enabling Custom layout. The Onboard OSD editor also requires a non-Mono runtime. The remaining eight rows depend on a different airframe, firmware or parameter schema. This audit used the captured ArduCopter 4.8.0-dev (15a10bb4) quadrotor, its 1,431-parameter fixture and existing component/GUI runs. [Vehicle release log](../gui-original-copter-adsb-thread-samples/long-window/release.log) · [Vehicle identity](../gui-original-copter-adsb-thread-samples/long-window/windows-adsb-90.txt) · [Parameter fixture](../sitl-evidence/setup-page-disabled-reasons/copter-all-parameters.csv) The subsequent [stock REPL capture](../gui-original-copter-script-repl-display/README.md) verifies that page on a connected, disarmed Copter. Both [friendly parameter pages](../gui-original-copter-custom-friendly-pages/README.md) also rendered after in-session Custom selection. Nine page types from this audit still lack stock display evidence.

## mp-page:ConfigTradHeli4

Different airframe. SETUP requires displayFrameType, a connected HELICOPTER heartbeat and all parameters. The captured vehicle identifies as QUADROTOR. Helicopters can still belong to the Copter family.

Missing evidence. An original SETUP capture from a helicopter identity with all parameters and frame display enabled.

[InitialSetup.cs line 89](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L89) · [InitialSetup.cs line 184](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L184) · [InitialSetup.cs line 187](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L187) · [long-window/windows-adsb-90.txt](../gui-original-copter-adsb-thread-samples/long-window/windows-adsb-90.txt) · [gui-original-copter-frame-calibration/release.log](../gui-original-copter-frame-calibration/release.log)

## mp-page:ConfigFrameType

Earlier Copter firmware. SETUP requires displayFrameType, connected ArduCopter2, all parameters and version below 3.5. The stored 4.8.0-dev run opened ConfigFrameClassType under the same Frame Type label.

Missing evidence. An original Frame Type capture naming ConfigFrameType on a connected pre-3.5 Copter.

[InitialSetup.cs line 79](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L79) · [InitialSetup.cs line 84](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L84) · [InitialSetup.cs line 188](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L188) · [InitialSetup.cs line 189](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L189) · [long-window/release.log](../gui-original-copter-adsb-thread-samples/long-window/release.log) · [gui-original-copter-frame-calibration/release.log](../gui-original-copter-frame-calibration/release.log)

## mp-page:ConfigHWCompass

Different parameter schema. With compass configuration enabled, an open link and all parameters, SETUP tests for the presence of COMPASS_PRIO1_ID. The captured cache contains it (97539), and the release opened ConfigHWCompass2. This branch has no firmware-version comparison.

Missing evidence. An original Compass capture naming ConfigHWCompass with a complete cache that lacks COMPASS_PRIO1_ID.

[InitialSetup.cs line 200](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L200) · [InitialSetup.cs line 202](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L202) · [InitialSetup.cs line 206](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L206) · [setup-page-disabled-reasons/copter-all-parameters.csv](../sitl-evidence/setup-page-disabled-reasons/copter-all-parameters.csv) · [sensors-FjBlM50a/release.log](../gui-original-copter-sensors/sensors-FjBlM50a/release.log)

## mp-page:ConfigAntennaTracker

Other firmware family. SETUP requires displayAntennaTracker and connected ArduTracker firmware. CONFIG also registers this type for an open ArduTracker with all parameters. The separately reviewed Antenna.TrackerUI page has a different registration.

Missing evidence. An original tracker-firmware session rendering ConfigAntennaTracker through either branch.

[InitialSetup.cs line 74](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L74) · [InitialSetup.cs line 311](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L311) · [InitialSetup.cs line 331](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L331) · [SoftwareConfig.cs line 148](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L148) · [SoftwareConfig.cs line 191](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L191) · [InitialSetup.cs line 313](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L313) · [SoftwareConfig.cs line 193](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L193) · [long-window/release.log](../gui-original-copter-adsb-thread-samples/long-window/release.log) · [coverage/copter-menu-capture-review.csv](../coverage/copter-menu-capture-review.csv) · [connected/faces-index.csv](../mission-planner-gui-faces/connected/faces-index.csv)

## mp-page:ConfigREPL

Reachable on modern Copter. SETUP requires isAdvancedMode, displayREPL and an open stream. The compiled Advanced preset enables both flags. The archived disconnected expanded menu showed Terminal only; the connected capture shows the collapsed Advanced group. The registration has no parameter-count or vehicle-family predicate. Activate constructs AP_REPL and subscribes to responses. Deactivate calls Stop, which attempts a scripting-stop command before cancellation even if Start was never called. This is source evidence only.

Missing evidence. A connected original Advanced > Script REPL selection with the visible initial page and its identity.

[InitialSetup.cs line 340](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L340) · [InitialSetup.cs line 349](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L349) · [InitialSetup.cs line 351](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L351) · [DisplayView.cs line 420](../mission-planner-1.3.83-source/ExtLibs/Utilities/DisplayView.cs#L420) · [ConfigREPL.cs line 28](../mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigREPL.cs#L28) · [ConfigREPL.cs line 44](../mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigREPL.cs#L44) · [AP_REPL.cs line 111](../mission-planner-1.3.83-source/ExtLibs/ArduPilot/AP_REPL.cs#L111) · [copter-advanced-menu-registration/release-il.txt](../copter-advanced-menu-registration/release-il.txt) · [recovered/windows-advanced.txt](../gui-original-advanced-warnings-route/recovered/windows-advanced.txt) · [long-window/windows-adsb-90.txt](../gui-original-copter-adsb-thread-samples/long-window/windows-adsb-90.txt)

## mp-page:ConfigArduplane

Other firmware family. CONFIG requires all parameters, an open link, ArduPlane firmware and displayBasicTuning. The connected Copter Basic Tuning menu leads to its own ConfigSimplePids registration.

Missing evidence. An original ArduPlane Basic Tuning page capture with ConfigArduplane identity.

[SoftwareConfig.cs line 148](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L148) · [SoftwareConfig.cs line 160](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L160) · [SoftwareConfig.cs line 173](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L173) · [SoftwareConfig.cs line 175](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L175) · [SoftwareConfig.cs line 177](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L177) · [long-window/release.log](../gui-original-copter-adsb-thread-samples/long-window/release.log) · [sensors-5eLzDluK/windows-config.txt](../gui-original-copter-friendly-params/sensors-5eLzDluK/windows-config.txt) · [connected-arduplane/faces-index.csv](../mission-planner-gui-faces/connected-arduplane/faces-index.csv)

## mp-page:ConfigArdurover

Other firmware family. CONFIG requires all parameters, an open link and ArduRover firmware. This branch registers its Basic Tuning page directly, with no displayBasicTuning condition.

Missing evidence. An original ArduRover Basic Tuning capture naming ConfigArdurover.

[SoftwareConfig.cs line 148](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L148) · [SoftwareConfig.cs line 186](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L186) · [SoftwareConfig.cs line 188](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L188) · [long-window/release.log](../gui-original-copter-adsb-thread-samples/long-window/release.log) · [connected-ardurover/faces-index.csv](../mission-planner-gui-faces/connected-ardurover/faces-index.csv)

## mp-page:ConfigFriendlyParams

Custom display profile. CONFIG requires all parameters, an open link and displayStandardParams. Basic and Advanced presets leave it off. Loading a saved display view at startup clears it. The released layout component enabled it after loading a valid Custom XML; the stock connected menu omitted it.

Missing evidence. A stock connected CONFIG capture of Standard Params after selecting an enabling Custom layout in the session.

[SoftwareConfig.cs line 148](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L148) · [SoftwareConfig.cs line 196](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L196) · [MainV2.cs line 900](../mission-planner-1.3.83-source/MainV2.cs#L900) · [ConfigPlanner.cs line 1028](../mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigPlanner.cs#L1028) · [SoftwareConfig.cs line 198](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L198) · [copter-friendly-custom-profile/profiles.csv](../copter-friendly-custom-profile/profiles.csv) · [sensors-5eLzDluK/windows-config.txt](../gui-original-copter-friendly-params/sensors-5eLzDluK/windows-config.txt) · [connected/faces-index.csv](../mission-planner-gui-faces/connected/faces-index.csv)

## mp-page:ConfigFriendlyParamsAdv

Custom display profile. CONFIG requires all parameters, an open link and displayAdvancedParams. The page is flagged advanced; drawing the menu also requires BackstageView.Advanced, set from isAdvancedMode. The recorded Custom XML enabled both, while the startup path clears the friendly-page flag.

Missing evidence. A stock connected CONFIG capture of Advanced Params with both flags enabled in-session.

[SoftwareConfig.cs line 148](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L148) · [SoftwareConfig.cs line 201](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L201) · [MainV2.cs line 601](../mission-planner-1.3.83-source/MainV2.cs#L601) · [MainV2.cs line 906](../mission-planner-1.3.83-source/MainV2.cs#L906) · [BackstageView.cs line 285](../mission-planner-1.3.83-source/ExtLibs/Controls/BackstageView/BackstageView.cs#L285) · [SoftwareConfig.cs line 203](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L203) · [copter-friendly-custom-profile/profiles.csv](../copter-friendly-custom-profile/profiles.csv) · [sensors-5eLzDluK/windows-config.txt](../gui-original-copter-friendly-params/sensors-5eLzDluK/windows-config.txt) · [connected/faces-index.csv](../mission-planner-gui-faces/connected/faces-index.csv)

## mp-page:ConfigOSD

Platform restriction. CONFIG requires all parameters, an open link, non-Mono runtime, displayOSD and at least one parameter starting with OSD (case insensitive). The captured cache has OSD_TYPE=0; key presence satisfies that predicate. Mono skips registration. SETUP’s visible ConfigHWOSD is a separate type.

Missing evidence. An original non-Mono CONFIG Onboard OSD capture with the display flag enabled and an OSD-prefixed cache entry.

[SoftwareConfig.cs line 148](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L148) · [SoftwareConfig.cs line 206](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L206) · [ConfigOSD.cs line 210](../mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigOSD.cs#L210) · [ConfigOSD.cs line 214](../mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigOSD.cs#L214) · [SoftwareConfig.cs line 208](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L208) · [setup-page-disabled-reasons/copter-all-parameters.csv](../sitl-evidence/setup-page-disabled-reasons/copter-all-parameters.csv) · [gui-original-copter-osd/registration.txt](../gui-original-copter-osd/registration.txt) · [manual-verified/config.png](../gui-original-copter-osd/manual-verified/config.png)

## mp-page:ConfigAteryxSensors

Other firmware family. CONFIG registers Ateryx Zero Sensors under the open-stream and Firmwares.Ateryx branch, outside the all-parameters block. The pinned vehicle reports ArduCopter.

Missing evidence. An original ConfigAteryxSensors page capture with an active Ateryx connection.

[SoftwareConfig.cs line 231](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L231) · [SoftwareConfig.cs line 233](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L233) · [SoftwareConfig.cs line 236](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L236) · [long-window/release.log](../gui-original-copter-adsb-thread-samples/long-window/release.log) · [connected/faces-index.csv](../mission-planner-gui-faces/connected/faces-index.csv)

## mp-page:ConfigAteryx

Other firmware family. CONFIG registers Ateryx Pids under the same open-stream and Firmwares.Ateryx branch, outside the all-parameters block. This is a separate type from ConfigAteryxSensors.

Missing evidence. An original ConfigAteryx page capture with an active Ateryx connection.

[SoftwareConfig.cs line 231](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L231) · [SoftwareConfig.cs line 233](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L233) · [SoftwareConfig.cs line 237](../mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs#L237) · [long-window/release.log](../gui-original-copter-adsb-thread-samples/long-window/release.log) · [connected/faces-index.csv](../mission-planner-gui-faces/connected/faces-index.csv)

## Evidence limits and replay

The disconnected component probe directly constructed all twelve types. The connected Copter component probe rendered ten and timed out on both friendly parameter pages. Plane and Rover component captures also construct pages by type. Those outcomes establish the behavior of the instrumented component path. None supplies the original stock menu selection and page image required by these twelve targets. [Disconnected component results](../mission-planner-gui-faces/faces-index.csv) · [Connected Copter results](../mission-planner-gui-faces/connected/faces-index.csv) · [Probe source](../research-tools/PageFacesProbe.cs)

Run `python -B copter-page-applicability-audit/verify.py` to check all twelve IDs, the 33-page roster, both registration owners, display presets, captured firmware and vehicle type, the parameter fixture, and component outcomes. On Windows, append `--replay-il` to reproduce the release instructions from the original archived executable using Mono.Cecil. Any later page promotion appears as a separate result. [Machine-readable rows](rows.json) · [Verifier](verify.py)
