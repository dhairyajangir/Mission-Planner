"""Open an unchanged archived TLOG in the stock offline player's private guest."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PRIOR = ROOT / "copter-stock-warning-display/playback"
INPUT = ROOT / "sitl-evidence/copter-fault-batch-b/um-drift-gps/mavlink.tlog"
GUEST = Path("/tmp/mission-planner-original-gui-nov21/root")


def main():
    assert hashlib.sha256(INPUT.read_bytes()).hexdigest() == "bf409790cf6d352557d4368c71ec36449730259cebdeba695f31c52168cc3186"
    scratch = Path(tempfile.mkdtemp(prefix="stock-gps-status-playback-"))
    print(scratch, flush=True)
    app, obs = scratch / "app", scratch / "obs"
    obs.mkdir()
    archive = ROOT / "mission-planner-portable.zip"
    subprocess.run(["unzip", "-q", archive, "-d", app], check=True)
    shutil.copyfile(ROOT / "gui-original-offline-warning-rule/focused/initial-user-config.xml", obs / "config.xml")
    setup = (PRIOR / "guest.sh").read_text().split('xdotool windowfocus "$main"')[0]
    setup = setup.replace(' /evidence/warnings.xml', '').replace(' "$profile/warnings.xml"', '')
    panel = (PRIOR / "panel.sh").read_text().replace("{0..51}", "{0..68}")
    (obs / "guest.sh").write_text(setup + panel)
    (obs / "archive.tlog").touch()
    os.sched_setaffinity(0, {max(os.sched_getaffinity(0))})
    result = subprocess.run([
        GUEST / "usr/bin/bwrap", "--die-with-parent", "--new-session", "--unshare-all", "--cap-drop", "ALL",
        "--clearenv", "--ro-bind", GUEST, "/", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
        "--tmpfs", "/home/test", "--tmpfs", "/var/lib/xkb", "--bind", app, "/opt/mp", "--bind",
        obs, "/evidence", "--ro-bind", INPUT, "/evidence/archive.tlog", "--chdir", "/opt/mp",
        "--setenv", "HOME", "/home/test", "--setenv", "USER", "test", "--setenv", "LANG", "C.UTF-8",
        "--setenv", "XDG_DATA_HOME", "/home/test/.local/share", "--setenv", "XDG_CONFIG_HOME",
        "/home/test/.config", "--setenv", "LIBGL_ALWAYS_SOFTWARE", "1", "--setenv", "PATH",
        "/usr/bin:/bin", "--setenv", "DISPLAY", ":68", "/bin/bash", "/evidence/guest.sh",
    ])
    subprocess.run([sys.executable, ROOT / "gui-original-mono-evidence-20261122/runtime/compare_archive.py",
                    archive, app, obs / "archive-comparison.json"], check=True)
    result.check_returncode()


if __name__ == "__main__":
    main()
