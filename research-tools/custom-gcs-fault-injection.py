"""Bounded fault injection against the custom-gcs prototype's mission code (custom-gcs/customgcs/mission.py) on disposable ArduPilot SITL in WSL. Simulator only.

    python3 custom-gcs-fault-injection.py <ardupilot tree> <out dir> <scenario> [...]

Scenarios (each starts its own fresh simulator with -w and stops only the process it started):
  link-drop       Copter, instance 11 (tcp 5870): the TCP link is closed by the ground side right after MISSION_ITEM_INT 2 of a 5-item upload is sent;
                  record what the prototype raises, reconnect, record what the vehicle holds, re-upload and fly the three-leg mission.
  item-drop-dup   Copter, instance 11: jump-loop mission uploaded with the first send of item 2 dropped and items 3 and 4 sent twice; verify and fly it.
  item-drop       Copter, instance 11: the same jump-loop mission with only drops (first send of items 2 and 4 swallowed); verify and fly it.
  ack-drop        Copter, instance 11: (a) every MISSION_ACK of an upload dropped on receive; (b) the first MISSION_ITEM_INT reply for item 2 of a download dropped;
                  (c) the link closed in the middle of a download, then reconnect and download again.
  fence-rally-bad Copter, instance 11: invalid fence and rally lists, first through the prototype's own checks (NaN, latitude 91, two vertices), then with the
                  prototype's check bypassed so the vehicle sees them (latitude 95, NaN vertex count, a vertex count that disagrees with the list, 500 vertices, 300 rally points).
  plane-bad-item  Plane, instance 12 (tcp 5880): a mission with unknown command 9999, one with latitude 95 (check bypassed), and a mission whose second waypoint is
                  at latitude 0 longitude 0 (the prototype's range check skips 0,0); the last is flown in AUTO and what the aircraft does is recorded.

The fault layer (FaultLink) sits between the prototype's functions and the pymavlink connection: it logs every mission-protocol message sent and received (the raw capture,
<scenario>-mission-protocol.log) and drops, duplicates or cuts according to the scenario. A pymavlink tlog of received traffic is kept as <scenario>.tlog.
Safety: refuses to start if the instance's TCP port already answers; never kills by name; deletes only its own work directory.
"""
import csv
import dataclasses
import math
import os
import shutil
import socket
import subprocess
import sys
import threading
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, 'custom-gcs'))
from customgcs import flight, link, mission  # noqa: E402

HOME = (-35.363261, 149.165230, 584.0)
M_LAT = 111320.0
TAKEOFF, WAYPOINT, RTL, LAND, DO_JUMP = 22, 16, 20, 21, 177


def port_of(instance: int) -> int:
    return 5760 + 10 * instance


def at(north_m: float, east_m: float) -> tuple:
    return HOME[0] + north_m / M_LAT, HOME[1] + east_m / (M_LAT * math.cos(math.radians(HOME[0])))


def metres(lat1, lon1, lat2, lon2) -> float:
    return math.hypot((lat2 - lat1) * M_LAT, (lon2 - lon1) * M_LAT * math.cos(math.radians(lat1)))


def item(seq, command, point=(0.0, 0.0), alt=0.0, p1=0.0, p2=0.0, frame=3) -> mission.Item:
    return mission.Item(seq, frame, command, 1 if seq == 1 else 0, 1, p1, p2, 0.0, 0.0, point[0], point[1], alt)


HOME_ITEM = item(0, WAYPOINT, HOME[:2], HOME[2], frame=0)


