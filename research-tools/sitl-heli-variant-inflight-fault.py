"""Deliberate in-flight rotor-speed loss on the named helicopter simulator variants. Simulator only (WSL, pymavlink), never a real aircraft or live link.

    python3 sitl-heli-variant-inflight-fault.py <ardupilot tree> <out dir> <instance 13..16> [variant ...]

Variants and their start-up (model name and default-parameter files as in Tools/autotest/pysim/vehicleinfo.json and research-tools/sitl-heli-variants.py):
heli, heli-dual, heli-quad, heli-gas, heli-ddvptail, heli-ddfptail, heli-blade360; plus FLTMODE_CH 0 and LOG_BITMASK 4194303.

Per variant, one simulator on -I <instance> (TCP 5760+10*I, refused if already bound), own work dir, only its own Popen terminated:
  arm in STABILIZE with collective low and the motor interlock (RC8) low by RC override; interlock high, 30 s runup; GUIDED; MAV_CMD_NAV_TAKEOFF 30 m;
  5 s hover; FAULT: SIM_ENGINE_MUL 0 + SIM_ENGINE_FAIL = the bit of the output whose SERVOn_FUNCTION is 31 (HeliRSC), i.e. the rotor-speed (RSC) output is
  forced to its minimum in the simulator (AP_HAL_SITL/SITL_State.cpp); watched 40 s or until the vehicle is on the ground (alt < 0.3 m for 3 s);
  fault cleared; LAND requested; watched 45 s for disarm; forced disarm if still armed (recorded).
Kept per variant in <out dir>/<variant>/: events.json (texts, mode/arm changes, ACKs, parameter read-backs, result), samples.csv (0.5 s state samples),
sitl-stdout.log, mavlink.tlog (gzipped if over 5 MB) and DataFlash as *.BIN.gz; <out dir>/summary.csv has one line per variant.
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

TREE, OUT, INSTANCE = sys.argv[1], os.path.abspath(sys.argv[2]), int(sys.argv[3])
if INSTANCE not in (13, 14, 15, 16):
    sys.exit('instance must be 13..16 (shared WSL)')
PORT = 5760 + 10 * INSTANCE
HOME = (-35.363261, 149.165230, 584.0)
BIN = os.path.join(TREE, 'build/sitl/bin/arducopter-heli')
DP = os.path.join(TREE, 'Tools/autotest/default_params')
WORKROOT = os.path.expanduser('~/cg-heli-inflight-fault-I%d' % INSTANCE)
MODES = {'STABILIZE': 0, 'GUIDED': 4, 'LAND': 9}
MODE_NAMES = {0: 'STABILIZE', 4: 'GUIDED', 6: 'RTL', 9: 'LAND', 26: 'AUTOROTATE'}
VARIANTS = {
    'heli': ('heli', ['copter-heli']),
    'heli-dual': ('heli-dual', ['copter-heli', 'copter-heli-dual']),
    'heli-quad': ('heli-quad:@ROMFS/models/heliquad.json', ['copter-heli', 'copter-heliquad']),
    'heli-gas': ('heli-gas', ['copter-heli', 'copter-heli-gas']),
    'heli-ddvptail': ('heli-ddvptail', ['copter-heli', 'copter-heli-ddvptail']),
    'heli-ddfptail': ('heli-ddfptail', ['copter-heli', 'copter-heli-ddfptail']),
    'heli-blade360': ('heli-blade360', ['copter-heli']),
}
WANT = sys.argv[4:] or list(VARIANTS)
BIG = 5 * 1024 * 1024


def port_free(port):
    s = socket.socket()
    try:
        return s.connect_ex(('127.0.0.1', port)) != 0
    finally:
        s.close()


class Sitl:
    def __init__(self, name, model, defaults):
        self.name, self.out, self.work = name, os.path.join(OUT, name), os.path.join(WORKROOT, name)
        shutil.rmtree(self.work, ignore_errors=True)
        os.makedirs(self.work)
        os.makedirs(self.out, exist_ok=True)
        extra = os.path.join(self.work, 'extra.parm')
        with open(extra, 'w') as f:
            f.write('FLTMODE_CH 0\nLOG_BITMASK 4194303\n')
        files = [os.path.join(DP, d + '.parm') for d in defaults] + [extra]
        self.cmd = [BIN, '-w', '--model', model, '--defaults', ','.join(files), '-I', str(INSTANCE), '-s', '1', '--home', '%f,%f,%f,0' % HOME]
        self.events, self.rows, self.phase, self.t0, self.next_sample = [], [], 'boot', time.time(), 0
        self.st = {'mode': None, 'armed': None, 'alt': None, 'climb': None, 'roll': None, 'pitch': None, 'gps_fix': None, 'rpm': None,
                   **{'s%d' % i: None for i in range(1, 9)}}
        self.rc, self.rc_on, self.m = [1500, 1500, 1000, 1500, 0, 0, 0, 1000], False, None
        self.log = open(os.path.join(self.out, 'sitl-stdout.log'), 'wb')
        self.tlog = os.path.join(self.out, 'mavlink.tlog')
        if os.path.exists(self.tlog):
            os.remove(self.tlog)
        self.proc = subprocess.Popen(self.cmd, cwd=self.work, stdout=self.log, stderr=subprocess.STDOUT)
        self.ev('started', cmd=self.cmd, pid=self.proc.pid)
        self.connect()
        threading.Thread(target=self._rc_loop, daemon=True).start()

    def connect(self, timeout=120):
        end = time.time() + timeout
        while time.time() < end:
            if self.proc.poll() is not None:
                raise RuntimeError('simulator exited %s' % self.proc.returncode)
            try:
                m = mavutil.mavlink_connection('tcp:127.0.0.1:%d' % PORT, autoreconnect=False, source_system=255)
                m.setup_logfile(self.tlog, mode='ab')
                if m.wait_heartbeat(timeout=20) is None:
                    m.close()
                    continue
                self.m = m
                for msgid, us in ((30, 100000), (33, 200000), (36, 100000), (24, 500000), (226, 200000)):
                    m.mav.command_long_send(m.target_system, m.target_component, 511, 0, msgid, us, 0, 0, 0, 0, 0)
                self.ev('connected')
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
                self.ev('mode', custom_mode=msg.custom_mode, name=MODE_NAMES.get(msg.custom_mode))
            if armed != s['armed']:
                self.ev('armed' if armed else 'disarmed')
            s['mode'], s['armed'] = msg.custom_mode, armed
        elif t == 'ATTITUDE':
            s['roll'], s['pitch'] = round(math.degrees(msg.roll), 1), round(math.degrees(msg.pitch), 1)
        elif t == 'GLOBAL_POSITION_INT':
            s['alt'], s['climb'] = round(msg.relative_alt / 1000.0, 2), round(-msg.vz / 100.0, 2)
        elif t == 'SERVO_OUTPUT_RAW':
            for i in range(1, 9):
                s['s%d' % i] = getattr(msg, 'servo%d_raw' % i)
        elif t == 'GPS_RAW_INT':
            s['gps_fix'] = msg.fix_type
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

    def set_mode(self, name):
        r = self.cmd_long(176, 1, MODES[name])
        self.pump(1)
        self.ev('set_mode', name=name, ack=r, now=self.st['mode'])

    def phase_(self, name):
        self.phase = name
        self.ev('phase')

    def close(self):
        self.rc_on = False
        self.proc.terminate()                       # only our own child
        try:
            self.proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        self.ev('stopped', code=self.proc.returncode)
        try:
            self.m.close()
        except Exception:
            pass
        kept = []
        logs = os.path.join(self.work, 'logs')
        if os.path.isdir(logs):
            for f in sorted(os.listdir(logs)):
                if f.endswith('.BIN'):
                    raw = open(os.path.join(logs, f), 'rb').read()
                    with gzip.open(os.path.join(self.out, f + '.gz'), 'wb') as dst:
                        dst.write(raw)
                    kept.append({'file': f + '.gz', 'raw_bytes': len(raw), 'raw_sha256': hashlib.sha256(raw).hexdigest()})
        if os.path.exists(self.tlog) and os.path.getsize(self.tlog) > BIG:
            with open(self.tlog, 'rb') as src, gzip.open(self.tlog + '.gz', 'wb') as dst:
                shutil.copyfileobj(src, dst)
            os.remove(self.tlog)
        with open(os.path.join(self.out, 'events.json'), 'w') as f:
            json.dump({'session': self.name, 'cmd': self.cmd, 'instance': INSTANCE, 'dataflash': kept, 'events': self.events}, f, indent=1, default=str)
        if self.rows:
            with open(os.path.join(self.out, 'samples.csv'), 'w', newline='') as f:
                w = csv.DictWriter(f, list(self.rows[0].keys()), lineterminator='\n')
                w.writeheader()
                w.writerows(self.rows)
        self.log.close()


def window(s, n0, phase):
    rows = [r for r in s.rows[n0:] if r['phase'] == phase]
    alts = [r['alt'] for r in rows if r['alt'] is not None]
    texts = [e['text'] for e in s.events if e['event'] == 'text' and e['phase'] == phase]
    return {
        'min_alt_m': min(alts) if alts else None,
        'max_descent_mps': -min([r['climb'] for r in rows if r['climb'] is not None] or [0]),
        'max_abs_roll_deg': max([abs(r['roll']) for r in rows if r['roll'] is not None] or [0]),
        'max_abs_pitch_deg': max([abs(r['pitch']) for r in rows if r['pitch'] is not None] or [0]),
        'rpm_first_last': [rows[0]['rpm'], rows[-1]['rpm']] if rows else None,
        'modes': sorted({MODE_NAMES.get(r['mode'], r['mode']) for r in rows if r['mode'] is not None}),
        'texts': texts,
    }


def fly(name):
    model, defaults = VARIANTS[name]
    s = Sitl(name, model, defaults)
    res = {'variant': name, 'model': model, 'defaults': ';'.join(d + '.parm' for d in defaults)}
    try:
        s.rc_on = True
        end = time.time() + 120
        while time.time() < end and (s.st['gps_fix'] or 0) < 3:
            s.pump(1)
        s.pump(20)
        res['params'] = {k: s.param_get(k) for k in ('FRAME_CLASS', 'H_RSC_MODE', 'H_TAIL_TYPE')}
        bit = None
        for ch in range(1, 17):
            if s.param_get('SERVO%d_FUNCTION' % ch) == 31:
                bit, res['rsc_output'] = 1 << (ch - 1), ch
                break
        s.ev('heli_rsc_output', channel=res.get('rsc_output'))
        s.set_mode('STABILIZE')
        end, armed = time.time() + 120, False
        while time.time() < end and not armed:
            s.cmd_long(400, 1, 0)
            s.pump(3)
            armed = bool(s.st['armed'])
        if not armed or bit is None:
            res['result'] = 'aborted: armed=%s rsc_output=%s' % (armed, res.get('rsc_output'))
            return res
        s.phase_('interlock high, runup')
        s.rc[7] = 2000
        s.pump(30)
        s.set_mode('GUIDED')
        s.rc[2] = 1500
        s.phase_('takeoff 30 m')
        s.ev('takeoff', ack=s.cmd_long(22, 0, 0, 0, 0, 0, 0, 30))
        end = time.time() + 90
        while time.time() < end and (s.st['alt'] or 0) < 27.6:
            s.pump(1)
        s.pump(5)
        res['alt_at_injection_m'], res['mode_at_injection'] = s.st['alt'], MODE_NAMES.get(s.st['mode'], s.st['mode'])
        res['rpm_before'] = s.st['rpm']
        if (s.st['alt'] or 0) < 20:
            res['result'] = 'aborted: did not reach altitude (%s m)' % s.st['alt']
            return res
        phase = 'FAULT rotor-speed loss: SIM_ENGINE_MUL 0 + SIM_ENGINE_FAIL bit of output %d (HeliRSC)' % res['rsc_output']
        s.phase_(phase)
        n0, t_inj = len(s.rows), time.time()
        s.param_set('SIM_ENGINE_MUL', 0)
        s.param_set('SIM_ENGINE_FAIL', bit)
        low_since, t_ground = None, None
        while time.time() - t_inj < 40:
            s.pump(0.5)
            if (s.st['alt'] if s.st['alt'] is not None else 99) < 0.3:
                low_since = low_since or time.time()
                if time.time() - low_since >= 3:
                    break
            else:
                low_since = None
        thrust = [e for e in s.events if e['event'] == 'text' and e['phase'] == phase and 'Thrust Loss' in e['text']]
        res['thrust_loss_text_after_s'] = round(thrust[0]['t'] - (t_inj - s.t0), 1) if thrust else None
        if low_since:
            t_ground = round(low_since - t_inj, 1)
        res['ground_contact_after_s'] = t_ground
        res['during_fault'] = window(s, n0, phase)
        res['armed_end_of_fault_window'] = s.st['armed']
        s.phase_('fault cleared, LAND')
        n1 = len(s.rows)
        s.param_set('SIM_ENGINE_FAIL', 0)
        s.param_set('SIM_ENGINE_MUL', 1)
        if s.st['armed']:
            s.set_mode('LAND')
        end, outcome = time.time() + 45, 'still armed'
        while time.time() < end:
            s.pump(1)
            if not s.st['armed']:
                outcome = 'disarmed'
                break
        res['after_clear'] = window(s, n1, 'fault cleared, LAND')
        res['after_clear']['outcome_45s'] = outcome
        if s.st['armed']:
            s.phase_('forced disarm (end of session)')
            s.cmd_long(400, 0, 21196)
            s.pump(2)
        res['result'] = 'completed'
    finally:
        s.ev('result', **res)
        s.close()
    return res


def main():
    os.makedirs(OUT, exist_ok=True)
    results = []
    for name in WANT:
        if not port_free(PORT):
            sys.exit('tcp %d already in use: refusing to start (instance %d may belong to another session)' % (PORT, INSTANCE))
        try:
            results.append(fly(name))
        except Exception as e:
            print(name, 'SESSION EXCEPTION', repr(e), flush=True)
            results.append({'variant': name, 'result': 'exception %r' % (e,)})
    with open(os.path.join(OUT, 'summary.csv'), 'w', newline='') as f:
        cols = ['variant', 'model', 'rsc_output', 'alt_at_injection_m', 'mode_at_injection', 'rpm_before', 'thrust_loss_text_after_s',
                'ground_contact_after_s', 'min_alt_m', 'max_descent_mps', 'max_abs_roll_deg', 'max_abs_pitch_deg', 'rpm_first_last', 'modes_during_fault',
                'armed_end_of_fault_window', 'after_clear_outcome_45s', 'texts_during_fault', 'result']
        w = csv.writer(f, lineterminator='\n')
        w.writerow(cols)
        for r in results:
            d, a = r.get('during_fault', {}), r.get('after_clear', {})
            w.writerow([r.get('variant'), r.get('model'), r.get('rsc_output'), r.get('alt_at_injection_m'), r.get('mode_at_injection'), r.get('rpm_before'),
                        r.get('thrust_loss_text_after_s'), r.get('ground_contact_after_s'), d.get('min_alt_m'), d.get('max_descent_mps'),
                        d.get('max_abs_roll_deg'), d.get('max_abs_pitch_deg'), d.get('rpm_first_last'), ' '.join(d.get('modes', [])),
                        r.get('armed_end_of_fault_window'), a.get('outcome_45s'), ' | '.join(d.get('texts', [])), r.get('result')])
    with open(os.path.join(OUT, 'results.json'), 'w') as f:
        json.dump(results, f, indent=1, default=str)


if __name__ == '__main__':
    main()
