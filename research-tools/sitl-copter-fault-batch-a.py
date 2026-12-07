"""Copter fault batch A: one injected fault per flown mode/feature ledger row. Simulator only (disposable Copter SITL, never hardware or a live link).

Rows and the fault each case adds to the earlier clean flights (pinned snapshot 72b23820 source read first):
  autotune-rc-loss          ledger:copter-autotune-entry-gates   AUTOTUNE active (entered from ALT_HOLD), then RC loss (SIM_RC_FAIL=1), then an AUTOTUNE request during the
                                                                   radio failsafe (events.cpp failsafe_radio_on_event; mode_autotune.cpp AutoTune::init allows only ALT_HOLD,
                                                                   LOITER, POSHOLD, STABILIZE as the current mode).
  flip-rc-loss              ledger:copter-flip-mode-flight       RC loss injected the moment FLIP is reported (SIM_RC_FAIL=1), then a second flip with SIM_RC_FAIL=2 (throttle
                                                                   950 pulses). mode_flip.cpp run() has no failsafe handling of its own; the radio failsafe changes mode.
  zigzag-gps-loss           ledger:copter-zigzag-auto-flight     GPS fix removed (SIM_GPS1_ENABLE=0 -> SIM_GPS.cpp have_lock false) during the first ZigZag auto leg; default
                                                                   FS_EKF_ACTION. ZigZag requires a position estimate (ekf_check.cpp failsafe_ekf_event).
  fence-backup-gps-loss     ledger:copter-fence-backup-recovery  After the first circle breach (BRAKE) and a pilot LOITER, GPS fix removed (FS_EKF_ACTION=2 AltHold), pilot flies
                                                                   outward, GPS restored. AC_Fence::check_fence_circle only refreshes _home_distance_m when
                                                                   get_relative_position_NE_home() succeeds ('we (may) remain breached if we can't update home').
  fence-giveup-gps-loss     ledger:copter-fence-giveup-distance  170 m north of home with the 50 m circle fence disabled, GPS fix removed (FS_EKF_ACTION=2), then
                                                                   MAV_CMD_DO_FENCE_ENABLE, then GPS restored. While the fence was disabled check_fence_circle returned before
                                                                   updating _home_distance_m, so with no position the stale value is the boot value.
  mission-pause-faults      ledger:mission-pause-restart         MAV_CMD_DO_PAUSE_CONTINUE with param1 = 2.0 and 256.0 (GCS_MAVLink_Copter.cpp handle_command_pause_continue
                                                                   tests '(uint8_t) packet.param1' against 0 and 1, else DENIED), then a GCS link drop (heartbeats stopped,
                                                                   FS_GCS_ENABLE=1 set after takeoff) while paused, link restored, AUTO re-entered.
  mission-pause-nan         ledger:mission-pause-restart         param1 = NaN alone (run 1 sent it second and the simulator aborted with 'Floating point exception'; run 1 is
                                                                   archived). Optional env FAULT_WRAPPER prefixes the simulator command (gdb for a backtrace).
  mission-pause-nan-no-fpe-trap                                  the same with SIM_FLOAT_EXCEPT=0 (AP_HAL_SITL Scheduler.cpp then does not enable the FE_INVALID trap), to
                                                                   see what the cast yields when nothing traps (x86-64 SITL, not hardware).

SITL RC input is the UDP '<16H' socket (port 5501 + 10*I); FLTMODE_CH=0 and throttle centred (1500) once airborne. Shared-host safety: only -I 13 or 14 are accepted, the script
refuses to start if the MAVLink TCP port (5760 + 10*I) is already in use, and it terminates only the simulator process it started (its own Popen).

    ~/venv-ap/bin/python sitl-copter-fault-batch-a.py <arducopter binary> <out dir> <custom-gcs dir> <13|14> <case>
"""
import csv
import json
import math
import os
import shutil
import socket
import struct
import subprocess
import sys
import time

BIN, OUT, GCS, INSTANCE, CASE = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5]
sys.path.insert(0, GCS)
from customgcs import flight, link, mission  # noqa: E402
from pymavlink import mavutil  # noqa: E402

ALLOWED_INSTANCES = (13, 14)
TCP_PORT = 5760 + 10 * INSTANCE
RC_PORT = 5501 + 10 * INSTANCE
HOME = (-35.363261, 149.165230, 584.0)
MODES = {'STABILIZE': 0, 'ACRO': 1, 'ALT_HOLD': 2, 'AUTO': 3, 'GUIDED': 4, 'LOITER': 5, 'RTL': 6, 'LAND': 9, 'DRIFT': 11, 'SPORT': 13,
         'FLIP': 14, 'AUTOTUNE': 15, 'POSHOLD': 16, 'BRAKE': 17, 'SMART_RTL': 21, 'ZIGZAG': 24}
