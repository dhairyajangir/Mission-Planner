# Who opened the second Mission Planner connection?

The original Mission Planner 1.3.83 session started through outbound AutoConnect. After the first connection ended, the relay logged availability for a new GUI connection at 1795373857.246717. The observer logged the toolbar click **10.970862927 seconds later**. The relay accepted its second GUI session another **5.171682073 seconds** after the click. These differences use the two recorders' saved epoch timestamps. Their decimal precision describes the stored readings. The restored HUD capture followed the second acceptance. [Relay record](visible-hud/link.log) · [Operator events](visible-hud/actions.log) · [Restored HUD](visible-hud/restored.png)

| Original application output, one-based line | Recorded event |
| --- | --- |
| 981, 1127–1128 | TCP opened, the host received AutoConnect’s new-connection event, and it adopted the preset stream. The saved profile identifies the outbound TCP entry. |
| 1928–1931 | The connection-menu handler started, logged cleanup of the old log files and began a new connection. Only then did the transport log its single TCP Close. |
| 1948, 2166 | The connection dialog opened the TCP transport path. The transport logged the second TCP Open. |

The relay recorded the earlier close independently, before the closed-state screenshot. The application's TCP Close line falls inside the later operator connection sequence. The application output does not timestamp that line, so the observer timestamps cannot establish when the GUI itself first detected the closure. The full output contains zero occurrences of either stock transport retry marker. During the recorded availability interval the relay accepted no replacement session before the click. This finding covers one session and leaves unlogged checks unobserved. [Full release output](visible-hud/full-release.log.gz) · [Starting profile](visible-hud/initial-user-config.xml) · [HUD after the relay closed](visible-hud/closed.png)

## Simulator telemetry across the two GUI connections

The simulator log records one ArduCopter start, one accepted SERIAL0 connection and one close. The relay used that upstream connection for both GUI sockets. It saved vehicle traffic in three successive files, including the interval when it withheld traffic from Mission Planner. [Simulator log](visible-hud/copter.log) · [Relay events](visible-hud/link.log) · [Recorder source](relay.c)

| Vehicle stream in capture order | Decoded frames from system 1, component 1 | First sequence | Last sequence |
| --- | ---: | ---: | ---: |
| [First GUI connection](visible-hud/down-1.bin.gz) | 878 | 0 | 109 |
| [Withheld from the GUI](visible-hud/during-1.bin.gz) | 2,424 | 110 | 229 |
| [Second GUI connection](visible-hud/down-2.bin.gz) | 1,515 | 230 | 208 |

Across all 4,817 decoded vehicle frames the packet counter advances by one modulo 256, including at both file boundaries. That counter repeats every 256 frames, so it cannot rule out losses in exact multiples of 256. The two AUTOPILOT_VERSION reports in each GUI stream carry UID zero, which provides no unique vehicle identity. The counter, advancing ATTITUDE boot times and single upstream connection are consistent with one uninterrupted simulator run. The middle file records what the relay received while Mission Planner's HUD was stale. [Continuity check](verify-recovery-attribution.py) · [Boot-time and HUD checks](verify.py)

## Paths in the release

- **Initial discovery.** The outbound AutoConnect worker creates and opens a TCP stream, reads a sample, and signals a new connection after recognizing a heartbeat. MainV2 adopts that stream as a preset connection. The compiled worker calls the TCP constructor, Open, Read, the packet parser and the new-connection event. [AutoConnect.cs](../mission-planner-1.3.83-source/ExtLibs/Utilities/AutoConnect.cs#L121) · [MainV2.cs](../mission-planner-1.3.83-source/MainV2.cs#L3307) · [Release metadata](recovery-methods.il.txt)
- **Status read.** The stock TCP constructor leaves the Boolean field `autoReconnect` at its CLR default of false. With a valid client, `get_IsOpen` checks that flag, socket connection status, and the opening and closed flags before it can call `doAutoReconnect`. The helper logs `doAutoReconnect {0} {1}` before its asynchronous connect call. The archive contains no sampled value for this field on the live instance. [CommsTCPSerial.cs](../mission-planner-1.3.83-source/ExtLibs/Comms/CommsTCPSerial.cs#L77) · [Release metadata](recovery-methods.il.txt)
- **I/O verification.** Several stock I/O methods and client initialization call `VerifyConnected`. That method checks `IsOpen`. If the stream is closed, the client exists and the retry count is positive, it logs `tcp reconnect` before its synchronous connect call. The constructor initializes this separate counter to three. After a returning connect it decrements the counter and throws the closed-stream exception to its caller. The two retry log messages identify distinct branches. [CommsTCPSerial.cs](../mission-planner-1.3.83-source/ExtLibs/Comms/CommsTCPSerial.cs#L363) · [Release metadata](recovery-methods.il.txt)

Run `python -B gui-original-copter-link-recovery/verify-recovery-attribution.py` from the repository root. The checker reads the saved logs, timestamps, profile, release comparison, original ZIP members and retained metadata. Add `--fresh-il` on a host with compatible PowerShell and the repository's Mono.Cecil library to reread the method bodies. The metadata reader never invokes a method from the inspected DLLs. [Verifier](verify-recovery-attribution.py) · [Metadata reader](inspect-recovery-il.ps1)
