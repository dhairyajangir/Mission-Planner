"""Rover / Sub / Blimp fault batch D on disposable SITLs (WSL, pymavlink). Simulator only, never a real vehicle or live link.

Rows served (coverage/claims.csv): ledger:rover-frame-motor-sweep, ledger:sub-frame-motor-sweep, ledger:blimp-frame-outputs.

    python3 sitl-surface-fault-batch-d.py <ardupilot tree> <out dir> <instance 13..16> <session> [<session> ...]

Each session starts its own simulator on -I <instance> (tcp 5760+10*I) in a fresh work dir, refuses if that port is already in use and terminates
only its own Popen (SITL reboots re-exec in place, so the PID stays ours). NaN sessions run the simulator under gdb (-batch -ex run -ex bt) so an
abort leaves a backtrace in sitl-stdout.log. Per session the out dir keeps sitl-stdout.log, mavlink.tlog (gzipped if over 5 MB), events.json (texts,
mode/arm changes, ACKs, parameter read-backs), samples.csv (0.5 s state samples) and cases.json where cases are run.

Sessions (source paths are in the pinned snapshot tree)
  rv-mt              Rover MAV_CMD_DO_MOTOR_TEST out-of-range seq / throttle / type / timeout. Rover/GCS_MAVLink_Rover.cpp (float casts to enum, uint8_t,
                     int16_t), Rover/motor_test.cpp mavlink_motor_test_check / mavlink_motor_test_start (MIN(timeout*1000, 30000) into uint32_t).
  rv-nan-<f>         one NaN field (seq, type, throttle, timeout), own simulator under gdb.
  rv-frame           invalid FRAME_CLASS / FRAME_TYPE + reboot, arm attempt and a throttle motor test each. Rover/Parameters.cpp, AP_MotorsUGV.cpp.
  rv-fail            rover-skid driving straight in MANUAL, SIM_ENGINE_FAIL bit 0 (servo 1 = throttle left) with SIM_ENGINE_MUL 0.
                     AP_HAL_SITL/SITL_State.cpp: for Rover the failed output becomes (pwm-1500)*mul+1500.
  sb-mt              Sub motor test (board order, armed, re-sent every 0.25 s) with out-of-range motor / pwm / percent / throttle type / test type,
                     then the 500 ms timeout and the 10 s cooldown. ArduSub/motors.cpp handle_do_motor_test, AP_MotorsMatrix::output_test_num(uint8_t,int16_t).
  sb-nan-<f>         one NaN field (motor, type, throttle, testtype = param6, timeout = param4 unused), own simulator under gdb.
  sb-frame           invalid FRAME_CONFIG + reboot, arm attempts, then motor test of outputs 0..7. AP_Motors6DOF::setup_motors (default case).
  sb-fail            Sub moving forward in MANUAL, SIM_ENGINE_FAIL bit 0 (servo 1 = motor 1) SIM_ENGINE_MUL 0; non-Rover formula (pwm-1000)*mul+1000.
  bl-mt              Blimp has no DO_MOTOR_TEST handler: the same out-of-range commands, plus out-of-range RC override (the stick test is
                     Blimp's equivalent, Blimp-Frame-Types-Trace.md).
  bl-nan-<f>         one NaN field (p1, p2, p3, p4) of DO_MOTOR_TEST, own simulator under gdb.
  bl-frame           invalid FRAME_CLASS + reboot, arm, force-arm and RC1 stick step. Blimp/Fins.cpp constructor, AP_Arming_Blimp::motor_checks.
  bl-fail            blimp-motor moving forward in MANUAL, SIM_ENGINE_FAIL bit 0 (servo 1) SIM_ENGINE_MUL 0.
"""
import csv
import gzip
import json
import math
import os
import shutil
import socket
import subprocess
import sys
import threading
import time

from pymavlink import mavutil

TREE, OUT, INSTANCE, SESSIONS = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4:]
if INSTANCE not in (13, 14, 15, 16):
    sys.exit('instance must be 13..16 (shared WSL: other sessions own the rest)')
