# The archived Copter report in the released viewer

The Mission Planner 1.3.83 report form contained 1,086 characters when it opened the archived Copter report in a private Mono/Xvfb session. Calling the release's theme method gave the text box a white foreground and a white background. All 246,218 pixels in the measured interior rectangle were white. In a fresh process, omitting that one call produced black text on white, and the framebuffer showed the header, the reported failures and the final displayed test, Empty. [Themed window](top.png) · [Unthemed control](plain.png) · [Text read from the control](report-text.txt)

| Capture | Input | Caret index | Selected characters | Nonwhite pixels in crop |
| --- | --- | ---: | ---: | ---: |
| [Themed, start](top.png) | Ctrl+Home | 0 | 0 | 0 |
| [Themed, end](bottom.png) | Ctrl+End | 1086 | 0 | 0 |
| [Themed, select attempt](selected.png) | Ctrl+A | 0 | 0 | 0 |
| [Unthemed, start](plain.png) | Ctrl+Home | 0 | 0 | 28,186 |

Both processes used the original XML reader and report form from the portable executable. The theme call matched the Flight Data handler. The standalone process used the theme defaults available without the main application's startup or saved user preferences. Each capture copied Xvfb's framebuffer after the window became visible and received a keyboard event. The measured rectangle starts at (40, 40) and is 602 × 409 pixels, inside the text box in both windows. These captures establish a component-level difference on 64-bit Mono 6.8.0.105. The appearance of a successful full-app analysis on Windows or Mono remains unverified. [Harness](ReportWindow.cs) · [Capture sequence](capture.sh) · [Runtime](runtime.txt)

The XML originated in the project's earlier Python 3 adaptation of the analysis scripts. It records 17 results. The released reader supplied the first 16 to the form and omitted the last result, VCC. The earlier Windows component probe varied the input to isolate that reader behavior. This run reused the archived XML to test rendering. [Original fixture](../sitl-evidence/loganalyzer-run/analysis.xml) · [Earlier parser controls](../copter-log-report-results/README.md)

## What the original application opens

Flight Data's Auto Analysis picker advertises LOG and BIN files. Its click handler calls `CheckLogFile` before looking for XML. Only then does it check the returned path, parse results, construct the report form, apply the theme and show it. The handler provides no direct import of a saved XML report. The archived portable release contains no analyzer ZIP or `runner.exe`. In the earlier disconnected full-app run, selecting a Copter LOG produced “Failed to download LogAnalyzer” followed by “Bad input file.” This component study displayed historical output without invoking the external analyzer. [Release instructions](release-il.txt) · [Original full-app evidence](../gui-original-log-analyzer/README.md)

The released helper also limits what a displayed report establishes about its provenance. If the download fails and there is no cached runner, the helper returns an empty string. If control reaches the runner attempt, the helper returns the expected LOG path plus `.xml` after the wait or after its process-error dialog. It does not check the exit code, remove an older sidecar or check that the sidecar was freshly written. A pre-existing sidecar could therefore pass the caller's existence check in that branch. The standalone run made no attempt to reproduce stale-file acceptance. [Release helper and caller instructions](release-il.txt)

## Verification

From the archive root, run `python -B copter-offline-log-report-audit/verify.py` with Pillow installed. On Windows, add `--replay-il` to rebuild the Cecil reader and compare the captured release instructions.

To repeat the window observation in the existing Ubuntu-E research environment, run `python3 -B copter-offline-log-report-audit/run.py --out /tmp/report-window-check` from the mounted archive root. Run the verifier with `--out /tmp/report-window-check` in an environment with Pillow. The capture requires the existing guest root at `/tmp/mission-planner-original-gui-nov21/root`, its Mono/Xvfb tools and host ImageMagick. Bubblewrap gives the guest its own network namespace and X server. The only recorded network interface was loopback. [Launcher](run.py) · [Checks](verify.py) · [Guest interfaces](interfaces.txt)
