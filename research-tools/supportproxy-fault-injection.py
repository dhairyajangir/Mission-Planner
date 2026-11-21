"""Bounded loopback fault-injection tests for the source-built SupportProxy.

Run from Windows: `python research-tools/supportproxy-fault-injection.py`. It re-runs itself in WSL with the same
staged dependencies and loopback LD_PRELOAD interposer used by run-supportproxy-local-tests.py, and writes a new
supportproxy-evidence/fault-injection/run-<UTC timestamp>/ directory (earlier runs are kept).

Loopback only: every socket the harness opens targets 127.0.0.1, and the proxy's wildcard binds are rewritten to
127.0.0.1 by the interposer (checked in /proc/net per run). Each proxy instance is started in its own session and
only that session's processes are signalled at the end; nothing is killed by name.

The harness records what it observed; it does not assert expected outcomes. Interpretation belongs in the trace.
"""
import json
import os
import sys
import time
from pathlib import Path

PORT_USER, PORT_ENG = 24552, 24553          # clear of the upstream tests (14552+) and ArduPilot SITL defaults
PASSPHRASE = 'fault_injection_test_only'

if sys.platform == 'win32':
    import subprocess
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from env_paths import ROOT, SUPPORTPROXY_BIND_SHIM, wsl_path
    shim = SUPPORTPROXY_BIND_SHIM if SUPPORTPROXY_BIND_SHIM.exists() else ROOT / 'supportproxy-deps/loopback-bind.so'
    base = wsl_path(ROOT)
    dep, repo = base + '/supportproxy-deps', base + '/supportproxy-source'
    args = ['wsl.exe', '-e', 'env',
            'PYTHONPATH=' + dep + '/python:' + dep + '/root/usr/lib/python3/dist-packages:' + repo + '/modules/mavlink',
            'LD_LIBRARY_PATH=' + dep + '/root/usr/lib/x86_64-linux-gnu',
            'FAULT_SHIM=' + wsl_path(shim),
            'MAVLINK_DIALECT=all', 'MAVLINK20=1', 'FAULT_ROOT=' + base,
            'PATH=' + dep + '/python-bin:/usr/bin:/bin',
            '/usr/bin/python3', wsl_path(Path(__file__))] + sys.argv[1:]
    sys.exit(subprocess.run(args, timeout=900).returncode)

# ---------------------------------------------------------------- Linux side
# Stage the interposer and libtdb in a WSL-native temp dir, then re-exec. The repo path contains spaces, which
# LD_PRELOAD cannot express, and the Windows checkout has no libtdb.so.1 symlink. Proxy work directories also live
# here because TDB on the /mnt drive was observed to block (first attempt, kept in the evidence directory).
if 'FAULT_STAGE' not in os.environ:
    import shutil
    import tempfile
    stage = tempfile.mkdtemp(prefix='sp-fault-')
    deplib = os.environ['FAULT_ROOT'] + '/supportproxy-deps/root/usr/lib/x86_64-linux-gnu'
    shutil.copy(os.environ['FAULT_SHIM'], stage + '/loopback-bind.so')
    os.makedirs(stage + '/lib')
    shutil.copy(deplib + '/libtdb.so.1.4.10', stage + '/lib/libtdb.so.1')
    env = dict(os.environ, FAULT_STAGE=stage, LD_PRELOAD=stage + '/loopback-bind.so',
               LD_LIBRARY_PATH=stage + '/lib:' + os.environ.get('LD_LIBRARY_PATH', ''))
    os.execve(sys.executable, [sys.executable, __file__] + sys.argv[1:], env)

import hashlib
import random
import signal
import socket
import struct
import subprocess
import threading

from pymavlink import mavutil

mavlink = mavutil.mavlink
ROOT = Path(os.environ['FAULT_ROOT'])
REPO = ROOT / 'supportproxy-source'
BIN = REPO / 'supportproxy'
KEYDB = REPO / 'keydb.py'
OUT = ROOT / 'supportproxy-evidence/fault-injection' / time.strftime('run-%Y%m%dT%H%M%SZ', time.gmtime())
KEY = hashlib.sha256(PASSPHRASE.encode()).digest()
T0 = time.time()
WORK = Path(os.environ['FAULT_STAGE']) / 'work'


