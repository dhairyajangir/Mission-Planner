"""Plane / QuadPlane fault cases (batch C) on a disposable ArduPlane simulator (WSL, pymavlink, the custom-gcs mission helper). Simulator only, never a real aircraft.

    python3 sitl-plane-fault-batch-c.py <ardupilot tree> <out root> <custom-gcs dir> <instance 17|18> <case>

Cases (each starts its own simulator `arduplane -w --model <m> -I <instance>`; refuses to start if the TCP or RC-input UDP port is already in use; stops only its own Popen):
  arspd-plane / arspd-vtail  model plane / plane-vtail, AUTO loiter at 80 m; SIM_ARSPD_FAIL 3 (reading stuck at 3 m/s) for 90 s, cleared, then SIM_ARSPD_FAIL 40 for 60 s, cleared.
                             Source: libraries/AP_HAL_SITL/sitl_airspeed.cpp (_update_airspeed: airspeed = arspd.fail when positive); libraries/AP_Airspeed/AP_Airspeed_Health.cpp
                             (check_sensor_ahrs_wind_max_failures: "Airspeed sensor %d failure. Disabling" / "now OK. Re-enabled"; ARSPD_OPTIONS default in AP_Airspeed.cpp).
  gps-modes                  model plane, AUTO loiter; invalid / odd DO_SET_MODE numbers and a legacy SET_MODE in flight (ArduPlane/system.cpp set_mode_by_number ->
                             control_modes.cpp mode_from_mode_num -> AP_Vehicle::notify_no_such_mode "No such mode %u"); then SIM_GPS1_ENABLE 0 for ~90 s with LOITER, GUIDED,
                             RTL, CRUISE and AUTO requested during the loss; GPS restored.
  mode-wrap                  model plane, AUTO loiter; custom modes 256, 267, 65548, 2^24+7 (low byte 0, 11, 12, 7) to test the uint32 -> uint8 narrowing in Plane::set_mode.
  qmotor                     model quadplane, QLOITER hover at ~30 m; SIM_ENGINE_FAIL = bit of the first output with SERVOn_FUNCTION 33 (motor 1), SIM_ENGINE_MUL 0.5 for 25 s, then 0
                             (libraries/AP_HAL_SITL/SITL_State.cpp: servos[i] = (servos[i]-1000)*engine_mul + 1000 for masked outputs).
  qmotor-full                added after qmotor (hover needed ~75 % on every motor, so x0.5 already brought it down to the ground before the x0 step): SIM_ENGINE_MUL 0
                             straight from the hover for 45 s.
  yaw-rc                     model plane booted with YAW_RATE_ENABLE 1, ACRO_YAW_RATE 60, FS_LONG_ACTN 1; invalid YAW_RATE_ENABLE / ACRO_YAW_RATE values set on the ground (read back);
                             AUTO takeoff, ACRO with rudder, ACRO_YAW_RATE -90 in flight, then SIM_RC_FAIL 1 (no pulses) during ACRO for 25 s, restored
                             (ArduPlane/events.cpp rc_failsafe_short_on_event: ACRO -> CIRCLE; system.cpp check_long_failsafe; libraries/AP_RCProtocol/AP_RCProtocol_UDP.cpp).
RC: centred sticks are sent as SITL UDP RC input (16 x uint16, port 5501 + 10 * instance) at 50 Hz, throttle low until set; FLTMODE_CH 0 is set from a --defaults file.
Output per case under <out root>/<case>/: sitl-stdout.log, mavlink.tlog.gz, events.json (commands, acks, texts, param readbacks), timeseries.csv (1 Hz).
"""
import csv
import gzip
import json
import math
import os
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time

from pymavlink import mavutil

TREE, OUT_ROOT, GCS, INSTANCE, CASE = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5]
sys.path.insert(0, GCS)
from customgcs import mission  # noqa: E402

if INSTANCE not in (17, 18):
    sys.exit('only instances 17 and 18 are allowed for this batch')
