"""Copter / helicopter / tailsitter fault batch B on disposable SITLs (WSL, pymavlink). Simulator only, never a real aircraft or live link.

Rows served (coverage/claims.csv): ledger:copter-fly-each-frame, ledger:copter-frame-variants-flown-logged, ledger:copter-frame-motor-sweep,
ledger:copter-tailsitter-reboot, ledger:copter-untested-modes-flight, ledger:heli-frame-variants-flown, ledger:heli-logged-flight.

    python3 sitl-copter-fault-batch-b.py <ardupilot tree> <out dir> <instance 15|16> <session> [<session> ...]

Each session starts its own simulator on -I <instance> (tcp 5760+10*I), in a fresh work dir; refuses if that port is already in use; terminates only its
own Popen (SITL reboots re-exec in place, so the PID stays ours). Per session the out dir keeps sitl-stdout.log, mavlink.tlog, events.json (texts, mode
and arm changes, ACKs, parameter read-backs), samples.csv (0.5 s state samples) and, for flights, the DataFlash .BIN gzipped.

Sessions
  mf-<frame>[-half]  multicopter motor failure: GUIDED takeoff to 30 m, SIM_ENGINE_MUL 0 (or 0.5) + SIM_ENGINE_FAIL bit 0 (servo output 1 = motor 1),
                     25 s watch, fault cleared, LAND. frames: X hexa octa y6 tri. Source: AP_HAL_SITL/SITL_State.cpp (engine_mul applied to masked servos),
                     ArduCopter/crash_check.cpp thrust_loss_check.
  mt-nan-seq / mt-nan-throttle / mt-nan-timeout / mt-nan-type   one NaN motor-test field each, own simulator (run 1: NaN index aborted it).
                     Optional env SITL_WRAPPER prefixes the simulator command (gdb backtrace).
  mt-quad            MAV_CMD_DO_MOTOR_TEST with out-of-range motor index / throttle / type / timeout / count. Source: ArduCopter/GCS_MAVLink_Copter.cpp
                     handle_MAV_CMD_DO_MOTOR_TEST (uint8_t casts), ArduCopter/motor_test.cpp.
  fr-copter          invalid FRAME_CLASS / FRAME_TYPE combinations, each followed by MAV_CMD_PREFLIGHT_REBOOT_SHUTDOWN and an arm attempt; restored at the end.
                     Source: ArduCopter/system.cpp allocate_motors, AP_Motors_Class.cpp arming_checks ("Check frame class and type").
  ts-tailsitter      arduplane quadplane-copter_tailsitter: Q_FRAME_CLASS 99, Q_TAILSIT_ENABLE+Q_TILT_ENABLE, Q_FRAME_TYPE 99 (each + reboot), and a runtime
                     Q_TAILSIT_ENABLE 0 without reboot. Source: ArduPlane/quadplane.cpp setup() (config_error, ahrs_view rotation chosen once at boot).
  um-<mode>-<fault>  untested mode in flight with a sensor fault: drift-gps sport-gps guidednogps-gps acro-mag. Centred RC override, FLTMODE_CH 0.
  hv-<model>         helicopter invalid swash / collective / RSC parameters with arm attempts (heli, heli-dual, heli-quad). Source: AP_MotorsHeli*.cpp
                     arming_checks and calculate_scalars, AP_MotorsHeli_Swash.cpp calculate_roll_pitch_collective_factors.
  hl-rotor           logged helicopter flight with partial then total rotor-speed loss (SIM_ENGINE_FAIL on the HeliRSC output) in GUIDED.
  hl-gov             helicopter with H_RSC_MODE 4 (autothrottle governor, SITL RPM sensor), runup, takeoff, partial engine loss. Source: AP_MotorsHeli_RSC.cpp.
"""
import csv
import gzip
import hashlib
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
if INSTANCE not in (15, 16):
    sys.exit('instance must be 15 or 16 (shared WSL: other sessions own 1..14)')