class FaultLink:
    """What the prototype's mission functions use of a pymavlink connection (.mav.*_send, .recv_match, target ids), with logging and injected faults."""

    def __init__(self, conn, log):
        self.conn, self.log = conn, log
        self.drop_item_once = set()      # seqs whose first MISSION_ITEM_INT send is swallowed
        self.dup_item = set()            # seqs whose MISSION_ITEM_INT is sent twice
        self.cut_after_item = None       # close the socket right after sending this MISSION_ITEM_INT seq
        self.cut_after_request = None    # close the socket right after sending MISSION_REQUEST_INT for this seq
        self.drop_rx = []                # predicates; a received message matching one is swallowed (as if lost on the link)
        self.mav = _Mav(self)
        self.t0 = time.time()

    @property
    def target_system(self):
        return self.conn.target_system

    @property
    def target_component(self):
        return self.conn.target_component

    def note(self, text):
        self.log('%7.3f %s' % (time.time() - self.t0, text))

    def recv_match(self, **kw):
        msg = self.conn.recv_match(**kw)
        if msg is not None and msg.get_type().startswith('MISSION'):
            for pred in list(self.drop_rx):
                if pred(msg):
                    self.note('RX DROPPED %s' % msg)
                    return None
            self.note('RX %s' % msg)
        elif msg is not None and msg.get_type() == 'STATUSTEXT':
            self.note('RX %s' % msg)
        return msg


class _Mav:
    def __init__(self, fl):
        self.fl = fl

    def __getattr__(self, name):
        real = getattr(self.fl.conn.mav, name)
        if not name.startswith('mission'):
            return real
        fl = self.fl

        def send(*args):
            seq = args[2] if name in ('mission_item_int_send', 'mission_request_int_send') else None
            if name == 'mission_item_int_send' and seq in fl.drop_item_once:
                fl.drop_item_once.discard(seq)
                fl.note('TX DROPPED %s%r' % (name, args))
                return
            fl.note('TX %s%r' % (name, args))
            real(*args)
            if name == 'mission_item_int_send' and seq in fl.dup_item:
                fl.note('TX DUPLICATE %s%r' % (name, args))
                real(*args)
            if (name == 'mission_item_int_send' and seq == fl.cut_after_item) or (name == 'mission_request_int_send' and seq == fl.cut_after_request):
                fl.cut_after_item = fl.cut_after_request = None
                fl.note('LINK CUT: ground side closes the TCP socket')
                fl.conn.close()
        return send