PORT = 5760 + 10 * INSTANCE
RCIN = 5501 + 10 * INSTANCE
HOME = (-35.363261, 149.165230, 584.0)
M_LAT = 111320.0
M_LON = M_LAT * math.cos(math.radians(HOME[0]))
BIN = os.path.join(TREE, 'build/sitl/bin/arduplane')
T = os.path.join(TREE, 'Tools/autotest')
MODELS = {'arspd-plane': ('plane', [T + '/models/plane.parm']), 'arspd-vtail': ('plane-vtail', [T + '/models/plane.parm', T + '/default_params/plane-vtail.parm']),
          'gps-modes': ('plane', [T + '/models/plane.parm']), 'mode-wrap': ('plane', [T + '/models/plane.parm']), 'qmotor': ('quadplane', [T + '/default_params/quadplane.parm']),
          'qmotor-full': ('quadplane', [T + '/default_params/quadplane.parm']),
          'yaw-rc': ('plane', [T + '/models/plane.parm'])}
EXTRA = {'yaw-rc': 'YAW_RATE_ENABLE 1\nACRO_YAW_RATE 60\nFS_LONG_ACTN 1\n'}
PLANE_MODES = {0: 'MANUAL', 1: 'CIRCLE', 2: 'STABILIZE', 3: 'TRAINING', 4: 'ACRO', 5: 'FBWA', 6: 'FBWB', 7: 'CRUISE', 8: 'AUTOTUNE', 10: 'AUTO', 11: 'RTL', 12: 'LOITER',
               13: 'TAKEOFF', 14: 'AVOID_ADSB', 15: 'GUIDED', 16: 'INITIALISING', 17: 'QSTABILIZE', 18: 'QHOVER', 19: 'QLOITER', 20: 'QLAND', 21: 'QRTL', 22: 'QAUTOTUNE',
               23: 'QACRO', 24: 'THERMAL', 25: 'LOITER_ALT_QLAND', 26: 'AUTOLAND'}
ARSPD_HEALTH_BIT = mavutil.mavlink.MAV_SYS_STATUS_SENSOR_DIFFERENTIAL_PRESSURE


def at(north, east):
    return HOME[0] + north / M_LAT, HOME[1] + east / M_LON


def tcp_free(port):
    s = socket.socket()
    try:
        return s.connect_ex(('127.0.0.1', port)) != 0
    finally:
        s.close()


def udp_free(port):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.bind(('0.0.0.0', port))
        return True
    except OSError:
        return False
    finally:
        s.close()


class Rc(threading.Thread):
    """SITL UDP RC input, 16 channels at 50 Hz."""

    def __init__(self):
        super().__init__(daemon=True)
        self.ch = [1500] * 16
        self.ch[2] = 1000
        self.running = True
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def run(self):
        while self.running:
            self.sock.sendto(struct.pack('<16H', *self.ch), ('127.0.0.1', RCIN))
            time.sleep(0.02)


