"""ArduSub MOTOR_DETECT (custom mode 20) on a disposable ArduSub SITL (WSL, pymavlink). Simulator only, never a real vehicle.

Source (snapshot 72b23820): ArduSub/mode_motordetect.cpp. While disarmed run() only resets the state to STANDBY (output_test_num refuses when
disarmed). Armed: SETTLING until |gyro|^2 <= 0.01 for 500 ms, THRUSTING motor n at 1500 + 300 * direction for 500 ms, DETECTING compares the sign
vector of the gyro (roll/pitch > 0.4 rad/s, yaw > 0.5 rad/s) with motors.get_motor_angular_factors(n): equal -> "Thruster n is ok!", negated ->
"Thruster n is reversed! Saving it!" (MOT_n_DIRECTION set_and_save -1), otherwise retry downwards, and a second bad read -> "Failed! Please check
Thruster n and frame setup!". DONE restores the previous mode and disarms (AP_Arming::Method::MOTORDETECTDONE). motors_output() returns early in
this mode, so only the mode itself drives the outputs.

Runs: (a) enter MOTOR_DETECT disarmed and watch; (b) force-arm in MOTOR_DETECT and watch until it disarms or 120 s pass; invalid input:
DO_SET_MODE with custom modes 22 and 255 (not defined in ArduSub/mode.h). Optional 4th argument FRAME_CONFIG=<n> sets FRAME_CONFIG, restarts
the simulator without wiping and repeats (b) with a frame that does not match the simulated vectored vehicle.
Uses instance -I 10 (tcp 5860) only and terminates only its own Popen handle.

    python sitl-sub-motordetect.py <ardusub binary> <work dir> <out dir> [FRAME_CONFIG=<n>]
"""
import csv
import json
import os
import socket
import subprocess
import sys
import time

from pymavlink import mavutil

INSTANCE = 10
PORT = 5760 + 10 * INSTANCE
HOME = '-35.363261,149.165230,-0.5,0'
ACK = {0: 'ACCEPTED', 1: 'TEMPORARILY_REJECTED', 2: 'DENIED', 3: 'UNSUPPORTED', 4: 'FAILED', 5: 'IN_PROGRESS'}
MODES = {0: 'STABILIZE', 1: 'ACRO', 2: 'ALT_HOLD', 3: 'AUTO', 4: 'GUIDED', 7: 'CIRCLE', 9: 'SURFACE', 16: 'POSHOLD', 19: 'MANUAL',
         20: 'MOTOR_DETECT', 21: 'SURFTRAK'}
DIR_PARAMS = ['MOT_%d_DIRECTION' % i for i in range(1, 9)]


def port_free(port):
    s = socket.socket()
    try:
        return s.connect_ex(('127.0.0.1', port)) != 0
    finally:
        s.close()


class Link:
    def __init__(self, m, tag, trace_rows, events):
        self.m, self.tag, self.rows, self.events = m, tag, trace_rows, events
        self.mode, self.armed, self.servo, self.gyro = None, None, {}, (0, 0, 0)
        self.t0 = time.time()

    def pump(self, seconds, want=None, match=None):
        end, found = time.time() + max(seconds, 0.3), None
        while time.time() < end:
            msg = self.m.recv_match(blocking=True, timeout=0.2)
            if msg is None:
                continue
            t, now = msg.get_type(), round(time.time() - self.t0, 2)
            if t == 'HEARTBEAT' and msg.type == mavutil.mavlink.MAV_TYPE_SUBMARINE:
                armed = bool(msg.base_mode & mavutil.mavlink.MAV_MODE_FLAG_SAFETY_ARMED)
                if msg.custom_mode != self.mode or armed != self.armed:
                    self.events.append({'run': self.tag, 't': now, 'event': 'heartbeat', 'mode': MODES.get(msg.custom_mode, msg.custom_mode), 'armed': armed})
                self.mode, self.armed = msg.custom_mode, armed
            elif t == 'STATUSTEXT':
                self.events.append({'run': self.tag, 't': now, 'event': 'statustext', 'severity': msg.severity, 'text': msg.text})
                print(self.tag, now, 'STATUSTEXT', msg.text, flush=True)
            elif t == 'ATTITUDE':
                self.gyro = (msg.rollspeed, msg.pitchspeed, msg.yawspeed)
            elif t == 'SERVO_OUTPUT_RAW':
                self.servo = [getattr(msg, 'servo%d_raw' % i) for i in range(1, 9)]
                self.rows.append([self.tag, now, msg.time_usec, MODES.get(self.mode, self.mode), self.armed] + self.servo + [round(g, 3) for g in self.gyro])
            if want and t == want and found is None and (match is None or match(msg)):
                found = msg
                if seconds <= 0:
                    break
        return found

    def command(self, cmd, *params, timeout=15):
        p = list(params) + [0] * (7 - len(params))
        self.m.mav.command_long_send(self.m.target_system, self.m.target_component, cmd, 0, *p)
        t0 = time.time()
        while time.time() < t0 + timeout:
            msg = self.pump(0, 'COMMAND_ACK', lambda a: a.command == cmd)
            if msg is not None:
                return ACK.get(msg.result, msg.result), round(time.time() - t0, 2)
        return None, None

    def set_mode(self, num):
        return self.command(mavutil.mavlink.MAV_CMD_DO_SET_MODE, mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED, num)

    def param(self, name):
        self.m.mav.param_request_read_send(self.m.target_system, self.m.target_component, name.encode(), -1)
        t0 = time.time()
        while time.time() < t0 + 15:
            msg = self.pump(0, 'PARAM_VALUE', lambda p: p.param_id.rstrip('\x00') == name)
            if msg is not None:
                return msg.param_value
        return None

    def param_set(self, name, value):
        self.m.mav.param_set_send(self.m.target_system, self.m.target_component, name.encode(), float(value), mavutil.mavlink.MAV_PARAM_TYPE_REAL32)
        t0 = time.time()
        while time.time() < t0 + 15:
            msg = self.pump(0, 'PARAM_VALUE', lambda p: p.param_id.rstrip('\x00') == name)
            if msg is not None:
                return msg.param_value
        return None