def now():
    return round(time.time() - T0, 3)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def listening(port, proto='tcp'):
    """Local addresses bound to `port` from /proc/net (hex IPv4 address, state)."""
    found = []
    for fn in ('/proc/net/' + proto, '/proc/net/' + proto + '6'):
        try:
            for line in open(fn).readlines()[1:]:
                f = line.split()
                addr, p = f[1].rsplit(':', 1)
                if int(p, 16) == port and (proto == 'udp' or f[3] == '0A'):
                    found.append(fn.rsplit('/', 1)[1] + ':' + addr)
        except OSError:
            pass
    return found


class Proxy:
    """One supportproxy process in its own session, cwd = a disposable work directory."""

    def __init__(self, name, workdir):
        self.name, self.workdir, self.lines = name, workdir, []
        self.proc = subprocess.Popen([str(BIN)], cwd=workdir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     text=True, bufsize=1, start_new_session=True, errors='replace')
        self.sid = self.proc.pid
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in iter(self.proc.stdout.readline, ''):
            self.lines.append((now(), line.rstrip('\n')))

    def mark(self):
        return len(self.lines)

    def since(self, idx):
        return [l for _, l in self.lines[idx:]]

    def wait_for(self, text, timeout, idx=0):
        end = time.time() + timeout
        while time.time() < end:
            if any(text in l for l in self.since(idx)):
                return True
            if self.proc.poll() is not None:
                time.sleep(0.2)
                return any(text in l for l in self.since(idx))
            time.sleep(0.05)
        return False

    def session_pids(self):
        """PIDs of processes still in this proxy's session (start_new_session makes sid == our pid)."""
        pids = []
        for d in os.listdir('/proc'):
            if d.isdigit():
                try:
                    stat = open('/proc/%s/stat' % d).read()
                    fields = stat[stat.rindex(')') + 2:].split()
                    if int(fields[3]) == self.sid:
                        pids.append(int(d))
                except (OSError, ValueError):
                    pass
        return pids

    def stop(self):
        rc_before = self.proc.poll()
        left = self.session_pids()
        for sig in (signal.SIGTERM, signal.SIGKILL):
            for pid in self.session_pids():
                try:
                    os.kill(pid, sig)
                except ProcessLookupError:
                    pass
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
            time.sleep(0.5)
            if not self.session_pids():
                break
        (OUT / (self.name + '-proxy.log')).write_text(''.join('%8.3f %s\n' % l for l in self.lines))
        return {'exit_before_stop': rc_before, 'session_pids_at_stop': left,
                'session_pids_after_stop': self.session_pids(), 'returncode': self.proc.returncode}


def make_db(workdir):
    workdir.mkdir(parents=True, exist_ok=True)
    out = []
    for args in (['initialise'], ['add', str(PORT_USER), str(PORT_ENG), 'fault_user', PASSPHRASE]):
        p = subprocess.run([sys.executable, str(KEYDB)] + args, cwd=workdir, capture_output=True, text=True)
        out.append({'args': args[:1] + (['<ports/name/passphrase>'] if len(args) > 1 else []),
                    'rc': p.returncode, 'out': (p.stdout + p.stderr)[-500:]})
    return out


# ------------------------------------------------------------- MAVLink frames
def encoder(sysid, compid, key=None):
    m = mavlink.MAVLink(None, srcSystem=sysid, srcComponent=compid)
    if key is not None:
        m.signing.secret_key = key
        m.signing.link_id = 0
        m.signing.timestamp = int((time.time() - 1420070400) * 1e5)
        m.signing.sign_outgoing = True
    return m


USER = encoder(1, 1)


def hb(enc=USER):
    return mavlink.MAVLink_heartbeat_message(mavlink.MAV_TYPE_QUADROTOR, mavlink.MAV_AUTOPILOT_ARDUPILOTMEGA,
                                             0, 0, mavlink.MAV_STATE_STANDBY, 3).pack(enc)


def marker(n, enc=USER):
    """SYSTEM_TIME whose time_unix_usec carries a test marker, so the receiver can tell frames apart."""
    return mavlink.MAVLink_system_time_message(1_000_000 + n, n).pack(enc)


def marker_v1(n):
    return mavlink.MAVLink_system_time_message(1_000_000 + n, n).pack(encoder(1, 1), force_mavlink1=True)


def unknown_msgid_frame():
    """Well-formed MAVLink2 frame for msgid 0xABCDE (not in the dialect); CRC computed with crc_extra 0."""
    payload = b'\x11' * 8
    hdr = struct.pack('<BBBBBBB', len(payload), 0, 0, 7, 1, 1, 0xDE) + bytes([0xBC, 0x0A])
    crc = mavlink.x25crc(hdr + payload)
    crc.accumulate(bytes([0]))
    return b'\xfd' + hdr + payload + struct.pack('<H', crc.crc)


