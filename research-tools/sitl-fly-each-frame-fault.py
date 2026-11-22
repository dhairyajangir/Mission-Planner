"""ArduPilot's own Copter FlyEachFrame case with one deliberate in-flight fault per flown frame. Simulator only (WSL), never a real aircraft or live link.

    python3 sitl-fly-each-frame-fault.py <out dir> [instance 13..16, default 13]

Steps:
  1. Builds a COPY of the pinned snapshot's autotest tree in ~/ap-fault-autotest: every top-level directory of ~/ap-snapshot is symlinked (except Tools, logs,
     terrain, scripts, buildlogs, test.*), Tools/* is symlinked except Tools/autotest, which is copied. ~/ap-snapshot itself is never written.
  2. Applies sitl-fly-each-frame-fault.patch (next to this script) with `patch -p1` in the copy. The patch:
       - runs the simulator as instance N (adds `-I N`; autotest connects to TCP 5760+10N and sends RC to UDP 5501+10N). Upstream autotest has no
         instance option and always uses 5760/5501;
       - disables the name/group based kills in the copy: pysim/util.py kill_screen_gdb (screen -S ardupilot-gdb quit), autotest.py alarm handler
         os.killpg(0, SIGKILL) and sim_vehicle.py kill_tasks (pkill by name; sim_vehicle is not used by this run). The run is also started under setsid,
         so its process group holds only this job;
       - in ArduCopter FlyEachFrame, after the suite's own takeoff(10) and hover(), sets SIM_ENGINE_MUL 0.5 + SIM_ENGINE_FAIL 1 (servo output 1) for 5 s of
         simulated time, clears it, watches 5 s, records attitude / altitude / texts / arm state into one JSON line per frame, then runs the suite's own
         remaining steps unchanged (ALT_HOLD, five yaw pulses with the roll/pitch hook, do_RTL to disarm at home). If those raise, the frame is recorded as
         such, the contexts are popped and the loop continues to the next frame; at the end the case fails if any frame's steps failed.
  3. Refuses to start if any port of the instance is already bound, runs `autotest.py --speedup=10 test.Copter.FlyEachFrame` from the copy root, and
     copies into <out dir>: fly-each-frame-fault.jsonl, the autotest transcript (autotest.log, gzipped if over 5 MB), the autotest tlog(s) and the
     DataFlash logs (*.BIN.gz).
Only the Popen this script started is terminated (on interrupt).
"""
import glob
import gzip
import os
import shutil
import socket
import subprocess
import sys

OUT = os.path.abspath(sys.argv[1])
INSTANCE = int(sys.argv[2]) if len(sys.argv) > 2 else 13
if INSTANCE not in (13, 14, 15, 16):
    sys.exit('instance must be 13..16 (shared WSL)')
HERE = os.path.dirname(os.path.abspath(__file__))
SNAP = os.path.expanduser('~/ap-snapshot')
COPY = os.path.expanduser('~/ap-fault-autotest')
BUILDLOGS = os.path.expanduser('~/ap-fault-autotest-buildlogs')
VENV_PY = os.path.expanduser('~/venv-ap/bin/python3')
SKIP_TOP = {'Tools', 'logs', 'terrain', 'scripts', 'buildlogs'}
BIG = 5 * 1024 * 1024


def ports_free():
    tcp = [5760 + 10 * INSTANCE + o for o in (0, 2, 3, 5, 6, 7, 8)]
    for p in tcp:
        s = socket.socket()
        try:
            if s.connect_ex(('127.0.0.1', p)) == 0:
                return 'tcp %d' % p
        finally:
            s.close()
    u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        u.bind(('127.0.0.1', 5501 + 10 * INSTANCE))
    except OSError:
        return 'udp %d' % (5501 + 10 * INSTANCE)
    finally:
        u.close()
    return None


def build_copy():
    shutil.rmtree(COPY, ignore_errors=True)
    os.makedirs(os.path.join(COPY, 'Tools'))
    for n in sorted(os.listdir(SNAP)):
        src = os.path.join(SNAP, n)
        if os.path.isdir(src) and n not in SKIP_TOP and not n.startswith('test.') and not n.startswith('.'):
            os.symlink(src, os.path.join(COPY, n))
    for n in sorted(os.listdir(os.path.join(SNAP, 'Tools'))):
        if n != 'autotest':
            os.symlink(os.path.join(SNAP, 'Tools', n), os.path.join(COPY, 'Tools', n))
    shutil.copytree(os.path.join(SNAP, 'Tools', 'autotest'), os.path.join(COPY, 'Tools', 'autotest'), symlinks=True,
                    ignore=shutil.ignore_patterns('__pycache__'))
    subprocess.check_call(['patch', '-p1', '-i', os.path.join(HERE, 'sitl-fly-each-frame-fault.patch')], cwd=COPY)


def keep(src, name):
    raw = open(src, 'rb').read()
    if name.endswith('.BIN') or len(raw) > BIG:
        with gzip.open(os.path.join(OUT, name + '.gz'), 'wb') as f:
            f.write(raw)
    else:
        with open(os.path.join(OUT, name), 'wb') as f:
            f.write(raw)


def main():
    busy = ports_free()
    if busy:
        sys.exit('%s already in use: refusing to start (instance %d may belong to another session)' % (busy, INSTANCE))
    build_copy()
    os.makedirs(OUT, exist_ok=True)
    shutil.rmtree(BUILDLOGS, ignore_errors=True)
    os.makedirs(BUILDLOGS)
    jsonl = os.path.join(COPY, 'fly-each-frame-fault.jsonl')
    env = dict(os.environ, AP_FAULT_SITL_INSTANCE=str(INSTANCE), BUILDLOGS=BUILDLOGS, FEF_FAULT_OUT=jsonl, FEF_FAULT_MUL='0.5', FEF_FAULT_S='5')
    log = os.path.join(COPY, 'autotest.log')
    cmd = ['setsid', VENV_PY, 'Tools/autotest/autotest.py', '--no-clean', '--no-check-parameter-leaks', '--speedup=10', 'test.Copter.FlyEachFrame']
    with open(log, 'wb') as f:
        f.write(('cmd: %s\ncwd: %s\ninstance: %d\n' % (cmd, COPY, INSTANCE)).encode())
        f.flush()
        proc = subprocess.Popen(cmd, cwd=COPY, env=env, stdout=f, stderr=subprocess.STDOUT)
        try:
            code = proc.wait()
        except KeyboardInterrupt:
            proc.terminate()                    # only our own child
            code = proc.wait()
    with open(log, 'ab') as f:
        f.write(('autotest exit code %d\n' % code).encode())
    keep(log, 'autotest.log')
    if os.path.exists(jsonl):
        shutil.copy(jsonl, os.path.join(OUT, 'fly-each-frame-fault.jsonl'))
    for p in sorted(glob.glob(os.path.join(BUILDLOGS, '*.tlog')) + glob.glob(os.path.join(COPY, '*.tlog'))):
        keep(p, os.path.basename(p))
    for p in sorted(glob.glob(os.path.join(COPY, 'logs', '*.BIN'))):
        keep(p, os.path.basename(p))
    print('exit', code)
    return code


if __name__ == '__main__':
    sys.exit(main())
