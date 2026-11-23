# What the stock DATA page showed during link loss and recovery

Mission Planner 1.3.83 showed a crossed link-quality indicator while the TCP socket was still open. The toolbar still read **DISCONNECT**. After the relay closed the GUI socket, the toolbar changed to **CONNECT**. The operator reconnected to the same running, disarmed multicopter simulator through the stock host and port dialogs. The HUD returned to **100%**, its clock advanced, and the toolbar again read **DISCONNECT**.

| Stock framebuffer | Time from start of withholding | Link indicator | Connection toolbar | HUD clock |
|---|---:|---|---|---|
| [Healthy](visible-hud/healthy.png) | −0.558 s | Green, 100% | DISCONNECT | 18:57:13 |
| [Stale](visible-hud/stale.png) | +14.999 s | Crossed | DISCONNECT | 18:57:15 |
| [Closed](visible-hud/closed.png) | +22.131 s | Crossed | CONNECT | 18:57:15 |
| [Restored](visible-hud/restored.png) | +54.406 s | Green, 100% | DISCONNECT | 18:58:09 |
| [Confirmed](visible-hud/confirmed.png) | +59.514 s | Green, 100% | DISCONNECT | 18:58:14 |

These are screenshot times. The first crossed frame precedes socket closure by 0.189 s. The relay kept the simulator socket open and allowed a second GUI connection at +22.234 s. The operator clicked the toolbar at +33.205 s and submitted the private endpoint through the stock dialogs. The relay accepted the second session at +38.377 s. This records a manual reconnect. The captured frames bound the changes visible to the operator. They do not establish the instant the application first painted each state. [Relay events](visible-hud/link.log) · [GUI input and capture times](visible-hud/actions.log) · [Host](visible-hud/host-1-input.png) · [Port](visible-hud/port-1-input.png)

The HUD clock was 15 whole seconds behind the guest capture time in the stale frame and 22 seconds behind in the closed frame. Both post-reconnect readings matched the guest capture time to the displayed second. In contrast, the vehicle’s last forwarded `SYSTEM_TIME` before withholding was 18:56:54.906687 UTC. During the combined outage the relay recorded 77 more vehicle time messages spanning 18:56:56.710965–18:57:34.711606 UTC and forwarded none of them. Even the final forwarded vehicle time in session two, 18:57:55.823991 UTC, preceded both restored HUD readings. The relay streams carry vehicle time fields but lack a guest arrival timestamp per message. [Capture times](visible-hud/actions.log) · [First downlink](visible-hud/down-1.bin.gz) · [Withheld messages](visible-hud/during-1.bin.gz) · [Second downlink](visible-hud/down-2.bin.gz)

Mission Planner binds the HUD clock to `CurrentState.datetime`. On its live-link read path the application assigns the local clock before waiting for input. It stores `SYSTEM_TIME.time_unix_usec` separately as `gpstime`. This explains why the HUD clock can match the guest clock after reconnection even when the vehicle reports a different time. A displayed second cannot identify the precise receipt time of the last packet. [HUD binding](../mission-planner-1.3.83-source/GCSViews/FlightData.Designer.cs#L362) · [Live-link reader](../mission-planner-1.3.83-source/ExtLibs/ArduPilot/Mavlink/MAVLinkInterface.cs#L4718) · [Vehicle time handling](../mission-planner-1.3.83-source/ExtLibs/ArduPilot/CurrentState.cs#L2597)

## Independent traffic evidence

| Capture | Disarmed quadrotor heartbeats from system 1, component 1 | ATTITUDE boot time, first–last |
|---|---:|---:|
| [First GUI session](visible-hud/down-1.bin.gz) | 16 | 2,622–13,372 ms |
| [Combined withholding and closure interval](visible-hud/during-1.bin.gz) | 38 | 14,884–52,884 ms |
| [Second GUI session](visible-hud/down-2.bin.gz) | 22 | 53,134–74,134 ms |

All 76 decoded vehicle heartbeats were disarmed. The retained first downlink also contains five groups classified as BAD_DATA by the decoder. Both recorded uplinks contain heartbeats, requests and file-transfer traffic. Command messages consisted of requests for messages, capabilities and the banner. During withholding, the relay discarded GUI bytes before logging and forwarded none. The intervening downlink spans withholding and closure together. The stock log records two TCP opens at the same local endpoint and two selections of system 1, component 1. The experiment used the isolated simulator only. [First uplink](visible-hud/up-1.bin.gz) · [Second uplink](visible-hud/up-2.bin.gz) · [Stock log](visible-hud/release-excerpt.log) · [Decoder](wire.py) · [Relay](relay.c)

The original archive comparison matched all 1,317 distribution files. The simulator executable had SHA-256 `24afb2e186bcdf66c66d7cb5b88fb7afeaa2a0b89bf63c9d58e4fb2029ac2b54`. The disposable profile selected outbound MAVLink over private loopback. A residual X child title can differ from the painted toolbar label. The five original framebuffer captures above show the operator-visible state. The verifier checks their hashes, the green and red indicator pixels, clock-region changes, traffic and event ordering. [Release identity](visible-hud/archive-comparison.json) · [Simulator identity](visible-hud/observation.log) · [Profile](visible-hud/initial-user-config.xml)

The [full stock application log](visible-hud/full-release.log.gz) was recovered from the original capture directory. Its observation, action and relay logs matched the retained files byte for byte. The uncompressed application log has SHA-256 `60151ec15520716b7bc800307260438b169865f88cce6f4b828cd278fb406021`. The historical excerpt filtered on the first transfer's byte count and omitted the second completion. The full log records both completions at lines 1790 and 2596. [Packed parameter downloads](../copter-stock-reconnect-parameter-files/README.md)

The [TCP recovery attribution](recovery-attribution.md) compares the complete application log with relay events, operator timestamps and compiled release methods. It identifies the manual connection accepted after the toolbar click and both TCP retry messages absent from the log.

## Earlier observations

| Guest | Last verified result |
|---|---|
| [Initial startup](observed/blocked.png) | The start and deadline frames showed identical splash pixels. The listener received no GUI connection. |
| [Post-startup manual connection](poststartup/blocked-window.png) | DATA and the stock host dialog rendered. The listener received no connection. |
| [Dialog observer](dialog-verified/observation.log) | The shell could not find awk. The listener received no connection. |
| [Bash dialog observer](retained/missing-host-1.png) | The toolbar click was recorded. The observer timed out looking for the host dialog and the listener received no connection. |
| [AutoConnect baseline](autoconnect-baseline.png) | The connection opened and the HUD showed 100% and DISARMED. A parameter-transfer dialog covered the map. The downlink contained 405 disarmed quadrotor heartbeats. This guest ended before an interruption. |

Run `python -B gui-original-copter-link-recovery/verify.py` from the repository root to replay the retained checks offline. [Verifier](verify.py) · [Successful capture script](visible-hud/capture.sh) · [Earlier component comparison](../copter-offline-link-quality-hud/README.md)