PORT = 5760 + 10 * INSTANCE
BIN = os.path.join(TREE, 'build/sitl/bin')
DP = os.path.join(TREE, 'Tools/autotest/default_params')
WORKROOT = os.path.expanduser('~/surface-fault-batch-d-I%d' % INSTANCE)
GDB = ['gdb', '-batch', '-ex', 'run', '-ex', 'bt', '-ex', 'info registers rip', '--args']
NAN = float('nan')
TLOG_GZIP_BYTES = 5 * 1024 * 1024
VEH = {  # binary, model, defaults, home, mode table
    'rover': ('ardurover', 'rover', ['rover'], '-35.363261,149.165230,584,0', {'MANUAL': 0, 'HOLD': 4}),
    'rover-skid': ('ardurover', 'rover-skid', ['rover', 'rover-skid'], '-35.363261,149.165230,584,0', {'MANUAL': 0, 'HOLD': 4}),
    'sub': ('ardusub', 'vectored', ['sub'], '-35.363261,149.165230,-0.5,0', {'MANUAL': 19, 'STABILIZE': 0}),
    'blimp': ('blimp', 'blimp', ['blimp'], '-35.363261,149.165230,584,0', {'LAND': 0, 'MANUAL': 1}),
    'blimp-motor': ('blimp', 'blimp-motor', ['blimp', 'blimp-motor'], '-35.363261,149.165230,584,0', {'LAND': 0, 'MANUAL': 1}),
}


def port_free(port):
    s = socket.socket()
    try:
        return s.connect_ex(('127.0.0.1', port)) != 0
    finally:
        s.close()


