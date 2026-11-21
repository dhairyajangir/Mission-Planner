# ArduSub frame configurations trace

Scope: what ArduSub does for each `FRAME_CONFIG` value in the supplied snapshot (commit `72b238201f5ea3b556e3809b2ec704fcf701474a`), checked with the motor test on disposable ArduSub simulators in the `Ubuntu-E` WSL distribution. Nothing here is a real vehicle or thruster. The sweep ran on simulator instance 1 (tcp 5770) beside a Plane autotest on instance 0.

## How the Sub motor test differs from the Copter one

From `ArduSub/motors.cpp` and `ArduSub/GCS_MAVLink_Sub.cpp`:

- Only the "board order" test type is accepted (`MAV_CMD_DO_MOTOR_TEST` param6 = 2); the vehicle must be armed; the safety switch must not be disarmed; the throttle type "pilot" is rejected.
- The command has to be repeated at least every 500 ms (`verify_motor_test`): after that the test ends with "Motor test timed out!", the vehicle is disarmed, and a ten second cooldown starts.
- Param1 is a **zero-based output number**: `AP_MotorsMatrix::output_test_num(output_channel, pwm)` checks `motor_enabled[output_channel]` and calls `rc_write(output_channel, pwm)`, so param1 = n drives servo output n + 1. There is no sequence or testing-order step as in Copter, and the `testing_order` argument of `add_motor_raw_6dof` is not used by it.

## Sweep

`research-tools/sitl-sub-frame-motor-sweep.py` (run by `research-tools/run-sub-frame-motor-sweep.sh`): for each `FRAME_CONFIG` 0 to 7 it starts a simulator, sets `FRAME_CONFIG`, restarts without wiping parameters, force-arms, sends the test for param1 = 0 to 11 at 10 percent (every 0.25 s for 1.4 s, back to back with the next output) and records `SERVO_OUTPUT_RAW` on the same link. An output counts as moved if it left its value at the start of that window by 20 us or more. The expected motors come from the `add_motor_raw_6dof(AP_MOTORS_MOT_n, ...)` lines of `AP_Motors6DOF.cpp` in the same tree.

| FRAME_CONFIG | Name | Motors defined in the source | Outputs that moved for their own number | Result |
|---|---|---|---|---|
| 0 | BLUEROV1 | 1 to 6 | 1 to 6 | match |
| 1 | VECTORED | 1 to 6 | 1 to 6 | match |
| 2 | VECTORED_6DOF | 1 to 8 | 1 to 7 with default parameters; 1 to 8 with `SERVO8_FUNCTION=40` | match once servo 8 is a motor |
| 3 | VECTORED_6DOF_90DEG | 1 to 8 | same as 2 | match once servo 8 is a motor |
| 4 | SIMPLEROV_3 | 1 to 3 | 1 to 3 | match |
| 5 | SIMPLEROV_4 | 1 to 5 | 1 to 5 | match |
| 6 | SIMPLEROV_5 | 1 to 5 | 1 to 5 | match |
| 7 | CUSTOM | 1 to 3 (falls through to SIMPLEROV_3) | 1 to 3 | match |

No output other than the tested one moved in any test. Evidence: `sitl-evidence/sub-frame-motor-sweep/` (all eight configurations, default parameters) and `sitl-evidence/sub-frame-motor-sweep-servo8-motor8/` (configurations 2 and 3 with `SERVO8_FUNCTION=40`, i.e. Motor8).

**Finding.** With the simulator's default Sub parameters (`default_params/sub.parm`), servo output 8 has `SERVO8_FUNCTION = 7`, which is not a motor function. Selecting an eight-thruster frame (`FRAME_CONFIG` 2 or 3) therefore leaves the eighth thruster without an output: the motor test for it moves nothing until `SERVO8_FUNCTION` is set to Motor8 (40). The extra frame file `sub-6dof.parm` that the simulator uses for `vectored_6dof` only sets `FRAME_CONFIG` among the servo-related parameters. I did not look at how a real vehicle is normally configured, or at what the default function 7 is meant to be; this is what the simulator does with its own defaults.

## Run history, kept

- `sub-frame-motor-sweep-run1-test-timed-out/`: my first version left 0.5 s of silence between outputs, exactly the timeout, so the vehicle ended the test and disarmed after the first output; only output 1 appeared to move and the run is not valid.
- `sub-frame-motor-sweep-run2-one-based-numbers/`: the second version kept the commands flowing but numbered the outputs from 1 and measured against the idle values, so every earlier output stayed deviated and each test seemed to move several outputs, shifted by one. That is what showed that param1 is zero-based; not valid either.
- The valid runs are the two folders named in the table.

## Not covered