NAMES = {v: k for k, v in MODES.items()}
EKF_POS_HORIZ_ABS = 16
TYPE_MASK_POSITION_ONLY = 0b0000111111111000
PITCH_FWD = 1300
DEG_M = 111319.5
PROC = None


def port_free(port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        return s.connect_ex(('127.0.0.1', port)) != 0
    finally:
        s.close()


class Rig:
    def __init__(self, conn):
        self.c = conn
        self.rc = [1500] * 16
        self.rc[2] = 1000
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.t_rc = self.t_hb = 0.0
        self.send_hb = True
        self.t0 = time.time()
        self.notes, self.rows, self.acks, self.texts = [], [], [], []
        self.mode = self.pos = self.alt = self.att = self.fstat = self.true_ne = None
        self.armed = False
        self.ekf_flags = None
        self.mis_seq = None
        self.params = {}

    def now(self):
        return time.time() - self.t0

    def note(self, s):
        line = 't=%7.2f %s' % (self.now(), s)
        self.notes.append(line)
        print(line, flush=True)

    def dist(self):
        return None if self.pos is None else math.hypot(self.pos[0], self.pos[1])

    def true_dist(self):
        return None if self.true_ne is None else math.hypot(*self.true_ne)

    def speed(self):
        return None if self.pos is None else math.hypot(self.pos[3], self.pos[4])

    def row(self, kind):
        p = self.pos or (None,) * 5
        a = self.att
        self.rows.append([round(self.now(), 3), kind, NAMES.get(self.mode, self.mode), self.armed,
                          *(None if v is None else round(v, 2) for v in p),
                          None if self.alt is None else round(self.alt, 2),
                          None if self.true_ne is None else round(self.true_ne[0], 1), None if self.true_ne is None else round(self.true_ne[1], 1),
                          None if a is None else round(math.degrees(a.roll), 1), None if a is None else round(math.degrees(a.pitch), 1),
                          None if a is None else round(math.degrees(a.rollspeed), 0), None if a is None else round(math.degrees(a.pitchspeed), 0),
                          None if self.fstat is None else self.fstat[1], self.ekf_flags, self.mis_seq, int(self.send_hb), self.rc[0], self.rc[1], self.rc[2]])

    def pump(self, secs, until=None):
        end = time.time() + secs
        while time.time() < end:
            if PROC is not None and PROC.poll() is not None:
                # added after the gdb NaN run, where pymavlink printed 'EOF on TCP socket' in a loop once the simulator had stopped
                raise RuntimeError('simulator process exited (code %s)' % PROC.returncode)
            if time.time() - self.t_rc >= 0.04:
                self.sock.sendto(struct.pack('<16H', *self.rc), ('127.0.0.1', RC_PORT))
                self.t_rc = time.time()
            if self.send_hb and time.time() - self.t_hb >= 1.0:
                self.c.mav.heartbeat_send(mavutil.mavlink.MAV_TYPE_GCS, mavutil.mavlink.MAV_AUTOPILOT_INVALID, 0, 0, 0)
                self.t_hb = time.time()
            msg = self.c.recv_match(blocking=True, timeout=0.02)
            if msg is not None:
                self.handle(msg)
            if until is not None and until():
                return True
        return False

    def handle(self, msg):
        k = msg.get_type()
        if k == 'STATUSTEXT':
            self.texts.append((self.now(), msg.text))
            self.note('vehicle: %s' % msg.text)
        elif k == 'HEARTBEAT' and msg.get_srcComponent() == 1 and msg.type not in (6, 27):
            m, armed = msg.custom_mode, flight.is_armed(msg)
            if m != self.mode or armed != self.armed:
                self.note('heartbeat mode=%s armed=%s dist=%s true_dist=%s alt=%s' % (NAMES.get(m, m), armed, rnd(self.dist()), rnd(self.true_dist()), rnd(self.alt)))
            self.mode, self.armed = m, armed
        elif k == 'COMMAND_ACK':
            self.acks.append((self.now(), msg.command, msg.result))
            self.note('COMMAND_ACK command=%d result=%d' % (msg.command, msg.result))
        elif k == 'PARAM_VALUE':
            self.params[msg.param_id.rstrip('\x00')] = msg.param_value
        elif k == 'GLOBAL_POSITION_INT':
            self.alt = msg.relative_alt / 1000.0
        elif k == 'LOCAL_POSITION_NED':
            self.pos = (msg.x, msg.y, -msg.z, msg.vx, msg.vy)
            self.row('pos')
        elif k == 'ATTITUDE':
            self.att = msg
            if self.mode == MODES['FLIP'] or getattr(self, 'att_rows', False):
                self.row('att')
        elif k == 'FENCE_STATUS':
            st = (msg.breach_status, msg.breach_count, msg.breach_type)
            if self.fstat is None or st[:2] != self.fstat[:2]:
                self.note('FENCE_STATUS breached=%d count=%d type=%d dist=%s true_dist=%s' % (st[0], st[1], st[2], rnd(self.dist()), rnd(self.true_dist())))
            self.fstat = st
        elif k == 'EKF_STATUS_REPORT':
            if msg.flags != self.ekf_flags:
                self.note('EKF_STATUS_REPORT flags=0x%x (pos_horiz_abs=%d) pos_var=%.2f' % (msg.flags, bool(msg.flags & EKF_POS_HORIZ_ABS), msg.pos_horiz_variance))
            self.ekf_flags = msg.flags
        elif k == 'SIMSTATE':
            self.true_ne = ((msg.lat * 1e-7 - HOME[0]) * DEG_M, (msg.lng * 1e-7 - HOME[1]) * DEG_M * math.cos(math.radians(HOME[0])))
        elif k == 'MISSION_CURRENT':
            if msg.seq != self.mis_seq:
                self.note('MISSION_CURRENT seq=%d' % msg.seq)
            self.mis_seq = msg.seq

    def cmd(self, command, *p):
        p = list(p) + [0.0] * (7 - len(p))
        self.c.mav.command_long_send(self.c.target_system, self.c.target_component, command, 0, *p)

    def wait_ack(self, command, since, timeout=3.0):
        self.pump(timeout, until=lambda: any(a[1] == command and a[0] >= since for a in self.acks))
        got = [a for a in self.acks if a[1] == command and a[0] >= since]
        return got[0][2] if got else None

    def set_mode(self, name, settle=1.0):
        t = self.now()
        self.cmd(176, 1, MODES[name])
        ack = self.wait_ack(176, t, settle)
        self.pump(max(0.0, settle - (self.now() - t)))
        self.note('set_mode %s -> ack %s, mode now %s' % (name, ack, NAMES.get(self.mode, self.mode)))
        return ack

    def setp(self, name, value, timeout=3.0):
        """Set a parameter without stopping the RC/heartbeat pump; wait for the PARAM_VALUE echo."""
        self.params.pop(name, None)
        self.c.mav.param_set_send(self.c.target_system, self.c.target_component, name.encode(), float(value), mavutil.mavlink.MAV_PARAM_TYPE_REAL32)
        self.pump(timeout, until=lambda: name in self.params)
        self.note('param %s := %s echo %s' % (name, value, self.params.get(name)))
        return self.params.get(name)

    def texts_since(self, t):
        return [(round(a, 2), b) for a, b in self.texts if a >= t]


def rnd(v, n=1):
    return None if v is None else round(v, n)


def stream(conn):
    for mid, us in ((30, 20000), (32, 100000), (33, 200000), (162, 200000), (193, 500000), (164, 200000), (42, 500000), (0, 200000)):
        conn.mav.command_long_send(conn.target_system, conn.target_component, 511, 0, mid, us, 0, 0, 0, 0, 0)


def boot(work, defaults):
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    parm = os.path.join(OUT, CASE + '-defaults.parm')
    with open(parm, 'w') as f:
        f.writelines('%s %g\n' % kv for kv in defaults.items())
    cmd = [BIN, '-w', '--model', '+', '-I', str(INSTANCE), '-s', '1', '--home', '%s,%s,%s,0' % HOME, '--defaults', parm]
    wrapper = os.environ.get('FAULT_WRAPPER')      # e.g. "gdb -batch -ex run -ex bt --args" for a backtrace after an abort
    if wrapper:
        cmd = wrapper.split() + cmd
    proc = subprocess.Popen(cmd, cwd=work, stdout=open(os.path.join(OUT, CASE + '-sitl-stdout.log'), 'w'), stderr=subprocess.STDOUT)
    return proc, cmd


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(60)
        except subprocess.TimeoutExpired:
            proc.kill()


def readback(r, names):
    vals = link.read_params(r.c)
    r.note('readback ' + ' '.join('%s=%s' % (n, vals.get(n)) for n in names))
    return {n: vals.get(n) for n in names}


def takeoff(r, alt):
    r.note('GUIDED: %s' % flight.set_mode(r.c, 'GUIDED', table='copter').detail)
    armed = flight.arm(r.c, timeout=120.0)
    r.note('arm: %s' % armed.detail)
    if not armed.ok:
        return False
    r.cmd(22, 0, 0, 0, 0, 0, 0, alt)
    r.pump(60, until=lambda: r.alt is not None and r.alt > alt - 1.0)
    r.rc[2] = 1500
    r.pump(4)
    r.note('takeoff alt=%s' % rnd(r.alt))
    return True


def finish(r, secs=120):
    """Leave the autopilot's own mode to finish; if still armed after secs, LAND."""
    r.pump(secs, until=lambda: not r.armed)
    if r.armed:
        r.note('still armed after %d s: LAND to finish' % secs)
        r.set_mode('LAND')
        r.pump(90, until=lambda: not r.armed)
    r.note('finish: armed=%s mode=%s' % (r.armed, NAMES.get(r.mode, r.mode)))


def goto_local(r, north, east, alt, timeout=120.0, tol=4.0):
    end = time.time() + timeout
    while time.time() < end:
        r.c.mav.set_position_target_local_ned_send(0, r.c.target_system, r.c.target_component, mavutil.mavlink.MAV_FRAME_LOCAL_NED, TYPE_MASK_POSITION_ONLY,
                                                   north, east, -alt, 0, 0, 0, 0, 0, 0, 0, 0)
        if r.pump(0.5, until=lambda: r.pos is not None and math.hypot(r.pos[0] - north, r.pos[1] - east) <= tol):
            return True
    return False


# ---------------------------------------------------------------- cases

def case_autotune(r, res):
    if not takeoff(r, 25.0):
        return
    r.set_mode('ALT_HOLD', 3.0)
    res['autotune_ack'] = r.set_mode('AUTOTUNE', 1.0)
    r.pump(5)
    res['mode_before_fault'] = NAMES.get(r.mode, r.mode)
    t_fault = r.now()
    res['t_fault'] = round(t_fault, 2)
    r.setp('SIM_RC_FAIL', 1)
    r.pump(15, until=lambda: r.mode != MODES['AUTOTUNE'])
    res['mode_after_fault'] = NAMES.get(r.mode, r.mode)
    res['s_fault_to_mode_change'] = round(r.now() - t_fault, 2) if r.mode != MODES['AUTOTUNE'] else None
    r.pump(5)
    t = r.now()
    res['autotune_during_failsafe_ack'] = r.set_mode('AUTOTUNE', 2.0)
    res['mode_after_autotune_request_in_failsafe'] = NAMES.get(r.mode, r.mode)
    res['texts_fault'] = r.texts_since(t_fault)
    r.setp('SIM_RC_FAIL', 0)
    r.pump(8)
    res['mode_after_rc_restored'] = NAMES.get(r.mode, r.mode)
    t = r.now()
    res['autotune_after_restore_ack'] = r.set_mode('AUTOTUNE', 2.0)
    res['mode_after_autotune_request_after_restore'] = NAMES.get(r.mode, r.mode)
    res['texts_after_restore'] = r.texts_since(t)
    finish(r)


def flip_once(r, rc_fail, label):
    out = {'label': label, 'SIM_RC_FAIL': rc_fail}
    r.rc[0] = r.rc[1] = 1500
    r.rc[2] = 1500
    r.set_mode('ALT_HOLD', 4.0)
    out['alt_start'] = rnd(r.alt)
    r.att_rows = True
    t_req = r.now()
    r.cmd(176, 1, MODES['FLIP'])
    r.pump(3, until=lambda: r.mode == MODES['FLIP'])
    out['flip_seen_s'] = rnd(r.now() - t_req, 2) if r.mode == MODES['FLIP'] else None
    t_fault = r.now()
    r.setp('SIM_RC_FAIL', rc_fail, timeout=1.0)
    out['t_fault_after_request_s'] = round(t_fault - t_req, 2)
    r.pump(10)
    r.att_rows = False
    seg = [x for x in r.rows if x[0] >= t_req and x[1] == 'att']
    out['peak_roll_rate_dps'] = max((x[14] for x in seg if x[14] is not None), key=abs, default=None)
    alts = [x[9] for x in r.rows if x[0] >= t_req and x[9] is not None]
    out['alt_min'] = min(alts) if alts else None
    modes = []
    for x in r.rows:
        if x[0] >= t_req and (not modes or modes[-1][1] != x[2]):
            modes.append((round(x[0] - t_req, 2), x[2]))
    out['mode_sequence_from_request'] = modes
    out['texts'] = r.texts_since(t_req)
    upright = [x for x in seg if x[0] > t_fault and x[12] is not None and abs(x[12]) < 20 and abs(x[13]) < 20]
    out['first_near_level_after_fault_s'] = rnd(upright[0][0] - t_req, 2) if upright else None
    r.setp('SIM_RC_FAIL', 0)
    r.pump(6)
    out['mode_after_restore'] = NAMES.get(r.mode, r.mode)
    out['armed'] = r.armed
    r.note('FLIP RESULT ' + json.dumps(out))
    return out


def case_flip(r, res):
    if not takeoff(r, 30.0):
        return
    res['flips'] = [flip_once(r, 1, 'rc-fail-1-no-pulses')]
    if r.armed:
        r.set_mode('GUIDED', 1.0)
        r.cmd(22, 0, 0, 0, 0, 0, 0, 30.0)
        goto_local(r, 0.0, 0.0, 30.0, timeout=60.0)
        r.pump(30, until=lambda: r.alt is not None and r.alt > 28.5)
        if r.mode == MODES['GUIDED'] and r.alt and r.alt > 15:
            res['flips'].append(flip_once(r, 2, 'rc-fail-2-throttle-950'))
        else:
            r.note('second flip skipped: mode=%s alt=%s' % (NAMES.get(r.mode, r.mode), r.alt))
    finish(r)


def case_zigzag(r, res):
    res['zigzag_params'] = [(n, r.setp(n, v)) for n, v in (('ZIGZ_LINE_NUM', 3), ('ZIGZ_SIDE_DIST', 8), ('ZIGZ_WP_DELAY', 0), ('ZIGZ_DIRECTION', 0))]
    if not takeoff(r, 20.0):
        return
    r.set_mode('LOITER', 3.0)
    r.set_mode('ZIGZAG', 1.0)
    t = r.now()
    r.rc[7] = 1100
    r.pump(3, until=lambda: any('point A' in x for _, x in r.texts_since(t)))
    pos_a = r.pos
    r.rc[0] = 1700
    r.pump(15, until=lambda: math.hypot(r.pos[0] - pos_a[0], r.pos[1] - pos_a[1]) > 15)
    r.rc[0] = 1500
    r.pump(15, until=lambda: r.speed() is not None and r.speed() < 0.3)
    r.rc[7] = 1500
    r.pump(0.5)
    t = r.now()
    r.rc[7] = 1900
    r.pump(3, until=lambda: any('point B' in x for _, x in r.texts_since(t)))
    r.rc[7] = 1500
    r.pump(1)
    res['pos_a'], res['pos_b'] = pos_a, r.pos
    t_auto = r.now()
    r.rc[8] = 1900
    r.pump(10, until=lambda: any('moving to' in x for _, x in r.texts_since(t_auto)))
    r.pump(1.0)
    res['mode_before_fault'] = NAMES.get(r.mode, r.mode)
    res['speed_before_fault'] = rnd(r.speed(), 2)
    t_fault = r.now()
    res['t_fault'] = round(t_fault, 2)
    r.setp('SIM_GPS1_ENABLE', 0)
    r.pump(60, until=lambda: r.mode != MODES['ZIGZAG'])
    res['mode_after_fault'] = NAMES.get(r.mode, r.mode)
    res['s_fault_to_mode_change'] = round(r.now() - t_fault, 2) if r.mode != MODES['ZIGZAG'] else None
    res['est_vs_true_at_change'] = (r.pos[:2] if r.pos else None, r.true_ne)
    r.pump(20, until=lambda: not r.armed)
    res['texts_fault'] = r.texts_since(t_fault)
    r.setp('SIM_GPS1_ENABLE', 1)
    r.rc[8] = 1500
    finish(r)
    res['final_true_ne'] = r.true_ne


def case_fence_backup(r, res):
    if not takeoff(r, 20.0):
        return
    r.set_mode('LOITER', 3.0)
    r.rc[1] = PITCH_FWD
    r.pump(60, until=lambda: r.fstat is not None and r.fstat[1] >= 1 and r.mode != MODES['LOITER'])
    res['first_breach'] = {'mode': NAMES.get(r.mode, r.mode), 'dist': rnd(r.dist()), 'count': None if r.fstat is None else r.fstat[1]}
    r.rc[1] = 1500
    r.pump(4)
    r.set_mode('LOITER', 2.0)
    res['dist_at_pilot_loiter'] = rnd(r.dist())
    t_fault = r.now()
    res['t_fault'] = round(t_fault, 2)
    r.setp('SIM_GPS1_ENABLE', 0)
    r.pump(45, until=lambda: r.mode != MODES['LOITER'])
    res['mode_after_gps_loss'] = NAMES.get(r.mode, r.mode)
    res['s_fault_to_mode_change'] = round(r.now() - t_fault, 2) if r.mode != MODES['LOITER'] else None
    r.pump(2)
    n0 = r.fstat[1]
    t_out = r.now()
    r.rc[1] = PITCH_FWD
    r.pump(10)
    r.rc[1] = 1500
    r.pump(10)
    res['outward_leg'] = {'est_dist': rnd(r.dist()), 'true_dist': rnd(r.true_dist()), 'count_before': n0, 'count_after': r.fstat[1], 'mode': NAMES.get(r.mode, r.mode),
                          'texts': r.texts_since(t_out)}
    t_back = r.now()
    res['t_gps_restore'] = round(t_back, 2)
    r.setp('SIM_GPS1_ENABLE', 1)
    r.pump(40, until=lambda: r.fstat[1] > n0 and r.mode not in (MODES['ALT_HOLD'], MODES['LOITER']))
    r.pump(5)
    res['after_gps_restore'] = {'est_dist': rnd(r.dist()), 'true_dist': rnd(r.true_dist()), 'count': r.fstat[1], 'mode': NAMES.get(r.mode, r.mode),
                                'texts': r.texts_since(t_back), 'ekf_flags': r.ekf_flags}
    finish(r, 150)


def case_fence_giveup(r, res):
    if not takeoff(r, 20.0):
        return
    res['reached'] = goto_local(r, 170.0, 0.0, 20.0)
    r.pump(4)
    res['dist_before_fault'] = rnd(r.dist())
    t_fault = r.now()
    res['t_fault'] = round(t_fault, 2)
    r.setp('SIM_GPS1_ENABLE', 0)
    r.pump(60, until=lambda: r.mode != MODES['GUIDED'] and r.ekf_flags is not None and not r.ekf_flags & EKF_POS_HORIZ_ABS)
    r.pump(3)
    res['before_enable'] = {'mode': NAMES.get(r.mode, r.mode), 'ekf_flags': r.ekf_flags, 'est_dist': rnd(r.dist()), 'true_dist': rnd(r.true_dist()),
                            's_since_fault': round(r.now() - t_fault, 2), 'fence_status': r.fstat}
    t_cmd = r.now()
    r.cmd(207, 1)
    res['fence_enable_ack'] = r.wait_ack(207, t_cmd)
    m0 = r.mode
    r.pump(15, until=lambda: r.mode != m0)
    res['after_enable_15s'] = {'mode': NAMES.get(r.mode, r.mode), 'fence_status': r.fstat, 'texts': r.texts_since(t_cmd)}
    t_back = r.now()
    res['t_gps_restore'] = round(t_back, 2)
    r.setp('SIM_GPS1_ENABLE', 1)
    m1 = r.mode
    r.pump(45, until=lambda: r.mode != m1)
    r.pump(3)
    res['after_gps_restore'] = {'mode': NAMES.get(r.mode, r.mode), 's_restore_to_mode_change': round(r.now() - t_back - 3, 2) if r.mode != m1 else None,
                                'fence_status': r.fstat, 'est_dist': rnd(r.dist()), 'true_dist': rnd(r.true_dist()), 'texts': r.texts_since(t_back), 'ekf_flags': r.ekf_flags}
    finish(r, 150)
    res['final_true_dist'] = rnd(r.true_dist())


def pause_cmd(r, p1, label):
    t = r.now()
    v0 = r.speed()
    r.cmd(193, p1)
    ack = r.wait_ack(193, t)
    r.pump(5)
    out = {'label': label, 'param1': repr(p1), 'ack': ack, 'speed_before': rnd(v0, 2), 'speed_5s_after': rnd(r.speed(), 2),
           'mode': NAMES.get(r.mode, r.mode), 'mission_seq': r.mis_seq, 'texts': r.texts_since(t)}
    r.note('PAUSE RESULT ' + json.dumps(out))
    return out


def case_mission_pause(r, res):
    lat, lon = HOME[0], HOME[1]
    dn = 250.0 / DEG_M
    de = 250.0 / (DEG_M * math.cos(math.radians(lat)))
    items = [mission.Item(0, 0, 16, 0, 1, 0, 0, 0, 0, lat, lon, 0),
             mission.Item(1, 3, 22, 0, 1, 0, 0, 0, 0, 0, 0, 20),
             mission.Item(2, 3, 16, 0, 1, 0, 0, 0, 0, lat + dn, lon, 20),
             mission.Item(3, 3, 16, 0, 1, 0, 0, 0, 0, lat + dn, lon + de, 20),
             mission.Item(4, 3, 20, 0, 1, 0, 0, 0, 0, 0, 0, 0)]
    res['upload_ack'] = mission.upload(r.c, items)
    r.note('mission upload ack %s' % res['upload_ack'])
    if not takeoff(r, 20.0):
        return
    r.set_mode('AUTO', 2.0)
    r.pump(40, until=lambda: r.mis_seq == 2 and r.speed() is not None and r.speed() > 4)
    r.pump(3)
    res['cruise_speed'] = rnd(r.speed(), 2)
    if NAN_ONLY:
        # run 1 sent NaN second and the simulator aborted ('Floating point exception'); this case sends only NaN, optionally under gdb (FAULT_WRAPPER)
        res['pause'] = [pause_cmd(r, float('nan'), 'param1=NaN')]
        r.pump(5)
        res['after_nan'] = {'mode': NAMES.get(r.mode, r.mode), 'speed': rnd(r.speed(), 2), 'armed': r.armed}
        finish(r, 180) if r.armed else None
        return
    res['pause'] = [pause_cmd(r, 2.0, 'param1=2.0'), pause_cmd(r, 256.0, 'param1=256.0')]
    if res['pause'][-1]['speed_5s_after'] is not None and res['pause'][-1]['speed_5s_after'] < 0.5:
        res['pause'].append(pause_cmd(r, 1.0, 'resume after 256.0'))
        r.pump(3)
    if res['pause'][-1]['speed_5s_after'] is None or res['pause'][-1]['speed_5s_after'] > 0.5:
        res['pause'].append(pause_cmd(r, 0.0, 'param1=0.0 (valid pause)'))
    res['paused_mode'] = NAMES.get(r.mode, r.mode)
    res['FS_GCS_ENABLE_echo'] = r.setp('FS_GCS_ENABLE', 1)
    t_drop = r.now()
    res['t_link_drop'] = round(t_drop, 2)
    r.note('LINK DROP: GCS heartbeats stopped (nothing sent on MAVLink; UDP RC continues)')
    r.send_hb = False
    r.pump(15, until=lambda: r.mode != MODES['AUTO'])
    res['mode_after_drop'] = NAMES.get(r.mode, r.mode)
    res['s_drop_to_mode_change'] = round(r.now() - t_drop, 2) if r.mode != MODES['AUTO'] else None
    r.pump(5)
    r.send_hb = True
    t_back = r.now()
    r.note('LINK RESTORED')
    r.pump(4)
    res['texts_drop'] = r.texts_since(t_drop)
    res['mode_after_restore'] = NAMES.get(r.mode, r.mode)
    res['auto_reentry_ack'] = r.set_mode('AUTO', 1.0)
    t_auto = r.now()
    r.pump(20)
    res['after_auto_reentry'] = {'mode': NAMES.get(r.mode, r.mode), 'mission_seq': r.mis_seq, 'speed_20s': rnd(r.speed(), 2), 'texts': r.texts_since(t_auto)}
    if r.speed() is not None and r.speed() < 0.5 and r.mode == MODES['AUTO']:
        res['resume_after_reentry'] = pause_cmd(r, 1.0, 'resume after AUTO re-entry')
    r.setp('FS_GCS_ENABLE', 0)
    r.set_mode('RTL', 1.0)
    finish(r, 180)


CASES = {
    'autotune-rc-loss': (case_autotune, {}),
    'flip-rc-loss': (case_flip, {}),
    'zigzag-gps-loss': (case_zigzag, {'ZIGZ_AUTO_ENABLE': 1, 'RC8_OPTION': 61, 'RC9_OPTION': 83, 'LOIT_OPTIONS': 0}),
    'fence-backup-gps-loss': (case_fence_backup, {'AVOID_ENABLE': 0, 'FENCE_TYPE': 2, 'FENCE_RADIUS': 50, 'FENCE_ACTION': 4, 'FENCE_MARGIN': 2, 'FENCE_OPTIONS': 0,
                                                  'FENCE_ENABLE': 1, 'FS_EKF_ACTION': 2}),
    'fence-giveup-gps-loss': (case_fence_giveup, {'AVOID_ENABLE': 0, 'FENCE_TYPE': 2, 'FENCE_RADIUS': 50, 'FENCE_ACTION': 1, 'FENCE_MARGIN': 2, 'FENCE_OPTIONS': 0,
                                                  'FENCE_ENABLE': 0, 'FS_EKF_ACTION': 2}),
    'mission-pause-faults': (case_mission_pause, {}),
    'mission-pause-nan': (case_mission_pause, {}),
    'mission-pause-nan-no-fpe-trap': (case_mission_pause, {'SIM_FLOAT_EXCEPT': 0}),
}
NAN_ONLY = CASE.startswith('mission-pause-nan')
READBACK = ['FLTMODE_CH', 'FS_THR_ENABLE', 'FS_THR_VALUE', 'RC_FS_TIMEOUT', 'FS_EKF_ACTION', 'FS_EKF_THRESH', 'FS_GCS_ENABLE', 'FS_GCS_TIMEOUT', 'FS_OPTIONS',
            'AVOID_ENABLE', 'FENCE_ENABLE', 'FENCE_TYPE', 'FENCE_RADIUS', 'FENCE_ACTION', 'FENCE_MARGIN', 'ZIGZ_AUTO_ENABLE', 'ZIGZ_SIDE_DIST', 'RC8_OPTION', 'RC9_OPTION',
            'SIM_GPS1_ENABLE', 'SIM_RC_FAIL', 'MIS_RESTART', 'AUTOTUNE_AXES', 'FLIP_RATE', 'EK3_ENABLE', 'AHRS_EKF_TYPE']


def main():
    if INSTANCE not in ALLOWED_INSTANCES:
        sys.exit('instance %d not allowed (use 13 or 14)' % INSTANCE)
    if CASE not in CASES:
        sys.exit('unknown case %s (%s)' % (CASE, ', '.join(CASES)))
    if not port_free(TCP_PORT):
        sys.exit('tcp %d already in use: refusing to start (another session may own instance %d)' % (TCP_PORT, INSTANCE))
    os.makedirs(OUT, exist_ok=True)
    fn, extra = CASES[CASE]
    defaults = dict({'FLTMODE_CH': 0}, **extra)
    global PROC
    proc, cmd = boot(os.path.expanduser('~/cg-fault-batch-a-%d' % INSTANCE), defaults)
    PROC = proc
    res = {'case': CASE, 'instance': INSTANCE, 'tcp': TCP_PORT, 'rc_udp': RC_PORT, 'cmd': cmd, 'pid': proc.pid, 'defaults': defaults}
    r = None
    try:
        conn, _ = link.connect(TCP_PORT, timeout=120.0)
        r = Rig(conn)
        r.note('connected tcp %d (sitl pid %d), RC udp %d' % (TCP_PORT, proc.pid, RC_PORT))
        r.pump(15)
        res['readback'] = readback(r, READBACK)
        stream(conn)
        r.pump(3)
        fn(r, res)
    except Exception as e:  # noqa: BLE001 - recorded, not hidden
        res['exception'] = repr(e)
        if r is not None:
            r.note('EXCEPTION %r' % (e,))
    finally:
        stop(proc)
        res['sitl_exit_code'] = proc.returncode
        if r is not None:
            res['acks'] = r.acks
            with open(os.path.join(OUT, CASE + '-notes.txt'), 'w') as f:
                f.write('\n'.join(r.notes) + '\n')
            with open(os.path.join(OUT, CASE + '-track.csv'), 'w', newline='') as f:
                w = csv.writer(f)
                w.writerow(['seconds', 'kind', 'mode', 'armed', 'est_north_m', 'est_east_m', 'est_alt_m', 'vn_ms', 've_ms', 'rel_alt_m', 'true_north_m', 'true_east_m',
                            'roll_deg', 'pitch_deg', 'roll_rate_dps', 'pitch_rate_dps', 'fence_breach_count', 'ekf_flags', 'mission_seq', 'gcs_heartbeat_on',
                            'rc1', 'rc2', 'rc3'])
                w.writerows(r.rows)
        with open(os.path.join(OUT, CASE + '-result.json'), 'w') as f:
            json.dump(res, f, indent=1, default=repr)
    return 0


if __name__ == '__main__':
    sys.exit(main())
