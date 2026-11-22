# Copter-first Mission Planner and ArduPilot research plan

The objective is to reverse engineer Mission Planner 1.3.83 and the associated ArduPilot software, with Copter first. Follow operator workflows from the release executable and its managed dependencies through MAVLink to the firmware, then compare expected behavior with retained observations. The owner will decide future custom-GCS requirements separately. The prototype is evidence for individual exchanges. [Project instructions](AGENTS.md) · [Coverage ledger](Reverse-Engineering-Coverage.md) · [Prototype scope](Custom-GCS-Prototype-Trace.md)

At the initial work-plan checkpoint `ad90282a`, 385 of 454 rows met their evidence targets. The updated [summary](coverage/summary.md) and [gap register](coverage/gaps.md) give current counts. These targets measure the presence of specific forms of evidence. The per-row notes identify the runtime, version, outcome and remaining work. [Phase 0](PHASE0-BASELINE.md) · [Matrix definitions](coverage/README.md) · [Gap register](coverage/gaps.md) · [Copter scope](coverage/copter-scope.md)

## Execution and evidence

Task IDs and dependencies below define parallel work. A completed task means its stated observation or deliverable exists. Open, in-progress and environment-dependent tasks carry no result until their evidence has been reviewed. For each result, retain the version, input, action, raw observation, comparison and the strongest claim it supports. Record a failed attempt alongside any successful repeat. Preserve the boundary between source, REA/IL, original release components, a modified full application, the stock Mono GUI, the stock native Windows GUI, simulator data and hardware.

**reason_not_testable** applies to the research observations below in the ordinary red/green implementation sense. The study runs pinned software and measures existing behavior. Each task specifies its alternative runtime, archive or static check. Any new decoder or verifier should reject a mismatched input or expected outcome. The coordinator integrates reviewed results into claims and generated coverage, checks the task's local commit, and records the result, affected files and remaining limit here.

## Verified checkpoints

### T01: Establish the release, firmware and evidence baseline

- **depends_on**: []
- **Status**: Complete for provenance and the current replay baseline. Mission Planner 1.3.83, firmware archive `72b238201f5ea3b556e3809b2ec704fcf701474a`, and individual simulator build identifiers are recorded. Preserve the actual build attached to each capture. Inspect the executable map, firmware map and archive manifests when comparing versions. [Mission Planner provenance](Mission-Planner-Investigation.md) · [Firmware provenance](ArduPilot-Source-Map.md) · [Evidence verification](research-evidence-verification.json)

### T02: Verify representative stock Copter workflows

- **depends_on**: [T01]
- **Status**: Complete for the listed cases. At `48a81e9f`, a raw parameter edit was read independently, reopened and restored. At `d5d05cb4`, the connected PLAN download matched the independent reader. At `ac1d1454`, ordinary PLAN Write obtained an ACK and independent readback; stock SETUP displayed a partial parameter cache. At `92dc4204`, Retry Now followed three background list requests and SETUP reloaded at 1,431 of 1,431 parameters. Stock GUI observations here came from Linux/Mono. [Raw parameter edit](gui-original-copter-led-readback/README.md) · [PLAN Read](gui-original-copter-plan-download/README.md) · [PLAN Write](gui-original-copter-plan-upload-readback/README.md) · [Loading](gui-original-copter-param-loading/README.md) · [Retry and reload](gui-original-copter-param-retry/README.md)

### T03: Verify selected firmware and component comparisons

- **depends_on**: [T01]
- **Status**: Complete for the named comparisons. `aba328d0` distinguished GPS quality from internal EKF faults in three archived Copter runs. `c1495106` verified a battery selector after binding loss and restoration. `ad90282a` added battery warning evidence, plugin loading results, SETUP catalogue evidence, tuning bindings and a matched legacy-frame cache test. The legacy page enabled six selectors on a fresh cache containing `FRAME` and zero without it. Compare with the original 54-page sweep. [Estimator recordings](copter-vehicle-health-reporting/README.md) · [Battery selector](copter-battery-selector-binding/README.md) · [Battery reporting](copter-battery-warning-evidence/README.md) · [Plugin status](copter-plugin-load-status/README.md) · [Frame gate](copter-setup-state-gate/README.md) · [Tuning bindings](copter-tuning-binding-state/README.md) · [Screen catalogue](copter-screen-catalogue-loading/README.md)

## Copter and shared work

### T04: Reconstruct mission pause, interruption and resume