PORT = 5760 + 10 * INSTANCE
HOME = (-35.363261, 149.165230, 584.0)
BIN = os.path.join(TREE, 'build/sitl/bin')
DP = os.path.join(TREE, 'Tools/autotest/default_params')
WORKROOT = os.path.expanduser('~/cg-fault-batch-b-I%d' % INSTANCE)
CMODES = {'STABILIZE': 0, 'ACRO': 1, 'ALT_HOLD': 2, 'AUTO': 3, 'GUIDED': 4, 'LOITER': 5, 'RTL': 6, 'LAND': 9, 'DRIFT': 11, 'SPORT': 13,
          'GUIDED_NOGPS': 20, 'AUTOROTATE': 26}
PMODES = {'MANUAL': 0, 'FBWA': 5, 'QSTABILIZE': 17, 'QHOVER': 18, 'QLOITER': 19, 'QLAND': 20}
FRAMES = {'X': ['copter', 'copter-X'], 'hexa': ['copter', 'copter-hexa'], 'octa': ['copter', 'copter-octa'], 'y6': ['copter', 'copter-y6'],
          'tri': ['copter', 'copter-tri']}
HELI = {'heli': ['copter-heli'], 'heli-dual': ['copter-heli', 'copter-heli-dual'], 'heli-quad': ['copter-heli', 'copter-heliquad']}
HELI_MODEL = {'heli': 'heli', 'heli-dual': 'heli-dual', 'heli-quad': 'heli-quad:@ROMFS/models/heliquad.json'}


def port_free(port):
    s = socket.socket()
    try:
        return s.connect_ex(('127.0.0.1', port)) != 0
    finally:
        s.close()