class Sitl:
    """One simulator process (ours only) plus one MAVLink link, with event and sample capture."""

    def __init__(self, name, veh, gdb=False):
        binary, model, defaults, home, self.modes = VEH[veh]
        self.name = name
        self.out = os.path.join(OUT, name)
        self.work = os.path.join(WORKROOT, name)
        shutil.rmtree(self.work, ignore_errors=True)
        os.makedirs(self.work)
        os.makedirs(self.out, exist_ok=True)
        files = ','.join(os.path.join(DP, d + '.parm') for d in defaults)
        self.cmd = ([] if not gdb else GDB) + [os.path.join(BIN, binary), '-w', '--model', model, '--defaults', files, '-I', str(INSTANCE),
                                                '-s', '1', '--home', home]
        self.events, self.rows, self.phase, self.t0 = [], [], 'boot', time.time()
        self.last_rx = self.t0
        self.st = {'mode': None, 'armed': None, 'alt': None, 'vx': None, 'vy': None, 'gs': None, 'hdg': None, 'yaw': None, 'yawrate': None,
                   'gps_fix': None, **{'s%d' % i: None for i in range(1, 9)}}
        self.m, self.rc, self.rc_on, self.next_sample = None, [1500, 1500, 1500, 1500, 0, 0, 0, 0], False, 0
        self.log = open(os.path.join(self.out, 'sitl-stdout.log'), 'ab')
        self.proc = subprocess.Popen(self.cmd, cwd=self.work, stdout=self.log, stderr=subprocess.STDOUT)
        self.ev('started', cmd=self.cmd, pid=self.proc.pid)
        self.connect()
        threading.Thread(target=self._rc_loop, daemon=True).start()

    def connect(self, timeout=150):
        end = time.time() + timeout
        while time.time() < end:
            if self.proc.poll() is not None:
                raise RuntimeError('simulator exited %s' % self.proc.returncode)
            try:
                m = mavutil.mavlink_connection('tcp:127.0.0.1:%d' % PORT, autoreconnect=False, source_system=255)
                m.setup_logfile(os.path.join(self.out, 'mavlink.tlog'), mode='ab')
                if m.wait_heartbeat(timeout=20) is None:
                    m.close()
                    continue
                self.m = m
                for msgid, us in ((30, 100000), (33, 200000), (36, 100000), (24, 500000), (74, 200000)):
                    m.mav.command_long_send(m.target_system, m.target_component, 511, 0, msgid, us, 0, 0, 0, 0, 0)
                self.ev('connected', sysid=m.target_system)
                return
            except (ConnectionRefusedError, OSError):
                time.sleep(1)
        raise RuntimeError('no heartbeat on tcp %d' % PORT)

    def _rc_loop(self):
        while self.proc.poll() is None:
            if self.rc_on and self.m is not None:
                try:
                    self.m.mav.rc_channels_override_send(self.m.target_system, self.m.target_component, *self.rc)
                except Exception:
                    pass
            time.sleep(0.1)

    def ev(self, kind, **kw):
        e = {'t': round(time.time() - self.t0, 2), 'phase': self.phase, 'event': kind, **kw}
        self.events.append(e)
        print(self.name, e, flush=True)

    def handle(self, msg):
        t = msg.get_type()
        if t == 'BAD_DATA' or msg.get_srcSystem() != self.m.target_system:
            return
        self.last_rx = time.time()
        s = self.st
        if t == 'HEARTBEAT' and msg.get_srcComponent() == 1 and msg.type not in (6, 27):
            armed = bool(msg.base_mode & 128)
            if msg.custom_mode != s['mode']:
                self.ev('mode', custom_mode=msg.custom_mode)
            if armed != s['armed']:
                self.ev('armed' if armed else 'disarmed')
            s['mode'], s['armed'] = msg.custom_mode, armed
        elif t == 'ATTITUDE':
            s['yaw'], s['yawrate'] = round(math.degrees(msg.yaw), 1), round(math.degrees(msg.yawspeed), 1)
        elif t == 'GLOBAL_POSITION_INT':
            s['alt'], s['vx'], s['vy'] = round(msg.relative_alt / 1000.0, 2), msg.vx / 100.0, msg.vy / 100.0
        elif t == 'VFR_HUD':
            s['gs'], s['hdg'] = round(msg.groundspeed, 2), msg.heading
        elif t == 'SERVO_OUTPUT_RAW':
            for i in range(1, 9):
                s['s%d' % i] = getattr(msg, 'servo%d_raw' % i)
        elif t == 'GPS_RAW_INT':
            s['gps_fix'] = msg.fix_type
        elif t == 'STATUSTEXT':
            self.ev('text', text=msg.text)
        elif t == 'COMMAND_ACK':
            self.ev('ack', command=msg.command, result=msg.result)
        if time.time() >= self.next_sample:
            self.next_sample = time.time() + 0.5
            self.rows.append({'t': round(time.time() - self.t0, 2), 'phase': self.phase, **s})

    def pump(self, seconds, until=None):
        end = time.time() + seconds
        while time.time() < end:
            if self.proc.poll() is not None:
                self.ev('simulator_exited', code=self.proc.returncode)
                return False
            try:
                msg = self.m.recv_match(blocking=True, timeout=0.2)
            except (ConnectionResetError, OSError) as e:
                self.ev('link_error', error=repr(e))
                return False
            if msg is not None:
                self.handle(msg)
                if until and until(msg):
                    return True
        return False

    def alive(self):
        return self.proc.poll() is None

    def send_long(self, command, *p):
        p = list(p) + [0] * (7 - len(p))
        self.m.mav.command_long_send(self.m.target_system, self.m.target_component, command, 0, *p)

    def cmd_long(self, command, *p, wait=4):
        self.send_long(command, *p)
        got = {}

        def ok(msg):
            if msg.get_type() == 'COMMAND_ACK' and msg.command == command:
                got['r'] = msg.result
                return True
        self.pump(wait, ok)
        return got.get('r')

    def param_get(self, name, wait=3, tries=2):
        for _ in range(tries):
            self.m.mav.param_request_read_send(self.m.target_system, self.m.target_component, name.encode(), -1)
            got = {}

            def ok(msg):
                if msg.get_type() == 'PARAM_VALUE' and msg.param_id.rstrip('\x00') == name:
                    got['v'] = msg.param_value
                    return True
            self.pump(wait, ok)
            if 'v' in got:
                return got['v']
        return None

    def param_set(self, name, value):
        self.m.mav.param_set_send(self.m.target_system, self.m.target_component, name.encode(), float(value), mavutil.mavlink.MAV_PARAM_TYPE_REAL32)
        got = {}

        def ok(msg):
            if msg.get_type() == 'PARAM_VALUE' and msg.param_id.rstrip('\x00') == name:
                got['v'] = msg.param_value
                return True
        self.pump(4, ok)
        self.ev('param_set', name=name, sent=value, readback=got.get('v'))
        return got.get('v')

    def params(self, names):
        r = {n: self.param_get(n) for n in names}
        self.ev('params', values=r)
        return r

    def set_mode(self, name):
        r = self.cmd_long(176, 1, self.modes[name])
        self.pump(1)
        self.ev('set_mode', name=name, ack=r, now=self.st['mode'])
        return r

    def wait_gps(self, timeout=120):
        end = time.time() + timeout
        while time.time() < end and (self.st['gps_fix'] or 0) < 3:
            if not self.pump(1) and not self.alive():
                return False
        self.pump(15)
        return (self.st['gps_fix'] or 0) >= 3

    def arm(self, timeout=60, force=False):
        end = time.time() + timeout
        while time.time() < end:
            r = self.cmd_long(400, 1, 21196 if force else 0)
            self.pump(1)
            if self.st['armed']:
                self.ev('arm', ack=r, ok=True, force=force)
                return True
            if timeout <= 5 or not self.alive():
                break
            self.pump(3)
        self.ev('arm', ok=False, force=force)
        return False

    def disarm(self):
        r = self.cmd_long(400, 0, 21196)
        self.pump(1)
        return r

    def reboot(self):
        """MAV_CMD_PREFLIGHT_REBOOT_SHUTDOWN: SITL re-execs itself (drops -w), same PID."""
        r = self.cmd_long(246, 1, wait=3)
        self.ev('reboot_sent', ack=r)
        try:
            self.m.close()
        except Exception:
            pass
        time.sleep(3)
        self.st.update({'mode': None, 'armed': None, 'gps_fix': None})
        self.connect()

    def phase_(self, name):
        self.phase = name
        self.ev('phase')

    def window(self, n0):
        rows = self.rows[n0:]
        hi = {('s%d' % i): max([x['s%d' % i] or 0 for x in rows] or [0]) for i in range(1, 9)}
        lo = {('s%d' % i): min([x['s%d' % i] or 0 for x in rows] or [0]) for i in range(1, 9)}
        texts = [e['text'] for e in self.events if e['event'] == 'text' and e['phase'] == self.phase]
        return {'max_pwm': hi, 'min_pwm': lo, 'last_pwm': {k: rows[-1][k] for k in hi} if rows else None, 'texts': texts,
                'armed_end': self.st['armed'], 'sim_alive': self.alive()}

    def close(self):
        self.rc_on = False
        # run 1: the Sub NaN sessions terminated gdb while it was still printing the backtrace (the stopped simulator still counted as alive),
        # so a gdb session whose link has gone silent (simulator stopped on a signal) now gets up to 90 s to finish 'bt' and exit by itself.
        # run 2 checked the log for 'received signal' instead, but gdb's output to a file is buffered, so that check missed it once.
        if self.cmd[0] == 'gdb' and self.alive():
            self.pump(4)
            if time.time() - self.last_rx > 3:
                self.ev('link_silent_waiting_for_gdb')
                end = time.time() + 90
                while time.time() < end and self.alive():
                    time.sleep(1)
        if self.alive():
            self.proc.terminate()                       # only our own child (gdb or the simulator)
        try:
            self.proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        self.ev('stopped', code=self.proc.returncode)
        with open(os.path.join(self.out, 'events.json'), 'w') as f:
            json.dump({'session': self.name, 'cmd': self.cmd, 'instance': INSTANCE, 'events': self.events}, f, indent=1, default=str)
        if self.rows:
            with open(os.path.join(self.out, 'samples.csv'), 'w', newline='') as f:
                w = csv.DictWriter(f, list(self.rows[0].keys()), lineterminator='\n')
                w.writeheader()
                w.writerows(self.rows)
        self.log.close()
        tlog = os.path.join(self.out, 'mavlink.tlog')
        if os.path.exists(tlog) and os.path.getsize(tlog) > TLOG_GZIP_BYTES:
            with open(tlog, 'rb') as src, gzip.open(tlog + '.gz', 'wb') as dst:
                shutil.copyfileobj(src, dst)
            os.remove(tlog)