class Sim:
    def __init__(self, tree, binary, model, instance, out, name):
        self.tree, self.binary, self.model, self.instance, self.out, self.name = tree, binary, model, instance, out, name
        self.lines, self.failed, self.proto, self.proc, self.beat = [], [], [], None, {'on': True}
        self.work = os.path.expanduser('~/cg-fault-I%d' % instance)

    def say(self, text=''):
        print(text, flush=True)
        self.lines.append(text)

    def check(self, label, ok, seen=''):
        self.say('%-4s %s%s' % ('OK' if ok else 'FAIL', label, ('   [' + str(seen) + ']') if seen != '' else ''))
        if not ok:
            self.failed.append(label)
        return ok

    def start(self, settle=45):
        port = port_of(self.instance)
        with socket.socket() as s:
            s.settimeout(1)
            if s.connect_ex(('127.0.0.1', port)) == 0:
                raise SystemExit('refusing to start: tcp %d already answers (another session owns instance %d)' % (port, self.instance))
        shutil.rmtree(self.work, ignore_errors=True)
        os.makedirs(self.work)
        cmd = [os.path.join(self.tree, 'build/sitl/bin', self.binary), '-w', '--model', self.model, '-I', str(self.instance), '-s', '1', '--home', '%s,%s,%s,0' % HOME]
        self.say('simulator: %s (cwd %s)' % (' '.join(cmd), self.work))
        self.proc = subprocess.Popen(cmd, cwd=self.work, stdout=open(os.path.join(self.work, 'sitl.log'), 'w'), stderr=subprocess.STDOUT)
        self.say('simulator pid %d' % self.proc.pid)
        self.fl = self.connect()
        # Read (and log) everything while the vehicle settles. The first plane run slept here without reading: 45 s of telemetry queued in the socket, the vehicle's
        # MISSION_REQUEST and its 1 s re-request then arrived together and the prototype answered both (plane-bad-item-run1-duplicate-requests-after-undrained-settle-*).
        end = time.time() + settle
        while time.time() < end:
            self.fl.recv_match(blocking=True, timeout=1)

    def connect(self):
        conn, _ = link.connect(port_of(self.instance))
        conn.setup_logfile(os.path.join(self.out, self.name + '.tlog'), mode='ab')
        conn.mav.command_long_send(conn.target_system, conn.target_component, 511, 0, 33, 100000, 0, 0, 0, 0, 0)
        fl = FaultLink(conn, self.proto.append)
        self.beat = {'on': True}
        beat = self.beat

        def beats():
            while beat['on']:
                try:
                    conn.mav.heartbeat_send(6, 8, 0, 0, 0)
                except Exception:
                    return
                time.sleep(1.0)
        threading.Thread(target=beats, daemon=True).start()
        return fl

    def reconnect(self):
        self.beat['on'] = False
        try:
            self.fl.conn.close()
        except Exception:
            pass
        self.fl = self.connect()
        self.fl.note('RECONNECTED')

    def restart(self):
        """After the simulator died: keep its log, start a fresh one on the same instance."""
        self.beat['on'] = False
        dead = os.path.join(self.out, '%s-sitl-died-%d.log' % (self.name, self.proc.pid))
        shutil.copy(os.path.join(self.work, 'sitl.log'), dead)
        self.say('     simulator log kept as %s; starting a fresh simulator' % os.path.basename(dead))
        try:
            self.fl.conn.close()
        except Exception:
            pass
        self.start()

    def stop(self):
        self.beat['on'] = False
        if self.proc:
            alive = self.proc.poll() is None
            self.say('simulator still running at the end: %s (exit code %s)' % (alive, self.proc.poll()))
            self.proc.terminate()
            try:
                self.proc.wait(10)
            except Exception:
                self.proc.kill()
            shutil.copy(os.path.join(self.work, 'sitl.log'), os.path.join(self.out, self.name + '-sitl.log'))

    def finish(self, track=None):
        self.say('')
        self.say('RESULT %s' % ('all checks passed' if not self.failed else '%d checks failed: %s' % (len(self.failed), '; '.join(self.failed))))
        with open(os.path.join(self.out, self.name + '.txt'), 'w') as f:
            f.write('\n'.join(self.lines) + '\n')
        with open(os.path.join(self.out, self.name + '-mission-protocol.log'), 'w') as f:
            f.write('\n'.join(self.proto) + '\n')
        if track:
            with open(os.path.join(self.out, self.name + '-track.csv'), 'w', newline='') as f:
                w = csv.writer(f)
                w.writerow(['seconds', 'lat', 'lon', 'relative_alt_m', 'mode'])
                w.writerows(track)


def bypass_check():
    """Context: the prototype's own pre-send check switched off, so the vehicle receives what the check would refuse (the rest of upload() is unchanged)."""
    class Ctx:
        def __enter__(self):
            self.saved = mission.check_all
            mission.check_all = lambda items: None

        def __exit__(self, *a):
            mission.check_all = self.saved
    return Ctx()


def attempt(sim, label, fn):
    """Run fn and return ('ok', value) or ('raised', repr)."""
    try:
        value = fn()
        sim.say('     %s -> returned %r' % (label, value))
        return 'ok', value
    except Exception as e:
        sim.say('     %s -> raised %r' % (label, e))
        return 'raised', repr(e)


