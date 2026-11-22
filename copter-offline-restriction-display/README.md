# The offline restriction overlay on Flight Data

Mission Planner 1.3.83 displayed a fictional restricted-area triangle in its original, disconnected Flight Data window on Mono. At startup zoom 12.0, the stock loader read the local fixture, constructed its named polygon and returned from the Flight Data overlay event. The first settled map crop matched the empty-input control pixel for pixel. Clicking the normal zoom increment changed the display to 12.5. The triangle then appeared with a purple outline and translucent blue fill. The empty-input window showed only the offline map background at both zoom levels.

| Stock window | Local fictional triangle | Empty local input |
| --- | --- | --- |
| Startup at zoom 12.0 | [First map](synthetic.png) | [Matched map](empty.png) |
| After one click, zoom 12.5 | [Visible triangle](synthetic-zoomed.png) | [Matched map](empty-zoomed.png) |

The verifier compares a 741 × 378-pixel rectangle inside the map at each zoom. At 12.5, 76,992 pixels differed between cases. The difference was confined to a 508 × 313-pixel rectangle. The synthetic window had 6,500 pixels of exact purple, and the control had zero. A sample inside the triangle changed from gray (128, 128, 128) to (113, 113, 143). The tile-error messages in both windows report unavailable map imagery. They convey no restriction-data status.

## Release route and limits

The released main window queues a background restriction scan on load. The scanner looks for local KMZ files and parses KML. Flight Data subscribes to the overlay event and posts the overlay addition to the UI thread. In both runs, method traces show the scan and the event handler returning. Only the fixture run entered the local KML loader and created the polygon named `fictional-triangle`. The source assigns the polygon a purple stroke and blue fill. [Compiled route](release-route.txt) · [Fixture trace](synthetic-methods.txt) · [Empty-input trace](empty-methods.txt)

Each session started the original executable in a fresh private Ubuntu-E/Mono Xvfb guest. The two sessions had identical settings, including a synthetic map center and disabled optional plugins. Only the local restriction inputs differed. The portable archive's real restriction datasets were excluded from both test copies. The guest had only loopback, no vehicle session and no fetched map imagery. Screenshots came from the Xvfb framebuffer. The visible result supports `mp-module:NoFly` for this local-data display route. Real data coverage and currency, regional services, vehicle behavior, and the reason the first view lacked the outline remain outside this observation. [Fixture](synthetic.kml) · [Launcher](run.py)

Run `python -B copter-offline-restriction-display/verify.py` from the archive root with Pillow installed. On Windows, `--replay-il` recompiles the Cecil reader and compares the release instructions. In the existing Ubuntu-E environment, `python3 -B copter-offline-restriction-display/run.py --out /tmp/restriction-display-check` repeats both private sessions. It requires the archived release, the earlier offline Grid harness's startup script, ImageMagick and the existing guest root at `/tmp/mission-planner-original-gui-nov21/root`. The verifier's exact pixel counts describe the retained captures at this screen size and runtime. [Verifier](verify.py)