def save_cases(s, results):
    with open(os.path.join(s.out, 'cases.json'), 'w') as f:
        json.dump(results, f, indent=1, default=str)


# ---------------------------------------------------------------- Rover
RV_CASES = [  # label, seq, type, throttle, timeout, watch seconds
    ('baseline seq1 (throttle) pct 50 2 s', 1, 0, 50, 2, 4),
    ('seq 0', 0, 0, 50, 2, 4),
    ('seq 5 (main sail, rejected by check)', 5, 0, 50, 2, 4),
    ('seq 6', 6, 0, 50, 2, 4),
    ('seq 255', 255, 0, 50, 2, 4),
    ('seq -1.0 (float to enum)', -1, 0, 50, 2, 4),
    ('seq 1.9 (truncates to 1)', 1.9, 0, 50, 2, 4),
    ('pct 101', 1, 0, 101, 2, 4),
    ('pct -150 (no lower check, constrained -100)', 1, 0, -150, 2, 4),
    ('pct 40000 (int16 cast wraps to -25536)', 1, 0, 40000, 2, 4),
    ('pwm 2201', 1, 1, 2201, 2, 4),
    ('pwm 2200', 1, 1, 2200, 2, 4),
    ('pwm 0', 1, 1, 0, 2, 4),
    ('pwm 70000 (int16 cast wraps to 4464)', 1, 1, 70000, 2, 4),
    ('throttle type 3', 1, 3, 50, 2, 4),
    ('throttle type 258 (uint8 cast wraps to 2, pilot)', 1, 258, 50, 2, 4),
    ('timeout 0', 1, 0, 50, 0, 4),
    ('timeout 100 (capped 30 s)', 2, 0, 50, 100, 6),
    ('stop by re-sending timeout 1', 2, 0, 0, 1, 4),
    ('timeout -5 (negative into uint32)', 1, 0, 30, -5, 12),
    ('stop by re-sending timeout 1', 1, 0, 0, 1, 4),
    ('pwm 65000 (int16 cast wraps to -536)', 1, 1, 65000, 2, 5),
]
RV_NAN = {'rv-nan-seq': ('seq NaN', NAN, 0, 50, 2, 8), 'rv-nan-type': ('throttle type NaN', 1, NAN, 50, 2, 8),
          'rv-nan-throttle': ('throttle NaN', 1, 0, NAN, 2, 8), 'rv-nan-timeout': ('timeout NaN', 1, 0, 30, NAN, 35)}