class Sitl:
    """One simulator process (ours only) plus one MAVLink link, with event and sample capture."""

    def __init__(self, name, binary, model, defaults, extra_params=None, table='copter'):
        self.name, self.table = name, table
        self.out = os.path.join(OUT, name)
        self.work = os.path.join(WORKROOT, name)
        shutil.rmtree(self.work, ignore_errors=True)
        os.makedirs(self.work)
        os.makedirs(self.out, exist_ok=True)
        files = [os.path.join(DP, d + '.parm') for d in defaults]
        if extra_params:
            extra = os.path.join(self.work, 'extra.parm')
            with open(extra, 'w') as f:
                f.writelines('%s %s\n' % kv for kv in extra_params.items())
            shutil.copy(extra, os.path.join(self.out, 'extra.parm'))
            files.append(extra)
        self.cmd = [os.path.join(BIN, binary), '-w', '--model', model, '--defaults', ','.join(files), '-I', str(INSTANCE), '-s', '1',
                    '--home', '%f,%f,%f,0' % HOME]
        self.events, self.rows, self.phase, self.t0 = [], [], 'boot', time.time()
        self.st = {'mode': None, 'armed': None, 'alt': None, 'roll': None, 'pitch': None, 'yaw': None, 'climb': None, 'gps_fix': None,
                   'ekf_flags': None, 'rpm': None, **{'s%d' % i: None for i in range(1, 9)}}
        self.m, self.rc, self.rc_on, self.next_sample = None, [1500, 1500, 1500, 1500, 0, 0, 0, 0], False, 0
        self.log = open(os.path.join(self.out, 'sitl-stdout.log'), 'ab')
        wrapper = os.environ.get('SITL_WRAPPER')       # e.g. "gdb -batch -ex run -ex bt --args" for a backtrace of an abort
        if wrapper:
            self.cmd = wrapper.split() + self.cmd
        self.proc = subprocess.Popen(self.cmd, cwd=self.work, stdout=self.log, stderr=subprocess.STDOUT)
        self.ev('started', cmd=self.cmd, pid=self.proc.pid)
        self.connect()
        threading.Thread(target=self._rc_loop, daemon=True).start()

    # ---- link
    def connect(self, timeout=120):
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
                for msgid, us in ((30, 100000), (33, 200000), (36, 100000), (24, 500000), (74, 200000), (193, 500000), (226, 500000)):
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
        s = self.st
        if t == 'HEARTBEAT' and msg.get_srcComponent() == 1 and msg.type not in (6, 27):
            armed = bool(msg.base_mode & 128)
            if msg.custom_mode != s['mode']:
                self.ev('mode', custom_mode=msg.custom_mode)
            if armed != s['armed']:
                self.ev('armed' if armed else 'disarmed')
            s['mode'], s['armed'] = msg.custom_mode, armed
        elif t == 'ATTITUDE':
            s['roll'], s['pitch'], s['yaw'] = round(math.degrees(msg.roll), 1), round(math.degrees(msg.pitch), 1), round(math.degrees(msg.yaw), 1)
        elif t == 'GLOBAL_POSITION_INT':
            s['alt'], s['climb'] = round(msg.relative_alt / 1000.0, 2), round(-msg.vz / 100.0, 2)
        elif t == 'SERVO_OUTPUT_RAW':
            for i in range(1, 9):
                s['s%d' % i] = getattr(msg, 'servo%d_raw' % i)
        elif t == 'GPS_RAW_INT':
            s['gps_fix'] = msg.fix_type
        elif t == 'EKF_STATUS_REPORT':
            s['ekf_flags'] = msg.flags
        elif t == 'RPM':
            s['rpm'] = round(msg.rpm1, 0)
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

    # ---- commands
    def cmd_long(self, command, *p, wait=4):
        p = list(p) + [0] * (7 - len(p))
        self.m.mav.command_long_send(self.m.target_system, self.m.target_component, command, 0, *p)
        got = {}

        def ok(msg):
            if msg.get_type() == 'COMMAND_ACK' and msg.command == command:
                got['r'] = msg.result
                return True
        self.pump(wait, ok)
        return got.get('r')

    def param_get(self, name, wait=3):
        self.m.mav.param_request_read_send(self.m.target_system, self.m.target_component, name.encode(), -1)
        got = {}

        def ok(msg):
            if msg.get_type() == 'PARAM_VALUE' and msg.param_id.rstrip('\x00') == name:
                got['v'] = msg.param_value
                return True
        self.pump(wait, ok)
        return got.get('v')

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
        num = (CMODES if self.table == 'copter' else PMODES)[name]
        r = self.cmd_long(176, 1, num)
        self.pump(1)
        self.ev('set_mode', name=name, ack=r, now=self.st['mode'])
        return r

    def wait_gps(self, timeout=120):
        end = time.time() + timeout
        while time.time() < end and (self.st['gps_fix'] or 0) < 3:
            if not self.pump(1) and self.proc.poll() is not None:
                return False
        self.pump(20)            # EKF settles after the fix
        return (self.st['gps_fix'] or 0) >= 3

    def arm(self, timeout=90, force=False):
        end = time.time() + timeout
        while time.time() < end:
            r = self.cmd_long(400, 1, 21196 if force else 0)
            self.pump(1)
            if self.st['armed']:
                self.ev('arm', ack=r, ok=True)
                return True
            if timeout <= 5:
                break
            self.pump(3)
        self.ev('arm', ok=False)
        return False

    def disarm(self, force=True):
        r = self.cmd_long(400, 0, 21196 if force else 0)
        self.pump(1)
        return r

    def takeoff(self, alt, timeout=60):
        r = self.cmd_long(22, 0, 0, 0, 0, 0, 0, alt)
        self.ev('takeoff', alt=alt, ack=r)
        end = time.time() + timeout
        while time.time() < end and (self.st['alt'] or 0) < alt * 0.92:
            if self.pump(1) is False and self.proc.poll() is not None:
                return False
        return (self.st['alt'] or 0) >= alt * 0.92

    def watch_disarm(self, timeout):
        end = time.time() + timeout
        was = self.st['armed']
        while time.time() < end:
            self.pump(1)
            if self.proc.poll() is not None:
                return 'simulator exited'
            if was and not self.st['armed']:
                return 'disarmed'
            was = self.st['armed']
        return 'still armed' if self.st['armed'] else 'disarmed'

    def reboot(self):
        """MAV_CMD_PREFLIGHT_REBOOT_SHUTDOWN: SITL re-execs itself (HAL_SITL::actually_reboot drops -w), same PID."""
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

    def close(self, keep_logs=False):
        self.rc_on = False
        self.proc.terminate()                       # only our own child
        try:
            self.proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        self.ev('stopped', code=self.proc.returncode)
        kept = []
        logs = os.path.join(self.work, 'logs')
        if keep_logs and os.path.isdir(logs):
            for f in sorted(os.listdir(logs)):
                if f.endswith('.BIN'):
                    raw = open(os.path.join(logs, f), 'rb').read()
                    target = os.path.join(self.out, 'dataflash-%s.gz' % f)
                    with gzip.open(target, 'wb') as dst:
                        dst.write(raw)
                    kept.append({'file': os.path.basename(target), 'raw_bytes': len(raw), 'raw_sha256': hashlib.sha256(raw).hexdigest()})
        with open(os.path.join(self.out, 'events.json'), 'w') as f:
            json.dump({'session': self.name, 'cmd': self.cmd, 'instance': INSTANCE, 'dataflash': kept, 'events': self.events}, f, indent=1, default=str)
        if self.rows:
            with open(os.path.join(self.out, 'samples.csv'), 'w', newline='') as f:
                w = csv.DictWriter(f, list(self.rows[0].keys()), lineterminator='\n')
                w.writeheader()
                w.writerows(self.rows)
        self.log.close()