class Run:
    def __init__(self, m, rc):
        self.m, self.rc, self.events, self.rows, self.t0 = m, rc, [], [], time.time()
        self.phase = 'boot'
        self.st = {'mode': None, 'armed': None, 'alt_rel_m': None, 'airspeed': None, 'groundspeed': None, 'throttle': None, 'roll_deg': None, 'pitch_deg': None,
                   'gps_fix': None, 'gps_sats': None, 'arspd_healthy': None, 'est_lat': None, 'est_lon': None, 'sim_lat': None, 'sim_lon': None, 'sim_alt': None,
                   'servo3': None, 'servo5': None, 'servo6': None, 'servo7': None, 'servo8': None}
        self.acks, self.texts, self.next_row, self.next_hb = [], [], 0.0, 0.0

    def now(self):
        return round(time.time() - self.t0, 2)

    def ev(self, kind, **kw):
        e = {'t': self.now(), 'phase': self.phase, 'event': kind, **kw}
        self.events.append(e)
        print(e, flush=True)

    def handle(self, msg):
        t = msg.get_type()
        if msg.get_srcSystem() != self.m.target_system:
            return
        s = self.st
        if t == 'HEARTBEAT' and msg.get_srcComponent() == 1:
            mode = PLANE_MODES.get(msg.custom_mode, msg.custom_mode)
            armed = bool(msg.base_mode & 128)
            if mode != s['mode'] or armed != s['armed']:
                self.ev('heartbeat', mode=mode, armed=armed)
            s['mode'], s['armed'] = mode, armed
        elif t == 'GLOBAL_POSITION_INT':
            s['alt_rel_m'], s['est_lat'], s['est_lon'] = round(msg.relative_alt / 1000, 1), msg.lat / 1e7, msg.lon / 1e7
        elif t == 'VFR_HUD':
            s['airspeed'], s['groundspeed'], s['throttle'] = round(msg.airspeed, 1), round(msg.groundspeed, 1), msg.throttle
        elif t == 'ATTITUDE':
            s['roll_deg'], s['pitch_deg'] = round(math.degrees(msg.roll), 1), round(math.degrees(msg.pitch), 1)
        elif t == 'GPS_RAW_INT':
            s['gps_fix'], s['gps_sats'] = msg.fix_type, msg.satellites_visible
        elif t == 'SYS_STATUS':
            s['arspd_healthy'] = bool(msg.onboard_control_sensors_health & ARSPD_HEALTH_BIT)
        elif t == 'SIMSTATE':
            s['sim_lat'], s['sim_lon'] = msg.lat / 1e7, msg.lng / 1e7
        elif t == 'SERVO_OUTPUT_RAW':
            s['servo3'], s['servo5'], s['servo6'], s['servo7'], s['servo8'] = msg.servo3_raw, msg.servo5_raw, msg.servo6_raw, msg.servo7_raw, msg.servo8_raw
        elif t == 'STATUSTEXT':
            self.texts.append(msg.text)
            self.ev('text', text=msg.text, severity=msg.severity)
        elif t == 'COMMAND_ACK':
            self.acks.append(msg.result)
            self.ev('command_ack', command=msg.command, result=msg.result)

    def row(self):
        s = dict(self.st)
        err = None
        if None not in (s['est_lat'], s['sim_lat']):
            err = round(math.hypot((s['est_lat'] - s['sim_lat']) * M_LAT, (s['est_lon'] - s['sim_lon']) * M_LON), 1)
        self.rows.append({'t': self.now(), 'phase': self.phase, **s, 'est_vs_sim_horiz_m': err, 'rc_ch3': self.rc.ch[2], 'rc_ch4': self.rc.ch[3]})

    def pump(self, seconds, until=None):
        end = time.time() + seconds
        while time.time() < end:
            if time.time() >= self.next_hb:
                self.next_hb = time.time() + 1
                self.m.mav.heartbeat_send(mavutil.mavlink.MAV_TYPE_GCS, mavutil.mavlink.MAV_AUTOPILOT_INVALID, 0, 0, 0)
            msg = self.m.recv_match(blocking=True, timeout=0.1)
            if msg is not None:
                self.handle(msg)
            if time.time() >= self.next_row:
                self.next_row = time.time() + 1
                self.row()
            if until is not None and until(self.st):
                return True
        return False

    def param(self, name, value=None):
        """Set (or, with value None, read) a parameter and return the value read back."""
        if value is None:
            self.m.mav.param_request_read_send(self.m.target_system, self.m.target_component, name.encode(), -1)
        else:
            self.m.mav.param_set_send(self.m.target_system, self.m.target_component, name.encode(), float(value), mavutil.mavlink.MAV_PARAM_TYPE_REAL32)
        end = time.time() + 5
        while time.time() < end:
            msg = self.m.recv_match(blocking=True, timeout=0.2)
            if msg is None:
                continue
            self.handle(msg)
            if msg.get_type() == 'PARAM_VALUE' and msg.param_id.rstrip('\x00') == name:
                self.ev('param', name=name, sent=None if value is None else str(value), readback=msg.param_value)
                return msg.param_value
        self.ev('param', name=name, sent=None if value is None else str(value), readback=None)
        return None

    def mode(self, number, label=None, base=mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED, wait=3.0):
        self.phase = label or 'mode %s' % number
        before, n_acks, n_texts = self.st['mode'], len(self.acks), len(self.texts)
        self.m.mav.command_long_send(self.m.target_system, self.m.target_component, mavutil.mavlink.MAV_CMD_DO_SET_MODE, 0, base, number, 0, 0, 0, 0, 0)
        self.pump(wait)
        r = {'requested': number, 'base_mode': base, 'mode_before': before, 'acks': self.acks[n_acks:], 'texts': self.texts[n_texts:], 'mode_after': self.st['mode'],
             'armed_after': self.st['armed'], 'alt_after': self.st['alt_rel_m']}
        self.ev('mode_request', **r)
        return r

    def arm(self, timeout=180):
        self.phase = 'arm'
        end = time.time() + timeout
        while time.time() < end:
            self.m.mav.command_long_send(self.m.target_system, self.m.target_component, 400, 0, 1, 0, 0, 0, 0, 0, 0)
            if self.pump(4, until=lambda s: s['armed']):
                return True
        return False