def rover_cases(s, cases):
    results = []
    for label, seq, typ, thr, tmo, watch in cases:
        if not s.alive():
            results.append({'case': label, 'skipped': 'simulator not running'})
            continue
        s.phase_('motor test: ' + label)
        n0 = len(s.rows)
        r = s.cmd_long(209, seq, typ, thr, tmo, 0, 0, 0)
        s.pump(watch)
        res = {'case': label, 'seq': seq, 'type': typ, 'throttle': thr, 'timeout': tmo, 'ack': r, **s.window(n0)}
        results.append(res)
        s.ev('case_result', **res)
        s.pump(2)
    return results


def rover_mt(name):
    s = Sitl(name, 'rover', gdb=name in RV_NAN)
    try:
        s.wait_gps()
        s.params(['FRAME_CLASS', 'FRAME_TYPE', 'SERVO1_FUNCTION', 'SERVO3_FUNCTION', 'FS_GCS_ENABLE', 'FS_THR_ENABLE', 'FS_CRASH_CHECK'])
        cases = RV_CASES if name == 'rv-mt' else RV_CASES[:1] + [RV_NAN[name]]
        save_cases(s, rover_cases(s, cases))
        if s.alive():
            s.phase_('after tests')
            s.params(['FS_GCS_ENABLE', 'FS_THR_ENABLE', 'FS_CRASH_CHECK'])
    finally:
        s.close()


def rover_frame(name):
    s = Sitl(name, 'rover')
    results = []
    try:
        s.wait_gps()
        for cls, typ in ((1, 0), (99, 0), (0, 0), (-1, 0), (1, 99), (2, 99), (1, 0)):
            s.phase_('FRAME_CLASS %d FRAME_TYPE %d + reboot' % (cls, typ))
            s.param_set('FRAME_CLASS', cls)
            s.param_set('FRAME_TYPE', typ)
            s.pump(2)
            s.reboot()
            s.wait_gps(90)
            p = s.params(['FRAME_CLASS', 'FRAME_TYPE', 'SERVO1_FUNCTION', 'SERVO3_FUNCTION'])
            s.set_mode('MANUAL')
            armed = s.arm(20)
            if armed:
                s.disarm()
            n0 = len(s.rows)
            r = s.cmd_long(209, 1, 0, 50, 2, 0, 0, 0)
            s.pump(4)
            res = {'frame_class': cls, 'frame_type': typ, 'readback': p, 'armed_normally': armed, 'motor_test_seq1_ack': r, **s.window(n0)}
            results.append(res)
            s.ev('case_result', **res)
            s.pump(3)
        save_cases(s, results)
    finally:
        s.close()


def rover_fail(name):
    s = Sitl(name, 'rover-skid')
    try:
        s.wait_gps()
        s.params(['FRAME_CLASS', 'SERVO1_FUNCTION', 'SERVO3_FUNCTION', 'FS_CRASH_CHECK'])
        s.rc = [1500, 1500, 1500, 1500, 0, 0, 0, 0]
        s.rc_on = True
        s.set_mode('MANUAL')
        if not s.arm():
            return
        s.phase_('drive straight RC3 1700')
        s.rc[2] = 1700
        s.pump(15)
        s.phase_('fault SIM_ENGINE_MUL 0 SIM_ENGINE_FAIL 1 (servo1 = throttle left)')
        s.param_set('SIM_ENGINE_MUL', 0)
        s.param_set('SIM_ENGINE_FAIL', 1)
        s.pump(20)
        s.phase_('fault cleared')
        s.param_set('SIM_ENGINE_FAIL', 0)
        s.pump(10)
        s.phase_('stop')
        s.rc[2] = 1500
        s.pump(5)
        s.disarm()
        s.pump(2)
    finally:
        s.close()