- **depends_on**: [T02]
- **Status**: Complete for reconstruction of the recorded interruptions at `5b6ce188`. The four onboard CMD records matched field for field between the failed and successful runs. Both clients reported sequence 2 during the pause. The failed run reached ground before the rejected return to AUTO. The comparison resumed and progressed to sequence 3. The failed client omitted pause altitude; 53 onboard samples recovered its descent. The root cause and an intentionally injected restart fault remain open in the workflow ledger. [Measurements and replay](copter-mission-pause-log-review/README.md) · [Updated execution trace](Mission-Execution-Trace.md)
- **Acceptance and validation**: Compare the requested operation and reply with mission sequence, mode, and vehicle state before and after interruption. Identify the same mission by its items or independent readback. Keep a refused request, an accepted pause and a demonstrated resume distinct. Record which conclusions the archived time series supports and which require another controlled simulator observation. [Mission execution trace](Mission-Execution-Trace.md) · [Workflow status](coverage/copter-scope.md)

### T05: Resolve advanced-menu and profile-dependent registration

- **depends_on**: [T02, T03]
- **Status**: Complete for the examined registration and profile cases. Release IL establishes Terminal and REPL registration at `e7ede990`. The disconnected stock Terminal page rendered at `5ca52314`. The release layout component at `12a132a8` can enable both friendly parameter flags for a custom XML profile. At `ad23c165` the [stock Script REPL](gui-original-copter-script-repl-display/README.md) showed its initial prompt with the page selected through termination. At `1dc8322e`, with Custom selected in the connected application, Standard Params showed AHRS Trim Roll and Pitch by the 45-second check. Advanced Params showed Acro Balance Pitch and Roll by the final roughly 100-second check. [Two stock page captures](gui-original-copter-custom-friendly-pages/README.md) [Registration](copter-advanced-menu-registration/README.md) · [Terminal](gui-original-offline-terminal-page/README.md) · [Layout fixtures](copter-friendly-custom-profile/README.md)
- **Acceptance and validation**: For each examined entry, identify the stock registration predicate and compare the profile, firmware and available parameter names against it. Capture the submenu, selected control and visible content when reachable. Record the reason and tested conditions for omissions. Treat `ConfigFrameType` separately from `ConfigFrameClassType`, and the application OSD editor separately from the hardware OSD page. [Friendly pages](gui-original-copter-friendly-params/README.md) · [OSD evidence](gui-original-copter-osd/README.md) · [Registration and page inventory](coverage/page-catalogue.csv)

### T06: Observe offline firmware screens and their limits

- **depends_on**: [T01]
- **Status**: Complete for offline display at `60665c26`. The stock release rendered both catalogue and legacy controls. The Legacy view displayed a catalogue-host error across its upper-left corner. Three navigation clicks were recorded and all 1,317 release files matched. No firmware operation was started. [Captures, errors and verifier](gui-original-firmware-page-faces/README.md)
- **Acceptance and validation**: Match the exact page type and local availability state to its release handler, window tree and screenshot. Record any dependency on a catalogue or device, whether a control actually rendered, and the last observed action. Keep the parser, mock uploader, catalogue display and physical firmware installation separate. [Firmware workflow](Firmware-Workflow-Trace.md) · [Stock firmware menu](gui-original-copter-firmware-menu/README.md)

### T07: Resolve the stock ADS-B display and remaining Copter page behavior

- **depends_on**: [T02, T03]
- **Status**: The ADS-B display is verified at `8de9bef7`. The stock Linux/Mono pane was blank at 15 and 45 seconds after selection and visible at 90 seconds. All 33 named Copter menu pages now meet the original-GUI display target. The UI thread continued to use most of one CPU after the page became visible. A separate [managed-stack run](gui-original-copter-adsb-managed-stacks/README.md) ended at startup, so the responsible method remains unidentified. The [page-applicability audit](copter-page-applicability-audit/README.md) at `82c9a327` accounts for all 12 page targets open at the time of that audit and their 13 release registration sites. Subsequent captures verified Script REPL and both friendly parameter pages. The nine other page targets depend on a different vehicle family, airframe, firmware, parameter schema or runtime. Control behavior beyond display remains qualified by its own evidence. [Friendly pages](gui-original-copter-custom-friendly-pages/README.md) The disconnected Secure page rendered at `1fc12f2f`. [ADS-B captures](gui-original-copter-adsb-thread-samples/long-window/README.md) · [Earlier thread measurements](gui-original-copter-adsb-thread-samples/README.md) · [Secure page](gui-original-offline-secure-page/README.md)
- **Acceptance and validation**: Correlate stock selection and paint with the actual client pixels. For each remaining Copter-relevant SETUP or CONFIG gap, identify a specific control, state change or readback still missing. Compare a normal case with a relevant unavailable-input or interrupted case. Only a visible stock application result satisfies an original-GUI display claim. [ADS-B stock trace](gui-original-copter-adsb-runtime-trace/README.md) · [Stock versus component limits](coverage/copter-scope.md) · [Current page gaps](coverage/gaps.md)

