# Antenna tracker trace

Scope: how Mission Planner 1.3.83 turns the vehicle position into antenna-tracker commands, plus a library-level probe of the bearing and elevation maths and of the three output drivers. No tracker hardware, servo controller, vehicle or simulator was used; the serial port was an in-memory stand-in. The dialog, real serial behaviour and any device response were **not** tested. This is Mission Planner's own serial-driven tracker, not the ArduPilot AntennaTracker vehicle firmware.

## Source path

- `Antenna/TrackerUI.cs` is the dialog; `Antenna/TrackerGeneric.cs` wires its controls to one of three drivers in `ExtLibs/Antenna/` (`Maestro`, `ArduTracker`, `DegreeTracker`, all implementing `ITrackerOutput`).
- `BUT_connect_Click` (`TrackerGeneric.cs:87`) builds the driver, opens the serial port, copies ranges, trims, reversal and PWM settings from the dialog, calls `Init`, `Setup` and `PanAndTilt(0, 0)`, then starts a background thread.
- The thread (`mainloop`, `:207`) sends `MAV.cs.AZToMAV` and `MAV.cs.ELToMAV` to `PanAndTilt` every 100 ms. It catches and discards every exception, so a failing port is silent.
- `AZToMAV`, `ELToMAV` and `DistToHome` are in `ExtLibs/ArduPilot/CurrentState.cs` (`:1807`, `:1827`, `:1763`). The tracker position is `TrackerLocation`, which falls back to the home location when the tracker longitude is exactly 0.
- `TXT_panrange_TextChanged` (`TrackerGeneric.cs:238`) parses the entered range and then overwrites it with 360, so the pan-trim slider always spans plus or minus 180 whatever range is entered. Source reading only.
- The `PanReverse` and `TiltReverse` getters are inverted in `ArduTracker` and `DegreeTracker` (they return true when not reversed). The dialog only sets them, so this has no effect on the probe output.

## Drivers

- `Maestro` writes Pololu "compact protocol" commands: `0x87` speed and `0x89` acceleration per channel in `Setup`, then `0x84` set-target (channel 0 pan, channel 1 tilt, microseconds times four in two 7-bit bytes).
- `ArduTracker` writes the ASCII line `!!!PAN:<pwm>,TLT:<pwm>\n`, with PWM values computed like Maestro's, but truncates the wrapped angle to a whole degree first.
- `DegreeTracker` writes the same line shape with angles in tenths of a degree. It ignores trim, range and reversal.

## Library-level probe

`research-tools/AntennaTrackerProbe.cs` runs the compiled drivers and `CurrentState` from `mission-planner-isolated/` (the earlier data-redirected utility DLL; the antenna, comms and ArduPilot DLLs are unchanged). The driver output goes to an in-memory `ICommsSerial` placed in `SerialPort._baseport`, a seam the library provides. Files: `coverage/golden/tracker-geometry.csv` (165 positions), `tracker-output.csv` (792 driver calls across four configurations) and `tracker-probe-output.txt`.

Geometry, compared with a spherical great-circle bearing and distance computed in the probe:

- At 500 m from trackers at the ArduPilot SITL field (southern hemisphere), Zurich and latitude 70, `AZToMAV` was within 0.007 degrees of the great-circle bearing. At 20 km the worst error was 0.07, 0.10 and 0.26 degrees respectively.
- `DistToHome` ran about 0.1 per cent longer than the great-circle distance (500.56 m for 500 m, constant 111,319.5 m per degree).
- Elevation for a 100 m height difference at 500 m came out at 11.30 degrees; for -50 m at 500 m, -5.70.
- The result is **zero azimuth, zero elevation and zero distance** when the tracker latitude is exactly 0, when the tracker longitude is exactly 0 and no home is set, when the vehicle is at latitude and longitude 0, or when the vehicle is directly above the tracker (elevation 0 rather than 90). These come from the `lat == 0`, `TrackerLocation.Lat == 0` and `dist == 0` guards.
- A tracker at longitude 179.999 and a vehicle at -179.999 (about 220 m apart) gave a distance of 39,466 km, because longitudes are subtracted without wrapping.

Driver output, pan range 360 degrees (plus or minus 180), tilt range 90, 1000 microsecond range centred at 1500:

- `Maestro` and `ArduTracker` agree on PWM values for 126 of the 132 compared pan/tilt pairs in the first two configurations. The 6 differences are all at pan 359.9, where Maestro gives 1499 and ArduTracker 1500 (its whole-degree truncation). Pan 0 gives 1500, 90 gives 1750, 180 gives 2000, 181 gives 1002 (the seam wraps through the full range), 270 gives 1250; tilt 0 gives 1500, 45 gives 2000, -20 gives 1277.
- With pan trim 20, tilt trim 5 and reversal on, pan 0 gives 1555 and tilt 0 gives 1555, tilt 45 gives 1055. `DegreeTracker` ignores all three and writes the untrimmed angle.
- `ArduTracker` pan 359.9 gives 1500, which is the same as pan 0 (the wrapped -0.1 degree is truncated to zero). `DegreeTracker` writes `3599` and for negative angles `-0100`, which is one character wider than the `0000` pattern.
- Maestro with a 360-degree pan range and a tilt range above 120 degrees takes a "flip" branch for targets behind the tracker. With tilt range 180, pan 135 and any tilt from 10 to 90 produced the same tilt pulse (2000 microseconds), because `Tilt(180 - tilt)` falls outside plus or minus 90. With tilt range 360 the same inputs gave 1972, 1875 and 1750.

## Not established

Behaviour on a real Maestro, servos or the receiving firmware of the other two drivers, serial timing and failure handling beyond the in-memory port, the dialog, and use of the Maestro "get position" paths. The comparison with great-circle values shows the library's flat-earth approximation; it does not show the tracker points at the vehicle.

## ArduPilot AntennaTracker SERVO_TEST mode in SITL (21 November 2026)

This section is about the ArduPilot AntennaTracker firmware, not Mission Planner's serial tracker above. It ran on a disposable source-built SITL (`~/ap-snapshot/build/sitl/bin/antennatracker`, snapshot `72b23820`, model `tracker`, instance `-I 9`, tcp 5850). No servo, tracker or vehicle hardware.

Source (`AntennaTracker/GCS_MAVLink_Tracker.cpp`, `mode_servotest.cpp`, `system.cpp`): the `MAV_CMD_DO_SET_SERVO` case of `handle_command_int_packet` calls `tracker.set_mode(mode_servotest)` **before** `ModeServoTest::set_servo(param1, param2)`. `set_servo` takes a `uint8_t` servo number (1 yaw, 2 pitch; anything else returns false and the command is acked `FAILED`) and a `uint16_t` PWM, writes it to the `k_tracker_yaw`/`k_tracker_pitch` function and calls `SRV_Channels::constrain_pwm`, which is `constrain_int16(output_pwm, SERVOn_MIN, SERVOn_MAX)`. SERVO_TEST `requires_armed_servos()`, so entering it soft-arms the servos; its `update()` is empty, so the last value holds. COMMAND_LONG reaches the same handler through the common long-to-int conversion.

Script `research-tools/sitl-tracker-servotest.py`; evidence `sitl-evidence/tracker-servotest/` (`tracker-servotest.csv`, `tracker-servotest.json`, raw incoming MAVLink `mavlink.tlog`, simulator stdout `sitl-stdout.log`, `console.txt`). Parameters read back: `SERVO1_FUNCTION` 71 (yaw), `SERVO2_FUNCTION` 72 (pitch), both MIN 1100, MAX 1900, TRIM 1500; `INITIAL_MODE` 10 (AUTO).

- `DO_SET_MODE` custom 3 was accepted; the heartbeat showed mode 3 and the armed flag set. Servo outputs read 0 until the first `DO_SET_SERVO`.
- Valid commands: yaw 1300 and 1700, pitch 1200 and pitch 1800 (that one sent as COMMAND_INT) were all `ACCEPTED` and `SERVO_OUTPUT_RAW` showed exactly that value on servo 1 or 2; the other servo did not change. Yaw 1250 then held at 1250 for five one-second samples with no further commands.
- Invalid servo numbers 0, 3, 9 and -1 (PWM 1600): all acked `FAILED`, outputs unchanged, mode stayed SERVO_TEST. -1 is a float converted to `uint8_t` (result platform-defined); it still ended up invalid here.
- Out-of-range PWM, each preceded by setting that servo to 1500: 900 gave 1100 and 2500 gave 1900 (clamped to MIN/MAX, acked `ACCEPTED`); pitch 0 gave 1100; 65535 gave 1100 and 40000 gave 1100. The last two are above 32767, so `constrain_int16` sees a negative number and clamps to MIN, not MAX; source and output agree. Every out-of-range PWM is acked `ACCEPTED`, so the ack does not show that the value was clamped.
- Mode side effect: from AUTO, `DO_SET_SERVO` with servo 3 was acked `FAILED` **and the tracker still switched to SERVO_TEST** (heartbeat AUTO then SERVO_TEST). From MANUAL, a valid pitch 1650 switched to SERVO_TEST and set 1650. In other words a rejected servo command still stops tracking.

