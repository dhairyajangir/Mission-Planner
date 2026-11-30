# Firmware catalogue label updates

The released Mission Planner 1.3.83 `ConfigFirmwareManifest` control initially tags Quad and Hexa as Copter. In an off-screen host, the probe deliberately disabled both icons and the two shared catalogue controls before supplying synthetic records to the private `UpdateIconName` handler. It used the original executable from the data-redirected isolated copy. The fixture did not invoke activation, device detection, catalogue fetching or firmware installation.

| Input | Observed result |
| --- | --- |
| Null record | Quad caption and all four disabled states stayed unchanged. |
| Empty display string, numeric version 9.8.7 | The call returned before the caption changed. After pumping WinForms events, Quad showed `FixtureCopter 9.8.7 OFFICIAL`. Quad and both shared controls enabled while Hexa stayed disabled. |
| Explicit display string 9.8.7-fixture | Hexa showed `FixtureCopter 9.8.7-fixture BETA` and enabled. Quad kept its prior caption. |

The probe recorded type token `0x02000224` and handler token `0x06000F08`, checked against the retained REA index. The executable SHA-256 matches the portable release. This observes label dispatch and state changes with single records, while catalogue selection, full application behavior and firmware programming remain outside the experiment.

Run 1 recorded seven passing assertions and a PNG, but Windows PowerShell returned a blank exit code from the runner. The raw results and that runner are retained. Run 2 held the process handle before waiting, recorded exit code 0 and repeated all seven assertions.

`research-tools/run-firmware-manifest-label-probe.ps1` accepts the existing isolated distribution and a new output directory. The raw transcript, PNG and REA comparison are retained under `gui-manifest-label-evidence-run2/`.
