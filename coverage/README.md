# Coverage matrix

`matrix.csv` has one row per Mission Planner 1.3.83 / ArduPilot item (setup pages, source modules, ArduPilot libraries, vehicles, modes) plus one row per workflow in `Reverse-Engineering-Coverage.md`. `summary.md` counts rows per area.

For Copter, the [scope report](copter-scope.md) connects setup page registrations to the captured menu, simulator observations and remaining original-GUI checks. Regenerate it with `python research-tools/build-copter-scope.py` after updating the matrix.

## Columns that carry evidence

| Column | Meaning |
| --- | --- |
| `level` | **L0** inventoried (source exists, nothing else). **L1** a trace or source-map document names it (automatic text match). **L2** the type exists in the REA main-executable index (automatic; Mission Planner rows only). **L3** executed against the original library or a simulator (only via `claims.csv`); the cited trace says whether a vehicle or simulator was involved. |
| `fault_injected` | `yes` when drops, corruption, resets or invalid input were injected during the L3 evidence. |
| `gui_kind` | `none`, `modified-copy` (patched data paths / disabled plugins) or `original` (unmodified release executable). A modified copy never counts as original. |
| `target` / `at_target` | Required minimum: `L3`, `L3+fault`, or `L3+gui` (original GUI). Defaults per area are in `build-coverage-matrix.py`. |
| `evidence`, `evidence_sha12` | Files backing an L3 claim and the first 12 hex digits of each file's SHA-256. |

Level records the strongest kind of evidence reached. Nearly every L3 row covers part of the workflow. For an original-GUI claim, read the row's note for the operating system, runtime, connection state and observed action. A release component loaded in a separate probe process cannot satisfy the original-GUI target.

## Updating

1. Add or edit a row in `claims.csv` (`row_id`, `level`, `fault_injected`, `gui_kind`, `evidence` as `;`-separated repo-relative paths, `note`).
2. `python research-tools/build-coverage-matrix.py` rewrites `matrix.csv` and `summary.md`.
3. `python research-tools/build-coverage-matrix.py --check` fails if an evidence file is missing, a claim names an unknown row, an L3 claim has no evidence, or the committed matrix is stale. Run it before committing.

The library autotest map joins historical results to libraries by test name. These rows record an attributed scenario. Confirming that a library branch ran requires a matching test body, runtime observation or direct instrumentation. For example, the archived battery case has all eight relevant transcript lines, while the GPS position test once matched to the water-leak detector checks the estimator. [Case audit](../copter-autotest-library-case-audit/README.md)

Run `python research-tools/build-ap-lib-autotest-map.py --check` for a read-only map comparison. After changing a library level, rebuild the matrix, regenerate the library map and then rebuild the matrix again. The map reads the matrix level and the matrix records the resulting map hash.

Claims are made by hand and only checked for existence, not truth. A cited file proves that a capture exists, not that the claim follows from it.

## Other generated files

`mavlink-surface.csv` (`research-tools/build-mavlink-surface.py`): which Mission Planner types call each `MAVLinkInterface` action method, from IL call sites in `rea-main-index.sqlite`. Direct calls in `MissionPlanner.exe` only; delegates, reflection and other assemblies are not followed, and some compiler-generated closure types appear under their own names rather than their outer type.

`ardupilot-param-names.csv` (`research-tools/build-ardupilot-param-names.py`) lists every parameter name the pinned snapshot's own metadata generator declares, per vehicle. `config-page-params.csv` and `config-page-params-summary.md` (`research-tools/build-config-param-map.py`, `--check` supported) map the quoted parameter names in `GCSViews/ConfigurationView/*.cs` to call shapes and to that list; it is a static text scan and does not see names built at run time.

`page-catalogue.csv` (`research-tools/build-page-catalogue.py`, `--check` supported) lists, for each of 67 screens, the MAVLink calls, `MAV_CMD` names, parameter counts and network/file/dialog/thread references found in its source (static scan). `gaps.md` (`research-tools/build-gap-register.py`, `--check` supported) lists every matrix row that has not reached its target.

`plugin-catalogue.csv` (`research-tools/build-plugin-catalogue.py`, `--check` supported) lists the 39 bundled plugin projects and loose example scripts under `Plugins/` with textual counts of Host calls, MAVLink calls, network, serial/UDP, file, UI, thread and process-start references (static scan only).