# ---------------------------------------------------------------- Sub
SB_KEEP = (0, 1, 1500, 0, 0, 2)  # motor 0 (output 1) at 1500 us keeps the test alive between cases
SB_CASES = [  # label, motor, throttle type, throttle, timeout, count, test type
    ('baseline motor 0 pwm 1700', 0, 1, 1700, 0, 0, 2),
    ('motor 6 (output 7, not a motor on vectored)', 6, 1, 1700, 0, 0, 2),
    ('motor 11', 11, 1, 1700, 0, 0, 2),
    ('motor 31', 31, 1, 1700, 0, 0, 2),
    ('motor 32 (above AP_MOTORS_MAX_NUM_MOTORS-1)', 32, 1, 1700, 0, 0, 2),
    ('motor 255', 255, 1, 1700, 0, 0, 2),
    ('motor -1.0 (uint8 cast)', -1, 1, 1700, 0, 0, 2),
    ('motor 256.0 (uint8 cast wraps to 0)', 256, 1, 1700, 0, 0, 2),
    ('motor 1.9 (truncates to 1)', 1.9, 1, 1700, 0, 0, 2),
    ('pct 150 (constrained 100)', 1, 0, 150, 0, 0, 2),
    ('pct -50 (constrained 0)', 1, 0, -50, 0, 0, 2),
    ('pwm 2500 (no upper check)', 1, 1, 2500, 0, 0, 2),
    ('pwm 900', 1, 1, 900, 0, 0, 2),
    ('pwm 0', 1, 1, 0, 0, 0, 2),
    ('throttle type 2 (pilot, rejected)', 1, 2, 1700, 0, 0, 2),
    ('throttle type 3', 1, 3, 1700, 0, 0, 2),
    ('throttle type 1.5', 1, 1.5, 1700, 0, 0, 2),
    ('test type 0 (param6)', 1, 1, 1700, 0, 0, 0),
    ('test type 1', 1, 1, 1700, 0, 0, 1),
    ('test type 3', 1, 1, 1700, 0, 0, 3),
    ('timeout 600 (param4 unused)', 1, 1, 1700, 600, 0, 2),
    ('count 8 (param5 unused)', 1, 1, 1700, 0, 8, 2),
    ('pwm 70000 (int16 cast wraps to 4464)', 1, 1, 70000, 0, 0, 2),
    ('pwm 65000 (int16 cast wraps to -536, uint16 65000)', 1, 1, 65000, 0, 0, 2),
]
SB_NAN = {'sb-nan-motor': ('motor NaN', NAN, 1, 1700, 0, 0, 2), 'sb-nan-type': ('throttle type NaN', 1, NAN, 1700, 0, 0, 2),
          'sb-nan-throttle': ('pwm NaN', 1, 1, NAN, 0, 0, 2), 'sb-nan-testtype': ('test type NaN (param6)', 1, 1, 1700, 0, 0, NAN),
          'sb-nan-timeout': ('timeout NaN (param4)', 1, 1, 1700, NAN, 0, 2)}


def sub_stream(s, p, seconds):
    """Re-send one motor test command every 0.25 s; collect ACK results."""
    acks = []
    end = time.time() + seconds
    while time.time() < end and s.alive():
        s.send_long(209, *p)

        def ok(msg):
            if msg.get_type() == 'COMMAND_ACK' and msg.command == 209:
                acks.append(msg.result)
            return False
        s.pump(0.25, ok)
    return acks


def sub_case(s, label, p, seconds=1.5):
    s.phase_('motor test: ' + label)
    n0 = len(s.rows)
    acks = sub_stream(s, p, seconds)
    res = {'case': label, 'params': p, 'acks': {str(a): acks.count(a) for a in set(acks)}, **s.window(n0)}
    s.ev('case_result', **res)
    if s.alive():
        sub_stream(s, SB_KEEP, 0.75)
    return res


def sub_arm(s):
    s.set_mode('MANUAL')
    return s.arm(30, force=True)


