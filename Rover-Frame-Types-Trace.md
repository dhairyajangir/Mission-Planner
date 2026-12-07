# ArduRover frame types trace

Scope: what ArduRover's motor test does for each Rover simulator frame in the supplied snapshot (commit `72b238201f5ea3b556e3809b2ec704fcf701474a`), on disposable ArduRover simulators in the `Ubuntu-E` WSL distribution. Nothing here is a real vehicle. The sweep ran on simulator instance 1 (tcp 5770) beside a Plane autotest on instance 0.

## How the Rover motor test works

From `Rover/motor_test.cpp`, `Rover/GCS_MAVLink_Rover.cpp` and `libraries/AR_Motors/AP_MotorsUGV.cpp`: `MAV_CMD_DO_MOTOR_TEST` param1 selects what to test: 1 throttle, 2 steering, 3 throttle left, 4 throttle right, 5 main sail (`AP_MotorsUGV::motor_test_order`). The test drives every output whose `SERVOn_FUNCTION` matches: throttle (70) or motor1 (33) for 1; steering (26) or motor2 (34) for 2; throttle left (73) or motor3 (35) for 3; throttle right (74) or motor4 (36) for 4; main sail sheet (89), wing sail elevator (128) or mast rotation (137) for 5. It arms the vehicle and switches off the GCS, throttle and crash failsafes while the test runs.

So the tested outputs depend on the frame's servo function assignment, which comes from the frame's default parameter files.

## Sweep

`research-tools/sitl-rover-frame-motor-sweep.py` (run by `research-tools/run-rover-frame-motor-sweep.sh`) starts each frame (`--model <frame>`), reads `SERVO1_FUNCTION` to `SERVO16_FUNCTION` from the vehicle, sends the test for param1 = 1 to 5 (50 percent, 2 s), records `SERVO_OUTPUT_RAW`, and compares the outputs that moved with the outputs those function values predict. The prediction comes from the same vehicle's parameters, not from a table of mine.

| Frame | Servo functions on outputs 1 to 6 | Tests 1 to 4 | Test 5 (main sail) |
|---|---|---|---|
| rover | 26 (steering), 0, 70 (throttle), 0, 0, 0 | match: throttle moves output 3, steering output 1 | nothing to move |
| rover-skid | 73, 0, 74, 0, 0, 0 | match: left output 1, right output 3 | nothing to move |
| rover-omni3mecanum | 33, 34, 35, 0, 0, 0 | match: motor1, motor2, motor3 on outputs 1, 2, 3; test 4 moves nothing | nothing to move |
| rover-vectored | same as rover | match | nothing to move |
| balancebot | same as rover-skid | match | nothing to move |
| motorboat, motorboat-skid | same as rover, rover-skid | match | nothing to move |
| sailboat | 26, 0, 70, 89 (main sail), 137 (mast rotation), 0 | match | **does not move** |
| sailboat-motor | 26, 0, 70, 89, 0, 0 | match | **does not move** |

Of the 45 tests (nine frames, five tests each), 43 did exactly what the vehicle's own function values predicted (all 36 throttle, steering, left and right tests, and 7 main-sail tests that had nothing to move); the other 2 are the sailboat main-sail tests below. Evidence: `sitl-evidence/rover-frame-motor-sweep/` (`rover-sweep-summary.csv`, `rover-sweep-per-test.csv`, simulator logs).

### The main sail test cannot be started over MAVLink

For the two sailboat frames the vehicle answered `Motor Test: invalid motor (5)` and no output moved. Reading the source: `Rover::mavlink_motor_test_check` rejects any sequence above `AP_MotorsUGV::MOTOR_TEST_THROTTLE_RIGHT` (4), while `AP_MotorsUGV::output_test_pct` has a `MOTOR_TEST_MAINSAIL` (5) case that drives the sail outputs. So that case is unreachable through `MAV_CMD_DO_MOTOR_TEST` in this snapshot, and a ground station cannot test the main sail, wing sail elevator or mast rotation outputs with it. I did not check whether another path (for example the pilot stick through the pass-through type) reaches the sail case, and I have not looked at the upstream history for this.

## Not covered

