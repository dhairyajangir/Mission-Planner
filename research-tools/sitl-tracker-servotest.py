"""AntennaTracker SERVO_TEST mode on a disposable AntennaTracker SITL (WSL, pymavlink). Simulator only, never a real tracker.

Source (snapshot 72b23820): AntennaTracker/GCS_MAVLink_Tracker.cpp handle_command_int_packet, case MAV_CMD_DO_SET_SERVO, first calls
tracker.set_mode(mode_servotest) and only then ModeServoTest::set_servo(param1, param2) (mode_servotest.cpp). set_servo takes uint8_t servo_num
(1 = yaw, 2 = pitch, anything else -> MAV_RESULT_FAILED) and uint16_t pwm, writes it to the tracker yaw/pitch function and constrains it with
SRV_Channels::constrain_pwm (constrain_int16(output_pwm, SERVOn_MIN, SERVOn_MAX)). COMMAND_LONG is converted to COMMAND_INT by GCS_Common.

This script: starts the simulator on instance -I 9 (tcp 5850) only, enters SERVO_TEST with DO_SET_MODE, sends valid and invalid DO_SET_SERVO
(COMMAND_LONG and one COMMAND_INT; out-of-range PWM cases first set that servo to 1500), records COMMAND_ACK, heartbeat mode and SERVO_OUTPUT_RAW after each, and checks that an invalid servo number
sent from AUTO still switches the mode. It terminates only its own Popen handle; it never kills processes by name.

    python sitl-tracker-servotest.py <antennatracker binary> <work dir> <out dir>
"""
import json
import os
import socket
import subprocess
import sys
import time

from pymavlink import mavutil

INSTANCE = 9
PORT = 5760 + 10 * INSTANCE
HOME = '-35.363261,149.165230,584,0'
MODES = {0: 'MANUAL', 1: 'STOP', 2: 'SCAN', 3: 'SERVO_TEST', 4: 'GUIDED', 10: 'AUTO', 16: 'INITIALISING'}
ACK = {0: 'ACCEPTED', 1: 'TEMPORARILY_REJECTED', 2: 'DENIED', 3: 'UNSUPPORTED', 4: 'FAILED', 5: 'IN_PROGRESS'}

# (label, servo number, pwm, kind) - kind 'long' = COMMAND_LONG, 'int' = COMMAND_INT
CASES = [
    ('valid yaw 1300', 1, 1300, 'long'),
    ('valid yaw 1700', 1, 1700, 'long'),
    ('valid pitch 1200', 2, 1200, 'long'),
    ('valid pitch 1800 (COMMAND_INT)', 2, 1800, 'int'),
    ('invalid servo 0', 0, 1600, 'long'),
    ('invalid servo 3', 3, 1600, 'long'),
    ('invalid servo 9', 9, 1600, 'long'),
    ('invalid servo -1', -1, 1600, 'long'),
    ('pwm below SERVO1_MIN (900)', 1, 900, 'long'),
    ('pwm above SERVO1_MAX (2500)', 1, 2500, 'long'),
    ('pwm 0', 2, 0, 'long'),
    ('pwm 65535 (int16 -1)', 2, 65535, 'long'),
    ('pwm 40000 (int16 negative)', 1, 40000, 'long'),
    ('restore yaw 1500', 1, 1500, 'long'),
    ('restore pitch 1500', 2, 1500, 'long'),
]


def port_free(port):
    s = socket.socket()
    try:
        return s.connect_ex(('127.0.0.1', port)) != 0
    finally:
        s.close()