def launch_plane(r):
    items = [mission.Item(0, 0, 16, 0, 1, 0, 0, 0, 0, HOME[0], HOME[1], HOME[2]), mission.Item(1, 3, 22, 1, 1, 15.0, 0, 0, 0, 0.0, 0.0, 60.0),
             mission.Item(2, 3, 17, 0, 1, 0, 0, 0, 0, at(300, 0)[0], at(300, 0)[1], 80.0)]
    r.ev('mission_upload', ack=mission.upload(r.m, items))
    r.mode(0, 'MANUAL before arming')
    if not r.arm():
        r.ev('abort', reason='not armed')
        return False
    r.mode(10, 'AUTO takeoff')
    r.phase = 'climb'
    ok = r.pump(120, until=lambda s: (s['alt_rel_m'] or 0) > 70)
    r.ev('climb', reached_70m=ok, alt=r.st['alt_rel_m'])
    r.phase = 'cruise baseline'
    r.pump(30)
    return ok


def case_arspd(r):
    if not launch_plane(r):
        return
    r.param('ARSPD_OPTIONS')
    r.param('ARSPD_USE')
    for value, hold in ((3.0, 90), (40.0, 60)):
        r.param('SIM_ARSPD_FAIL', value)
        r.phase = 'SIM_ARSPD_FAIL %g' % value
        r.pump(hold)
        r.param('ARSPD_USE')
        r.param('SIM_ARSPD_FAIL', 0)
        r.phase = 'SIM_ARSPD_FAIL cleared after %g' % value
        r.pump(60)
        r.param('ARSPD_USE')


def case_gps_modes(r):
    if not launch_plane(r):
        return
    for num in (9, 16, 17, 20, 22, 24, 26, 27, 99, 255, -1, 10.7, 1e10):
        res = r.mode(num, 'invalid mode %s' % num)
        if res['mode_after'] != 'AUTO':
            r.mode(10, 'back to AUTO after %s' % num)
    res = r.mode(11, 'RTL with base_mode 0 (no custom-mode flag)', base=0)
    if res['mode_after'] != 'AUTO':
        r.mode(10, 'back to AUTO')
    r.phase = 'legacy SET_MODE custom 99'
    r.m.mav.set_mode_send(r.m.target_system, mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED, 99)
    r.pump(3)
    r.ev('legacy_set_mode', custom=99, mode_after=r.st['mode'])
    r.param('SIM_GPS1_ENABLE', 0)
    r.phase = 'GPS lost, AUTO'
    r.pump(20)
    for num, name in ((12, 'LOITER'), (15, 'GUIDED'), (11, 'RTL'), (7, 'CRUISE'), (10, 'AUTO')):
        r.mode(num, 'GPS lost: request %s' % name, wait=12)
    r.param('SIM_GPS1_ENABLE', 1)
    r.phase = 'GPS restored'
    r.pump(60)


def case_mode_wrap(r):
    """Added after gps-modes: custom mode 1e10 was accepted as MANUAL. Plane::set_mode(uint8_t) (system.cpp) receives the uint32 custom_mode of
    GCS_MAVLINK::_set_mode_common, so only the low 8 bits count; these values are exact in float32 and need no out-of-range float conversion."""
    if not launch_plane(r):
        return
    for num in (256, 267, 65548, 2 ** 24 + 7):
        r.mode(num, 'wrapped mode %d (low byte %d)' % (num, num & 255), wait=5)
        if r.st['mode'] != 'AUTO':
            r.mode(10, 'back to AUTO after %d' % num)


def case_qmotor(r, steps=((0.5, 25), (0.0, 40))):
    funcs = {i: r.param('SERVO%d_FUNCTION' % i) for i in range(1, 13)}
    motor1 = next((i for i, f in funcs.items() if f == 33), None)
    r.ev('motor1_output', output=motor1)
    if motor1 is None:
        return
    r.mode(19, 'QLOITER before arming')
    if not r.arm():
        r.ev('abort', reason='not armed')
        return
    r.phase = 'climb (throttle stick 1800)'
    r.rc.ch[2] = 1800
    ok = r.pump(40, until=lambda s: (s['alt_rel_m'] or 0) > 30)
    r.rc.ch[2] = 1500
    r.ev('climb', reached_30m=ok, alt=r.st['alt_rel_m'])
    r.phase = 'hover baseline'
    r.pump(20)
    r.param('SIM_ENGINE_FAIL', 1 << (motor1 - 1))
    for mul, hold in steps:
        r.param('SIM_ENGINE_MUL', mul)
        r.phase = 'output %d (motor 1) thrust x%g' % (motor1, mul)
        r.pump(hold)
    r.ev('end_state', **r.st)


