"""Launch the stock PLAN screen against a disposable copy of the battery parameter EEPROM."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

REPO = Path("/mnt/e/DroneProject/The Drone Project/mission-planner-rea-upload")
WORK = Path("/tmp/mission-planner-original-gui-nov21")
ROOT = WORK / "root"
ARCHIVE = REPO.parent / "mission-planner-portable.zip"
BATTERY_EEPROM = REPO / "sitl-evidence/archive-copter-battery-failsafe/eeprom.bin"
FIRMWARE = REPO / "sitl-evidence/archive-built/arducopter"


def launch():
    assert hashlib.sha256(FIRMWARE.read_bytes()).hexdigest() == "646e5b5a2d294a200dfeee25558963ca50141b6dc5c08c1dd6880607e0c35a57"
    assert hashlib.sha256(BATTERY_EEPROM.read_bytes()).hexdigest() == "490462a2913310ff8debb6c1bb6e4b8a49a3a88aa1da06581fd925ac2ee7edb2"
    out = Path(tempfile.mkdtemp(prefix="sensors-", dir=WORK / "results"))
    app = Path(tempfile.mkdtemp(prefix="app-params-", dir=WORK))
    libraries = Path(tempfile.mkdtemp(prefix="rally-libs-", dir=WORK))
    (libraries / "libdl.so").symlink_to("/usr/lib/x86_64-linux-gnu/libdl.so.2")
    print(out.name, flush=True)
    subprocess.run(["unzip", "-qo", ARCHIVE, "-d", app], check=True)
    (out / "extracted-path.txt").write_text(str(app))
    capture = (REPO / "gui-original-copter-plan-download/capture.sh").read_text()
    capture = capture.replace("/observer/eeprom.bin", "/tmp/battery-eeprom.bin")
    capture = capture.replace("./arducopter --model +", "./arducopter --model quad --home=-35.363261,149.165230,584,0")
    probe = Path(__file__).resolve().with_name("filter.sh").read_text().rstrip()
    capture = capture.replace('    snapshot "$label"\n', probe + '\n    snapshot "$label"\n')
    capture = capture.replace('xwininfo -root -tree > "/evidence/windows-$1.txt"',
                              'xwininfo -root -tree > "/evidence/windows-$1.txt" || true')
    (out / "capture.sh").write_text(capture)
    subprocess.run([
        ROOT / "usr/bin/bwrap", "--die-with-parent", "--new-session", "--unshare-all",
        "--cap-drop", "ALL", "--clearenv", "--ro-bind", ROOT, "/", "--proc", "/proc",
        "--dev", "/dev", "--tmpfs", "/tmp", "--tmpfs", "/sim", "--tmpfs", "/home/test",
        "--tmpfs", "/var/lib/xkb", "--bind", app, "/opt/mp", "--bind", out, "/evidence",
        "--ro-bind", BATTERY_EEPROM, "/tmp/battery-eeprom.bin",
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