def start(binary, work, out, tag, wipe):
    if not port_free(PORT):
        sys.exit('tcp %d already in use: refusing to start (another session may own instance %d)' % (PORT, INSTANCE))
    log = open(os.path.join(out, 'sitl-stdout-%s.log' % tag), 'w')
    proc = subprocess.Popen([binary] + (['-w'] if wipe else []) + ['--model', 'vectored', '-I', str(INSTANCE), '-s', '1', '--home', HOME],
                            cwd=work, stdout=log, stderr=subprocess.STDOUT)
    m = None
    for _ in range(60):
        try:
            m = mavutil.mavlink_connection('tcp:127.0.0.1:%d' % PORT, autoreconnect=False, source_system=255)
            break
        except Exception:
            time.sleep(0.5)
    m.setup_logfile(os.path.join(out, 'mavlink-%s.tlog' % tag), mode='wb')
    m.wait_heartbeat(timeout=60)
    m.mav.request_data_stream_send(m.target_system, m.target_component, mavutil.mavlink.MAV_DATA_STREAM_ALL, 10, 1)
    return proc, log, m


def stop(proc, log):
    proc.terminate()                     # only our own child
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
    log.close()
    return proc.returncode


def detect_run(L, res, key, watch=120):
    """Force-arm in MOTOR_DETECT and watch until it disarms (DONE) or `watch` s pass."""
    res[key] = {'set_mode_20': L.set_mode(20)}
    L.pump(2)
    res[key]['mode_before_arm'] = MODES.get(L.mode, L.mode)
    res[key]['arm'] = L.command(mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM, 1, 21196)
    t0, armed_seen = time.time(), False
    while time.time() - t0 < watch:
        L.pump(1)
        armed_seen = armed_seen or bool(L.armed)
        if armed_seen and L.armed is False:
            break
    res[key].update({'armed_seen': armed_seen, 'watch_s': round(time.time() - t0, 1), 'mode_end': MODES.get(L.mode, L.mode), 'armed_end': L.armed})
    L.pump(2)
    res[key]['directions_after'] = {n: L.param(n) for n in DIR_PARAMS}
    print(key, res[key], flush=True)


def main():
    binary, work, out = sys.argv[1], sys.argv[2], sys.argv[3]
    frame = int(sys.argv[4].split('=')[1]) if len(sys.argv) > 4 else None
    os.makedirs(work, exist_ok=True)
    os.makedirs(out, exist_ok=True)
    rows, events, res = [], [], {'binary': binary, 'instance': INSTANCE, 'port': PORT}
    proc, log, m = start(binary, work, out, 'run1', True)
    try:
        L = Link(m, 'run1', rows, events)
        L.pump(20)                                            # let the EKF/GPS settle
        res['params_start'] = {n: L.param(n) for n in ['FRAME_CONFIG'] + DIR_PARAMS + ['SERVO%d_FUNCTION' % i for i in range(1, 9)]}
        res['mode_start'] = MODES.get(L.mode, L.mode)
        print('start', res['mode_start'], res['params_start'], flush=True)
        # invalid input: undefined custom modes
        res['invalid_mode_22'] = {'ack': L.set_mode(22)}
        L.pump(2)
        res['invalid_mode_22']['mode_after'] = MODES.get(L.mode, L.mode)
        res['invalid_mode_255'] = {'ack': L.set_mode(255)}
        L.pump(2)
        res['invalid_mode_255']['mode_after'] = MODES.get(L.mode, L.mode)
        # (a) disarmed in MOTOR_DETECT
        res['disarmed'] = {'set_mode_20': L.set_mode(20)}
        L.pump(10)
        res['disarmed'].update({'mode_after_10s': MODES.get(L.mode, L.mode), 'armed': L.armed, 'servo': L.servo})
        print('disarmed', res['disarmed'], flush=True)
        L.set_mode(19)
        L.pump(2)
        # (b) armed
        detect_run(L, res, 'armed_default_frame')
        if frame is not None:
            res['frame_set'] = {'FRAME_CONFIG': L.param_set('FRAME_CONFIG', frame)}
            res['exit_run1'] = stop(proc, log)
            time.sleep(2)
            proc, log, m = start(binary, work, out, 'run2', False)
            L = Link(m, 'run2', rows, events)
            L.pump(20)
            res['frame_set']['readback_after_restart'] = L.param('FRAME_CONFIG')
            detect_run(L, res, 'armed_frame_%d' % frame)
    finally:
        res['exit_last'] = stop(proc, log)
        res['events'] = events
        json.dump(res, open(os.path.join(out, 'sub-motordetect.json'), 'w'), indent=1, default=str)
        with open(os.path.join(out, 'servo-trace.csv'), 'w', newline='') as f:
            w = csv.writer(f, lineterminator='\n')
            w.writerow(['run', 'wall_s', 'time_usec', 'mode', 'armed'] + ['servo%d' % i for i in range(1, 9)] + ['rollspeed', 'pitchspeed', 'yawspeed'])
            w.writerows(rows)


if __name__ == '__main__':
    main()