# ---------------------------------------------------------------- sessions
def motor_failure(name):
    parts = name.split('-')
    frame, mul = parts[1], (0.5 if name.endswith('-half') else 0.0)
    s = Sitl(name, 'arducopter', frame, FRAMES[frame])
    try:
        s.wait_gps()
        s.set_mode('GUIDED')
        if not s.arm():
            return s
        s.phase_('takeoff 30 m')
        s.takeoff(30)
        s.pump(5)
        s.phase_('fault SIM_ENGINE_MUL %g SIM_ENGINE_FAIL 1 (servo1 = motor 1)' % mul)
        s.param_set('SIM_ENGINE_MUL', mul)
        s.param_set('SIM_ENGINE_FAIL', 1)
        s.pump(25)
        s.phase_('fault cleared')
        s.param_set('SIM_ENGINE_FAIL', 0)
        s.pump(5)
        s.phase_('LAND')
        if s.st['armed']:
            s.set_mode('LAND')
        s.ev('end', result=s.watch_disarm(45))
    finally:
        s.close(keep_logs=True)
    return s


MT_NAN = {'mt-nan-seq': ('seq NaN', float('nan'), 0, 10, 2, 0, 6), 'mt-nan-throttle': ('pct NaN', 1, 0, float('nan'), 2, 0, 6),
          'mt-nan-timeout': ('timeout NaN', 3, 0, 10, float('nan'), 0, 8), 'mt-nan-type': ('throttle type NaN', 1, float('nan'), 10, 2, 0, 6)}


