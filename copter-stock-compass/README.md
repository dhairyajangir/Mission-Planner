# Stock Compass display of archived calibration reports

The fixture uses the single-sensor case in the archived `SITLCompassCalibration` suite transcript. The three payloads are the final 99% progress update, the status-10 result, and the subsequent successful report. The recorded values are reused in fresh MAVLink envelopes. The peer answers the stock client on private loopback using a fixed 1,431-parameter Copter profile. It does not change the cache when the stock client clicks Start, Cancel or Accept. [Payloads](reports.json) · [Peer source](peer.py) · [Peer events](stock/vehicle-events.jsonl)

| Stock action or fixture event | Observed result |
| --- | --- |
| First Start and progress report | Mag 1 showed 99% and the text read `id:0 99%`. |
| Status-10 report | The bar filled, the indicator turned green, and the result text ended in `10`. |
| Cancel, second Start and success report | The bar filled and the indicator turned green with `MAG_CAL_SUCCESS` in the result text. |
| Accept | Stock sent `DO_ACCEPT_MAG_CAL` and the peer acknowledged it. Stock sent no fresh offset request after Accept. |

The two reports displayed the same rounded offsets of 100.0, 200.0 and 300.0. Their full-precision values differ and are retained. The tlog contains 168 disarmed heartbeats from the scripted peer and no parameter writes. The portable archive comparison matched all 1,317 original files after the run. The fresh Mono profile disabled startup plugins. The earlier launcher that failed to parse is retained. [Stock observations](stock/observation.log) · [Archive comparison](stock/archive-comparison.json) · [Failed launcher](run1-launch-syntax/launch.py.txt)

The archived firmware suite verified the fitted values after its own acceptance command. This run exercised the stock display and its command path with a fixture ACK. It leaves fresh firmware offset readback after a stock Accept unverified. [Archived suite case](../sitl-evidence/autotest/Copter-rerun1.log.gz)

Run `python -B copter-stock-compass/verify.py` to check the retained frames, command sequence, isolation markers, and screenshots. Pass the phase2 source checkout as an argument to also compare the replay fixture to the archived suite transcript and rerun its offset checks. The launcher uses that checkout's prepared guest root and previous scripted peer.
