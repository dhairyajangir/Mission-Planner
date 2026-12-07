# Airspeed pin when the parameter is absent

The recorded Copter 4.8.0-dev parameter download lacked `ARSPD_PIN`, yet the original Airspeed screen displayed “APM 2 analog pin 0.” An offline comparison reproduced that label on the released `ConfigHWAirspeed` page's own pin control. The control displays the first available choice when its parameter is absent. The label alone cannot identify simulator or aircraft wiring. [Recorded Copter session](../gui-original-copter-air-flow/README.md) · [Original screen](../gui-original-copter-air-flow/settled/airspeed.png)

| Control instance | In-memory parameter list | Enabled | Selected key | Text property |
| --- | --- | --- | ---: | --- |
| Fresh | Includes pin 15 | Yes | 15 | Pixhawk Analog AS Port |
| Fresh | Omits pin | No | 0 | APM 2 analog pin 0 |
| Same instance, rebound after previously seeing pin 15 | Omits pin | Yes | 0 | APM 2 analog pin 0 |

All three cases remained visible, had 14 choices and emitted zero value-update events during binding. Each list also contained `ARSPD_ENABLE=0`. The reuse case shows why an enabled combo cannot by itself prove that the current parameter list contains the key. Reuse is a component test here. The previous original-window capture establishes only the fresh missing-parameter label. [Measured properties](results.json)

The Airspeed page passes its explicitly ordered options to the list-based `MavlinkComboBox.setup` overload. The widget starts disabled. Setup assigns the options, name and parameter name before testing for the key. A present key enables the control and selects the parameter value. The absent branch leaves the current enabled state alone. Binding a new list returns the selection to the first entry. [Page binding](../mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigHWAirspeed.cs#L59) · [Widget constructor and overload](../mission-planner-1.3.83-source/Controls/MavlinkComboBox.cs#L31)

The Windows harness extracts stock assemblies and binding configuration from the pinned portable ZIP, constructs the actual Airspeed page offscreen and invokes that overload on its pin field. Each call uses a fresh list of choices parsed from the pinned page source. A value-update listener counts any update-path entry without providing a vehicle or transport. The page's connection-dependent activation method is outside this experiment. [Probe](ComboAvailability.cs) · [Runner](run.py)

The 161 × 21 offscreen bitmaps capture the enabled and disabled appearance. The fresh missing case differs from the present case in 3,378 pixels. The rebound image is identical to the present image. Windows Forms omitted the selected text from these bitmap captures, so the table uses the live widget properties. The earlier full-window screenshot supplies the visible text for the simulator's missing case. [Present](fresh_present.png) · [Absent](fresh_absent.png) · [Rebound](rebound_absent.png)

This adds component evidence for `mp-page:ConfigHWAirspeed` and `mp-module:Controls`. The prior 168-control write/readback/restore run contains no Airspeed pin row. Its `ledger:setup-page-controls-with-combos` fault requirement remains open. The new run exercised binding only, with no settings writes, vehicle connection or hardware. [Prior 168 controls](../sitl-evidence/page-controls-3/page-controls.csv)

On Windows with Python and the .NET Framework 4.x compiler, run `python -B copter-setup-combo-availability/run.py --check` from the repository root. The check rebuilds the temporary probe, repeats all three cases, compares their measured properties and raster counts, and checks the saved image hashes. Pixel counts reflect the recorded Windows rendering environment.
