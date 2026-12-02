# Stock MAVFTP parameter gap recovery

Mission Planner 1.3.83 connected to disarmed Copter SITL through a private loopback relay. The relay withheld one checksum-valid MAVLink burst reply. Its 110 data bytes started at offset 2,200. The complete simulator input stream and the forwarded stream differ by exactly that one packet. [Dropped packet](dropped.bin) · [Simulator stream](from-simulator.bin) · [Stock input stream](to-stock.bin) · [Stock output stream](from-stock.bin)

After continuing the burst, the stock client made two single-block reads at offset 2,200. Both replies matched the missing bytes. The 145 delivered burst replies and the repaired block covered offsets 0 through 15,971 without gaps. The reconstructed file contained 1,431 names and defaults. The released application showed rows in Full Parameter List. No second file open, burst restart, or ordinary parameter-list request appeared. [Stock tlog](vehicle-1.tlog.gz) · [Recovered list](recovered-grid.png)

The application logged `Done 0 2310` after the repaired block. The burst EOF packet reported 15,972, which was also the reconstructed file length. Stock sent an extra single-block read with offset `4294967295` and the simulator answered with a NAK carrying code 10. Both events are retained. [Release log](release.log) · [Relay event log](relay-events.jsonl)

The guest used the original portable application under Mono and a new profile with startup plugins disabled. All 99 vehicle heartbeats were disarmed. Two earlier attempts with the Mono interpreter stayed on the splash screen before opening the relay. The recorded run used standard Mono execution. The portable archive comparison matched all 1,317 files. This covers one lost burst reply on a connected TCP session. Recovery across disconnect or persistent loss remains open. [First startup attempt](run1-interp-splash/release.log) · [Second startup attempt](run2-interp-splash/release.log) · [Archive comparison](archive-comparison.json)

Run `python -B copter-stock-mavftp-gap/verify.py` from the repository root to reproduce the wire comparison and validation. `launch.py` requires the prepared private Ubuntu-E guest and the pinned Copter binary.