def fly(sim, table='copter', limit=240.0, plane=False):
    fl = sim.fl
    flight.set_mode(fl, 'MANUAL' if plane else 'STABILIZE', table=table)
    armed = flight.arm(fl, timeout=150.0)
    sim.check('armed', armed.ok, armed.detail)
    if not armed.ok:
        return [], [], None, []
    auto = flight.set_mode(fl, 'AUTO', table=table)
    retry = time.time() + 90.0
    while not auto.ok and time.time() < retry:
        time.sleep(3)
        auto = flight.set_mode(fl, 'AUTO', table=table)
    sim.check('AUTO accepted', auto.ok, auto.detail)
    if not auto.ok:
        return [], [], None, []
    if not plane:
        sim.say('     mission start: %s' % flight.start_mission(fl).detail)
    track, reached, texts, last_hb, pos, start = [], [], [], None, None, time.time()
    while time.time() - start < limit:
        msg = fl.conn.recv_match(type=['MISSION_ITEM_REACHED', 'GLOBAL_POSITION_INT', 'HEARTBEAT', 'STATUSTEXT', 'MISSION_CURRENT'], blocking=True, timeout=1)
        if msg is None:
            continue
        now, kind = time.time() - start, msg.get_type()
        if kind == 'GLOBAL_POSITION_INT':
            pos = (msg.lat / 1e7, msg.lon / 1e7, msg.relative_alt / 1000.0)
            track.append([round(now, 1), pos[0], pos[1], round(pos[2], 2), flight.mode_name(last_hb.custom_mode, table) if last_hb else ''])
        elif kind == 'MISSION_ITEM_REACHED' and msg.seq != 65535:
            reached.append(msg.seq)
            sim.say('     t=%5.1f s item %d reached at %s' % (now, msg.seq, ('%.6f, %.6f, %.1f m' % pos) if pos else '?'))
        elif kind == 'STATUSTEXT':
            texts.append(msg.text)
            sim.say('     t=%5.1f s vehicle: %s' % (now, msg.text))
        elif kind == 'HEARTBEAT' and msg.get_srcComponent() == 1 and msg.type not in (6, 27):
            if last_hb is None or last_hb.custom_mode != msg.custom_mode or flight.is_armed(last_hb) != flight.is_armed(msg):
                sim.say('     t=%5.1f s heartbeat: %s, mode %s' % (now, 'ARMED' if flight.is_armed(msg) else 'DISARMED', flight.mode_name(msg.custom_mode, table)))
            last_hb = msg
            if not flight.is_armed(msg) and now > 20:
                break
    if pos:
        sim.say('     last position %.6f, %.6f, %.1f m up, %.1f m from home' % (pos[0], pos[1], pos[2], metres(pos[0], pos[1], HOME[0], HOME[1])))
    return track, reached, last_hb, texts


# ---------------------------------------------------------------- scenarios

def three_leg():
    n, ne = at(78, 0), at(78, 82)
    return [HOME_ITEM, item(1, TAKEOFF, alt=15), item(2, WAYPOINT, n, 15), item(3, WAYPOINT, ne, 15), item(4, RTL)]


def link_drop(sim):
    items = three_leg()
    sim.say('== upload with the link cut after MISSION_ITEM_INT 2 is sent')
    sim.fl.cut_after_item = 2
    sim.fl.note('--- upload, cut after item 2')
    kind, value = attempt(sim, 'mission.upload (5 items)', lambda: mission.upload(sim.fl, items))
    sim.check('the prototype did not report success for the cut upload', kind == 'raised' or value != 0, value)
    t_cut = time.time()
    sim.reconnect()
    sim.say('     reconnected %.1f s after the cut' % (time.time() - t_cut))
    sim.fl.note('--- download right after reconnect')
    kind, held = attempt(sim, 'mission.download right after reconnect', lambda: mission.download(sim.fl))
    if kind == 'ok':
        sim.say('     vehicle holds %d items after the cut upload' % len(held))
    sim.fl.note('--- 15 s of listening')
    end = time.time() + 15
    while time.time() < end:
        sim.fl.recv_match(type=['MISSION_ACK', 'MISSION_REQUEST_INT', 'MISSION_REQUEST', 'STATUSTEXT'], blocking=True, timeout=1)
    sim.fl.note('--- re-upload')
    kind, ack = attempt(sim, 'mission.upload again', lambda: mission.upload(sim.fl, items))
    sim.check('re-upload after reconnect accepted (ack 0)', kind == 'ok' and ack == 0, ack)
    back = mission.download(sim.fl)
    problems = mission.verify(items, back)
    sim.check('vehicle mission equals the uploaded one', problems == [], problems[:3])
    sim.say('== fly the re-uploaded mission')
    track, reached, hb, _ = fly(sim)
    sim.check('items 1 to 4 reached in order', [r for r in reached if r in (1, 2, 3, 4)][:4] == [1, 2, 3, 4], reached)
    sim.check('vehicle disarmed by itself', hb is not None and not flight.is_armed(hb))
    return track