### T08: Trace shared executable and GCS module behavior

- **depends_on**: [T01]
- **Status**: Partial. The stock Survey (Grid) settings rendered a local polygon and three preview strips at `a03c83cb`. The archive comparison matched all 1,317 release files. At `f621bb0e` the standalone released log report held 16 results. On Mono its themed text was white on white. The stock full-app analyzer runner is still missing. At `f1d9e712` the disconnected [log-based compass utility](copter-offline-magcalib-display/README.md) showed its insufficient-data dialog on a telemetry log containing only a heartbeat. At `a0071877` a fictional restriction polygon appeared in the disconnected stock application after a map zoom, with an empty-input control. [Map overlay](copter-offline-restriction-display/README.md) [Report comparison](copter-offline-log-report-audit/README.md) [Grid preview](gui-original-offline-grid-settings/README.md) · [Module gaps](coverage/gaps.md)
- **Acceptance and validation**: Start with a named Copter-facing action in map/terrain, logs, calibration, scripts/plugins, radio, update or another shared module. Match the pinned release method to its dependency, inputs and externally visible result. Record failure or unavailable behavior with an offline fixture where applicable. Track support binaries, cross-assembly edges and unresolved dispatch in their own right. A module can be shared without evidence for all of its vehicle-specific paths. [Managed references](Mission-Planner-Managed-References.md) · [MAVLink call sites](coverage/mavlink-surface.csv) · [Shared workflow ledger](Reverse-Engineering-Coverage.md) · [Module gaps](coverage/gaps.md)

### T09: Account for Copter firmware modes, frame variants and library behavior

- **depends_on**: [T01, T03]
- **Status**: Partial. The mode audit at `a33a543e` identifies 11 scenario outcomes, eight measured windows and nine entry or execution cases across 28 pinned files. The frame index at `9db5650b` covers 44 named simulator frames. Of these, 38 have a matched flight. Dedicated recordings cover 35 names including all seven helicopter variants. The remaining six have no matched flight. [Frame audit](copter-frame-evidence-audit/README.md) [Mode audit](copter-mode-evidence-audit/README.md)
- **Acceptance and validation**: For each unresolved Copter family in the ledger, start from the source preconditions and use retained SITL, DataFlash, heartbeat or autotest evidence. Record request, acceptance/refusal, observed effect and recovery separately. Label quad, helicopter and specialised frame findings with the tested build and configuration. For library, frame, mode and message censuses, identify the branch actually exercised and retain a comparison or state the missing case. [Mode table](coverage/copter-scope.md) · [Frame traces](Copter-Frame-Types-Trace.md) · [Flight and arming evidence](Aerial-Mode-and-Arming-Requirements.md) · [Library execution](ArduPilot-Aerial-Library-Execution-Trace.md)

### T10: Reconcile remaining Copter operator workflows and failure cases

- **depends_on**: [T02, T03]
- **Status**: Partial. The eleven-row audit at `9f19da85` matches operator actions to controls and open cases. The disconnected Warning Manager test at `74feed38` saved one inactive rule and displayed it after a fresh process opened the same profile. Triggering and speech remain unverified in the stock GUI. At `ffe5a742`, four visible Quad/Plus motor labels match the packaged layout selected by independently recorded frame parameters. [Motor layout display](copter-motor-layout-display-audit/README.md) [Workflow audit](copter-operator-workflow-audit/README.md) · [Warning Manager restart](gui-original-offline-warning-rule/README.md)
- **Acceptance and validation**: Build from the outstanding workflow notes, including calibration and sensor availability, telemetry continuity, parameter read/write restoration and log interpretation. For each proposed promotion, connect an operator action or documented input to a protocol reply, independent intended state, or an explicit error. Include a comparable control and restore disposable state when testing a write. Keep invalid-input and crash observations qualified by the actual available trace. Record any feature that needs a peripheral in T13. [Coverage ledger](Reverse-Engineering-Coverage.md) · [Parameter workflow](Parameter-Workflow-Trace.md) · [Connection workflow](Connection-Telemetry-Trace.md) · [Log workflow](Log-Workflow-Trace.md)

## Secondary vehicles and environment-dependent evidence

### T11: Extend shared findings to secondary vehicles and related software

