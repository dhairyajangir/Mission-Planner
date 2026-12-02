# Persistent Copter battery parameters

The archived battery case recorded three non-default settings. Two new read-only boots used the same source-built Copter binary. The fresh boot used empty storage, and the seeded boot used an exact copy of the archived EEPROM. Neither independent client uplink contains a parameter write. [Archived result](../sitl-evidence/archive-copter-battery-failsafe/results.json) · [Read-only boots](run1/results.json)

| Name | Fresh boot or stock default | Seeded boot and stock readback |
| --- | ---: | ---: |
| `BATT_LOW_VOLT` | 10.5 V | 14.3 V |
| `BATT_LOW_TIMER` | 10 s | 2 s |
| `BATT_FS_LOW_ACT` | 0 | 1 |

The independent client received `14.300000190734863` on the wire for the REAL32 voltage. The stock list displayed `14.3`. In a separate connected observation, the stock client fetched a complete 16,010-byte parameter file, showed the three current values and defaults, disconnected, and fetched a second complete file after reconnecting to the same simulator. The two files reported 1,431 parameter names each. The selected values and defaults matched both times. [Before reconnect](stock/battery-before.png) · [Reconnect fetch](stock/reconnect-port.png) · [After reconnect](stock/battery-after.png) · [Action value before](stock/action-before.png) · [Action value after](stock/action-after.png)

The stock application ran under Mono in a fresh guest profile with startup plugins disabled. Only private loopback was available. The tlogs show 345 disarmed heartbeats and record no parameter writes. At first the raw-parameter warning covered the grid. The action log retains those attempts and the acknowledgement. All 1,317 archive files matched after the run. [Stock actions](stock/observation.log) · [First connection](stock/vehicle-1.tlog.gz) · [Second connection](stock/vehicle-2.tlog.gz) · [Archive comparison](stock/archive-comparison.json)

The prior write was performed by the archived simulator client. The stock actions here were reads and grid searches. This does not establish a stock GUI write followed by a reconnect or validate any real vehicle setting. Run `python -B copter-param-persistence/verify.py` from the repository root to reassemble both stock downloads and compare them to the independent reads.
