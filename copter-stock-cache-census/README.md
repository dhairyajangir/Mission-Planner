# Full stock parameter exports and cache snapshots

The stock Full Parameter List exported all 1,431 names from a disarmed Copter simulator before and after reconnect. Each connection downloaded a 16,010-byte packed file. The guest also copied the stock application's own `param.json` after each export. The three name sets agreed within each connection. [First grid](before.param) · [First cache](before-cache.json) · [Second grid](after.param) · [Second cache](after-cache.json)

At the stock display's seven significant digits, the first grid matched all packed values. The second grid matched 1,430 packed values and showed `STAT_RUNTIME=251`, which arrived in a later scalar notification. The cache represented an independently timed state.

| Connection | Param | Packed current | Grid export | Latest value retained in the cache | Packed / cache default |
| --- | --- | ---: | ---: | ---: | --- |
| Before | `BARO1_GND_PRESS` | 94502.828125 | 94502.83 | 101325.1 | 0 / null |
| Before | `BARO2_GND_PRESS` | 94502.90625 | 94502.91 | 101326.2 | 0 / null |
| Before | `STAT_RUNTIME` | 66 | 66 | 189 | 0 / null |
| After | `STAT_RUNTIME` | 220 | 251 | 344 | 0 / null |

Each changed cache value matches a later `PARAM_VALUE` notification from its own connection. All other cache values agree with the packed current values after the release's REAL32 rounding. All other default values agree exactly. The scalar message handler creates a replacement parameter object without passing its prior default. The cache writer serializes the parameter list on a timer, while the grid export reads the grid cells. [Packed downloads and later notifications](vehicle-1.tlog.gz) · [Reconnect telemetry](vehicle-2.tlog.gz) · [Scalar update handler](../mission-planner-1.3.83-source/ExtLibs/ArduPilot/Mavlink/MAVLinkInterface.cs#L5758) · [Cache writer](../mission-planner-1.3.83-source/ExtLibs/ArduPilot/Mavlink/MAVState.cs#L69) · [Grid export](../mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigRawParams.cs#L224)

Both connections used the same private simulator. The stock Mono guest used a fresh profile with startup plugins disabled. The tlogs contain 307 disarmed heartbeats and no parameter write. The archive comparison matched all 1,317 release files. The first attempt to confirm the enlarged second save dialog missed its moved Save button. The window tree and both actions are retained. [Observed actions](observation.log) · [Shifted dialog](run2-save-dialog-shifted/windows-after-saved.txt) · [Archive comparison](archive-comparison.json)

Run `python -B copter-stock-cache-census/verify.py` to check the complete name sets, both packed transfers, both cache and grid snapshots, and the differences above.