class Run:
    def __init__(self, m, events):
        self.m, self.events = m, events
        self.mode, self.servo = None, {}

    def pump(self, seconds, want=None):
        """Read messages for `seconds`, tracking mode and servo outputs; return the first message of type `want` if given."""
        end, found = time.time() + max(seconds, 0.3), None
        while time.time() < end:
            msg = self.m.recv_match(blocking=True, timeout=0.2)
            if msg is None:
                continue
            t = msg.get_type()
            if t == 'HEARTBEAT' and msg.get_srcSystem() == self.m.target_system and msg.type == mavutil.mavlink.MAV_TYPE_ANTENNA_TRACKER:
                if msg.custom_mode != self.mode:
                    self.events.append({'t': round(time.time(), 2), 'event': 'mode', 'custom_mode': msg.custom_mode, 'name': MODES.get(msg.custom_mode)})
                self.mode = msg.custom_mode
                self.armed = bool(msg.base_mode & mavutil.mavlink.MAV_MODE_FLAG_SAFETY_ARMED)
            elif t == 'SERVO_OUTPUT_RAW':
                self.servo = {i: getattr(msg, 'servo%d_raw' % i) for i in range(1, 5)}
                self.sim_us = msg.time_usec
            elif t == 'STATUSTEXT':
                self.events.append({'t': round(time.time(), 2), 'event': 'statustext', 'text': msg.text})
            if want and t == want and found is None:
                found = msg
                if seconds <= 0:
                    break
            if want and t == 'COMMAND_ACK' and t != want:
                self.events.append({'t': round(time.time(), 2), 'event': 'unexpected_ack', 'command': msg.command, 'result': msg.result})
        return found

    def ack(self, cmd, timeout=30):
        t0 = time.time()
        while time.time() < t0 + timeout:
            msg = self.pump(0, 'COMMAND_ACK')
            if msg is not None and msg.command == cmd:
                self.last_ack_latency = round(time.time() - t0, 2)
                return ACK.get(msg.result, msg.result)
        self.last_ack_latency = None
        return None

    def param(self, name):
        self.m.mav.param_request_read_send(self.m.target_system, self.m.target_component, name.encode(), -1)
        end = time.time() + 5
        while time.time() < end:
            msg = self.pump(0.3, 'PARAM_VALUE')
            if msg is not None and msg.param_id.rstrip('\x00') == name:
                return msg.param_value
        return None

    def set_mode(self, num):
        self.m.mav.command_long_send(self.m.target_system, self.m.target_component, mavutil.mavlink.MAV_CMD_DO_SET_MODE, 0,
                                     mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED, num, 0, 0, 0, 0, 0)
        res = self.ack(mavutil.mavlink.MAV_CMD_DO_SET_MODE)
        self.pump(1.5)
        return res

    def set_servo(self, servo, pwm, kind):
        cmd = mavutil.mavlink.MAV_CMD_DO_SET_SERVO
        if kind == 'int':
            self.m.mav.command_int_send(self.m.target_system, self.m.target_component, 0, cmd, 0, 0, servo, pwm, 0, 0, 0, 0, 0)
        else:
            self.m.mav.command_long_send(self.m.target_system, self.m.target_component, cmd, 0, servo, pwm, 0, 0, 0, 0, 0)
        res = self.ack(cmd)
        self.pump(2.0)                 # SERVO_OUTPUT_RAW at 4 Hz: settle on the post-command value
        return res


