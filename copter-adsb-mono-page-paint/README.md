# ADS-B under Mono in a standalone WinForms host

The stock ADSB page painted in the private Xvfb framebuffer, and Mono continued dispatching UI work after the page switch. The image shows the toolbar, disabled identification fields, both parameter descriptions and two dropdowns reading Disabled. The two parameter headings received paint events but their rectangles stayed uniformly dark. [ADSB framebuffer](adsb-screen.png) / [Mandatory Hardware framebuffer](mandatory-screen.png)

| Measurement | Mandatory Hardware | ADSB |
| --- | ---: | ---: |
| Queued WM_PAINT messages for the page and descendants | 2 | 25 |
| Managed Paint callbacks for the page and descendants | 2 | 19 |
| Posted callbacks on the UI thread | 1 | 1 |
| Consecutive 150 ms timer ticks on the UI thread | 5 | 5 |
| Distinct RGB colors in the 900 × 650 framebuffer crop | 201 | 1,091 |
| Distinct RGB colors in the later DrawToBitmap image | 1 | 1 |
| Writes to the open memory-only transport | 0 | 0 |

Each heading received one queued WM_PAINT message and one managed Paint callback. ADSB Type occupied (16, 80, 800, 16) and Enable Avoidance using ADSB occupied (16, 169, 800, 16), measured in page coordinates. Every pixel in both rectangles was RGB (38, 39, 40). The release controls reported a white foreground and that same dark background, with DejaVu Sans at 9.75 points. The visible descriptions used the same foreground and background at 8.25 points. The identification-label crops contained 279 and 323 colors, the description crops contained 225 and 192, and each dropdown crop contained 111. These observations leave the missing heading glyphs unexplained. [Recorded geometry and events](facts.tsv) / [Label properties](adsb-label-style.tsv) / [Pixel measurements](observations.json)

## Comparison with Windows and the full application

Both standalone hosts loaded the same archived assemblies, used BackstageView.AddPage and ActivatePage on ConfigMandatory followed by ConfigADSB, and supplied ADSB_TYPE=0 and AVD_ENABLE=0 with the release backup metadata. Both ran the same page fixture, callback, timer and event-counting code. Windows reported 20 queued ADSB paint messages and 17 Paint callbacks. Its requested ADSB bitmap contained 565 colors. Mono uses different WinForms and font backends, and the Windows study captured requested pixels only. The two standalone runs agreed that UI-thread dispatch resumed. [Windows component study](../copter-adsb-native-page-paint/README.md)

The Mono interpreter ran as amd64 version 6.8.0.105 in a bubblewrap guest with Xvfb at 1280 × 800. Only loopback was present. It ran without a simulator or physical link. Observation ended before the harness copied the private Xvfb framebuffer file and then called DrawToBitmap. The two single-color requested images differ from the painted framebuffer. [Runtime](mono-version.txt) / [Interfaces](interfaces.txt) / [Requested ADSB bitmap](adsb-requested.png)

The integrated release on Mono previously returned from ActivatePage and retained a blank pane. This smaller host shows that the same release pages and Mono backend can dispatch and paint with two cached parameters. The standalone form omits full application startup, full parameter metadata, integration with a running vehicle connection and the complete application theme. The cause of the integrated blank pane remains open. [Full-application trace](../gui-original-copter-adsb-runtime-trace/README.md)

## Reproduce

From the repository root, run `python -B copter-adsb-mono-page-paint/verify.py` with Pillow to check the retained evidence. Inside Ubuntu-E with the existing private guest root, run `python3 -B copter-adsb-mono-page-paint/run-guest.py --replay` to compile a new probe, start an isolated Xvfb and compare both stages' event counts, geometry, label properties and pixels. The replay reconstructs the probe from the Windows comparator and changes its desktop check and capture method. Its temporary files are separate from the retained capture. [Guest launcher](run-guest.py) / [Guest command](capture.sh)
