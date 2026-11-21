# Copter parameter comparison

The Mission Planner 1.3.83 comparison form showed 102 checked changes for two representations of the same 1,425 settings. All 102 value pairs are equal at float32 precision. For example, the form showed `AHRS_COMP_BETA` changing from `0.100000001490116` to `0.100000001`. The prototype compared all 1,431 names, including the six omitted by the release loader, and reported zero changes.

The stock file reader returned 1,425 names from the 1,431-entry Copter simulator backup. One input kept the values returned by the reader. The other modeled values after a telemetry round trip by converting each value to float32 and widening it back to double. This isolates the effect of precision on a saved file. It does not establish the values of a newly connected simulator.

The release form compares formatted strings for names present on both sides. In a four-entry control, it displayed `CHANGE` and `ROUND` as checked. The prototype reported `CHANGE` and `FILE_ONLY`. Both omitted `CURRENT_ONLY`. A checked Mission Planner row can therefore represent a difference in decimal formatting, while a parameter present only in the file can be absent from the grid.

[All displayed rows and assembly hashes](rows.json) | [Release harness](CompareRows.cs) | [Verifier](replay.py) | [Backup exchange and skipped names](../copter-parameter-backup-interop/README.md)

The Full Parameter List Compare button passes the current vehicle dictionary and parsed file to this same form. The prototype rounds both values to float32 before checking equality. [Compare button](../mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigRawParams.cs#L396) | [Release row selection](../mission-planner-1.3.83-source/Controls/paramcompare.cs#L41) | [Prototype diff](../custom-gcs/customgcs/params.py#L50)

A [second experiment using captured telemetry](../copter-parameter-compare-wire/README.md) found 103 checked rows. One differed at wire precision, the recorded runtime counter.

## Replay

The probe constructed the release's `MissionPlanner.Controls.ParamCompare` form offscreen on Windows .NET Framework using invariant culture and read its DataGridView. It stopped before Continue and used no vehicle connection. This experiment measures row contents. It supplies no evidence of interactive rendering or parameter writes.

Run `python -B copter-parameter-compare/replay.py` from the repository to verify the stored rows, backup hash and module hashes. Add `--replay` on Windows with .NET Framework to compile the temporary harness, repeat both comparisons and check the result against the retained record.