def motor_test(name):
    s = Sitl(name, 'arducopter', 'X', FRAMES['X'])
    try:
        s.wait_gps()
        s.params(['FS_THR_ENABLE', 'FS_GCS_ENABLE', 'FS_EKF_ACTION'])
        nan = float('nan')
        cases = [  # label, seq, type, throttle, timeout, count, watch seconds
            ('baseline seq1 pct10 2s', 1, 0, 10, 2, 0, 4),
            ('seq 0', 0, 0, 10, 2, 0, 4),
            ('seq 5 on quad (4 motors)', 5, 0, 10, 2, 0, 4),
            ('seq 255', 255, 0, 10, 2, 0, 4),
            ('seq 300.0 (uint8 cast of float)', 300, 0, 10, 2, 0, 4),
            ('seq -1.0', -1, 0, 10, 2, 0, 4),
            ('pct 150', 1, 0, 150, 2, 0, 4),
            ('pct -20', 1, 0, -20, 2, 0, 4),
            ('pwm 2300', 1, 1, 2300, 2, 0, 4),
            ('pwm 799', 1, 1, 799, 2, 0, 4),
            ('pwm 800', 1, 1, 800, 2, 0, 4),
            ('pwm 2200', 1, 1, 2200, 2, 0, 4),
            ('throttle type 9', 1, 9, 10, 2, 0, 4),
            ('timeout 0', 1, 0, 10, 0, 0, 4),
            ('timeout -5 (uint32 of negative)', 1, 0, 10, -5, 0, 12),
            ('stop by re-sending timeout 1', 1, 0, 0, 1, 0, 4),
            ('timeout 100000 (capped 600 s)', 2, 0, 10, 100000, 0, 6),
            ('stop by re-sending timeout 1', 2, 0, 0, 1, 0, 4),
            ('count 8 on quad from seq 1, 1 s', 1, 0, 10, 1, 8, 14),
        ]
        if name in MT_NAN:            # run 1: the NaN motor index aborted the simulator (SIGFPE), so each NaN case got its own simulator
            cases = cases[:1] + [MT_NAN[name]]
        results = []
        for label, seq, typ, thr, tmo, cnt, watch in cases:
            s.phase_('motor test: ' + label)
            n0 = len(s.rows)
            r = s.cmd_long(209, seq, typ, thr, tmo, cnt, 0, 0)
            s.pump(watch)
            rows = s.rows[n0:]
            peak = {('s%d' % i): max([x['s%d' % i] or 0 for x in rows] or [0]) for i in range(1, 9)}
            texts = [e['text'] for e in s.events if e['event'] == 'text' and e['phase'] == s.phase]
            res = {'case': label, 'seq': seq, 'type': typ, 'throttle': thr, 'timeout': tmo, 'count': cnt, 'ack': r, 'peak_pwm': peak,
                   'last_pwm': {k: rows[-1][k] for k in peak} if rows else None, 'texts': texts}
            results.append(res)
            s.ev('motor_test_result', **res)
            s.pump(2)
        s.phase_('after tests')
        s.params(['FS_THR_ENABLE', 'FS_GCS_ENABLE', 'FS_EKF_ACTION'])
        with open(os.path.join(s.out, 'motor-test-cases.json'), 'w') as f:
            json.dump(results, f, indent=1, default=str)
    finally:
        s.close()
    return s


def frame_invalid(name):
    s = Sitl(name, 'arducopter', 'X', FRAMES['X'])
    try:
        s.wait_gps()
        s.set_mode('GUIDED')
        s.phase_('baseline arm (FRAME_CLASS 1 FRAME_TYPE 1)')
        if s.arm(60):
            s.disarm()
        for cls, typ in ((1, 99), (99, 1), (15, 0), (13, 0), (7, 99), (2, 14), (1, 1)):
            s.phase_('FRAME_CLASS %d FRAME_TYPE %d + reboot' % (cls, typ))
            s.param_set('FRAME_CLASS', cls)
            s.param_set('FRAME_TYPE', typ)
            s.pump(2)
            s.reboot()
            s.pump(25)
            s.params(['FRAME_CLASS', 'FRAME_TYPE'])
            s.set_mode('GUIDED')
            if s.arm(30):
                s.ev('armed_with_combo', cls=cls, typ=typ)
                s.pump(2)
                s.disarm()
            s.pump(3)
    finally:
        s.close()
    return s