def sub_mt(name):
    s = Sitl(name, 'sub', gdb=name in SB_NAN)
    results = []
    try:
        s.pump(20)
        s.params(['FRAME_CONFIG', 'SERVO7_FUNCTION', 'SERVO8_FUNCTION'])
        s.set_mode('MANUAL')
        if name == 'sb-mt':
            s.phase_('motor test while disarmed')
            n0 = len(s.rows)
            r = s.cmd_long(209, 0, 1, 1700, 0, 0, 2)
            s.pump(2)
            results.append({'case': 'disarmed motor 0 pwm 1700', 'ack': r, **s.window(n0)})
            s.pump(3)                                    # past the 2 s re-init guard
        if not sub_arm(s):
            return
        cases = SB_CASES if name == 'sb-mt' else SB_CASES[:1] + [SB_NAN[name]]
        for label, *p in cases:
            if not s.alive():
                results.append({'case': label, 'skipped': 'simulator not running'})
                continue
            results.append(sub_case(s, label, p))
        if name == 'sb-mt' and s.alive():
            s.phase_('stop sending: 500 ms timeout')
            n0 = len(s.rows)
            s.pump(3)
            results.append({'case': 'silence 3 s', **s.window(n0)})
            s.phase_('re-arm and test inside the 10 s cooldown')
            sub_arm(s)
            n0 = len(s.rows)
            acks = sub_stream(s, (0, 1, 1700, 0, 0, 2), 1.5)
            results.append({'case': 'within cooldown', 'acks': acks, **s.window(n0)})
            s.disarm()
        save_cases(s, results)
    finally:
        save_cases(s, results)
        s.close()


def sub_frame(name):
    s = Sitl(name, 'sub')
    results = []
    try:
        s.pump(20)
        for cfg in (1, 99, 8, -1, 1):
            s.phase_('FRAME_CONFIG %d + reboot' % cfg)
            s.param_set('FRAME_CONFIG', cfg)
            s.pump(2)
            s.reboot()
            s.pump(15)
            p = s.params(['FRAME_CONFIG'])
            s.set_mode('MANUAL')
            normal = s.arm(8)
            if not normal:
                s.arm(20, force=True)
            moved = {}
            for motor in range(8):
                r = sub_case(s, 'FRAME_CONFIG %d motor %d pwm 1700' % (cfg, motor), (motor, 1, 1700, 0, 0, 2), 1.0)
                moved[motor] = {'acks': r['acks'], 'max_pwm': r['max_pwm']}
            res = {'frame_config': cfg, 'readback': p, 'armed_normally': normal, 'per_motor': moved}
            results.append(res)
            s.ev('frame_result', **res)
            s.disarm()
            s.pump(12)                                    # let any motor-test cooldown pass
        save_cases(s, results)
    finally:
        s.close()


def sub_fail(name):
    s = Sitl(name, 'sub')
    try:
        s.pump(20)
        s.params(['FRAME_CONFIG', 'SERVO1_FUNCTION', 'SERVO1_MIN', 'SERVO1_MAX', 'SERVO1_TRIM'])
        s.rc = [1500, 1500, 1500, 1500, 1500, 1500, 0, 0]
        s.rc_on = True
        if not sub_arm(s):
            return
        s.phase_('forward RC5 1800')
        s.rc[4] = 1800
        s.pump(15)
        s.phase_('fault SIM_ENGINE_MUL 0 SIM_ENGINE_FAIL 1 (servo1 = motor 1)')
        s.param_set('SIM_ENGINE_MUL', 0)
        s.param_set('SIM_ENGINE_FAIL', 1)
        s.pump(20)
        s.phase_('fault cleared')
        s.param_set('SIM_ENGINE_FAIL', 0)
        s.pump(10)
        s.phase_('stop')
        s.rc[4] = 1500
        s.pump(5)
        s.disarm()
        s.pump(2)
    finally:
        s.close()


# ---------------------------------------------------------------- Blimp
BL_MT = [('seq 1 pct 10 2 s', 1, 0, 10, 2), ('seq 0', 0, 0, 10, 2), ('seq 255', 255, 0, 10, 2), ('pct 150', 1, 0, 150, 2),
         ('pwm 2300', 1, 1, 2300, 2), ('type 9', 1, 9, 10, 2), ('timeout -5', 1, 0, 10, -5)]
BL_NAN = {'bl-nan-p1': ('p1 NaN', NAN, 0, 10, 2), 'bl-nan-p2': ('p2 NaN', 1, NAN, 10, 2), 'bl-nan-p3': ('p3 NaN', 1, 0, NAN, 2),
          'bl-nan-p4': ('p4 NaN', 1, 0, 10, NAN)}
BL_RC = [('RC1 2500', 0, 2500), ('RC1 800', 0, 800), ('RC1 3000', 0, 3000), ('RC1 65534', 0, 65534), ('RC1 65535 (ignore)', 0, 65535),
         ('RC1 0 (release)', 0, 0), ('RC2 1 ', 1, 1)]