def corrupt_cases():
    rnd = random.Random(20261121)
    bad = bytearray(marker(3)); bad[-1] ^= 0xFF
    overflow = b'\xfd' + bytes([255, 0, 0, 9, 1, 1, 2, 0, 0]) + bytes(257)
    return [('valid', 1, marker(1)), ('garbage64', None, bytes(rnd.randrange(256) for _ in range(64))),
            ('valid', 2, marker(2)), ('bad_crc', 3, bytes(bad)),
            ('valid', 4, marker(4)), ('truncated_first10', 5, marker(5)[:10]),
            ('valid', 6, marker(6)), ('len255_bad_crc', None, overflow),
            ('valid', 7, marker(7)), ('zero_bytes32', None, bytes(32)),
            ('valid', 8, marker(8)), ('mavlink1_valid', 9, marker_v1(9)),
            ('valid', 10, marker(10))]


# ------------------------------------------------------------------ peers
class Engineer:
    """TCP engineer peer. Parses everything it receives with an unsigned, robust decoder."""

    def __init__(self, label, key=None, connect=True):
        self.label, self.key = label, key
        self.enc = encoder(255, 190, key)
        self.dec = mavlink.MAVLink(None)
        self.dec.robust_parsing = True
        self.counts, self.markers, self.texts, self.signed_rx = {}, [], [], 0
        self.eof_at = self.connect_at = self.connect_error = None
        self.sock = None
        self.stop_hb = threading.Event()
        if connect:
            self.connect()

    def connect(self):
        try:
            self.sock = socket.create_connection(('127.0.0.1', PORT_ENG), timeout=3)
            self.connect_at = now()
            threading.Thread(target=self._rx, daemon=True).start()
        except OSError as e:
            self.connect_error = repr(e)

    def _rx(self):
        self.sock.settimeout(None)
        while True:
            try:
                data = self.sock.recv(4096)
            except OSError as e:
                self.eof_at = (now(), repr(e)); return
            if not data:
                self.eof_at = (now(), 'EOF'); return
            for m in self.dec.parse_buffer(data) or []:
                t = m.get_type()
                self.counts[t] = self.counts.get(t, 0) + 1
                if getattr(m, '_signed', False):
                    self.signed_rx += 1
                if t == 'SYSTEM_TIME':
                    self.markers.append(m.time_boot_ms)
                elif t == 'STATUSTEXT':
                    self.texts.append(m.text)

    def send(self, data):
        try:
            self.sock.sendall(data); return True
        except OSError:
            return False

    def heartbeat_loop(self, period=0.5, unsigned=False):
        enc = encoder(255, 190) if unsigned else self.enc
        def run():
            while not self.stop_hb.is_set() and self.send(hb(enc)):
                self.stop_hb.wait(period)
        threading.Thread(target=run, daemon=True).start()

    def rst(self):
        """Abrupt close: SO_LINGER 0 makes close() send RST instead of FIN."""
        self.stop_hb.set()
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 0))
        self.sock.close()

    def close(self):
        self.stop_hb.set()
        try:
            self.sock.close()
        except (OSError, AttributeError):
            pass

    def report(self):
        return {'label': self.label, 'connect_at': self.connect_at, 'connect_error': self.connect_error,
                'eof': self.eof_at, 'counts': self.counts, 'markers': self.markers, 'statustext': self.texts,
                'signed_frames_rx': self.signed_rx}