def item_drop_dup(sim):
    jump = [HOME_ITEM, item(1, TAKEOFF, alt=15), item(2, WAYPOINT, at(50, 0), 15), item(3, WAYPOINT, at(50, 50), 15), item(4, DO_JUMP, p1=2, p2=2), item(5, RTL)]
    sim.say('== jump-loop upload: first send of item 2 dropped, items 3 and 4 sent twice')
    sim.fl.drop_item_once, sim.fl.dup_item = {2}, {3, 4}
    sim.fl.note('--- upload with faults')
    t = time.time()
    kind, ack = attempt(sim, 'mission.upload (6 items)', lambda: mission.upload(sim.fl, jump))
    sim.say('     upload took %.1f s' % (time.time() - t))
    sim.fl.dup_item = set()
    reqs = [ln for ln in sim.proto if 'MISSION_REQUEST' in ln and 'seq : 2' in ln and ' RX ' in ln]
    sim.say('     MISSION_REQUEST(_INT) for item 2 received %d times' % len(reqs))
    sim.check('upload accepted (ack 0)', kind == 'ok' and ack == 0, ack)
    back = mission.download(sim.fl)
    problems = mission.verify(jump, back)
    sim.check('vehicle mission equals the uploaded one', problems == [], problems[:3])
    sim.say('== fly it')
    track, reached, hb, _ = fly(sim, limit=300.0)
    want = [1, 2, 3, 2, 3, 2, 3, 5]
    sim.check('reached sequence %s' % want, reached == want, reached)
    sim.check('vehicle disarmed by itself', hb is not None and not flight.is_armed(hb))
    return track


def item_drop(sim):
    jump = [HOME_ITEM, item(1, TAKEOFF, alt=15), item(2, WAYPOINT, at(50, 0), 15), item(3, WAYPOINT, at(50, 50), 15), item(4, DO_JUMP, p1=2, p2=2), item(5, RTL)]
    sim.say('== jump-loop upload: the first send of item 2 and of item 4 dropped (no duplicates)')
    sim.fl.drop_item_once = {2, 4}
    sim.fl.note('--- upload with two dropped items')
    t = time.time()
    kind, ack = attempt(sim, 'mission.upload (6 items)', lambda: mission.upload(sim.fl, jump))
    sim.say('     upload took %.1f s' % (time.time() - t))
    for seq in (2, 4):
        n = len([ln for ln in sim.proto if ' RX MISSION_REQUEST' in ln and 'seq : %d,' % seq in ln])
        sim.say('     MISSION_REQUEST(_INT) for item %d received %d times' % (seq, n))
    sim.check('upload accepted (ack 0)', kind == 'ok' and ack == 0, ack)
    back = mission.download(sim.fl)
    problems = mission.verify(jump, back)
    sim.check('vehicle mission equals the uploaded one', problems == [], problems[:3])
    sim.say('== fly it')
    track, reached, hb, _ = fly(sim, limit=300.0)
    want = [1, 2, 3, 2, 3, 2, 3, 5]
    sim.check('reached sequence %s' % want, reached == want, reached)
    sim.check('vehicle disarmed by itself', hb is not None and not flight.is_armed(hb))
    return track