- **depends_on**: [T01, T08, T09]
- **Status**: Partial. At `a66c17c7`, six archive-built executables returned the six basic client checks. The compared parameter differed by family, and Plane and QuadPlane reported the same heartbeat vehicle type with different Q_ENABLE settings. The index identifies recorded exceptions and untested interfaces. New Rover, Sub and Blimp runs remain paused. [Vehicle and software evidence](secondary-vehicle-evidence-index/README.md)
- **Acceptance and validation**: For each applicable remaining family, record what is inherited, overridden or unavailable, with its own firmware and telemetry evidence. Cover the related ArduPilot software named in the ledger, including MAVProxy, support tools, repositories and the existing prototype. Keep inventory, library execution and complete workflow evidence distinct. Preserve work requiring a later vehicle or device without counting it as Copter completion. [Organization inventory](ArduPilot-Organization-Inventory.md) · [MAVProxy](MAVProxy-Architecture-Trace.md) · [Vehicle/workflow ledger](Reverse-Engineering-Coverage.md) · [Secondary gaps](coverage/gaps.md)

### T12: Capture the original application on native Windows

- **depends_on**: [T01]
- **Status**: Deferred pending an isolated Windows guest suitable for the unmodified release. This does not block the Copter simulator or component tasks.
- **Acceptance and validation**: Verify original release hashes and capture startup, connected DATA, SETUP and CONFIG, followed by the specific controls that need a native comparison. Retain the guest configuration, window tree, screenshots and relevant telemetry. Private-desktop component probes and modified Windows captures keep their own evidence labels. [Host feasibility](native-windows-gui-feasibility/README.md) · [Runtime inventory](coverage/copter-scope.md)

### T13: Account for device-only behavior

- **depends_on**: [T01]
- **Status**: Deferred. The current work uses source, components, archived data and disposable simulation. Any future physical procedure requires its own scope and suitable equipment.
- **Acceptance and validation**: Identify the specific capability missing from simulation and the precise observation that would settle it. Keep device programming, physical sensor calibration, radio/peripheral behavior and real-aircraft effects explicitly qualified. Share the existing emulator or mock evidence and its boundary. [Project evidence rules](AGENTS.md) · [Firmware workflow](Firmware-Workflow-Trace.md) · [Setup sweep](Setup-Page-State-Trace.md)

### T14: Audit the Copter handoff

- **depends_on**: [T04, T05, T06, T07, T08, T09, T10]
- **Status**: Partial. Integration commit `dac61ffa` passed 348 retained-evidence checks with all 33 named Copter display targets met. An independent handoff review checked evidence links and coverage labels. It identified previously omitted raw-log links, a stale Grid GUI statement and a missing original-GUI classification for warnings. The shared ledger and generated scope now include these corrections. After the connected profile captures, 354 retained-evidence checks passed. Nine of 61 page types, seven of 26 modules and 42 of 116 workflow rows still lack their specified evidence. All nine outstanding page types have recorded registration prerequisites. Stock operator feedback across a temporary link interruption and recovery is still unverified. [Connection workflow evidence](copter-operator-workflow-audit/README.md) [Copter results](coverage/copter-scope.md) · [Open targets](coverage/gaps.md)
- **Acceptance and validation**: Review each in-scope requirement against matching release/source paths, observed behavior, artifacts and limits. Summarize open, deferred and externally dependent work from T11–T13 alongside the Copter results. From the repository root run `python research-tools/verify-research-evidence.py`, then `python research-tools/build-coverage-matrix.py --check`, `python research-tools/build-gap-register.py --check` and `python research-tools/build-copter-scope.py --check`. Run focused verifiers for changed claims, inspect their raw inputs, and cite the actual local integration commit. Complete the full objective only when the agreed scope is accounted for and its supporting code, behavior and tests have been reviewed. [Coverage rules](coverage/README.md) · [Project handoff](AGENTS.md)

### T15: Reconcile the full reverse-engineering objective

- **depends_on**: [T11, T14]
- **Status**: Open. At this checkpoint 396 of 454 rows meet their specified evidence target. The 58 outstanding rows span several vehicle families. The mode and frame audits, secondary software index, original native Windows window observations and physical-device scope have separate acceptance conditions. [Remaining targets](coverage/gaps.md) · [Vehicle evidence](secondary-vehicle-evidence-index/README.md)
- **Acceptance and validation**: Compare the original project requirements with the final Copter, shared and secondary results. Include the scope, commit, validation and evidence boundary for each conclusion. An unverified native or physical behavior remains open if it is required by the agreed scope. Record an explicit scope decision if it is deferred beyond the project. Identify any unresolved code path, runtime result or test that prevents closure. Keep prospective custom-application requirements for the owner's later decision. [Project objective](AGENTS.md) · [Evidence ledger](Reverse-Engineering-Coverage.md)
