# Missing altitude samples in Copter tracking reports

The project's tracking analyzer reported the **same 32,121 airborne roll samples and 0.1203° roll RMS error** with 804 measured airborne heights and with only the first and last of those heights. In the sparse case the analyzer spanned **80.299534 seconds** between height observations. The log still contained the same attitude data. The uninterrupted airborne classification came from the analyzer's interval rule, without intermediate height measurements in the sparse input.

| Input supplied to the original analyzer | Airborne heights | Largest gap between airborne heights | Roll samples | Reported altitude RMS |
| --- | ---: | ---: | ---: | ---: |
| Recorded control | 804 | 0.100793 s | 32,121 | 0.0191 m |
| First and last airborne height retained | 2 | 80.299534 s | 32,121 | 0.0029 m |
| All height records omitted | 0 | — | No roll row | No altitude row |

With every CTUN record removed, the CLI exited successfully and wrote only its 966-sample battery summary, although all 38,636 attitude records were still present. The analyzer identifies the Copter path from the CTUN schema. Its airborne time window starts and ends on the available above-threshold height records. The lower two-sample altitude RMS describes only those endpoints. [Analyzer](../research-tools/analyze-control-tracking.py) · [Results](results.json)

All three inputs were derived offline from the same archived Copter flight. The control retained the format, attitude, altitude and battery records needed for the five rows under study and reproduced all five published rows. An independent binary decoder checked the roll and altitude statistics, timestamps and record counts. The original stream ends with one byte of an unfinished header, after its last complete record. No log was altered in place. [Source log](../sitl-evidence/aerial-library-evidence/copter-logged-flight-00000001.BIN.gz) · [Published control report](../sitl-evidence/aerial-library-evidence/control-tracking.csv)

Run `python -B copter-tracking-log-dropout/replay.py --replay` in Linux with pymavlink installed for a fresh CLI comparison. Omitting the flag checks the saved rows directly from the pinned input bytes. [Replay](replay.py)