class UdpUser:
    def __init__(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(('127.0.0.1', 0))
        self.stop = threading.Event()

    def send(self, data):
        self.sock.sendto(data, ('127.0.0.1', PORT_USER))

    def stream(self, hz=10, with_marker_base=None):
        def run():
            i = 0
            while not self.stop.is_set():
                self.send(hb())
                if with_marker_base is not None:
                    self.send(marker(with_marker_base + i)); i += 1
                self.stop.wait(1 / hz)
        threading.Thread(target=run, daemon=True).start()

    def close(self):
        self.stop.set(); self.sock.close()


def wait_session_end(px, idx, timeout=25):
    ok = px.wait_for('exited', timeout, idx)
    time.sleep(1.0)
    return {'child_exit_seen': ok, 'tcp_listen_user': listening(PORT_USER), 'tcp_listen_eng': listening(PORT_ENG)}


def authed(px, eng, idx, timeout=5):
    eng.heartbeat_loop()
    return px.wait_for('Got good signature', timeout, idx)


# ------------------------------------------------------------------ tests
def t_missing_db():
    wd = WORK / 'missing-db'; wd.mkdir(parents=True)  # under WORK
    px = Proxy('missing-db', wd)
    try:
        px.proc.wait(timeout=8)
    except subprocess.TimeoutExpired:
        pass
    return {'stop': px.stop(), 'log': px.since(0)}


def t_corrupt_db():
    wd = WORK / 'corrupt-db'; wd.mkdir(parents=True)  # under WORK
    rnd = random.Random(7)
    (wd / 'keys.tdb').write_bytes(bytes(rnd.randrange(256) for _ in range(8192)))
    px = Proxy('corrupt-db', wd)
    try:
        px.proc.wait(timeout=8)
    except subprocess.TimeoutExpired:
        pass
    return {'keys_tdb_sha256': sha256(wd / 'keys.tdb'), 'stop': px.stop(), 'log': px.since(0)}


def t_port_in_use():
    wd = WORK / 'port-in-use'
    db = make_db(wd)
    tcp = socket.socket(); tcp.bind(('127.0.0.1', PORT_ENG)); tcp.listen(1)
    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); udp.bind(('127.0.0.1', PORT_ENG))
    px = Proxy('port-in-use', wd)
    px.wait_for('Added 1 ports', 8)
    time.sleep(2)
    r = {'db': db, 'alive_with_blocker': px.proc.poll() is None,
         'listen_user_tcp': listening(PORT_USER), 'listen_user_udp': listening(PORT_USER, 'udp'),
         'listen_eng_tcp_with_blocker': listening(PORT_ENG), 'log_with_blocker': px.since(0)}
    idx = px.mark()
    tcp.close(); udp.close()
    released = now()
    time.sleep(12)          # parent reloads ports every 5 s
    r.update({'blocker_released_at': released, 'listen_eng_tcp_after_release': listening(PORT_ENG),
              'listen_eng_udp_after_release': listening(PORT_ENG, 'udp'), 'log_after_release': px.since(idx)})
    # does the engineer port actually work after release?
    u, e = UdpUser(), Engineer('after_release', KEY)
    if e.connect_error is None:
        u.stream(10, 500)
        r['auth_after_release'] = authed(px, e, idx)
        time.sleep(2)
    u.close(); e.close()
    r['engineer_after_release'] = e.report()
    r['stop'] = px.stop()
    return r


def t_corrupt_frames_udp(px):
    idx = px.mark()
    e = Engineer('good', KEY)
    u = UdpUser(); u.send(hb())
    r = {'auth': authed(px, e, idx)}
    sent = []
    for label, mk, data in corrupt_cases():
        u.send(data); sent.append({'label': label, 'marker': mk, 'len': len(data)}); time.sleep(0.05)
    time.sleep(1.5)
    r.update({'sent': sent, 'engineer': e.report(), 'proxy_alive': px.proc.poll() is None})
    u.close(); e.close()
    r['session_end'] = wait_session_end(px, idx)
    r['log'] = px.since(idx)
    return r


def t_unknown_msgid_udp(px):
    idx = px.mark()
    e1, e2 = Engineer('good_1', KEY), Engineer('good_2', KEY)
    u = UdpUser(); u.send(hb())
    r = {'auth': authed(px, e1, idx) and authed(px, e2, idx)}
    time.sleep(0.5)
    u.send(marker(21)); time.sleep(0.2)
    frame = unknown_msgid_frame(); u.send(frame); time.sleep(0.5)
    u.send(marker(22)); time.sleep(1.5)
    r.update({'unknown_frame_hex': frame.hex(), 'engineers': [e1.report(), e2.report()],
              'proxy_alive': px.proc.poll() is None})
    u.close(); e1.close(); e2.close()
    r['session_end'] = wait_session_end(px, idx)
    r['log'] = px.since(idx)
    return r


def t_corrupt_frames_tcp_user(px):
    idx = px.mark()
    e = Engineer('good', KEY)
    us = socket.create_connection(('127.0.0.1', PORT_USER), timeout=3)
    us.sendall(hb())
    r = {'auth': authed(px, e, idx)}
    time.sleep(0.3)
    sent = []
    for label, mk, data in corrupt_cases():
        us.sendall(data); sent.append({'label': label, 'marker': mk, 'len': len(data)}); time.sleep(0.05)
    us.sendall(hb())
    time.sleep(1.5)
    r.update({'sent': sent, 'engineer': e.report(), 'proxy_alive': px.proc.poll() is None})
    us.close(); e.close()
    r['session_end'] = wait_session_end(px, idx)
    r['log'] = px.since(idx)
    return r


