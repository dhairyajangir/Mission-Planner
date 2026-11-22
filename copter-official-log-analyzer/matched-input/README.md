# Two analyzers on the same Copter recording

The official Windows runner and the project's Python 3 adaptation both read the same 8,267,692-byte Mission Planner text export. Both XML reports contain 140,847 input lines, zero skipped lines, 17 named tests and the same 1,431 parameter values. Five statuses differ. [Official XML](../observed/report.xml) · [Adapted XML](observed/report.xml) · [Input provenance](../../sitl-evidence/nonempty-log-probe/conversion-verification.json)

| Test | Official runner | Python 3 adaptation | Adaptation message |
|---|---|---|---|
| Compass | GOOD | UNKNOWN | Ordered comparison between a float and `NoneType` |
| Dupe Log Data | GOOD | UNKNOWN | Cannot interpret a float as an integer |
| Parameters | FAIL | UNKNOWN | Undefined name `VehicleType` |
| Pitch/Roll | GOOD | UNKNOWN | Undefined name `VehicleType` |
| Thrust | GOOD | UNKNOWN | Undefined name `VehicleType` |

The official Parameters result reported that `MAG_ENABLE` was absent. Five of the 12 tests with matching statuses had different messages. For Vibration, both said UNKNOWN. The official report said it found no stable LOITER data. The adaptation reported an undefined name. These observations distinguish the analyzers' output on one fixed recording. They leave the individual effects of packaging, source differences and interpreter version unresolved.

The original parser outputs are separate from the report window, which omitted the last XML result in the stock application. The adaptation ran on Windows with CPython 3.10.11 and NumPy 2.2.6, using the project's documented four compatibility edits and import shim in a temporary copy. The official and adapted processes received matching input bytes. The historical Python 3 report used a different recording. [Stock application observation](../../copter-official-log-analyzer-full-app/README.md) · [Earlier adaptation](../../sitl-evidence/loganalyzer-run/EDITS.md) · [Runtime](observed/runtime.txt)

Run `python -B copter-official-log-analyzer/matched-input/verify.py` to check the retained reports. For a fresh adapted report, run `replay.py <new-directory>` with NumPy installed, then pass that directory's `report.xml` to `verify.py`. The verifier compares results by name and compares parameter values numerically.
