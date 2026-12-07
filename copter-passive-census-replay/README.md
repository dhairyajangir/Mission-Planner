# A receive gap in the passive Copter message census

The original census counter returned zero packets after five consecutive one-second receive timeouts. It returned 657 packets in the five-second window starting immediately afterward. This gap exists in the original timestamped Mission Planner file. The replay reads a local file, checks its SHA-256, decodes all 82,885 MAVLink frames, and supplies the 1/1 downlink to the counter. The other 1,776 frames came from the ground station. All 1,215 vehicle heartbeats reported a disarmed quadrotor. The file comes from the separate LED readback study, which used an active ground station. [Preserved recording](../gui-original-copter-led-readback/vehicle.tlog.gz) · [Recording provenance](../gui-original-copter-led-readback/README.md)

## Recorded interval

The largest space between adjacent vehicle records was 5.236849 seconds. Its endpoint packet sequence numbers were 95 and 96. The two ATTITUDE records bracketing the gap were 5.381967 seconds apart on the file clock but only 250 ms apart in their onboard timestamps. The recorder had no downlink entry in that interval. These two clocks and the adjacent sequence numbers leave the physical cause unresolved. [Timestamps and per-message counts](results.json)

| Window relative to the gap | Nominal duration | Messages counted | Heartbeats | One-second receive timeouts | Elapsed file-clock time |
|---|---:|---:|---:|---:|---:|
| Before | 5 s | 327 | 5 | 2 | 5.999999 s |
| Inside | 5 s | 0 | 0 | 5 | 5.000000 s |
| After | 5 s | 657 | 10 | 0 | 5.061328 s |

## Matched file-only interruption

In an earlier populated interval of the same file, the replay withheld 327 CRC-validated downlink packets from the reader for exactly five seconds. The unchanged file and clock supplied the comparison. With complete input, the original counter returned 328 packets including five heartbeats. With input withheld, it returned zero after five timeouts. In the following aligned window the two file views returned identical counts for all 31 message types, totaling 331 packets including five heartbeats. The 327 withheld records are a controlled test input. The five-second gap above is an observation from the unmodified recording.

The full-input count included one packet arriving 151.267 ms past the nominal deadline. The counter checks the deadline before each blocking receive and counts a packet when the receive returns. A timeout can also extend the window. Each comparison starts with a fresh cursor at the same file timestamp, so adjacent window totals can overlap at the boundary. Summing them would double-count some observations. [Original count function, lines 67–77](../research-tools/sitl-mavlink-census.py#L67) · [Replay adapter and independent tally](verify.py)

## Historical census

The original Copter survey retained seven message types and counts of 108 and 70 heartbeats in nominal 60- and 30-second windows. The collectors slept for 45 and 40 seconds before those windows and did not drain the receiver at either boundary. The CSV has aggregate counts and nominal rates. It lacks individual arrival timestamps, queue depth and source timestamps needed to reconstruct those windows or establish transmitter cadence. The present test establishes how the original passive counting function handles unavailable input. It cannot identify any outage in the original survey. [Collector](../research-tools/sitl-mavlink-census.py#L92) · [Historical CSV](../sitl-evidence/mavlink-census/mavlink-census.csv) · [Historical notes](../sitl-evidence/mavlink-census/mavlink-census-notes.txt)

Run `python -B copter-passive-census-replay/verify.py` from the repository root. The verifier extracts only the pinned `count` function, runs it against a timestamp-driven file reader, compares each result to a separate tally, and checks all values against the frozen output. The file reader models blocking up to the requested timeout. This test does not measure operating-system scheduling, a transmitter, or network delivery.