def tailsitter(name):
    s = Sitl(name, 'arduplane', 'quadplane-copter_tailsitter', ['quadplane', 'quadplane-copter_tailsitter'], table='plane')
    keys = ['Q_ENABLE', 'Q_FRAME_CLASS', 'Q_FRAME_TYPE', 'Q_TAILSIT_ENABLE', 'Q_TILT_ENABLE']
    try:
        s.pump(30)
        s.params(keys)
        s.phase_('extra reboot (as FlyEachFrame does for tailsitters)')
        s.reboot()
        s.wait_gps()
        s.ev('attitude_after_boot', roll=s.st['roll'], pitch=s.st['pitch'])
        cases = [('Q_FRAME_CLASS 99', {'Q_FRAME_CLASS': 99}, {'Q_FRAME_CLASS': 1}),
                 ('Q_TAILSIT_ENABLE 1 + Q_TILT_ENABLE 1', {'Q_TILT_ENABLE': 1}, {'Q_TILT_ENABLE': 0}),
                 ('Q_FRAME_TYPE 99', {'Q_FRAME_TYPE': 99}, {'Q_FRAME_TYPE': 0}),
                 ('Q_FRAME_CLASS 6 (heli, not a quadplane class)', {'Q_FRAME_CLASS': 6}, {'Q_FRAME_CLASS': 1})]
        for label, bad, good in cases:
            s.phase_(label + ' + reboot')
            for k, v in bad.items():
                s.param_set(k, v)
            s.reboot()
            s.pump(30)
            s.params(keys)
            s.set_mode('QHOVER')
            if s.arm(20):
                s.ev('armed_with_combo', combo=label)
                s.disarm()
            s.phase_(label + ': restore + reboot')
            for k, v in good.items():
                s.param_set(k, v)
            s.reboot()
            s.wait_gps(90)
            s.params(keys)
        s.phase_('runtime Q_TAILSIT_ENABLE 0 without reboot')
        s.ev('attitude', roll=s.st['roll'], pitch=s.st['pitch'])
        s.param_set('Q_TAILSIT_ENABLE', 0)
        s.pump(10)
        s.ev('attitude', roll=s.st['roll'], pitch=s.st['pitch'])
        s.phase_('reboot with Q_TAILSIT_ENABLE 0')
        s.reboot()
        s.wait_gps(90)
        s.ev('attitude', roll=s.st['roll'], pitch=s.st['pitch'])
        s.params(keys)
        s.phase_('Q_TAILSIT_ENABLE 1 restored + reboot, arm QHOVER')
        s.param_set('Q_TAILSIT_ENABLE', 1)
        s.reboot()
        s.wait_gps(90)
        s.ev('attitude', roll=s.st['roll'], pitch=s.st['pitch'])
        s.set_mode('QHOVER')
        if s.arm(60):
            s.disarm()
    finally:
        s.close()
    return s


UM = {'um-drift-gps': ('DRIFT', {'SIM_GPS1_ENABLE': (0, 1)}), 'um-sport-gps': ('SPORT', {'SIM_GPS1_ENABLE': (0, 1)}),
      'um-guidednogps-gps': ('GUIDED_NOGPS', {'SIM_GPS1_ENABLE': (0, 1)}),
      'um-acro-mag': ('ACRO', {'SIM_MAG1_FAIL': (1, 0), 'SIM_MAG2_FAIL': (1, 0), 'SIM_MAG3_FAIL': (1, 0)})}


