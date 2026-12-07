# Altitude during the two recorded Copter mission pauses

A [follow-up comparison of throttle inputs, controller targets and landing events](control-evidence.md) explains which altitude the vehicle was trying to maintain during each pause.

The first client's report did not save altitude during the pause. The vehicle's onboard log did. Its first relative-to-home altitude sample after entry into LOITER was 5.064 m. The last sample before the rejected return to AUTO was -0.033 m. Across those 53 samples the estimate ranged from -0.109 to 5.069 m. The simulator's ground-contact message preceded the rejection by 2.425 seconds. The vehicle logged disarm afterward. The client recorded the same rejection and marked its test failed. [First client report](../sitl-evidence/archive-copter-mission-resume/results.json) Â· [Onboard measurements](observations.json)

In the separately archived comparison, the first and last values were 5.069 m and 4.991 m. All 52 samples fell between 4.961 and 5.069 m. The onboard mode record shows that AUTO resumed before the later ground contact. Both runs used the same firmware binary. The onboard CMD records for all four mission items matched field for field before interruption. During the pause, all sampled current-sequence reports identified item 2. Only the successful run later reported progression to item 3. The traces establish altitude and event order in each run. These observations do not isolate the cause of the first descent. [Comparison client report](../sitl-evidence/archive-copter-mission-loiter-centered/results.json)

The verifier uses vehicle microseconds for mode entries, estimated altitude, rejection, ground contact and disarm. It reads the raw DataFlash files independently of the client event clock. Run `python -B copter-mission-pause-log-review/verify.py` from the repository root. [Verifier](verify.py)

## What the client actually observed

Both clients labeled the end of a heartbeat wait `AUTO_resumed` and saved a separate Boolean result. In the rejected run that label appears at client time **76.974 s with `observed: false`**, after a 20-second wait for AUTO. The status list contains “Auto: Missing Takeoff Cmd” and “Mode change to Auto failed: init failed” without receipt times. The onboard log places the rejection **5.247067 s** after LOITER entry and records no subsequent AUTO entry. The 25.414 s between the client’s two mode labels includes the unsuccessful wait. Neither report records a pause/resume command ACK. Its accepted ACK field belongs to the earlier mission upload. [Rejected client report](../sitl-evidence/archive-copter-mission-resume/results.json) · [Heartbeat test](../sitl-evidence/copter-mission-resume-probe.py#L156) · [Onboard comparison](observations.json)

The successful client observed LOITER at **51.597 s** and AUTO at **56.850 s**. Its two heartbeat observations were **5.253 s** apart. The vehicle’s own two mode entries were **5.252065 s** apart on its separate clock. Item 2 appeared in all 20 pause-phase sequence reports, sampled 246–256 ms apart. The rejected case had 21 such reports, 246–252 ms apart. The sequence is known at those sample times. Events between samples are unobserved. After the successful return, the last sampled current item 2 was at 70.843 s, the item-2 reached notice at 70.978 s, and the first sampled current item 3 at 71.096 s. Those are client receipt times. The exact internal sequence-change instant is unobserved. [Successful client report](../sitl-evidence/archive-copter-mission-loiter-centered/results.json) · [Heartbeat test](../sitl-evidence/copter-mission-loiter-centered.py#L174) · [Onboard file](../sitl-evidence/archive-copter-mission-loiter-centered/logs/00000001.BIN)

## Which successful recording supplied the 52 samples?

Two separate runs each recorded 52 onboard altitude samples during the pause. Their clients each reported mission item 2 twenty times during the pause and later reported item 3. The mode entries and altitude minima distinguish the recordings. Times below use each vehicle's onboard clock.

| Successful archive | Pause mode | Pause entry to AUTO return (µs) | Relative altitude range (m) |
|---|---|---:|---:|
| `archive-copter-mission-loiter-centered` | LOITER (5) | 50,667,225 to 55,919,290 | 4.961–5.069 |
| `archive-copter-mission-resume-2` | BRAKE (17) | 50,689,716 to 55,939,282 | 4.958–5.069 |

The 4.961 m minimum and the paired comparison with the rejected LOITER run come from `archive-copter-mission-loiter-centered`. The verifier checks each client report and onboard file against its own SHA-256 digest. [LOITER client](../sitl-evidence/archive-copter-mission-loiter-centered/results.json) · [LOITER onboard file](../sitl-evidence/archive-copter-mission-loiter-centered/logs/00000001.BIN) · [BRAKE client](../sitl-evidence/archive-copter-mission-resume-2/results.json) · [BRAKE onboard file](../sitl-evidence/archive-copter-mission-resume-2/logs/00000001.BIN)
