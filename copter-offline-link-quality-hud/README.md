# Link quality during an offline packet gap

Mission Planner 1.3.83's released current-state component reported 100% after reading two disarmed Copter heartbeats from a local file. With the same counters and an 11.792 s old last-valid-packet timestamp, it reported 0%. The released HUD drew a red cross over 0%. Reading the third heartbeat advanced the timestamp and restored the same 100% pixels, including all three green bars. The transport stayed closed at every observation. [Readbacks](observed/stages.csv) · [Initial](observed/fresh.png) · [Stale](observed/stale.png) · [Restored](observed/resumed.png)

| Component observation | Packets read | Age since last valid packet | Link quality |
|---|---:|---:|---:|
| First update | 2 | 0.133 s | 100% |
| Short gap | 2 | 2.762 s | 100% |
| Long gap | 2 | 11.792 s | 0% |
| Next heartbeat | 3 | 0.000 s at recorded precision | 100% |

The fixture contains three synthetic MAVLink 2 heartbeats, one recorded second apart, with consecutive sequence numbers from system 1/component 1. The harness opened them through the release's file-stream constructor. It waited between reads, called the release's `UpdateCurrentSettings` at each sample and copied the resulting property to the same HUD property used by the DATA designer. The software HUD rendered each sample. No packet timestamps, packet counters or quality values were assigned to the release objects. [Fixture](observed/heartbeat.tlog) · [Harness](LinkQuality.cs) · [Stock DATA binding](../mission-planner-1.3.83-source/GCSViews/FlightData.Designer.cs#L374)

## What stock DATA playback covers

In file mode the reader decodes a log record and updates the vehicle's last-valid-packet time to the current UTC clock. With a nonzero received-packet count, CurrentState assigns zero quality when that time is more than ten seconds old. For a fresh timestamp it uses the received fraction. Independent of this method, the stock application's serial loop attenuates quality when a packet is at least one second old and schedules a HUD repaint. The component exercise ran only the explicit state updates. Its 100% reading at 2.762 s does not establish what the application's intervening serial-loop and binding updates would show. [Reader](../mission-planner-1.3.83-source/ExtLibs/ArduPilot/Mavlink/MAVLinkInterface.cs#L5455) · [State rule](../mission-planner-1.3.83-source/ExtLibs/ArduPilot/CurrentState.cs#L4441) · [Stock serial loop](../mission-planner-1.3.83-source/MainV2.cs#L2772)

A gap in the recording alone cannot substitute for the measured wait. DATA sets recorded intervals over 9,999 ms to zero and caps the initial scaled per-record wait at 1,000 ms before timing correction. The toolbar separately checks whether the underlying stream is open. File mode can mark the connection control active while taking the closed-stream branch for the menu icon. DATA also cancels file playback when the stream is open. The application's “WARNING No Data” message has a separate armed-state prerequisite. [Playback timing and transport](../mission-planner-1.3.83-source/GCSViews/FlightData.cs#L3375) · [Toolbar logic](../mission-planner-1.3.83-source/MainV2.cs#L2443) · [Message conditions](../mission-planner-1.3.83-source/MainV2.cs#L2788)

The earlier stock GUI capture covers a healthy simulated connection. A separate library test recorded a transport reset and explicit reopening. Stock GUI feedback throughout a live disconnect and reconnect remains open, including the toolbar and any operator message. This four-stage capture is a component experiment with the release DLLs and a local file. [Previous workflow captures](../copter-operator-workflow-audit/README.md#connect-and-display-telemetry)

Run `python -B copter-offline-link-quality-hud/verify.py` to check the retained file, readbacks, release hashes and HUD pixels. For a fresh component run on Windows with .NET Framework installed, run `python -B copter-offline-link-quality-hud/capture.py NEW_DIRECTORY`. [Capture](capture.py) · [Release hashes](observed/release.json)