def case_yaw_rc(r):
    for name, values, good in (('YAW_RATE_ENABLE', (float('nan'), float('inf'), -1, 2, 255), 1), ('ACRO_YAW_RATE', (float('nan'), float('inf'), -90, 1e6), 60)):
        r.phase = 'invalid %s on ground' % name
        for v in values:
            r.param(name, v)
        r.param(name, good)
    if not launch_plane(r):
        return
    r.rc.ch[2] = 1500
    r.mode(4, 'ACRO', wait=10)
    r.phase = 'ACRO rudder 1700'
    r.rc.ch[3] = 1700
    r.pump(8)
    r.param('ACRO_YAW_RATE', -90)
    r.phase = 'ACRO rudder 1700, ACRO_YAW_RATE -90'
    r.pump(8)
    r.param('ACRO_YAW_RATE', 60)
    r.phase = 'ACRO rudder 1700 restored'
    r.pump(4)
    r.param('SIM_RC_FAIL', 1)
    r.phase = 'SIM_RC_FAIL 1 (no pulses) in ACRO'
    r.pump(25)
    r.param('SIM_RC_FAIL', 0)
    r.phase = 'RC restored'
    r.rc.ch[3] = 1500
    r.pump(25)


CASES = {'arspd-plane': case_arspd, 'arspd-vtail': case_arspd, 'gps-modes': case_gps_modes, 'mode-wrap': case_mode_wrap, 'qmotor': case_qmotor, 'qmotor-full': lambda r: case_qmotor(r, ((0.0, 45),)), 'yaw-rc': case_yaw_rc}


def main():
    model, defaults = MODELS[CASE]
    if not tcp_free(PORT) or not udp_free(RCIN):
        sys.exit('tcp %d or udp %d already in use: refusing to start (instance %d may belong to another session)' % (PORT, RCIN, INSTANCE))
    out = os.path.join(OUT_ROOT, CASE)
    os.makedirs(out, exist_ok=True)
    work = os.path.expanduser('~/cg-fault-c-%s' % CASE)
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    extra = os.path.join(work, 'batch-c.parm')
    with open(extra, 'w') as f:
        f.write('FLTMODE_CH 0\n' + EXTRA.get(CASE, ''))
    cmd = [BIN, '-w', '--model', model, '--defaults', ','.join(defaults + [extra]), '-I', str(INSTANCE), '-s', '1', '--home', '%s,%s,%s,0' % HOME]
    log = open(os.path.join(out, 'sitl-stdout.log'), 'w')
    proc = subprocess.Popen(cmd, cwd=work, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    rc = Rc()
    rc.start()
    result = {'case': CASE, 'cmd': cmd, 'extra_defaults': open(extra).read(), 'pid': proc.pid}
    r = None
    tlog = os.path.join(out, 'mavlink.tlog')
    try:
        m = None
        for _ in range(60):
            try:
                m = mavutil.mavlink_connection('tcp:127.0.0.1:%d' % PORT, autoreconnect=False, source_system=255)
                break
            except Exception:
                time.sleep(1)
        m.setup_logfile(tlog, mode='wb')
        m.wait_heartbeat(timeout=60)
        m.mav.request_data_stream_send(m.target_system, m.target_component, mavutil.mavlink.MAV_DATA_STREAM_ALL, 4, 1)
        r = Run(m, rc)
        r.pump(40)                       # let the EKF settle
        CASES[CASE](r)
    except Exception as e:
        result['exception'] = repr(e)
    finally:
        rc.running = False
        proc.terminate()                 # only our own child
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        log.close()
        result['exit_code'] = proc.returncode
        if r is not None:
            result['events'] = r.events
            with open(os.path.join(out, 'timeseries.csv'), 'w', newline='') as f:
                w = csv.DictWriter(f, list(r.rows[0].keys()), lineterminator='\n')
                w.writeheader()
                w.writerows(r.rows)
        with open(os.path.join(out, 'events.json'), 'w') as f:
            json.dump(result, f, indent=1, default=str)
        if os.path.exists(tlog):
            with open(tlog, 'rb') as src, gzip.open(tlog + '.gz', 'wb') as dst:
                shutil.copyfileobj(src, dst)
            os.remove(tlog)


if __name__ == '__main__':
    main()
