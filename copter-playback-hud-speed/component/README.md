# Exactly zero airspeed switches the HUD speed tape to groundspeed

With groundspeed fixed at **17 m/s**, the released HUD control drew **17 m/s** on the tape for an airspeed of exactly zero. Supplying **0.01 m/s** airspeed changed the tape to **0 m/s**. The captions underneath remained pixel-identical in those two renders: **AS 0.0 m/s** and **GS 17.0 m/s**. A displayed decimal zero therefore does not establish which input the tape used. [Zero airspeed](observed/zero-air.png) · [Near-zero airspeed](observed/near-zero-air.png)

| Airspeed input, m/s | Groundspeed input, m/s | Tape, m/s | AS and GS captions, m/s |
|---:|---:|---:|---|
| 0 | 17 | 17 | 0.0 and 17.0 |
| 0.01 | 17 | 0 | 0.0 and 17.0 |
| 17 | 3 | 17 | 17.0 and 3.0 |
| 0 | 0 | 0 | 0.0 and 0.0 |

The tape numeral in the first row matched the third row pixel for pixel. The second matched the fourth. The comparison uses the digits and unit at the center of the tape and checks the decimal captions separately. This agrees with the released source’s exact-zero test before formatting. [17 m/s reference](observed/positive-reference.png) · [0 m/s reference](observed/zero-reference.png) · [HUD drawing code](../../mission-planner-1.3.83-source/ExtLibs/Controls/HUD.cs)

The offline Windows probe instantiated a fresh `MissionPlanner.Controls.HUD` from the original release DLL for each pair, read back the public properties, called the stock software drawing method, and retained a 140 × 195 crop from its 800 × 480 bitmap. It opened no application window or link. These synthetic values exercise the component directly. The [full-application playback capture](../README.md) covers different, recorded values. [Input readbacks](observed/inputs.csv) · [Release files](observed/release.json) · [Probe](HudSpeedProbe.cs)

Run `python -B copter-playback-hud-speed/component/verify.py` to check the retained result. The separate capture script requires a new output directory, the portable ZIP and the Windows .NET Framework C# compiler. [Verifier](verify.py) · [Capture](capture.py)
