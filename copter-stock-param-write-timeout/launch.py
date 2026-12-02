"""Launch the stock client against a private parameter-write timeout."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

REPO = Path("/mnt/e/DroneProject/The Drone Project/mission-planner-rea-upload")
WORK = Path("/tmp/mission-planner-original-gui-nov21")
ROOT = WORK / "root"
ARCHIVE = REPO.parent / "mission-planner-portable.zip"
FIRMWARE = REPO / "sitl-evidence/archive-built/arducopter"


def launch():
    assert hashlib.sha256(FIRMWARE.read_bytes()).hexdigest() == "646e5b5a2d294a200dfeee25558963ca50141b6dc5c08c1dd6880607e0c35a57"
    out = Path(tempfile.mkdtemp(prefix="sensors-", dir=WORK / "results"))
    app = Path(tempfile.mkdtemp(prefix="app-log-fault-", dir=WORK))
    libraries = Path(tempfile.mkdtemp(prefix="log-fault-libs-", dir=WORK))
    (libraries / "libdl.so").symlink_to("/usr/lib/x86_64-linux-gnu/libdl.so.2")
    print(out.name, flush=True)
    subprocess.run(["unzip", "-qo", ARCHIVE, "-d", app], check=True)
    (out / "extracted-path.txt").write_text(str(app))
    capture = (REPO / "gui-original-copter-plan-download/capture.sh").read_text()
    capture = capture.replace('xwininfo -root -tree > "/evidence/windows-$1.txt"',
                              'xwininfo -root -tree > "/evidence/windows-$1.txt" || true')
    here = Path(__file__).resolve().parent
    capture = capture.replace("    cp /observer/eeprom.bin /sim/eeprom.bin\n    sha256sum /sim/eeprom.bin\n", "")
    capture = capture.replace("    sitl_pid=$!\n", "    sitl_pid=$!\n" + (here / "relay-start.sh").read_text())
    capture = capture.replace('"Port":5760', '"Port":5770')
    capture = capture.replace("./arducopter --model +", "./arducopter --model quad --home=-35.363261,149.165230,584,0")
    capture = capture.replace("mono --interp MissionPlanner.exe", "mono MissionPlanner.exe")
    capture = capture.replace("for name in list item0 item1 ack;", "for name in capacity;")
    capture = capture.replace("/observer/request-", "/tmp/private-requests/request-")
    capture = capture.replace('    xdotool mousemove "$x" "$y" click 1',
        '    xdotool mousemove "$x" "$y" click 1\n'
        '    if [[ "$label" == search ]]; then\n'
        '        xdotool key ctrl+a type BATT_CAPACITY\n'
        '    elif [[ "$label" == edited ]]; then\n'
        '        xdotool click 1 key ctrl+a type 3400\n'
        '        xdotool key Return\n'
        '    fi')
    (out / "capture.sh").write_text(capture)
    subprocess.run([
        ROOT / "usr/bin/bwrap", "--die-with-parent", "--new-session", "--unshare-all",
        "--cap-drop", "ALL", "--clearenv", "--ro-bind", ROOT, "/", "--proc", "/proc",
        "--dev", "/dev", "--tmpfs", "/tmp", "--tmpfs", "/sim", "--tmpfs", "/home/test",
        "--tmpfs", "/var/lib/xkb", "--bind", app, "/opt/mp", "--bind", out, "/evidence",
        "--ro-bind", "/usr/bin/python3.12", "/tmp/pyhost/bin/python3.12",
        "--ro-bind", "/usr/lib/python3.12", "/tmp/pyhost/lib/python3.12",
        "--ro-bind", REPO / "sitl-evidence/python", "/tmp/pyhost/vendor",
        "--ro-bind", here / "relay.py", "/tmp/pyhost/relay.py",
        "--ro-bind", here, "/tmp/private-requests",
        "--setenv", "PYTHONHOME", "/tmp/pyhost", "--setenv", "PYTHONPATH", "/tmp/pyhost/vendor",
        "--ro-bind", FIRMWARE, "/sim/arducopter", "--ro-bind", libraries, "/tmp/playback-libs",
        "--chdir", "/opt/mp", "--setenv", "HOME", "/home/test", "--setenv", "USER", "test",
        "--setenv", "LANG", "C.UTF-8", "--setenv", "PATH", "/usr/bin:/bin",
        "--setenv", "XDG_CONFIG_HOME", "/home/test/.config",
        "--setenv", "XDG_DATA_HOME", "/home/test/.local/share", "--setenv", "DISPLAY", ":29",
        "--setenv", "LD_LIBRARY_PATH", "/tmp/playback-libs", "--setenv", "SKIP_STARTUP_PLUGINS", "2",
        "--setenv", "USE_COPTER", "1", "--setenv", "LIBGL_ALWAYS_SOFTWARE", "1",
        "/bin/bash", "/evidence/capture.sh",
    ], check=True)
    subprocess.run([
        sys.executable, REPO / "gui-original-mono-evidence-20261122/runtime/compare_archive.py",
        ARCHIVE, app, out / "archive-comparison.json",
    ], check=True)


if __name__ == "__main__":
    launch()
