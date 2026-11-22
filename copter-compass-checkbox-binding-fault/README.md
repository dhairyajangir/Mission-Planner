# Use Compass 3 after its parameter disappears

On a fresh stock Compass page, removing the cached parameter disabled and unchecked **Use Compass 3**. A page that had already seen the same parameter stayed enabled and checked when reopened against the missing cache. The label and check mark therefore depend on the page's history. [Measured states](results.json)

| Page activation | Cached COMPASS_USE3 | Visible result | Control binding |
| --- | --- | --- | --- |
| Fresh baseline | 1 | Enabled, checked | COMPASS_USE3 |
| Same baseline page after removal | Absent | Enabled, checked | Retained COMPASS_USE3 |
| Fresh page after removal | Absent | Disabled, unchecked | Empty |
| Same fresh page after restoration | 1 | Enabled, checked | COMPASS_USE3 |

The component images come from the checkbox rectangle in the original page's WinForms render. The fresh present and absent images differ in 678 of 1,854 pixels. The reused stale check and the restored check are pixel-identical to the baseline. The neighbouring **Use Compass 2** stayed enabled and checked in all four control trees. [Baseline](present.png) · [Reused after removal](removed_reused.png) · [Fresh after removal](absent_fresh.png) · [Restored](restored_reused.png) · [Fresh missing control tree](absent_fresh.tsv)

The earlier connected probe exercised this exact checkbox on ConfigHWCompass2. It read 1, unchecked the box, read back 0, and restored and read back 1. In this offline comparison the fixture called the released page's Activate method on an empty memory transport and changed only the local cache. It kept the alternate key COMPASS3_USE absent throughout. Each step reported zero received packets, sent packets and calls to the three transport write methods. No checkbox was clicked, no vehicle was connected and no calibration was started. [Original connected observation, row 13](../sitl-evidence/page-controls-2/page-controls.csv#L13) · [Offline fixture](CompassBinding.cs)

The page passes both candidate keys to the checkbox's array overload. The overload calls the single-key setup only when it finds a candidate. When both keys are absent it returns with the existing control state. A new checkbox starts disabled in its constructor and designer. This accounts for the difference between the two missing-key captures. This is a display and binding fault case on a specific checkbox; the earlier connected record supplies its successful write and restoration. [Page activation](../mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigHWCompass2.cs#L134) · [Checkbox overload](../mission-planner-1.3.83-source/Controls/MavlinkCheckBox.cs#L46)

Run `python -B copter-compass-checkbox-binding-fault/verify.py` to check the four recorded control trees, screenshot pixels, traffic counters, original assemblies and historical control row. It requires Pillow. On Windows, `python -B copter-compass-checkbox-binding-fault/run.py` compiles the fixture and repeats all four observations with the pinned portable archive. It initializes a temporary settings directory and preloads the two unrelated options lists from the release's packaged metadata. A successful replay matches the retained runtime measurements and image hashes on the recorded Windows rendering environment.
