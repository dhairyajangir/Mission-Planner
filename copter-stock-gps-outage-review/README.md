# GPS fix loss and recovery in the stock Log Browser

Mission Planner 1.3.83 drew the recorded fall from GPS status 6 to 1 and return to 6 when the operator selected **DATA → DataFlash Logs → Review a Log → GPS → 0 → Status**. The outage graph shows a low plateau between two high segments. The same-build nominal recording stayed at 6. Both files were opened read-only in separate disconnected Linux/Mono application sessions. [Outage graph](outage/graph.png) · [Control graph](control/graph.png) · [DATA menu](outage/dataflash.png) · [GPS fields](outage/fields.png)

| Copter recording | Status-6 records | Status-1 records | What the operator sees |
|---|---:|---:|---|
| [Extended outage](../sitl-evidence/archive-copter-gps-loss/logs/00000001.BIN) | 121 | 126 | Full 6 → 1 → 6 trace. Legend minimum 1, maximum 6 and mean 3.44. |
| [Nominal flight](../sitl-evidence/archive-copter-flight-3/logs/00000001.BIN) | 182 | 0 | Flat trace at 6. |

The first no-fix sample came at 48.809635 s on the vehicle boot clock. The first subsequent status-6 sample came at 74.009551 s, a 25.199916 s interval. The original GPS instance and file hashes match the comparison that independently checked the receiver and both EKF3 cores. The nominal run used the same simulator binary and a different flight timeline. [Input evidence](../copter-vehicle-health-reporting/README.md) · [Retained graph selection](outage/release-excerpt.log)

The chart connects adjacent samples with lines. Its slopes at the two transitions do not supply intermediate fix statuses. The mean across all 247 records rounds to 3.45. Omitting the first record gives 3.44, consistent with the released ZedGraph legend calculation previously traced for the altitude chart. [Legend analysis](../gui-original-copter-log-browser/README.md#legend-and-recorded-values)

Both stock windows identified the mounted input as `downloaded.bin`. Each guest logged its input digest and the release's `GraphItem: GPS Status 0` entry. All 1,317 distributed files matched the portable archive after each session. Mode, Error, Event and MSG annotations were hidden through ordinary checkboxes so the plotted field and its legend could be read. [Outage session](outage/observation.log) · [Control session](control/observation.log) · [Outage release check](outage/archive-comparison.json) · [Control release check](control/archive-comparison.json)

The two controlled outages retain onboard DataFlash files and selected client event fields. Neither archive includes a timestamped MAVLink recording for the stock Telemetry Logs player. These captures establish what operators can review after the flight. They leave the live DATA HUD's response to this GPS outage open.

Two early guests stopped before selecting a file. A later outage attempt reached the stock **Scanning File** dialog and ended before the GPS tree populated. The final observer waited for the filename-bearing Log Browser window and confirmed that the loading dialog had closed. [Earlier DATA menu](first-dataflash.png) · [Scanning dialog](first-review.png)

Run `python -B copter-stock-gps-outage-review/verify.py` to check the file identities, decode GPS status directly from both binaries, and compare the retained graph pixels. To repeat the GUI exercise in the prepared Ubuntu-E environment, run `python3 -B copter-stock-gps-outage-review/run.py outage` or `control` with a fresh output location. The script preserves existing result directories. [Observer](run.py) · [Verifier](verify.py)
