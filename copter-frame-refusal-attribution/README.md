# Three class-15 frame refusals

Each of the three refused simulator recordings contains an opening onboard `PARM` record with `SCR_ENABLE` value **0** and effective default **0**. Each matched follow-up contains **1** for both fields. All three initial summaries report “PreArm: Motors: Check frame class and type,” a final acknowledgment result of 4, and zero counted flights. Each follow-up reports acknowledgment result 0 and one counted flight. [Initial summaries and recordings](../sitl-evidence/copter-variants/) · [Follow-ups](../sitl-evidence/copter-variants-scripted/)

The runner recorded the same model and the same list of frame-default files in each pair. All six summaries report that every listed file was present. None of the listed files assigns `SCR_ENABLE`. The runner's ordinary setup leaves scripting at its default. Its optional setup adds a script, changes the effective default, and restarts the simulator. The recorded preflight boot counts are 1 for every refusal and 2 for every follow-up. This evidence establishes a configuration difference. It provides no evidence that the initial operator deliberately withheld a prerequisite to test the refusal or that any single setup change accounted for the later acceptance. [Runner source](../research-tools/sitl-copter-variants.py) · [Earlier execution account](../ArduPilot-Aerial-Library-Execution-Trace.md#L481)

| Frame | Initial archive time, UTC | Follow-up archive time, UTC |
| --- | --- | --- |
| `dotriaconta_octaquad_x` | 10:32:44 | 10:58:43 |
| `hexadeca-octa` | 10:35:54 | 11:02:33 |
| `hexadeca-octa-cwx` | 10:39:01 | 11:06:24 |

The times are from the six gzip headers dated November 10, 2026. They establish the ordering of the packed artifacts. The simulation events use their own clocks. The prior frame audit matched the recording hashes and firmware records to `ArduCopter V4.8.0-dev (15a10bb4)`. [Frame audit](../copter-frame-evidence-audit/README.md)

Run `python -B copter-frame-refusal-attribution/verify.py` from the repository root. The [verifier](verify.py) checks the gzip hashes and timestamps, reads the original DataFlash field layouts and effective values, and joins them to the named run summaries. All inputs are archived.
