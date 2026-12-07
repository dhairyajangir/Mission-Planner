# Copter sensor-fault archive review

Three completed simulator runs contain an intentional sensor interruption, a vehicle-reported protective response and a final disarmed status. The archived notes, results and sampled telemetry for each case came from the same observer. Their agreement checks the ordering and transcription of the messages. These records do not supply a second receiver or a native Mission Planner display.

| Matrix workflow | Evidence qualifying for L3+fault | Limit |
| --- | --- | --- |
| ZigZag auto flight | The vehicle reported an active segment before the interruption, announced the first line and then reported position loss and a change to LAND. The ordinary three-line comparison reached every line and returned to manual control. | One fault run. The control was a separate session. |
| Fence backup recovery | The archive contains an initial protective response, an intentional sensor loss during the recorded recovery case, an estimator warning, a recovery message and terminal disarm. | Multiple safety functions were active. The record only supports the combined observed outcome. |
| Fence distance response | The planned fault case recorded loss of sensor input, an estimator response, a subsequent fence notification and terminal disarm. | Individual controller contributions to the final mode cannot be assigned solely from the terminal heartbeat. |

The [retained vehicle messages](vehicle-messages.json) give the exact status text, its line in the source notes and the terminal state. The [input manifest](source-sha256.json) identifies the three result files, their contemporaneous notes and sampled tracks, and the ordinary ZigZag comparison. Run `python -B copter-archived-protective-responses/verify.py` in the research checkout to compare their hashes and replay these claims. All three admissions are limited to the matrix criterion.