- Gazebo, AirSim and calibration frames (external simulators).
- Thruster or wheel direction, the `MOT_*` parameters, the actual vehicle behaviour on the ground or in water.
- The Mission Planner motor test page for Rover (the page's source returns four motors for ground rovers and boats; not run).
- Rover-specific flight-mode behaviour; the Rover autotest suite results are in the main ledger (137 of 138).

## Fault batch D: invalid motor-test input, NaN fields, invalid frame, wheel-motor failure (23 November 2026)

Disposable source-built ArduRover SITL (`~/ap-snapshot/build/sitl/bin/ardurover`, snapshot `72b23820`, `--defaults rover.parm` or `rover.parm,rover-skid.parm`, instance `-I 13` or `-I 14`, tcp 5890/5900). Script `research-tools/sitl-surface-fault-batch-d.py` (sessions `rv-mt`, `rv-nan-*`, `rv-frame`, `rv-fail`); evidence `sitl-evidence/surface-fault-batch-d/<session>/` (`cases.json`, `events.json`, `samples.csv`, raw `mavlink.tlog`, `sitl-stdout.log`) and `console-I13.txt` / `console-I14.txt`. No vehicle, wheels or water.

Source (pinned snapshot): `Rover/GCS_MAVLink_Rover.cpp:488-492` passes param1 cast straight to the `motor_test_order` enum, `static_cast<uint8_t>(param2)`, `static_cast<int16_t>(param3)` and param4 as a float. `Rover/motor_test.cpp:84-103` rejects seq > 4, type > 2, PWM > 2200 and percent > 100 (after those casts); line 143 sets `motor_test_timeout_ms = MIN(timeout_sec * 1000, 30000)` into a `uint32_t`. `AP_MotorsUGV::output_test_pct` constrains to -100..100 and returns true for a sequence with no `case`.

Out-of-range cases (`rv-mt`, model `rover`, servo 3 = throttle, servo 1 = steering):

| Case | ACK | Observed |
|---|---|---|
| seq 5, 6, 255 | FAILED | "Motor Test: invalid motor (n)", nothing moved |
| seq 0, seq -1.0 | ACCEPTED | armed for the 2 s timeout, no output moved, disarmed (-1 passes the `> 4` check, so the enum compare was signed in this build) |
| seq 1.9 | ACCEPTED | truncated to 1: servo 3 to 1750 |
| pct 101 / pwm 2201 / type 3 | FAILED | "percentage (101) too high", "pwm (2201) too high", "invalid throttle type: 3" |
| pct -150 | ACCEPTED | no lower check: servo 3 to 1000 (full reverse) |
| **pct 40000** | **ACCEPTED** | the `int16_t` cast gives -25536, which passes the "too high" check: **servo 3 to 1000, full reverse** |
| pwm 70000 | FAILED | cast to 4464: "pwm (4464) too high" |
| pwm 0 | ACCEPTED | servo 3 to 0 |
| **pwm 65000** | **ACCEPTED** | cast to -536 passes the check; **servo 3 reported 65000**; the simulator kept running |
| type 258 | ACCEPTED | `uint8_t` wraps to 2 (pilot pass-through); nothing moved with the stick centred |
| timeout 0 | ACCEPTED | armed and disarmed at once |
| timeout 100 | ACCEPTED | still running after 6 s (cap 30 s); stopped by re-sending with timeout 1 |
| **timeout -5** | **ACCEPTED** | still armed with servo 3 at 1650 after 12 s: the negative value became a near-infinite `uint32_t` timeout; only re-sending with timeout 1 stopped it |

After the tests the vehicle had restored `FS_GCS_ENABLE`, `FS_THR_ENABLE`, `FS_CRASH_CHECK` (read back in `rv-mt/events.json`).

NaN fields, each in its own simulator under gdb (`rv-nan-seq`, `-type`, `-throttle`, `-timeout`): **all four aborted the simulator with SIGFPE** (SITL enables floating-point exceptions). Backtraces in each `sitl-stdout.log`: seq at `GCS_MAVLink_Rover.cpp:488` (float to enum), type at line 490 (`static_cast<uint8_t>`), throttle at line 491 (`static_cast<int16_t>`), all called from `GCS_MAVLINK::try_command_long_as_command_int` (`GCS_Common.cpp:5330`); timeout in `MIN<float, short>` (`AP_Math.h:302`, the `one < two` compare) called from `Rover::mavlink_motor_test_start`. Whether these conversions misbehave on flight-controller hardware (where exceptions are not normally trapped) was not tested.

Invalid frame (`rv-frame`): FRAME_CLASS/FRAME_TYPE 99/0, 0/0, -1/0, 1/99 and 2/99 each set, rebooted (`MAV_CMD_PREFLIGHT_REBOOT_SHUTDOWN`) and read back unchanged. Every combination armed normally, produced no frame message, and the throttle motor test drove servo 3 to 1750 as on the valid frame; `SERVO1/3_FUNCTION` stayed 26/70. Rover does not validate these values at boot in this snapshot.

Actuator failure in motion (`rv-fail`, `rover-skid`, servo 1 = throttle left 73, servo 3 = throttle right 74, MANUAL, RC3 1700): driving straight at about 0.7 m/s, heading 2 to 3 degrees, yaw rate under 1 deg/s. `SIM_ENGINE_MUL 0` + `SIM_ENGINE_FAIL 1` (bit 0 = servo 1) put the left motor at neutral in the simulator (`AP_HAL_SITL/SITL_State.cpp:339-350`, Rover formula `(pwm-1500)*mul+1500`) while the autopilot kept commanding 1680 on both outputs. The rover turned on the spot at about -50 deg/s for the 20 s of the fault (heading 342 -> 100 -> 208), with no failsafe or message (`FS_CRASH_CHECK` 0). After clearing it drove straight again (heading 70, 1.2 to 1.4 m/s). Simulated motor model only.
