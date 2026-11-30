# Populated Copter rally list after restart

Two rally points survived a restart of the archived source-built Copter SITL. A fresh process booted a disposable copy of the earlier fence/rally rejection run's 16 KiB EEPROM. Before any write request, a standalone MAVLink 2 client requested mission type 2 and received count 2 with both entries. The six fields retained per point by the earlier client matched after restart.

| Sequence | Latitude (degrees) | Longitude (degrees) | Relative altitude |
| --- | ---: | ---: | ---: |
| 0 | −35.3627610 | 149.1652300 | 20 m |
| 1 | −35.3622610 | 149.1662300 | 20 m |

The client and firmware ran in a network namespace with only loopback. Copter reported disarmed at both ends of the readback. The raw uplink contains one heartbeat, the rally list request, two item requests and the download acknowledgement. The copied EEPROM changed during boot, but its four rally storage regions matched the input byte-for-byte. The archived source image kept its original hash. [Earlier result](../sitl-evidence/archive-fence-rally-rejection/results.json) · [New result](run2/result.json) · [Packets to SITL](run2/uplink.bin) · [Packets from SITL](run2/downlink.bin)

Run 1 returned both points, but the recorder hashed its buffered downlink before flushing. Run 2 opened both captures unbuffered and recorded the uplink. The first result and packet file are retained. [First run](run1/result.json) · [Run harness](run.py)

## Mission Planner PLAN

A separate disposable guest ran the released application under Mono with only loopback and startup plugins disabled. The first list download occurred during connection before opening PLAN. Selecting Rally displayed two rows and two markers from that download. Pressing Read showed a confirmation because the grid already had rows. Confirming started a second mission-type-2 download, and both rows remained visible. The returned fields in both transfers matched the standalone restart readback. The 161 recorded heartbeats all reported disarmed. The protocol log contained no mission or parameter write. The release comparison matched 1,317 files after the run. [Rally selected](stock-plan/rally-ready.png) · [Read prompt](stock-plan/rally-read.png) · [Grid after confirmation](stock-plan/rally-read-confirmed.png) · [Telemetry](stock-plan/vehicle.tlog.gz)

The map markers were visible over the guest's unavailable offline tiles. The run checked the PLAN selector and Read control with one populated list. Native Windows display, the separate rally context-menu action and rally writes remain outside this capture.

Run `python -B copter-rally-restart-readback/verify.py` and `python -B copter-rally-restart-readback/verify_plan.py` from the repository root with `pymavlink` available in `sitl-evidence/python`. Pass the research checkout path as an argument when using a sparse worktree.
