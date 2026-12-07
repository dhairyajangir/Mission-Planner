"""Replay two pure RTC conversions from the existing stock unit-test build in Ubuntu-E."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BUILD = Path("/home/think/ap-snapshot")
SANDBOX = Path("/tmp/mission-planner-original-gui-nov21/root")
BINARY = BUILD / "build/sitl/tests/test_rtc"
SOURCES = ("libraries/AP_RTC/AP_RTC.cpp", "libraries/AP_RTC/tests/test_rtc.cpp")
FILTER = "AP_RTC.date_field_conversions:AP_RTC.pre_epoch_rejected"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def replay():
    identity = digest(BINARY)
    assert identity == "490bb3428162812b018c2e659380505c7dd75d9c07dc192bf149587590272218"
    sources = {p: digest(BUILD / p) for p in SOURCES}
    assert all(digest(ROOT / "ardupilot-source/ardupilot-master" / p) == value for p, value in sources.items())
    notes = subprocess.check_output(["readelf", "-n", BINARY], text=True)
    elf_id = re.search(r"Build ID: ([0-9a-f]+)", notes)[1]
    # The guest has no firmware executable, vehicle connection or host network.
    cmd = [SANDBOX / "usr/bin/bwrap", "--die-with-parent", "--new-session", "--unshare-all", "--cap-drop", "ALL",
           "--clearenv", "--ro-bind", SANDBOX, "/", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
           "--ro-bind", BINARY, "/tmp/test_rtc", "--chdir", "/tmp", "--setenv", "TZ", "UTC",
           "/tmp/test_rtc", "--gtest_color=no", "--gtest_filter=" + FILTER]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    (HERE / "replay.log").write_text(proc.stdout+proc.stderr, encoding="utf8")
    result = dict(binary_path=str(BINARY), board="sitl", executable_bytes=BINARY.stat().st_size,
                  executable_sha256=identity, elf_build_id=elf_id, source_sha256=sources, filter=FILTER,
                  exit_code=proc.returncode)
    (HERE / "build-and-run.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf8")
    proc.check_returncode()
    print(proc.stdout, end="")


if __name__ == "__main__":
    replay()
