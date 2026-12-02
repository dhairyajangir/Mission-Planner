"""Observe one stock GUI link interruption on the approved loopback-only disarmed SITL build."""
import gzip
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = Path("/mnt/e/DroneProject/The Drone Project/mission-planner-rea-upload")
BASE = ROOT / "research-tools/observe-original-copter-sensors.sh"
EXPECTED = "24afb2e186bcdf66c66d7cb5b88fb7afeaa2a0b89bf63c9d58e4fb2029ac2b54"


def disarmed(raw):
    sys.path.insert(0, str(ROOT / "sitl-evidence/python"))
    from pymavlink.dialects.v20 import ardupilotmega as mav
    decoder = mav.MAVLink(None)
    decoder.robust_parsing = True
    received = decoder.parse_buffer(raw) or []
    states = [m.base_mode for m in received if m.get_type() == "HEARTBEAT" and
              (m.get_srcSystem(), m.get_srcComponent(), m.type) == (1, 1, mav.MAV_TYPE_QUADROTOR)]
    return len(states) >= 2 and all(not (v & mav.MAV_MODE_FLAG_SAFETY_ARMED) for v in states)


def visible_quality(frame):
    raw = frame.read_bytes()
    if len(raw) < 100:
        return False
    fields = struct.unpack_from(">25I", raw)
    header_len, w, h, stride, colors = fields[0], fields[4], fields[5], fields[12], fields[19]
    if (w, h, fields[7], fields[11], stride) != (1280, 800, 0, 32, 5120):
        return False
    offset = header_len + 12 * colors
    if len(raw) != offset + h * stride:
        return False
    green = 0
    for y in range(158, 180):
        for x in range(337, 386):
            i = offset + y * stride + 4 * x
            green += raw[i:i+3] == bytes((0, 128, 0))
    return green >= 30


def retain_release_log(scratch, destination):
    path = scratch / "release.log"
    data = path.read_bytes() if path.is_file() else b""
    if path.is_file():
        (destination / "full-release.log.gz").write_bytes(gzip.compress(data, mtime=0))
    markers = ("appload time", "MAVFtp - GetFile ", "MAVFtp - Done ", "kCmdBurstReadFile kErrEOF",
               "Not Open", "TCP", "Connecting", "Disconnect", "HB Selection", "lost connection", "Closed")
    lines = (line for line in data.decode("utf-8", errors="replace").splitlines()
             if any(marker in line for marker in markers))
    (destination / "release-excerpt.log").write_text("\n".join(lines) + "\n", encoding="utf-8")


