# Altitude during the two recorded Copter mission pauses

A [follow-up comparison of throttle inputs, controller targets and landing events](control-evidence.md) explains which altitude the vehicle was trying to maintain during each pause.

The first client's report did not save altitude during the pause. The vehicle's onboard log did. Its first relative-to-home altitude sample after entry into LOITER was 5.064 m. The last sample before the rejected return to AUTO was -0.033 m. Across those 53 samples the estimate ranged from -0.109 to 5.069 m. The simulator's ground-contact message preceded the rejection by 2.425 seconds. The vehicle logged disarm afterward. The client recorded the same rejection and marked its test failed. [First client report](../sitl-evidence/archive-copter-mission-resume/results.json) Â· [Onboard measurements](observations.json)

In the separately archived comparison, the first and last values were 5.069 m and 4.991 m. All 52 samples fell between 4.961 and 5.069 m. The onboard mode record shows that AUTO resumed before the later ground contact. Both runs used the same firmware binary. The onboard CMD records for all four mission items matched field for field before interruption. During the pause, each client reported sequence 2 throughout; only the successful run later reported progression to sequence 3. The traces establish altitude and event order in each run. These observations do not isolate the cause of the first descent. [Comparison client report](../sitl-evidence/archive-copter-mission-loiter-centered/results.json)

The verifier uses vehicle microseconds for mode entries, estimated altitude, rejection, ground contact and disarm. It reads the raw DataFlash files independently of the client event clock. Run `python -B copter-mission-pause-log-review/verify.py` from the repository root. [Verifier](verify.py)

## Which successful recording supplied the 52 samples?

Two separate runs each recorded 52 onboard altitude samples during the pause. Their clients each reported mission item 2 twenty times during the pause and later reported item 3. The mode entries and altitude minima distinguish the recordings. Times below use each vehicle's onboard clock.

| Successful archive | Pause mode | Pause entry to AUTO return (µs) | Relative altitude range (m) |
|---|---|---:|---:|
| `archive-copter-mission-loiter-centered` | LOITER (5) | 50,667,225 to 55,919,290 | 4.961–5.069 |
| `archive-copter-mission-resume-2` | BRAKE (17) | 50,689,716 to 55,939,282 | 4.958–5.069 |

The 4.961 m minimum and the paired comparison with the rejected LOITER run come from `archive-copter-mission-loiter-centered`. The verifier checks each client report and onboard file against its own SHA-256 digest. [LOITER client](../sitl-evidence/archive-copter-mission-loiter-centered/results.json) · [LOITER onboard file](../sitl-evidence/archive-copter-mission-loiter-centered/logs/00000001.BIN) · [BRAKE client](../sitl-evidence/archive-copter-mission-resume-2/results.json) · [BRAKE onboard file](../sitl-evidence/archive-copter-mission-resume-2/logs/00000001.BIN)