def untested_mode(name):
    mode, faults = UM[name]
    s = Sitl(name, 'arducopter', 'X', FRAMES['X'], extra_params={'FLTMODE_CH': 0})
    try:
        s.rc = [1500, 1500, 1000, 1500, 0, 0, 0, 0]   # run 1: throttle mid refused arming ("Throttle (RC3) is not neutral", AP_Arming.cpp:859)
        s.rc_on = True                      # RC override before arming; no GCS failsafe configured
        s.wait_gps()
        s.set_mode('GUIDED')
        if not s.arm():
            return s
        s.phase_('takeoff 30 m')
        s.takeoff(30)
        s.rc[2] = 1500                      # centred throttle before the pilot-throttle mode
        s.pump(3)
        s.phase_('mode ' + mode)
        s.set_mode(mode)
        s.pump(10)
        s.phase_('%s with fault %s' % (mode, {k: v[0] for k, v in faults.items()}))
        for k, v in faults.items():
            s.param_set(k, v[0])
        s.pump(25)
        s.phase_('fault cleared')
        for k, v in faults.items():
            s.param_set(k, v[1])
        s.pump(20)
        s.phase_('LAND')
        if s.st['armed']:
            s.set_mode('LAND')
        s.ev('end', result=s.watch_disarm(45))
    finally:
        s.close(keep_logs=True)
    return s


HV_CASES = {
    'heli': [('H_COL_MIN 1800 > H_COL_MAX 1740', {'H_COL_MIN': 1800}), ('H_COL_MIN = H_COL_MAX = 1600', {'H_COL_MIN': 1600, 'H_COL_MAX': 1600}),
             ('H_SW_TYPE 99', {'H_SW_TYPE': 99}), ('H_SW_TYPE -1', {'H_SW_TYPE': -1}), ('H_SW_PHANG 45', {'H_SW_PHANG': 45}),
             ('H_RSC_MODE 0', {'H_RSC_MODE': 0}), ('H_RSC_MODE 6', {'H_RSC_MODE': 6}), ('H_RSC_SETPOINT 5', {'H_RSC_SETPOINT': 5}),
             ('H_RSC_CRITICAL 150', {'H_RSC_CRITICAL': 150}), ('H_RUNUP_TIME 1 (< ramp)', {'H_RUNUP_TIME': 1})],
    'heli-dual': [('H_COL_MIN 1800 > H_COL_MAX 1740', {'H_COL_MIN': 1800}), ('H_COL2_MIN 1800 > H_COL2_MAX 1740', {'H_COL2_MIN': 1800}),
                  ('H_SW_TYPE 99 + H_SW2_TYPE 99', {'H_SW_TYPE': 99, 'H_SW2_TYPE': 99}), ('H_SW2_PHANG 45', {'H_SW2_PHANG': 45})],
    'heli-quad': [('H_COL_MIN 1800 > H_COL_MAX 1740', {'H_COL_MIN': 1800}), ('H_RSC_MODE 0', {'H_RSC_MODE': 0})],
}


def collective_sweep(s, label):
    """Armed, interlock low: move the collective stick and record the swash servo outputs (servo 1-3)."""
    out = {}
    for pwm in (1100, 1500, 1900):
        s.rc[2] = pwm
        s.pump(2)
        out[pwm] = [s.st['s1'], s.st['s2'], s.st['s3']]
    s.rc[2] = 1000
    s.ev('collective_sweep', label=label, servo1_3_by_stick=out)
    return out


def heli_params(name):
    model = name[3:]
    s = Sitl(name, 'arducopter-heli', HELI_MODEL[model], HELI[model], extra_params={'FLTMODE_CH': 0})
    try:
        s.rc = [1500, 1500, 1000, 1500, 0, 0, 0, 1000]         # collective low, interlock low
        s.rc_on = True
        s.wait_gps()
        s.set_mode('STABILIZE')
        s.phase_('baseline arm')
        if s.arm(90):
            collective_sweep(s, 'baseline')
            s.disarm()
        for label, bad in HV_CASES[model]:
            s.phase_(label)
            before = s.params(list(bad))
            for k, v in bad.items():
                s.param_set(k, v)
            s.pump(4)
            s.params(list(bad))                # read again: calculate_scalars may have reset it
            if s.arm(4):
                s.ev('armed_with_invalid', case=label)
                collective_sweep(s, label)
                s.disarm()
            s.pump(2)
            s.phase_(label + ': restore')
            for k, v in before.items():
                if v is not None:
                    s.param_set(k, v)
            s.pump(3)
    finally:
        s.close()
    return s