def run(destination, autoconnect=False):
    if destination.exists():
        raise FileExistsError(destination)
    setup = (ROOT / "gui-original-copter-sensor-options/capture.sh").read_text().split("# An operator reads")[0]
    setup = "\n".join(x for x in setup.splitlines() if "printf '<AutoConnect>" not in x) + "\n"
    setup = setup.replace("printf '</Config>", "printf '<AutoConnect>[]</AutoConnect><comport>TCP</comport></Config>")
    setup = setup.replace("mono --interp MissionPlanner.exe", "mono MissionPlanner.exe")
    setup = setup.replace("i<30;i++", "i<600;i++").replace("i<100;i++", "i<420;i++")
    sim_start = '    (cd /sim && exec ./arducopter --model +) > /evidence/copter.log 2>&1 &\n    sitl_pid=$!'
    assert sim_start in setup
    setup = setup.replace(sim_start, "    echo 'Waiting for stock application load before starting the simulator.'")
    actions = (HERE / "actions.sh").read_text().replace("wait_visible '^TCP$'", sim_start +
        "\n    /observer/relay >/evidence/link.log 2>&1 &\n    observer_pid=$!\nwait_visible '^TCP$'", 1)
    script = setup + actions
    if autoconnect:
        working_start = (ROOT / "gui-original-copter-script-repl-display/capture.sh").read_text()
        marker = 'if [[ "${SKIP_STARTUP_PLUGINS:-0}" == 1 ]]; then\n    sleep 38'
        setup = working_start.split(marker, 1)[0]
        assert setup.count('"Port":5760') == 1 and sim_start in setup
        setup = setup.replace('"Port":5760', '"Port":5775')
        setup = setup.replace(sim_start, sim_start + '\n    /observer/relay >/evidence/link.log 2>&1 &\n    observer_pid=$!\n' +
            '    for ((i=0;i<100;i++)); do grep -Fq "LISTEN 0" /evidence/link.log && break; sleep 0.1; done\n' +
            '    grep -Fq "LISTEN 0" /evidence/link.log || exit 2')
        setup = setup.replace('i<30;i++', 'i<600;i++')
        actions = (HERE / "actions.sh").read_text()
        actions = actions.replace("wait_visible '^TCP$'\ntoolbar\nanswer\n", "", 1)
        actions = actions.replace("wait_file_log /evidence/release.log 'Done 0 15968' 300\n", "")
        actions = actions.replace('sleep 8\ntake healthy', '\n'.join([
            'for ((n=0;n<90;n++)); do', '    snapshot candidate',
            '    touch /evidence/ready-for-check', '    [[ -f /evidence/disarmed-confirmed ]] && break',
            '    sleep 2', 'done', '[[ -f /evidence/disarmed-confirmed ]] || exit 2', 'take healthy']))
        script = setup + actions
    launcher = BASE.read_text().replace("    guest_inputs=(--tmpfs /sim",
        '    cc -std=c11 -Wall -Wextra -Werror -O2 -static "$repo/gui-original-copter-link-recovery/relay.c" -o "$observer/relay"\n    guest_inputs=(--tmpfs /sim')
    launcher = launcher.replace('cp "$evidence/capture.sh" "$out/capture.sh"',
                                'cat >"$out/capture.sh" <<\'CAPTURE\'\n' + script + '\nCAPTURE')
    assert EXPECTED in launcher and "observer/relay" in launcher
    os.sched_setaffinity(0, {max(os.sched_getaffinity(0))})
    proc = subprocess.Popen(["bash", "-c", launcher, str(BASE), "--copter"], stdout=subprocess.PIPE, text=True)
    line = proc.stdout.readline().strip()
    print(line, flush=True)
    scratch = Path(line.removeprefix("Observation directory "))
    if scratch.parent != Path("/tmp/mission-planner-original-gui-nov21/results"):
        raise RuntimeError("Launcher failed before allocating a private observation directory")
    approved = False
    while proc.poll() is None:
        if not approved and (scratch / "ready-for-check").exists():
            frame = scratch / "screen-candidate.xwd"
            if disarmed((scratch / "down-1.bin").read_bytes()) and (not autoconnect or
                    (frame.is_file() and frame.stat().st_size >= 4096000 and visible_quality(frame))):
                (scratch / "disarmed-confirmed").touch()
                approved = True
                print("Verified disarmed heartbeats and visible quality bars; single link observation started", flush=True)
        time.sleep(1)
    destination.mkdir()
    shutil.copyfile(scratch / "capture.sh", destination / "capture.sh")
    for raw in scratch.glob("screen-*.xwd"):
        if raw.stat().st_size >= 1280 * 800 * 4:
            label = raw.stem.removeprefix("screen-")
            subprocess.run(["convert", raw, destination / (label + ".png")], check=True)
            tree = (scratch / ("windows-" + label + ".txt")).read_text(errors="replace")
            (destination / (label + "-titles.txt")).write_text("\n".join(x.strip() for x in tree.splitlines() if any(k in x for k in
                ("Mission Planner 1.3.", '"CONNECT"', '"DISCONNECT"', '"TCP"', '"remote host"', '"remote Port"', '"Disconnected"'))) + "\n")
    for name in ("actions.log", "link.log", "observation.log", "copter.log", "initial-user-config.xml"):
        if (scratch / name).is_file():
            shutil.copyfile(scratch / name, destination / name)
    for raw in scratch.glob("*.bin"):
        with raw.open("rb") as source, gzip.open(destination / (raw.name + ".gz"), "wb") as target:
            shutil.copyfileobj(source, target)
    retain_release_log(scratch, destination)
    subprocess.run([sys.executable, ROOT / "gui-original-mono-evidence-20261122/runtime/compare_archive.py",
                    ROOT / "mission-planner-portable.zip", (scratch / "extracted-path.txt").read_text().strip(),
                    destination / "archive-comparison.json"], check=True)
    if proc.returncode:
        raise subprocess.CalledProcessError(proc.returncode, proc.args)


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve(), "--autoconnect" in sys.argv[2:])