def ack_drop(sim):
    items = three_leg()
    sim.say('== (a) upload with every MISSION_ACK dropped on receive')
    sim.fl.drop_rx = [lambda m: m.get_type() == 'MISSION_ACK']
    sim.fl.note('--- upload, all MISSION_ACK dropped')
    t = time.time()
    kind, value = attempt(sim, 'mission.upload', lambda: mission.upload(sim.fl, items))
    sim.say('     returned after %.1f s' % (time.time() - t))
    sim.fl.drop_rx = []
    sim.check('the prototype did not claim success without an ACK', kind == 'raised', value)
    back = mission.download(sim.fl)
    sim.say('     vehicle holds %d items; differences from the upload: %s' % (len(back), mission.verify(items, back)[:3]))
    sim.check('the vehicle stored the mission although the prototype saw no ACK', mission.verify(items, back) == [])
    sim.say('== (b) download with the first reply for item 2 dropped')
    seen = []

    def first_item2(m):
        if m.get_type() == 'MISSION_ITEM_INT' and m.seq == 2:
            seen.append(m)
            return len(seen) == 1
        return False
    sim.fl.drop_rx = [first_item2]
    sim.fl.note('--- download, first item 2 reply dropped')
    t = time.time()
    kind, back = attempt(sim, 'mission.download', lambda: len(mission.download(sim.fl)))
    sim.say('     took %.1f s' % (time.time() - t))
    sim.fl.drop_rx = []
    sim.check('download recovered (5 items)', kind == 'ok' and back == 5, back)
    sim.say('== (c) link closed right after MISSION_REQUEST_INT 2 of a download')
    sim.fl.cut_after_request = 2
    sim.fl.note('--- download, cut after request 2')
    kind, value = attempt(sim, 'mission.download', lambda: mission.download(sim.fl))
    sim.check('the prototype did not return a partial list as if complete', kind == 'raised', value)
    sim.reconnect()
    sim.fl.note('--- download after reconnect')
    kind, back = attempt(sim, 'mission.download after reconnect', lambda: mission.download(sim.fl))
    sim.check('download after reconnect complete and equal', kind == 'ok' and mission.verify(items, back) == [], (kind, mission.verify(items, back)[:3] if kind == 'ok' else back))
    hb = flight.current_heartbeat(sim.fl)
    sim.check('vehicle still sends heartbeats', hb is not None)