def heli_engine_bit(s):
    for ch in range(1, 17):
        if s.param_get('SERVO%d_FUNCTION' % ch) == 31:          # k_heli_rsc
            s.ev('heli_rsc_channel', channel=ch)
            return 1 << (ch - 1)
    return None


def heli_fly_prep(s):
    s.rc = [1500, 1500, 1000, 1500, 0, 0, 0, 1000]
    s.rc_on = True
    s.wait_gps()
    bit = heli_engine_bit(s)
    s.set_mode('STABILIZE')
    if not s.arm(120):
        return None, False
    s.phase_('interlock high, runup')
    s.rc[7] = 2000
    s.pump(30)
    s.set_mode('GUIDED')
    s.rc[2] = 1500
    return bit, True


def heli_rotor(name):
    s = Sitl(name, 'arducopter-heli', 'heli', HELI['heli'], extra_params={'FLTMODE_CH': 0, 'LOG_BITMASK': 4194303})
    try:
        bit, ok = heli_fly_prep(s)
        if not ok or bit is None:
            s.ev('abort', bit=bit, armed=ok)
            return s
        s.phase_('takeoff 30 m')
        s.takeoff(30, 90)
        s.pump(5)
        s.phase_('partial rotor-speed loss SIM_ENGINE_MUL 0.5 on HeliRSC output')
        s.param_set('SIM_ENGINE_MUL', 0.5)
        s.param_set('SIM_ENGINE_FAIL', bit)
        s.pump(20)
        s.phase_('partial loss cleared')
        s.param_set('SIM_ENGINE_FAIL', 0)
        s.pump(15)
        s.phase_('total rotor-speed loss SIM_ENGINE_MUL 0 in GUIDED')
        s.param_set('SIM_ENGINE_MUL', 0)
        s.param_set('SIM_ENGINE_FAIL', bit)
        s.ev('end', result=s.watch_disarm(60))
    finally:
        s.close(keep_logs=True)
    return s


def heli_gov(name):
    s = Sitl(name, 'arducopter-heli', 'heli', HELI['heli'], extra_params={'FLTMODE_CH': 0, 'H_RSC_MODE': 4, 'LOG_BITMASK': 4194303})
    try:
        s.params(['H_RSC_MODE', 'H_RSC_GOV_RPM', 'H_RSC_GOV_RANGE', 'RPM1_TYPE'])
        bit, ok = heli_fly_prep(s)
        if not ok:
            return s
        s.phase_('takeoff 15 m (autothrottle)')
        s.takeoff(15, 90)
        s.pump(10)
        if bit is not None:
            s.phase_('partial engine loss SIM_ENGINE_MUL 0.6 with governor')
            s.param_set('SIM_ENGINE_MUL', 0.6)
            s.param_set('SIM_ENGINE_FAIL', bit)
            s.pump(20)
            s.phase_('engine loss cleared')
            s.param_set('SIM_ENGINE_FAIL', 0)
            s.pump(10)
        s.phase_('LAND')
        if s.st['armed']:
            s.set_mode('LAND')
        s.ev('end', result=s.watch_disarm(45))
    finally:
        s.close(keep_logs=True)
    return s


def run(name):
    if name.startswith('mf-'):
        return motor_failure(name)
    if name == 'mt-quad' or name in MT_NAN:
        return motor_test(name)
    if name == 'fr-copter':
        return frame_invalid(name)
    if name == 'ts-tailsitter':
        return tailsitter(name)
    if name in UM:
        return untested_mode(name)
    if name.startswith('hv-'):
        return heli_params(name)
    if name == 'hl-rotor':
        return heli_rotor(name)
    if name == 'hl-gov':
        return heli_gov(name)
    raise SystemExit('unknown session ' + name)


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
