# Which speed the stock HUD showed during Copter log playback

A separate release-component comparison resolved the exact-zero fallback. Holding groundspeed at 17 m/s, the tape showed 17 at zero airspeed and 0 at 0.01 m/s airspeed. [Rendered fallback comparison](component/README.md)

At 13:52:38 in the archived Copter playback, Mission Planner’s left speed tape read **12 m/s**. The labels beneath it read **AS 11.7 m/s** and **GS 1.9 m/s**. Of the five VFR_HUD messages in that displayed second, one matches both decimal labels. Its airspeed was 11.705 m/s and its groundspeed was 1.917 m/s, rounded here to three decimal places. The tape reading agrees with the airspeed. [Original frame](../copter-stock-warning-display/playback/frame-26.png) · [Archived TLOG](../sitl-evidence/copter-fault-batch-b/mf-X/mavlink.tlog)

| Replayed HUD time, UTC | Left tape, m/s | AS label, m/s | GS label, m/s |
|---|---:|---:|---:|
| [13:52:22](../copter-stock-warning-display/playback/frame-18.png) | 2 | 2.5 | 0.0 |
| [13:52:24](../copter-stock-warning-display/playback/frame-19.png) | 2 | 2.5 | 0.0 |
| [13:52:38](../copter-stock-warning-display/playback/frame-26.png) | 12 | 11.7 | 1.9 |

The first two frames also show why the displayed decimal and integer can look inconsistent. At 13:52:24, all five recorded airspeeds fell between 2.484 and 2.491 m/s, to three decimal places. Each rounds to 2 m/s at whole-number precision and to 2.5 m/s at one decimal place. The pinned HUD drawing code independently formats the tape and decimal labels. Its input fields are bound to the DATA form’s current airspeed and groundspeed. The matched packet establishes consistency within the HUD’s one-second clock resolution. The GUI capture did not identify a packet at the instant of painting. [HUD drawing code](../mission-planner-1.3.83-source/ExtLibs/Controls/HUD.cs) · [DATA bindings](../mission-planner-1.3.83-source/GCSViews/FlightData.Designer.cs) · [Telemetry mapping](../mission-planner-1.3.83-source/ExtLibs/ArduPilot/CurrentState.cs)

The source selects groundspeed for the tape when airspeed is exactly zero. This file cannot visually distinguish that branch: 196 of its 926 vehicle VFR_HUD messages have zero airspeed, and the maximum groundspeed in those messages is 0.050145 m/s. Either input yields a displayed integer of zero. Other unit preferences, physical sensor accuracy and native Windows rendering remain outside this comparison.

Run `python -B copter-playback-hud-speed/verify.py` from the repository root. The verifier checks the original screenshot hashes, archive identity and message checksums. It compares the manually transcribed labels to the packet fields. This comparison used retained Linux/Mono full-application frames and launched no application or simulator. [Verifier](verify.py) · [Original capture provenance](../copter-stock-warning-display/playback/README.md)