def t_bad_auth_tcp(px):
    idx = px.mark()
    u = UdpUser(); u.send(hb()); time.sleep(0.3)
    u.stream(10, 100)
    good = Engineer('good_key', KEY)
    wrong = Engineer('wrong_key', hashlib.sha256(b'wrong_passphrase').digest())
    unsigned = Engineer('unsigned', None)
    silent = Engineer('silent_no_data', None)
    good.heartbeat_loop(); wrong.heartbeat_loop(); unsigned.heartbeat_loop(unsigned=True)
    time.sleep(9)
    r = {'engineers': [x.report() for x in (good, wrong, unsigned, silent)], 'proxy_alive': px.proc.poll() is None}
    u.close()
    for x in (good, wrong, unsigned, silent):
        x.close()
    r['session_end'] = wait_session_end(px, idx)
    r['log'] = px.since(idx)
    return r


def t_abrupt_disconnect(px):
    idx = px.mark()
    r = {}
    # part 1: engineer RST while the UDP user streams
    u = UdpUser(); u.send(hb()); time.sleep(0.3)
    u.stream(20, 1000)
    e1, e2 = Engineer('rst_victim', KEY), Engineer('bystander', KEY)
    r['auth'] = authed(px, e1, idx) and authed(px, e2, idx)
    time.sleep(2)
    before = len(e2.markers)
    rst_at = now(); e1.rst()
    time.sleep(2)
    r['engineer_rst'] = {'rst_at': rst_at, 'bystander_markers_before': before,
                         'bystander_markers_2s_after': len(e2.markers) - before,
                         'proxy_alive': px.proc.poll() is None}
    e3 = Engineer('reconnect', KEY)
    r['engineer_rst']['reconnect_auth'] = authed(px, e3, idx)
    time.sleep(1.5)
    r['engineer_rst']['reconnect_markers'] = len(e3.markers)
    r['engineer_rst']['engineers'] = [e1.report(), e2.report(), e3.report()]
    u.close(); e2.close(); e3.close()
    r['engineer_rst']['session_end'] = wait_session_end(px, idx)

    # part 2: TCP user sends half a frame, then RST
    idx2 = px.mark()
    us = socket.create_connection(('127.0.0.1', PORT_USER), timeout=3)
    us.sendall(hb())
    e4 = Engineer('watcher', KEY)
    r['user_rst'] = {'auth': authed(px, e4, idx2)}
    for i in range(20):
        us.sendall(hb() + marker(2000 + i)); time.sleep(0.05)
    us.sendall(marker(2999)[:9])
    us.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 0))
    rst_at = now(); us.close()
    end = wait_session_end(px, idx2)
    r['user_rst'].update({'rst_at': rst_at, 'watcher': e4.report(), 'session_end': end})
    e4.close()
    # a new user and engineer after the RST
    idx3 = px.mark()
    us2 = socket.create_connection(('127.0.0.1', PORT_USER), timeout=3)
    us2.sendall(hb())
    e5 = Engineer('after_user_rst', KEY)
    r['user_rst']['new_session_auth'] = authed(px, e5, idx3)
    for i in range(10):
        us2.sendall(hb() + marker(3000 + i)); time.sleep(0.05)
    time.sleep(1)
    r['user_rst']['new_session_engineer'] = e5.report()
    us2.close(); e5.close()
    r['user_rst']['new_session_end'] = wait_session_end(px, idx3)
    r['log'] = px.since(idx)
    return r