def main():
    binary, work, out = sys.argv[1], sys.argv[2], sys.argv[3]
    if not port_free(PORT):
        sys.exit('tcp %d already in use: refusing to start (another session may own instance %d)' % (PORT, INSTANCE))
    os.makedirs(work, exist_ok=True)
    os.makedirs(out, exist_ok=True)
    log = open(os.path.join(out, 'sitl-stdout.log'), 'w')
    proc = subprocess.Popen([binary, '-w', '-M', 'tracker', '-I', str(INSTANCE), '-s', '1', '--home', HOME], cwd=work, stdout=log, stderr=subprocess.STDOUT)
    events, rows, params = [], [], {}
    result = {'binary': binary, 'instance': INSTANCE, 'port': PORT, 'pid': proc.pid}
    try:
        m = None
        for _ in range(60):
            try:
                m = mavutil.mavlink_connection('tcp:127.0.0.1:%d' % PORT, autoreconnect=False, source_system=255)
                break
            except Exception:
                time.sleep(0.5)
        m.setup_logfile(os.path.join(out, 'mavlink.tlog'), mode='wb')     # raw incoming MAVLink with timestamps
        m.wait_heartbeat(timeout=30)
        m.mav.request_data_stream_send(m.target_system, m.target_component, mavutil.mavlink.MAV_DATA_STREAM_ALL, 4, 1)
        r = Run(m, events)
        r.pump(8)
        for n in ('SERVO1_FUNCTION', 'SERVO1_MIN', 'SERVO1_MAX', 'SERVO1_TRIM', 'SERVO2_FUNCTION', 'SERVO2_MIN', 'SERVO2_MAX', 'SERVO2_TRIM', 'INITIAL_MODE'):
            params[n] = r.param(n)
        result['initial'] = {'mode': r.mode, 'mode_name': MODES.get(r.mode), 'servo': dict(r.servo)}
        print('initial', result['initial'], params, flush=True)

        # 1. enter SERVO_TEST directly
        res = r.set_mode(3)
        result['set_mode_servotest'] = {'ack': res, 'mode_after': r.mode, 'armed_after': getattr(r, 'armed', None), 'servo': dict(r.servo)}
        print('set_mode 3', result['set_mode_servotest'], flush=True)

        # 2. DO_SET_SERVO cases
        for label, servo, pwm, kind in CASES:
            if servo in (1, 2) and not label.startswith('valid'):
                r.prime = r.set_servo(servo, 1500, 'long')     # known start value so a clamp is distinguishable from 'unchanged'
            before = dict(r.servo)
            w0, s0 = time.time(), getattr(r, 'sim_us', 0)
            res = r.set_servo(servo, pwm, kind)
            sim_rate = round((r.sim_us - s0) / 1e6 / (time.time() - w0), 2) if s0 else None
            row = {'case': label, 'servo_param1': servo, 'pwm_param2': pwm, 'message': 'COMMAND_INT' if kind == 'int' else 'COMMAND_LONG', 'ack': res,
                   'ack_latency_s': r.last_ack_latency, 'sim_time_per_wall_s': sim_rate,
                   'mode_after': MODES.get(r.mode, r.mode), 'servo1_before': before.get(1), 'servo2_before': before.get(2),
                   'servo1_after': r.servo.get(1), 'servo2_after': r.servo.get(2)}
            rows.append(row)
            print(row, flush=True)

        # 3. hold: does the last commanded output persist with no further commands?
        r.set_servo(1, 1250, 'long')
        hold = []
        for _ in range(5):
            r.pump(1.0)
            hold.append(r.servo.get(1))
        result['hold_yaw_1250_5s'] = hold

        # 4. invalid servo number while in AUTO: source switches mode before validating
        res = r.set_mode(10)
        result['set_mode_auto'] = {'ack': res, 'mode_after': MODES.get(r.mode, r.mode)}
        res = r.set_servo(3, 1600, 'long')
        result['invalid_servo_from_auto'] = {'ack': res, 'mode_after': MODES.get(r.mode, r.mode), 'servo': dict(r.servo)}
        print('from AUTO', result['set_mode_auto'], result['invalid_servo_from_auto'], flush=True)
        # 5. valid servo from MANUAL: implicit mode switch on a valid command
        r.set_mode(0)
        mode_before = MODES.get(r.mode, r.mode)
        res = r.set_servo(2, 1650, 'long')
        result['valid_servo_from_manual'] = {'mode_before': mode_before, 'ack': res, 'mode_after': MODES.get(r.mode, r.mode), 'servo': dict(r.servo)}
        print('from MANUAL', result['valid_servo_from_manual'], flush=True)
    finally:
        proc.terminate()                 # only our own child
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        log.close()
        result['exit_code'] = proc.returncode
        result['params'] = params
        result['cases'] = rows
        result['events'] = events
        json.dump(result, open(os.path.join(out, 'tracker-servotest.json'), 'w'), indent=1, default=str)
        if rows:
            import csv
            with open(os.path.join(out, 'tracker-servotest.csv'), 'w', newline='') as f:
                w = csv.DictWriter(f, list(rows[0].keys()), lineterminator='\n')
                w.writeheader()
                w.writerows(rows)


if __name__ == '__main__':
    main()