- The Mission Planner pages for Sub (the original motor test page is expected to be disabled for ArduSub because the vehicle has no `FRAME`, `FRAME_TYPE` or `Q_FRAME_TYPE` parameter; not yet run).
- Thruster direction (`MOT_n_DIRECTION`), the mixing factors, or any in-water behaviour. The sweep checks only which output a test number drives.
- The `gazebo-bluerov2` simulator frame (needs an external simulator).

## MOTOR_DETECT mode in SITL (21 November 2026)

Disposable source-built ArduSub SITL (`~/ap-snapshot/build/sitl/bin/ardusub`, snapshot `72b23820`, `--model vectored`, instance `-I 10`, tcp 5860, home 0.5 m below the surface). No thrusters, no water.

Source (`ArduSub/mode_motordetect.cpp`, `motors.cpp`, `AP_Motors6DOF.cpp`): custom mode 20. `Sub::motors_output()` returns early in this mode, so the mode drives outputs itself through `output_test_num`, which refuses while disarmed. Disarmed, `run()` only resets to STANDBY. Armed: SETTLING (all motors 1500, wait until the gyro magnitude squared is at most 0.01 for 500 ms), THRUSTING (motor n at 1500 + 300 x direction for 500 ms), DETECTING (signs of the gyro rates with thresholds 0.4 rad/s roll/pitch and 0.5 rad/s yaw, times the direction, compared with `get_motor_angular_factors(n)`). If they match it prints "Thruster n is ok!". If the negated vector matches it prints "Thruster n is reversed! Saving it!" and `set_and_save`s `MOT_n_DIRECTION` = -1. Otherwise it retries in the other direction, and a second bad read prints "Failed! Please check Thruster n and frame setup!". When the next motor is not enabled it prints "Motor direction detection is complete." DONE restores the previous mode and disarms. The comparison is between integer signs and the raw factors, so any motor whose factors are not -1, 0 or 1 (for example BLUEROV1 motors 3 and 4, factors plus or minus 0.5) cannot pass this check. That last point comes from reading the source; it was not run on a real BlueROV1 frame.

Script `research-tools/sitl-sub-motordetect.py` (run with `FRAME_CONFIG=0` for the second part); evidence `sitl-evidence/sub-motordetect/`: `sub-motordetect.json`, `servo-trace.csv` (every `SERVO_OUTPUT_RAW` with mode, armed state and the latest ATTITUDE rates), raw `mavlink-run1.tlog` / `mavlink-run2.tlog`, `sitl-stdout-run*.log`, `console.txt`.

- **Invalid input:** `DO_SET_MODE` with custom modes 22 and 255 (not in `ArduSub/mode.h`). Both were acked `FAILED` (result 4 in `mavlink-run1.tlog` at 17:26:15.20 and 17:26:16.36) and the mode stayed MANUAL. Under host load the script's own ack matching recorded no ack for 22 and attributed one `FAILED` to 255 after 15 s; the tlog is the authoritative record.
- **Disarmed:** mode 20 was accepted and held for 10 s. Outputs stayed at 1500 (servo 7 at 0), with no status text and no thrusting, as the source says.
- **Armed, default frame (vectored on the vectored model):** force-arm accepted in mode 20. Each of servos 1 to 6 went to 1800 for about 0.5 s in turn, and the gyro responded as expected (yaw about +1.0 / -0.35 to -0.9 rad/s for 1 to 4, roll +0.83 / -0.83 for 5 and 6). Status: "Thruster 1 is ok!" through "Thruster 6 is ok!", "Motor direction detection is complete.", then the vehicle disarmed and returned to MANUAL about 9 s after arming. `MOT_1..8_DIRECTION` stayed 1.
- **Fault injected, wrong frame:** `FRAME_CONFIG` set to 0 (BLUEROV1) on the vectored model, restart without wipe (read back 0). Thrusters 1 and 2 were reported "reversed" and **`MOT_1_DIRECTION` and `MOT_2_DIRECTION` were saved as -1**. BLUEROV1's yaw factors for motors 1 and 2 are the opposite of the vectored model's, so this is a false reversal written to parameters. Motor 3 (factors -0.5, 0.5, 0) gave "Bad thrust read" at 1800, again at 1200, then "Failed! Please check Thruster 3 and frame setup!", and the vehicle disarmed back to MANUAL. The mode does not undo the directions it already saved before failing.

Host note: the simulator ran slowly under load (the first parameter reads timed out, so `params_start` is empty, and run 1 took about 330 s of wall time before arming). Mode behaviour was unaffected because it uses simulated time.

Not established: real thrusters, water or buoyancy; other frames on matching models; Mission Planner's way of entering this mode; whether the gyro thresholds suit a real vehicle.