Run history: the first run requested every stream at 10 Hz. Under host load (two other sessions' simulators) the client read its backlog late and matched acks and servo samples to the wrong command (missing acks, values one command late). That capture was overwritten and is not retained; its console output showed the same values, shifted. The kept run asks for 4 Hz streams, waits up to 30 s for the ack of each command and logs ack latency (0.0 to 1.7 s) and simulated-to-wall time (0.6 to 1.4).

Not established: real servos or their response time, PWM written to a real output, `SERVOn_REVERSED` and other output-scaling parameters, the Mission Planner side of this command, and RC input in this mode.

## ArduPilot AntennaTracker AUTO-mode fault injection in SITL (22 November 2026)

Same disposable source-built simulator as the SERVO_TEST section (`~/ap-snapshot/build/sitl/bin/antennatracker`, snapshot `72b23820`, model `tracker`, `-I 9`, tcp 5850, home -35.363261, 149.165230, 584 m). The target vehicle is not a simulator: the script sends GLOBAL_POSITION_INT (and, where stated, HEARTBEAT and SCALED_PRESSURE) as MAVLink system 2 over the same TCP link as the GCS. Instance `-I 10` was not used. No tracker, servo or vehicle hardware.

Script `research-tools/sitl-tracker-fault.py`. Evidence is in `sitl-evidence/tracker-fault/<session>/`:

- `tracker-fault.csv`: state sampled every 0.5 s (mode, NAV_CONTROLLER_OUTPUT bearing/pitch/distance/altitude error, SERVO_OUTPUT_RAW 1 and 2, tracker ATTITUDE, the tracker's own GLOBAL_POSITION_INT, GPS fix)
- `tracker-fault.json`: events, STATUSTEXT, PARAM_VALUE/PARAM_ERROR, exit code
- `mavlink.tlog`: raw incoming MAVLink
- `sitl-stdout.log`: simulator stdout
- `console.txt`: script output

Sessions: `A` (default parameters, ALT_SOURCE set to 1); `Pnan`, `Pinf`, `Pzero`, `Pneg` (one bad pressure each); `Pnan-gdb` (`Pnan` under `gdb -batch`); `D` (the rest of A after its crash); `B` and `C` (bad limits loaded at boot from `boot-defaults.parm`). Each session ran a fresh simulator.

Source in the snapshot:

- `GCS_MAVLink_Tracker.cpp` `packetReceived` takes any GLOBAL_POSITION_INT and SCALED_PRESSURE while `SYSID_TARGET` is 0. A HEARTBEAT from a vehicle type locks `SYSID_TARGET` and sets `target_set`.
- `tracking.cpp` `tracking_update_position` rejects only lat == 0 && lon == 0, with no range check. `update_vehicle_pos_estimate` projects the position with the reported velocity for up to `TRACKING_TIMEOUT_SEC` (5 s), then clears `location_valid`. `update_bearing_and_distance` then returns early without clearing anything.
- `mode_auto.cpp`: with no valid target, AUTO scans only if `target_set` or AUTO_OPTIONS bit 0 is set. Otherwise it does nothing, so the servo outputs keep their last value.
- `mode.cpp` `update_auto` clamps pitch with `constrain_float(PITCH_MIN, PITCH_MAX)`. It moves the servos only if `DISTANCE_MIN <= 0 || distance >= DISTANCE_MIN || !location_valid` (DISTANCE_MIN default 5 m).
- `servos.cpp` sets the servo angle ranges once, in `init_servos` at boot. `update_*_position_servo` reads `YAW_RANGE`/`PITCH_MIN`/`PITCH_MAX` on every loop.

Simulator model caveat: the SITL tracker body (`libraries/SITL/SIM_Tracker.cpp`) is centred on yaw 270 with a +/-170 degree range. It slews yaw at 9 deg/s and pitch at 1 deg/s, and maps 1000-2000 microseconds onto that range. The firmware maps SERVO1 1100-1900 onto YAW_RANGE 360. A target at bearing 90 is therefore at the back of the simulated mount: from A09 onwards servo 1 sat at 1100 while the simulated body stopped at yaw about 135. The slow pitch slew makes servo 2 swing. The servo values below are firmware commands. Whether the simulated antenna pointed at the target was not tested, and often it did not.

Observed (session A unless stated; ALT_SOURCE 1; target 500 m away and 100 m up unless stated):

- **Baseline:** bearing 90, pitch 11.3 (atan(100/500) = 11.31), distance 500, mode AUTO.
- **Lost target, no heartbeat ever sent (A02, A14):** the outputs kept changing for about 5 s. Then servo 1 and servo 2 froze (1900/1433). NAV_CONTROLLER_OUTPUT kept showing the last bearing, pitch and distance. The mode stayed AUTO and no STATUSTEXT appeared. Packets with lat=0, lon=0 (A14) were ignored, and the same freeze followed about 5 s later.
- **Lost target while moving (A04/A05, vy 50 m/s):** the reported distance grew from 519 to 750 m over 5 s (250 m = 50 m/s x 5 s), then froze. With int16-maximum velocity on all axes (A18/A19, 327.67 m/s), the projection reached 2685 m distance, 1732 m altitude error and bearing 52 before freezing.
- **Heartbeat-locked target lost (D35/D36):** a HEARTBEAT of type QUADROTOR from system 2 locked the target. About 5 s after the last position report, AUTO ran the scan pattern. That 5 s includes a 6 s gap while a NaN parameter set timed out. Bearing rose 2 deg/s (SCAN_SPEED_YAW 2). Pitch rose 5 deg/s to 86.5, then reversed (SCAN_SPEED_PIT 5). Distance stayed at 500. The heartbeat mode stayed AUTO (10), not SCAN. When positions returned (D37), bearing 90 and pitch 11.3 came back at once.
- **Teleport (A07, A08):** the bearing jumped to 270, then to 180, within one sample. At 100 km, NAV_CONTROLLER_OUTPUT distance read 65535 (`MIN(distance, UINT16_MAX)`) and pitch 0.06. Servo 1 slewed across its range (1900 to 1103), limited only by the PID.
- **Out-of-range coordinates were accepted.** Lat +95 deg (A10) gave bearing 0, pitch 0, distance 65535. Lat and lon both at int32 max (214.7 deg, A11) gave bearing 89. Lon 200 deg (A12) gave bearing 90. Servo 2 went to 1100. Tracking resumed normally afterwards (A13).
- **Altitude at int32 max/min (A16/A17):** pitch 89.99 / -89.99, servo 2 at 1900 / 1100 (PITCH_MAX/MIN 90/-90).
- **NaN target input:** NaN cannot be sent in GLOBAL_POSITION_INT, whose position fields are integers. The float target input is SCALED_PRESSURE `press_abs`, used when ALT_SOURCE is 0. A valid pressure for +100 m gave pitch 11.1-11.2.
  - NaN (A26, Pnan): **the simulator aborted** ("Floating point exception - aborting", exit -6; SITL enables FE_INVALID traps). Under gdb (Pnan-gdb), the SIGFPE is in `find_atmosphere_layer_by_pressure(pressure=nan)` (`AP_Baro_atmosphere.cpp:114`, a comparison with NaN). The call chain is `AP_Baro::get_altitude_difference` from `Tracker::tracking_update_pressure` (`tracking.cpp:172`). The `isnan(alt_diff)` check on line 173 runs after that call.
  - +inf (Pinf): the same abort (exit -6). No backtrace was taken.
  - 0 and -500 (Pzero, Pneg): `PANIC: AP_InternalError::error_t::flow_of_ctrl` from `get_altitude_from_pressure` (`!is_positive(pressure_ratio)`). The panic happens because this is a SITL debug build (`AP_InternalError.cpp`, `HAL_DEBUG_BUILD`). Telemetry stopped, with simulated time frozen at 31.9 s. The process ignored SIGTERM and was killed (exit -9). A non-debug or hardware build would record the internal error instead; that path was not run.
- **Target overhead (A21, same lat/lon, +100 m):** pitch 89.98, distance 0, bearing 90. `Location::get_bearing` is 90 deg + atan2(0, 0), so a coincident point reads 90, not 0.
- **Target at the tracker position and altitude (A22):** distance 0. Pitch jumped between 0 and 71 deg, driven by centimetre-level altitude noise over a near-zero distance.
- **1 m east, +100 m (A23):** pitch 89.41.
- **Servos in A21-A23:** in all three, both servos held their previous values (1100/1100) although pitch read about 90. This matches the DISTANCE_MIN (5 m) gate in `update_auto`.
- **Tracker GPS loss (D33, `SIM_GPS1_ENABLE` 0 for 30 s):** fix type 1, `PreArm: GPS 1: Bad fix`, `EKF3 IMU0/1 stopped aiding`. The tracker's own reported position drifted by up to about 6 m, then returned to home. Bearing, pitch and distance to the target stayed correct and the mode stayed AUTO. This fits the source: `update_tracker_position` keeps the last AHRS location, and AHRS kept returning one. After re-enabling (D34), the EKF was using GPS again within 2 s.
- **Invalid parameters:**
  - NaN and +inf PARAM_SET (YAW_RANGE, SYSID_TARGET) returned PARAM_ERROR error 2 (value out of range) and no PARAM_VALUE (`GCS_Param.cpp` NaN/inf check).
  - Values outside the documented range were stored: YAW_RANGE -90 and 720 read back as sent.
  - At runtime, PITCH_MIN 30 with PITCH_MAX -30 (D28/D29) held servo 2 at 1367 for both a +100 m and a -50 m target. `update_pitch_position_servo` first clamps to >= 3000 cd, then to <= -3000 cd, so it ends at PITCH_MAX (-30 deg). With the boot angle range (9000 cd), -3000 cd maps to 1500 - 400/3 = 1367.
  - At runtime, YAW_RANGE 0 held servo 1 at 1500 (limit 0) for bearings 90 and 270. YAW_RANGE -90 held it at 1400: the limits are inverted, so it ends at -4500 cd = 1500 - 100. YAW_RANGE 720 behaved like 360, because outputs are clamped to +/-18000 cd anyway.
  - Inverted pitch at boot (session B): servo 2 stayed at 1481 for targets at +100 m, -50 m and +300 m. The servo angle range is then negative (-3000 cd). The arithmetic that gives 1481 was not derived.
  - YAW_RANGE 0 at boot (session C): servo 1 stayed at 1500, as expected from `pwm_from_angle` returning trim for a zero angle range. Servo 2 still tracked pitch.
  - In every parameter case the mode stayed AUTO and no STATUSTEXT warning appeared.

Failed and partial attempts (all retained):

- The first launch used `nohup ... &` inside a one-shot `wsl -e` shell. It died with that shell before writing anything (no files).
- Session A was meant to run every case in one simulator but aborted at A26 (NaN pressure). Its capture up to the crash is kept. The remaining cases ran as sessions P* and D.
- In the gdb session, the Python client died with a connection reset when gdb killed the inferior after printing the backtrace.
- Pzero and Pneg needed SIGKILL after the panic.

Not established: real tracker hardware or servos; how a non-debug firmware build responds to the bad pressure values; MAVLink routing through a real vehicle or Mission Planner; ALT_SOURCE 2; the onoff and continuous-rotation servo types; AUTO_OPTIONS bit 0; whether the simulated antenna body pointed at the target (limited by the simulator's mount model).

## Mission Planner tracker drivers: fault injection on an in-memory port (22 November 2026)

This section covers Mission Planner's own serial drivers (`ExtLibs/Antenna/Maestro.cs`, `ArduTracker.cs`, `DegreeTracker.cs`), not the ArduPilot AntennaTracker firmware in the two sections above. No tracker, servo controller, real COM port, network, vehicle or simulator was used, and SITL was neither started nor stopped.

How it ran: `research-tools/mp-tracker-drivers-fault.ps1` compiles `research-tools/mp-tracker-drivers-fault.cs` with the .NET Framework `csc` and runs it against `MissionPlanner.Antenna.dll`, `MissionPlanner.Comms.dll` and `MissionPlanner.Utilities.dll` from `mission-planner-isolated`, using the application's own `MissionPlanner.exe.config` binding redirects. As in the library probe above, this is the data-redirected copy. The Antenna and Comms DLLs are unchanged, and the SHA-256 of all three is in `run-log.txt`. Each driver gets a `MissionPlanner.Comms.SerialPort` whose public `_baseport` is `FaultSerial`, an in-memory `ICommsSerial` in the harness. **The failure modes are emulations, not captures of a real port:** open throws, write throws (from the first write or after N writes), and a closed port throws `InvalidOperationException("The port is closed.")` on write and `DiscardInBuffer`, modelled on `System.IO.Ports.SerialPort`. A `CustomMessageBox.ShowEvent` recorder stands in for the hook that `MainV2` normally registers. The base configuration is the dialog default: pan range 360, tilt range 90, PWM range 1000, centre 1500, speed 20, accel 5.

Evidence is in `mission-planner-binary-evidence/tracker-drivers-fault/`: `driver-faults.csv` (394 calls with driver, case, call, return value, exception, exact bytes written in hex, decoded command and any message box), `console.txt` (including the drivers' own `Console.Write` output) and `run-log.txt` (exit 0 and DLL hashes). `stderr.txt` is empty.

Normal session (the `TrackerGeneric.BUT_connect_Click` order: `Init`, `Setup`, `PanAndTilt(0,0)`): Maestro `Setup` wrote `87 00 14 00 87 01 14 00 89 00 05 00 89 01 05 00`. Each `PanAndTilt` wrote the tilt target (channel 1) **before** the pan target (channel 0), e.g. `84 01 70 2E 84 00 70 2E` for 1500/1500. ArduTracker wrote `!!!PAN:1750,TLT:1611\n` for (90, 10), and DegreeTracker wrote `!!!PAN:0900,TLT:0100\n`. These values match the earlier golden output.

Port faults (the same result for all three drivers unless noted):

- **Open throws** (`UnauthorizedAccessException`): `Init` caught it, showed `Error Connecting` plus the exception text, and returned false. A later `PanAndTilt` threw `InvalidOperationException` out of the driver. With no `ShowEvent` registered, `Init` threw `System.Exception: ShowEvent Not Set` instead of returning false. `CustomMessageBox.Show` (`ExtLibs/Utilities/CustomMessageBox.cs:43`) throws when no hook is set.
- **Write throws from the start:** Maestro `Setup` threw `IOException` (it writes, `Maestro.cs:92`). The ArduTracker and DegreeTracker `Setup` methods do not touch the port and returned true. Every `PanAndTilt` threw. No driver catches write errors (`Maestro.cs:222-223`, `ArduTracker.cs:150`, `DegreeTracker.cs:113`).
- **Write fails part-way:** with Maestro's fifth write failing, `PanAndTilt(0,0)` wrote the complete tilt command `84 01 70 2E` and then threw on the pan write. A real Maestro would therefore have moved tilt but not pan. The text drivers write one line per call, so the line was either written whole or not at all.
- **Closed mid-session** (`Close()` then `PanAndTilt`) and **port dropped underneath**: `InvalidOperationException` came out of `PanAndTilt`, with nothing written. Maestro fails earlier, in `DiscardInBuffer`. `Close()` itself swallows errors: with `_baseport` null it returned true.
- In the dialog, the connect-time `PanAndTilt(0,0)` exception is caught and shown (`TrackerGeneric.cs` `BUT_connect_Click`). After that, `mainloop` catches and discards every exception. Because `Thread.Sleep(100)` is inside the same `try` after `PanAndTilt`, a port that fails on every call would make the loop retry with no delay. That conclusion comes from reading the source only; the dialog and `mainloop` were not run.

Bad angles (open port, base configuration):

- **NaN:**
  - Maestro wrote target **0** (`84 00 00 00` for pan, `84 01 00 00` for tilt). `Constrain` (`Maestro.cs:204`) lets NaN through both comparisons, and `(short)NaN` gave 0. Pololu documents target 0 as "stop sending pulses". That was not checked on hardware.
  - ArduTracker wrote 1500 (its `Constrain` returns `(short)NaN` = 0 degrees, the centre).
  - DegreeTracker wrote `-2147483648` (`(int)(NaN*10)`).
  - The same happened for a NaN tilt. NaN trims made every Maestro target 0 and every ArduTracker value 1500.
- **+/-infinity, +/-1e9, double.MaxValue:**
  - Maestro and ArduTracker clamped to 2000/1000.
  - DegreeTracker wrote `-2147483648` for all of them, including +infinity and +1e9.
- **Angles beyond one turn:** `wrap_180` subtracts or adds 360 only once. Pan 540 and 720 gave 2000 (full one way), and -540 and -720 gave 1000, in Maestro and ArduTracker. A pan of 720 (equivalent to 0) is therefore commanded to the end stop, not the centre. DegreeTracker sent the raw tenths (`7200`, `-7200`, `32768`) with no limit.
- **Tilt beyond the range** (91, 180, 1000) clamped to 2000 in Maestro and ArduTracker. DegreeTracker sent `0910`, `1800`, `10000`.
- **Maestro flip branch** (tilt range 180): pan NaN with tilt 10 gave tilt 1555 and pan target 0. Pan 135 with tilt NaN gave tilt target 0 and pan 1875. Pan 135 with tilt +infinity gave tilt 1000, because `Tilt(180 - inf)` is -infinity.

Settings faults:

- **Zero pan or tilt range:** Maestro and ArduTracker refuse in `Init` (`Invalid Pan Range` / `Invalid Tilt Range`, return false, port not opened). Every later write failed because the port was closed. DegreeTracker has no range check and ignores ranges: it opened and wrote normal lines.
- **Range zeroed after a valid `Init`** (bypassing the check):
  - Maestro: (90, 10) gave 2000/2000, and (0, 0) gave target 0 (0/0 is NaN).
  - ArduTracker: wrote `PAN:-2147483648,TLT:-2147483648`.
- **Inverted range** (start 180, end -180; tilt 45/-45):
  - Maestro uses `Math.Abs` and the dialog's PWM limits, so its output was unchanged.
  - ArduTracker's `Constrain(x, start, end)` with min > max returns the start value for almost every input. Pan was then always 2000, and tilt always 2000 whatever the target.
  - DegreeTracker was unaffected.
- **PWM range 0:** Maestro and ArduTracker wrote 1500 for every target.
- **PWM range -1000:**
  - Maestro's limits become min 2000, max 1000, so every target was 2000.
  - ArduTracker has no output clamp and simply mirrored the output (90 gave 1250), acting as reversal.
- **Maestro two-byte commands:** `SendCompactMaestroCommand` (`Maestro.cs:218`) sends only `cmd, channel` with no data bytes when the value is negative.
  - Centre 0, target (270, -20): `84 01 84 00`, two bare 2-byte target commands. A device would then read the next command bytes as data. That was not tested on hardware.
  - Centre 10000: `target *= 4` overflows the `short` (40000 becomes -25536), so every command was a 2-byte command.
  - PWM range 70000: pan 90 wrapped to 2616 us, and tilt went negative and was sent as a 2-byte command.
  - Speed 70000 was masked to 14 bits (4464). Speed -1 and accel `int.MinValue` were sent as 2-byte commands. Accel 256 was sent as-is.
- **Text drivers with a large centre or range:** ArduTracker wrote unbounded values (`PAN:10250`, `PAN:-16000`, `TLT:24833`), some wider than the `0000` pattern. DegreeTracker ignores every PWM, trim, range and speed setting.

Device reads: ArduTracker and DegreeTracker never read. Maestro's only read path is the private `getCenterPWs` (`Maestro.cs:104`), whose call in `Setup` is commented out in 1.3.83 (`:99`). It is therefore dead code in the shipped flow. It was run by reflection on a worker thread with a 2 s limit:

- **No device:** it wrote `A2 93` (GoHome, GetState) and then spun on `BytesToRead` with no timeout (`:110` and `:227`, about 37 million polls in 2 s). Center values were unchanged.
- **Reply already in the buffer before the write:** the same spin. `DiscardInBuffer` runs before every write (`:222`) and threw the reply away.
- **Garbage reply streamed after each write** (`00`, `FF FF`, `34 12`): it returned and set `PanPWMCenter` to 65535 and `TiltPWMCenter` to 4660 with no range check.
- **Device always reporting "moving"** (`01`): it read once and then spun forever, because the rest of the reply was discarded before the next GetState.
- **Read throws `TimeoutException`:** the exception propagated out of `getCenterPWs`.

The threads still spinning were abandoned, and the process exited with code 0.

Not established: any real serial port's exception types or timing; how a Pololu Maestro, or the firmware behind the ArduTracker/DegreeTracker line formats, reacts to target 0, two-byte commands, out-of-pattern numbers or partial writes; the dialog and `mainloop` at run time; and `TXT_*` parsing of bad text (`int.Parse` in `BUT_connect_Click`, source only).