def t_flood(px, n_tcp=50, n_udp=2000):
    idx = px.mark()
    u = UdpUser(); u.send(hb()); time.sleep(0.3)
    good = Engineer('good', KEY)
    r = {'auth': authed(px, good, idx)}
    u.stream(10, 5000)
    time.sleep(1)
    before = len(good.markers)
    t_start = now()
    flood = [Engineer('flood_%d' % i, None) for i in range(n_tcp)]
    r['tcp_flood'] = {'started_at': t_start, 'requested': n_tcp,
                      'connected': sum(f.connect_error is None for f in flood),
                      'connect_errors': sorted({f.connect_error for f in flood if f.connect_error})}
    time.sleep(8)
    r['tcp_flood'].update({
        'eof_count_after_8s': sum(f.eof_at is not None for f in flood),
        'eof_times': sorted(f.eof_at[0] - f.connect_at for f in flood if f.eof_at and f.connect_at),
        'flood_frames_rx': {k: v for f in flood for k, v in f.counts.items()},
        'good_markers_during': len(good.markers) - before, 'good_eof': good.eof_at,
        'proxy_alive': px.proc.poll() is None})
    for f in flood:
        f.close()
    # UDP burst of random datagrams from the latched user source, then a marker
    rnd = random.Random(99)
    before = len(good.markers)
    for _ in range(n_udp):
        u.send(bytes(rnd.randrange(256) for _ in range(280)))
    burst_end = now()
    time.sleep(2)
    after_markers = [m for m in good.markers[before:]]
    r['udp_burst'] = {'datagrams': n_udp, 'bytes_each': 280, 'burst_end': burst_end,
                      'good_markers_in_2s_after': len(after_markers), 'good_eof': good.eof_at,
                      'proxy_alive': px.proc.poll() is None}
    u.close(); good.close()
    r['good_engineer'] = {k: v for k, v in good.report().items() if k != 'markers'}
    r['session_end'] = wait_session_end(px, idx)
    log = px.since(idx)
    r['log_counts'] = {'have TCP conn2': sum('have TCP conn2' in l for l in log),
                       'pre-auth deadline': sum('pre-auth deadline' in l for l in log),
                       'EOF TCP conn2': sum('EOF TCP conn2' in l for l in log)}
    r['log'] = log
    return r


def run(name, fn, *a):
    print('==', name, flush=True)
    t = now()
    try:
        res = fn(*a)
    except Exception as ex:          # keep going; a failed test is recorded, not hidden
        import traceback
        res = {'harness_exception': traceback.format_exc()}
    res['elapsed_s'] = round(now() - t, 2)
    (OUT / (name + '.json')).write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps({k: v for k, v in res.items() if k != 'log'}, default=str)[:1500], flush=True)
    return res


def main():
    OUT.mkdir(parents=True, exist_ok=False)
    pre = {'tcp': listening(PORT_USER) + listening(PORT_ENG),
           'udp': listening(PORT_USER, 'udp') + listening(PORT_ENG, 'udp')}
    meta = {'started_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'ports': [PORT_USER, PORT_ENG],
            'binary_sha256': sha256(BIN), 'interposer': os.environ.get('FAULT_SHIM'),
            'interposer_sha256': sha256(os.environ['FAULT_SHIM']), 'ports_in_use_before': pre,
            'harness_sha256': sha256(__file__)}
    print(json.dumps(meta), flush=True)
    if pre['tcp'] or pre['udp']:
        meta['aborted'] = 'test ports already in use'
        (OUT / 'meta.json').write_text(json.dumps(meta, indent=1)); return 2
    results = {}
    results['missing_db'] = run('missing_db', t_missing_db)
    results['corrupt_db'] = run('corrupt_db', t_corrupt_db)
    results['port_in_use'] = run('port_in_use', t_port_in_use)
    wd = WORK / 'shared'
    meta['shared_db_setup'] = make_db(wd)
    px = Proxy('shared', wd)
    meta['shared_started'] = px.wait_for('Added 1 ports', 8)
    time.sleep(1)
    meta['shared_bind_addresses'] = {'tcp': listening(PORT_USER) + listening(PORT_ENG),
                                     'udp': listening(PORT_USER, 'udp') + listening(PORT_ENG, 'udp')}
    try:
        for name, fn in (('corrupt_frames_udp', t_corrupt_frames_udp), ('unknown_msgid_udp', t_unknown_msgid_udp),
                         ('corrupt_frames_tcp_user', t_corrupt_frames_tcp_user), ('bad_auth_tcp', t_bad_auth_tcp),
                         ('abrupt_disconnect', t_abrupt_disconnect), ('flood', t_flood)):
            results[name] = run(name, fn, px)
    finally:
        meta['shared_stop'] = px.stop()
    import shutil
    shutil.copytree(WORK, OUT / 'work', ignore=shutil.ignore_patterns('*.pem'))
    meta['stage_dir'] = os.environ['FAULT_STAGE']
    meta['finished_utc'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    meta['tests'] = list(results)
    (OUT / 'meta.json').write_text(json.dumps(meta, indent=1, default=str))
    print('OUT', OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())
