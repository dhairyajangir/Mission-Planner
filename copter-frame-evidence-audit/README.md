# Copter simulator frame evidence

Of the 44 frame names in the pinned ArduCopter catalog, 38 have a matching archived flight. The remaining six were skipped in the upstream suite. Each row of [frames.csv](frames.csv) records the catalog name and model, the first line of its upstream test block, the dedicated recording when available, and any independent motor-output comparison. Names are counted as configured. For example, `quad` selects the same model as `+`, but the two have separate suite records. The seven helicopter entries also occur in the Helicopter catalog. [Pinned vehicle inventory](../ardupilot-source/ardupilot-master/Tools/autotest/pysim/vehicleinfo.json)

| Evidence for the exact catalog name | Names | What the archive records |
| --- | ---: | --- |
| Upstream flight and dedicated multicopter flight | 28 | Each upstream block records arming, attained altitude, RTL and disarming. Each independent run adds a flight summary and a DataFlash recording. |
| Dedicated helicopter flight | 7 | The multicopter suite skipped these names. All seven have separate helicopter runs with a recorded mission start, RTL step, terminal disarm and one counted flight. |
| Upstream flight only | 3 | `quad`, `copter-PPP` and `copter-periph-compass` have named flight records in the suite. The dedicated archive has no separate flight keyed to these names. |
| No matched flight | 6 | `IrisRos`, `airsim-copter`, `calibration`, `gazebo-iris` and `scrimmage-copter` were classified as external simulations. The `quad-can` block reports “needs CAN periph.” |

The upstream suite recorded 31 flights and 13 skips across the 44 names. It launched `arducopter` for the flights. For each helicopter it printed “wrong binary, different takeoff regime.” The dedicated runners select `arducopter-heli` for the baseline, Blade 360, direct-drive fixed-pitch tail, direct-drive variable-pitch tail, dual, gas and quad variants. In the baseline helicopter recording the DataFlash parameters report class 6 and type 1. The dual and quad helicopter records report classes 11 and 13. [Suite transcript](../sitl-evidence/autotest/Copter.log.gz) · [Helicopter baseline runner](../research-tools/sitl-heli-logged-flight.py) · [Helicopter variant runner](../research-tools/sitl-heli-variants.py) · [Multicopter runner](../research-tools/sitl-copter-variants.py)

The `calibration` row also links two disarmed fixture observations. The [retained launcher](../sitl-evidence/command-ack-calibration_full/relay-source.py) selected the calibration model for the full accelerometer case. The vehicle returned “Calibration successful” after six position responses. A separate process selected the same model and read 14 saved values from a copy of the original storage. Both runs used the same simulator binary. The suite skipped this catalog name in its flight sweep. [Six-position capture](../sitl-evidence/command-ack-calibration_full/summary.json) · [Restart readback](../sitl-evidence/accel-calibration-reboot/result.json)

## Build and flight evidence

The upstream `FlyEachFrame` case ran from line 94164 to its pass at line 99764 in `Copter.log.gz`. Its source exclusion table names eight helicopters. Seven appear in the ArduCopter catalog and have named skip blocks in the transcript. The eighth, `heli-compound`, has no ArduCopter catalog entry and the suite never enumerated it. At lines 99137–99139 the suite named `quad-can`, printed its CAN peripheral requirement and skipped the frame before setup. [Pinned exclusion table and loop](../ardupilot-source/ardupilot-master/Tools/autotest/arducopter.py#L17306) · [Suite transcript](../sitl-evidence/autotest/Copter.log.gz)

Three named frames had a scripting prerequisite. In each block the suite confirmed scripting enabled before arming and restored its previous value after disarming. The line numbers below refer to that same transcript. Disabling scripting was cleanup. The suite did not then exercise the frame with scripting disabled.

| Frame | Scripting enabled | Motors armed | Motors disarming | Scripting restored to zero |
| --- | ---: | ---: | ---: | ---: |
| `dotriaconta_octaquad_x` | 96140 | 96298 | 96343 | 96358 |
| `hexadeca-octa` | 97148 | 97276 | 97321 | 97336 |
| `hexadeca-octa-cwx` | 97455 | 97586 | 97631 | 97646 |

The 35 dedicated successful runs each have a compressed DataFlash log in this checkout. Three earlier rejected runs also have logs. The compressed size, SHA-256 and DataFlash firmware record can therefore be checked against the file itself. All 38 report `ArduCopter V4.8.0-dev (15a10bb4)` in `VER.FWS` and the matching revision in `VER.GH`. This identifies the reported runtime revision of these recordings. The catalog belongs to the separately pinned source tree. The CSV leaves the firmware field empty for suite-only evidence because an individual version record was not matched to those rows. [Frame index and raw file paths](frames.csv) · [Archived checksums](../sitl-evidence/aerial-library-evidence/raw-log-manifest.txt)

For `hexadeca-octa`, `hexadeca-octa-cwx` and `dotriaconta_octaquad_x`, the first summary records zero counted flights and a pre-arm failure reporting “Check frame class and type.” A separate scripted run for each records an accepted mission start, the RTL mission step, a terminal disarm and one counted flight on the same reported firmware revision. The two cohorts establish the different outcomes. They leave the contribution of each setup change unresolved. [Original runs](../sitl-evidence/copter-variants) · [Scripted runs](../sitl-evidence/copter-variants-scripted)

The motor-test records provide a second measurement for 26 catalog names. Across these names, 218 simulated output sequences matched a source expectation. The initial matrix provided 154 matches across 23 names. The scripted follow-ups account for 16, 16 and 32 matches on the three remaining names. Four further matches belong to `quad:FRAME_TYPE=19` (Y4), a parameter setting outside the 44-name count. Each applicable CSV row cites its motor summary. [Initial motor comparisons](../sitl-evidence/frame-motor-sweep/frame-sweep-summary.csv) · [Y4 and scripted comparisons](../sitl-evidence/frame-motor-sweep-scripted-and-y4/frame-sweep-summary.csv) · [16-output comparison](../sitl-evidence/frame-motor-sweep-scripted-rerun/frame-sweep-summary.csv) · [32-output comparison](../sitl-evidence/frame-motor-sweep-scripted-rerun2/frame-sweep-summary.csv)

## Remaining simulator evidence

- The five external entries have no matched flight. The separate calibration and restart observations establish use of the calibration model on the ground. The archived `quad-can` skip identifies a CAN peripheral dependency. It gives no flight result for a configured fixture.
- For the three suite-only entries, separate named recordings would tie a parameter set and firmware version to each run. The PPP and peripheral-compass flight records establish the flight sequence. They leave PPP traffic and the identity or use of the compass unverified.
- The unmeasured motor-output combinations remain visible as blank motor columns. A successful mission gives no per-output comparison. The recorded missions also leave repeatability under disturbances and control performance across builds unanswered.

Run `python copter-frame-evidence-audit/verify.py` from the repository root to reproduce the comparison against the retained transcript, summary records, motor tables and hydrated raw recordings. It checks the complete compressed file hash, reads firmware and parameter packets from the start of each recording, and compares the result with the saved CSV. Flight progression comes from the named suite blocks and dedicated event summaries. This check runs offline.
