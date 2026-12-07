# Battery Monitor selector with a missing parameter

The stock Battery Monitor page disables itself when an open connection's parameter list lacks `BATT_MONITOR`. The selector stays visible. A newly constructed page displays a blank selector, while a previously bound page keeps the old selection on screen.

| Page history | Parameter at activation | Page and selector | Selected text | Items | Transport writes |
| --- | --- | --- | --- | ---: | ---: |
| Fresh | 4 | Enabled | Analog Voltage and Current | 22 | 0 |
| Fresh | Absent | Disabled | Blank | 3 | 0 |
| Reused after 4 | Absent | Disabled | Analog Voltage and Current | 22 | 0 |
| Reused after absence | 4 | Disabled | Analog Voltage and Current | 22 | 0 |

The stock page exits before selector setup on both missing-key activations. Their logs contained no parameter-setting messages. On both present-key activations, the release logged an attempt to set `BATT_MONITOR` to its cached value and skipped transmission. The fresh positive also logged unchanged values for `BATT_AMP_PERVLT` and `BATT_VOLT_MULT`. Neither activation sequence requested a message box. [Frozen observations](observations.json) / [Release page source](../mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigBatteryMonitoring.cs) / [Combo binding source](../mission-planner-1.3.83-source/Controls/MavlinkComboBox.cs)

The original connected trace names the first battery page `ConfigBatteryMonitoring` and the run-time control `BATT_MONITOR`. The release control begins with designer name `CMB_batmontype` and adopts the parameter name during binding. The connected trace recorded a change from 4 to 6 (Bebop), read back 6, then restored 4 and read back 4. The offline probe exercises page activation with the same first selector. [Original trace](../sitl-evidence/page-controls-3/page-controls.csv) / [Connected probe](../research-tools/PageControlsProbe.cs)

## Reproduce

Run `python copter-battery-selector-binding/replay.py` from the archive root to verify the frozen rows, release files and original trace row. Add `--replay` on Windows with the .NET Framework 4 compiler to instantiate the release control twice, exercise both reuse orders and compare every measured field.

The probe reads the 22 choices from the portable release's bundled Copter metadata and preloads that one metadata-cache entry. It uses an open byte-array transport with all three write methods counted, a temporary settings directory and exact integer-valued calibration fixtures. Each sequence calls the stock page's Activate and Deactivate methods. The selector's WinForms Visible, Enabled, Text and SelectedValue properties were read from the instantiated component. Placement in a full application window and how often navigation reuses the same page instance remain outside this measurement. [Probe](BatterySelector.cs) / [Verifier](replay.py)
