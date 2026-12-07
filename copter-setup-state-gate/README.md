# When the legacy Copter frame page enables its controls

The 54-page Windows sweep recorded **ConfigFrameType** as visible and disabled on a Copter whose cache contained the modern frame keys. A matched in-memory comparison with the original Mission Planner 1.3.83 WinForms component confirms that adding the legacy key `FRAME=1` enables a **fresh** instance and selects X. The comparison held `FRAME_CLASS=1` and `FRAME_TYPE=1` constant. [Original sweep](../sitl-evidence/page-state/page-state.csv) · [Original gate](../mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigFrameType.cs#L25)

| Page instance and cache | Page enabled | Enabled frame radios | Checked |
| --- | --- | ---: | --- |
| [Fresh, legacy key missing](missing.png) | No | 0 of 6 | None |
| [Fresh, legacy key present](present.png) | Yes | 6 of 6 | X |
| [Previously disabled, then legacy key added](missing_then_present.png) | No | 0 of 6 | X |

In the third case, activating the same page again updated the selected frame while its controls stayed disabled. In the release source the missing-key branch disables the page, while the present-key branch updates the frame selection. Each page remained visible and the closed transport reported zero outgoing packets. The fixture seeded the unrelated preset-file list with an empty list in every case, which prevented a network lookup. [Recorded states](results.json) · [Fixture](FrameState.cs)

These are offscreen renders of the original Windows component with a controlled local cache. The earlier sweep supplies the connected Copter observation for the missing-key case. The full application did not navigate to this legacy page during this comparison.

Run `python -B copter-setup-state-gate/verify.py` to check retained evidence. On Windows, `python -B copter-setup-state-gate/run.py` extracts the pinned assemblies to a temporary directory, recompiles the fixture and repeats the comparison.