def fence_rally_bad(sim):
    fl = sim.fl
    square = mission.fence_polygon([at(60, -60), at(60, 60), at(-60, 60), at(-60, -60)])
    rally = mission.rally_points([at(45, 27) + (20.0,), at(-33, -27) + (25.0,)])
    sim.say('== baseline: valid 4-vertex fence and 2 rally points')
    sim.check('fence uploaded', mission.upload(fl, square, mission_type=mission.FENCE) == 0)
    sim.check('rally uploaded', mission.upload(fl, rally, mission_type=mission.RALLY) == 0)

    def still_baseline(after):
        f = mission.download(sim.fl, mission_type=mission.FENCE)
        r = mission.download(sim.fl, mission_type=mission.RALLY)
        p = link.read_params(sim.fl, quiet_seconds=4)
        same = mission.verify(square, f, skip_home=False) == [] and mission.verify(rally, r, skip_home=False) == []
        sim.say('     after %s: vehicle fence %d items, rally %d items, FENCE_TOTAL %s, RALLY_TOTAL %s, baseline kept: %s' % (after, len(f), len(r), p.get('FENCE_TOTAL'), p.get('RALLY_TOTAL'), same))
        return same, len(f), len(r)

    sim.say('== through the prototype\'s own checks (expected: refused before sending)')
    bad = {
        'fence vertex latitude NaN': ([mission.Item(0, 0, 5001, 0, 0, 4.0, 0, 0, 0, float('nan'), HOME[1], 0)] + square[1:], mission.FENCE),
        'fence vertex latitude 91': ([mission.Item(0, 0, 5001, 0, 0, 4.0, 0, 0, 0, 91.0, HOME[1], 0)] + square[1:], mission.FENCE),
        'rally altitude infinity': ([mission.Item(0, 3, 5100, 0, 0, 0, 0, 0, 0, HOME[0], HOME[1], float('inf'))], mission.RALLY),
        'rally longitude 181': ([mission.Item(0, 3, 5100, 0, 0, 0, 0, 0, 0, HOME[0], 181.0, 20.0)], mission.RALLY),
    }
    for label, (items, kind) in bad.items():
        before = len([ln for ln in sim.proto if ' TX ' in ln])
        fl.note('--- prototype check: %s' % label)
        result = attempt(sim, label, lambda: mission.upload(fl, items, mission_type=kind))
        sent = len([ln for ln in sim.proto if ' TX ' in ln]) - before
        sim.check('%s refused by the prototype, nothing sent' % label, result[0] == 'raised' and 'ValueError' in result[1] and sent == 0, '%s, %d messages sent' % (result[0], sent))
    r = attempt(sim, 'fence_polygon with 2 vertices', lambda: mission.fence_polygon([at(0, 0), at(10, 10)]))
    sim.check('two-vertex polygon refused by the prototype', r[0] == 'raised')
    sim.check('vehicle lists unchanged after the refused attempts', still_baseline('the refused attempts')[0])

    sim.say('== prototype check bypassed: what the vehicle does with invalid lists')
    n500 = [mission.Item(i, 0, 5001, 0, 0, 500.0, 0, 0, 0, *at(60 * math.cos(2 * math.pi * i / 500), 60 * math.sin(2 * math.pi * i / 500)), 0.0) for i in range(500)]
    r300 = [mission.Item(i, 3, 5100, 0, 0, 0, 0, 0, 0, *at(i % 20, i // 20), 20.0) for i in range(300)]
    raw = [
        ('fence vertex latitude 95', [mission.Item(0, 0, 5001, 0, 0, 4.0, 0, 0, 0, 95.0, HOME[1], 0)] + square[1:], mission.FENCE),
        ('fence vertex count says 4 but 3 vertices sent', square[:3], mission.FENCE),
        ('fence polygon of 500 vertices', n500, mission.FENCE),
        ('rally point latitude 95', [mission.Item(0, 3, 5100, 0, 0, 0, 0, 0, 0, 95.0, HOME[1], 20.0)], mission.RALLY),
        ('300 rally points', r300, mission.RALLY),
        ('rally point altitude NaN', [mission.Item(0, 3, 5100, 0, 0, 0, 0, 0, 0, HOME[0], HOME[1], float('nan'))], mission.RALLY),
        ('fence vertex count param1 NaN', [dataclasses.replace(s, param1=float('nan')) for s in square], mission.FENCE),
    ]
    outcomes = []
    for label, items, kind in raw:
        fl.note('--- bypassed: %s' % label)
        with bypass_check():
            result = attempt(sim, '%s (%d items)' % (label, len(items)), lambda: mission.upload(fl, items, mission_type=kind, timeout=60.0))
        alive = sim.proc.poll() is None
        sim.say('     simulator process alive: %s (exit code %s)' % (alive, sim.proc.poll()))
        if not alive:
            # run1 stopped here (fence-rally-bad-run1-simulator-fpe-abort-on-nan-vertex-count-*); now the death is recorded and a fresh simulator continues the list
            outcomes.append((label, result, 'simulator died', -1, -1))
            sim.restart()
            fl = sim.fl
            sim.check('baseline re-uploaded on the fresh simulator', mission.upload(fl, square, mission_type=mission.FENCE) == 0 and mission.upload(fl, rally, mission_type=mission.RALLY) == 0)
            continue
        same, nf, nr = still_baseline(label)
        outcomes.append((label, result, same, nf, nr))
    sim.say('== summary of the bypassed attempts')
    for label, result, same, nf, nr in outcomes:
        sim.say('     %-48s %-40s baseline kept: %s (fence %d, rally %d)' % (label, '%s %s' % result, same, nf, nr))


def plane_bad_item(sim):
    fl = sim.fl
    a, b = at(300, 0), at(300, 300)
    good = [HOME_ITEM, item(1, TAKEOFF, alt=60, p1=15), item(2, WAYPOINT, a, 60), item(3, WAYPOINT, b, 60), item(4, LAND, HOME[:2], 0)]
    sim.say('== baseline mission (takeoff, two waypoints, LAND)')
    sim.check('baseline uploaded', mission.upload(fl, good) == 0)

    def held(after):
        got = mission.download(fl)
        same = mission.verify(good, got, ignore=mission.VEHICLE_REWRITES) == []
        sim.say('     after %s: vehicle holds %d items, equal to the baseline: %s' % (after, len(got), same))
        return got, same

    sim.say('== item 2 with unknown command 9999 (passes the prototype check)')
    bad = good[:2] + [item(2, 9999, a, 60)] + good[3:]
    fl.note('--- unknown command 9999')
    r = attempt(sim, 'upload', lambda: mission.upload(fl, bad))
    sim.check('vehicle refused the mission with command 9999 (ack not 0)', r[0] == 'ok' and r[1] != 0, r)
    held('command 9999')
    sim.say('== item 2 latitude 95 (prototype check bypassed)')
    bad = good[:2] + [item(2, WAYPOINT, (95.0, a[1]), 60)] + good[3:]
    fl.note('--- latitude 95 bypassed')
    with bypass_check():
        r = attempt(sim, 'upload', lambda: mission.upload(fl, bad))
    sim.check('vehicle refused the mission with latitude 95 (ack not 0)', r[0] == 'ok' and r[1] != 0, r)
    held('latitude 95')
    sim.say('== item 2 at latitude 0, longitude 0 (the prototype\'s range check skips 0,0; the item is otherwise valid)')
    zero = good[:2] + [item(2, WAYPOINT, (0.0, 0.0), 60)] + good[3:]
    fl.note('--- 0,0 waypoint')
    r = attempt(sim, 'upload', lambda: mission.upload(fl, zero))
    got, _ = held('the 0,0 upload')
    sim.say('     item 2 as returned: %s' % (got[2] if len(got) > 2 else None,))
    if not (r[0] == 'ok' and r[1] == 0):
        sim.say('     vehicle refused the 0,0 mission; nothing to fly')
        return []
    sim.say('== fly the 0,0 mission in AUTO')
    track, reached, hb, texts = fly(sim, table='plane', limit=240.0, plane=True)
    far = max((metres(t[1], t[2], HOME[0], HOME[1]) for t in track), default=0.0)
    sim.say('     reached %s; farthest from home %.0f m; vehicle texts mentioning the mission: %s' % (reached, far, [t for t in texts if 'Mission' in t or 'command' in t][:8]))
    sim.check('the aircraft did not head for latitude 0, longitude 0 (stayed within 2 km of home)', far < 2000.0, '%.0f m' % far)
    return track


SCENARIOS = {
    'link-drop': ('arducopter', '+', 11, link_drop),
    'item-drop-dup': ('arducopter', '+', 11, item_drop_dup),
    'item-drop': ('arducopter', '+', 11, item_drop),
    'ack-drop': ('arducopter', '+', 11, ack_drop),
    'fence-rally-bad': ('arducopter', '+', 11, fence_rally_bad),
    'plane-bad-item': ('arduplane', 'plane', 12, plane_bad_item),
}


def main():
    tree, out, names = sys.argv[1], sys.argv[2], sys.argv[3:]
    os.makedirs(out, exist_ok=True)
    worst = 0
    for name in names:
        binary, model, instance, fn = SCENARIOS[name]
        sim = Sim(tree, binary, model, instance, out, name)
        track = None
        try:
            sim.start()
            track = fn(sim)
        except SystemExit:
            raise
        except Exception as e:
            sim.check('%s finished without an exception' % name, False, repr(e))
        finally:
            sim.stop()
            sim.finish(track)
        worst = worst or (1 if sim.failed else 0)
    return worst


if __name__ == '__main__':
    sys.exit(main())
