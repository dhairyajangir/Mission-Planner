# What the mode setter returned and what Copter reported

In the ordinary disarmed simulator run, the Mission Planner 1.3.83 library returned from its mode-setting call. The probe then read two heartbeats reporting the original mode, STABILIZE. Its third heartbeat reported GUIDED. Both partial-delivery controls showed that same sequence. These are three reads by the client after the call returned. The retained raw streams do not timestamp vehicle transmission against the return, so the two earlier-mode heartbeats could already have been buffered. [Ordinary client log, lines 165–184](../sitl-evidence/flight-mode-normal/probe.log) · [Original library study](../Flight-Mode-Workflow-Trace.md)

| Archived case | Mode-specific vehicle acknowledgment | Heartbeats the probe read after return |
|---|---|---|
| [Ordinary](../sitl-evidence/flight-mode-normal/to_client_output.bin) | Accepted before the first GUIDED heartbeat | STABILIZE twice, then GUIDED |
| [Partial delivery, first control](../sitl-evidence/flight-mode-drop_cmd/to_client_output.bin) | None in the captured downlink | STABILIZE twice, then GUIDED |
| [Partial delivery, second control](../sitl-evidence/flight-mode-drop_legacy/to_client_output.bin) | Accepted before the first GUIDED heartbeat | STABILIZE twice, then GUIDED |
| [All mode requests withheld](../sitl-evidence/flight-mode-drop_all/to_client_output.bin) | None in the captured downlink | STABILIZE seven times |
| [Separate rejected request](../sitl-evidence/flight-mode-invalid/to_client_output.bin) | Failed, followed by further STABILIZE heartbeats | STABILIZE nine times |

The two cases with no mode-specific acknowledgment ended in different states. In the first partial-delivery control, the vehicle itself reported GUIDED. In the withheld case it continued to report STABILIZE throughout the observation. Every capture also contained accepted acknowledgments for unrelated operations. The command identified by an acknowledgment and the mode in the heartbeat are both needed to interpret those records. [Partial-delivery client log](../sitl-evidence/flight-mode-drop_cmd/probe.log) · [Withheld client log](../sitl-evidence/flight-mode-drop_all/probe.log) · [Rejection client log](../sitl-evidence/flight-mode-invalid/probe.log)

The client stopped reading a successful case after the first heartbeat in the requested mode. The withheld case used a seven-second observation window. The simulator-to-relay bytes matched the bytes forwarded to the client in all five records. The probe printed the return marker itself and all vehicle heartbeats examined were disarmed. These captures cover the released managed library and simulated vehicle reports. They contain no stock GUI confirmation dialog, physical vehicle result, or measurement of post-return latency. [Probe source](../research-tools/FlightModeProbe.cs) · [Withheld capture manifest](../sitl-evidence/flight-mode-drop_all/relay-result.json)

## Where the refusal was reported

Two calls returned with Copter still reporting STABILIZE. The records identify who rejected each request.

| Archived case | Client transcript | Recorded traffic |
|---|---|---|
| [Unknown name only](../sitl-evidence/flight-mode-string_invalid/probe.log) | The library logged `No Mode Changed` before returning. It confirmed the loaded, populated mode metadata matched the archived XML. | Zero mode requests, zero mode acknowledgments and zero vehicle warnings beginning `No such mode`. The probe then read ten disarmed STABILIZE heartbeats. |
| [Numeric refusal](../sitl-evidence/flight-mode-invalid/probe.log) | After the call returned, the MAVLink interface logged the warning text three times. CurrentState also logged the same text once as `messageHigh` (lines 182–185). | Three mode requests reached the simulator. Its downlink carried one failed mode acknowledgment and three warning-severity status messages beginning `No such mode` from system 1, component 1. The probe read nine disarmed STABILIZE heartbeats after return. |

In a third recording, the library reported the same name-lookup error, then resolved the mixed-case name `gUiDeD` in the same connection. The vehicle subsequently reported GUIDED while disarmed. The two string fixtures used the released ArduPilot library with a test-modified Utilities assembly that redirected the metadata directory. [Same-session client log, lines 93–114](../sitl-evidence/flight-mode-string_verified/probe.log) · [Assembly hashes](../sitl-evidence/flight-mode-string_verified/summary.json)

The stock DATA handler can ask for confirmation during failsafe and return when the user declines. These probes called the library directly. No screen captures document a user declining that dialog or seeing the numeric refusal warning in the HUD. [DATA handler](../mission-planner-1.3.83-source/GCSViews/FlightData.cs#L1632) · [String probe](../research-tools/FlightModeStringSitlProbe.cs)

Run `python -B copter-mode-return-heartbeat-audit/verify.py` from the repository root to check the transcripts, captured packets and relay hashes. [Offline verifier](verify.py)
