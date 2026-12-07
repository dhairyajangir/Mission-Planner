# ADS-B page painting on a private Windows desktop

Mission Planner's 1.3.83 ADSB component handled Windows paint messages on a private desktop. The identification labels and both parameter headings each received a queued WM_PAINT and raised a managed Paint callback after the stock BackstageView switched pages. The UI thread also ran a posted callback and five consecutive 150 ms timer ticks. The same harness first activated Mandatory Hardware as a reference.

| Native control measurement | Mandatory Hardware | ADSB |
| --- | ---: | ---: |
| Client size | 900 × 650 | 900 × 650 |
| Queued WM_PAINT messages for the page and descendants | 4 | 20 |
| Managed Paint callbacks for the page and descendants | 4 | 17 |
| Distinct RGB colors in the explicitly requested bitmap | 45 | 565 |
| Writes to the in-memory transport | 0 | 0 |

The controls were visible within their page bounds. The identification fields inherited the disabled state of their designer panel. Both enabled parameter dropdowns displayed Disabled, the label for cached value zero.

| ADSB label | Page-relative x, y | Width × height | Enabled | Queued WM_PAINT / managed Paint |
| --- | --- | --- | --- | --- |
| Flight Identification | 17, 40 | 102 × 17 | No | 1 / 1 |
| Aircraft Registration | 322, 41 | 104 × 17 | No | 1 / 1 |
| ADSB Type (ADSB_TYPE) | 16, 80 | 816 × 16 | Yes | 1 / 1 |
| Enable Avoidance using ADSB (AVD_ENABLE) | 16, 169 | 816 × 16 | Yes | 1 / 1 |

The Windows message loop delivered paint events before the harness requested an image. The observation window ended before the call to DrawToBitmap. The two PNGs contain that explicit rendering to memory. Screen presentation on a user's desktop was outside the measurement. [Mandatory Hardware requested bitmap](mandatory-requested.png) / [ADSB requested bitmap](adsb-requested.png) / [Control geometry, events and hashes](observations.json)

## Runtime and scope

The 64-bit probe loaded the archived MissionPlanner.exe assembly (1.3.9384.38250), MissionPlanner.Controls.dll and their dependencies into Microsoft .NET Framework CLR v4.0.30319, runtime 4.0.30319.42000. It created an STA form and called the original BackstageView.AddPage and ActivatePage methods. Windows created the process on a uniquely named, newly created desktop. Before creating controls, the process verified that its UI thread was assigned to that desktop. The launcher never switches desktops.

The harness provided two zero-valued parameters, ADSB_TYPE and AVD_ENABLE, plus their metadata from the release backup XML, a temporary settings directory and an open memory-only transport. It ran the two pages in a standalone form with default component styling. MainV2 application startup, traffic from a simulator, physical hardware, full-application theme setup and the previous Mono/X11 failure were outside the test. The retained [Linux release trace](../gui-original-copter-adsb-runtime-trace/README.md) still documents a blank full-application pane after the page switch returned there.

## Reproduce

Run `python -B copter-adsb-native-page-paint/replay.py` from the archive root for the saved evidence. On Windows, `--replay` creates another private desktop, builds the component harness against the portable assemblies, checks live UI-thread and per-label paint assertions and compares the requested image pixels with the capture. Font, DPI and runtime changes can affect a pixel-exact comparison. Requires Python, Pillow, the .NET Framework x64 compiler and permission to create a private desktop. [Harness](PagePaint.cs) / [Launcher and verifier](replay.py)