def blimp_mt(name):
    s = Sitl(name, 'blimp', gdb=name in BL_NAN)
    results = []
    try:
        s.pump(25)
        s.params(['FRAME_CLASS'])
        cases = BL_MT if name == 'bl-mt' else BL_MT[:1] + [BL_NAN[name]]
        for label, *p in cases:
            if not s.alive():
                results.append({'case': label, 'skipped': 'simulator not running'})
                continue
            s.phase_('DO_MOTOR_TEST ' + label)
            n0 = len(s.rows)
            r = s.cmd_long(209, *p)
            s.pump(3)
            res = {'case': label, 'params': p, 'ack': r, **s.window(n0)}
            results.append(res)
            s.ev('case_result', **res)
        if name == 'bl-mt' and s.alive():
            s.set_mode('MANUAL')
            s.rc_on = True
            if s.arm(20, force=True):
                for label, ch, val in BL_RC:
                    s.phase_('RC override ' + label)
                    s.rc = [1500, 1500, 1500, 1500, 0, 0, 0, 0]
                    s.pump(2)
                    n0 = len(s.rows)
                    s.rc[ch] = val
                    s.pump(3)
                    res = {'case': label, 'channel': ch + 1, 'value': val, **s.window(n0)}
                    results.append(res)
                    s.ev('case_result', **res)
                s.rc = [1500, 1500, 1500, 1500, 0, 0, 0, 0]
                s.pump(2)
                s.disarm()
        save_cases(s, results)
    finally:
        save_cases(s, results)
        s.close()


def blimp_frame(name):
    s = Sitl(name, 'blimp')
    results = []
    try:
        s.pump(25)
        for cls in (1, 0, 3, 99, -1, 1):
            s.phase_('FRAME_CLASS %d + reboot' % cls)
            s.param_set('FRAME_CLASS', cls)
            s.pump(2)
            s.reboot()
            s.pump(20)
            p = s.params(['FRAME_CLASS'])
            s.set_mode('MANUAL')
            normal = s.arm(8)
            forced = normal or s.arm(20, force=True)
            s.rc = [1500, 1500, 1500, 1500, 0, 0, 0, 0]
            s.rc_on = True
            s.pump(2)
            n0 = len(s.rows)
            s.rc[0] = 1900
            s.pump(3)
            res = {'frame_class': cls, 'readback': p, 'armed_normally': normal, 'armed_forced': forced, 'rc1_1900': s.window(n0)}
            results.append(res)
            s.ev('frame_result', **res)
            s.rc[0] = 1500
            s.rc_on = False
            s.disarm()
            s.pump(2)
        save_cases(s, results)
    finally:
        s.close()


def blimp_fail(name):
    s = Sitl(name, 'blimp-motor')
    try:
        s.pump(25)
        s.params(['FRAME_CLASS', 'SERVO1_FUNCTION', 'SERVO1_MIN', 'SERVO1_MAX', 'SERVO1_TRIM'])
        s.rc = [1500, 1500, 1500, 1500, 0, 0, 0, 0]
        s.rc_on = True
        s.set_mode('MANUAL')
        if not (s.arm(10) or s.arm(20, force=True)):
            return
        s.phase_('forward RC2 1900')
        s.rc[1] = 1900
        s.pump(15)
        s.phase_('fault SIM_ENGINE_MUL 0 SIM_ENGINE_FAIL 1 (servo1 = motor 1)')
        s.param_set('SIM_ENGINE_MUL', 0)
        s.param_set('SIM_ENGINE_FAIL', 1)
        s.pump(20)
        s.phase_('fault cleared')
        s.param_set('SIM_ENGINE_FAIL', 0)
        s.pump(10)
        s.phase_('stop')
        s.rc[1] = 1500
        s.pump(5)
        s.disarm()
        s.pump(2)
    finally:
        s.close()


def run(name):
    if name == 'rv-mt' or name in RV_NAN:
        return rover_mt(name)
    if name == 'sb-mt' or name in SB_NAN:
        return sub_mt(name)
    if name == 'bl-mt' or name in BL_NAN:
        return blimp_mt(name)
    table = {'rv-frame': rover_frame, 'rv-fail': rover_fail, 'sb-frame': sub_frame, 'sb-fail': sub_fail, 'bl-frame': blimp_frame,
             'bl-fail': blimp_fail}
    if name not in table:
        raise SystemExit('unknown session ' + name)
    return table[name](name)


def main():
    os.makedirs(OUT, exist_ok=True)
    for name in SESSIONS:
        if not port_free(PORT):
            sys.exit('tcp %d already in use: refusing to start (instance %d may belong to another session)' % (PORT, INSTANCE))
        try:
            run(name)
        except Exception as e:                                   # keep going; the failure stays in the console capture
            print(name, 'SESSION EXCEPTION', repr(e), flush=True)
            with open(os.path.join(OUT, name + '-exception.txt'), 'w') as f:
                f.write(repr(e) + '\n')


if __name__ == '__main__':
    main()
