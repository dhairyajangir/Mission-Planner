"""Verify the retained startup timeout without launching Mission Planner."""
import json
from pathlib import Path
import re

from PIL import Image

HERE = Path(__file__).resolve().parent


def verify():
    archive = json.loads((HERE / "archive-comparison.json").read_text())
    assert archive["matching"] == archive["release_files"] == 1317 and not archive["missing"] and not archive["changed"]
    assert archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    observation = (HERE / "observation.log").read_text()
    assert re.findall(r"^\s*(\w+):\s+\d+", observation, re.M) == ["lo"]
    assert "24afb2e186bcdf66c66d7cb5b88fb7afeaa2a0b89bf63c9d58e4fb2029ac2b54  /sim/arducopter" in observation
    release = (HERE / "release.log").read_text(errors="replace")
    assert "appload time" not in release
    capture = (HERE / "capture.sh").read_text()
    assert "address=127.0.0.1:55873,server=y,suspend=n" in capture
    assert capture.index("wait_log 'appload time'") < capture.index("xdotool mousemove 207 116 click 1")
    assert not any((HERE / name).exists() for name in ("managed-stacks.tsv", "thread-identity.txt", "vehicle.tlog.gz"))
    assert not re.search(r"^Open .*Config(?:Mandatory|ADSB)", release, re.M)
    tree = (HERE / "windows-startup.txt").read_text()
    assert tree.count("Mission Planner 1.3.83 build 1.3.9384.38258") >= 1
    with Image.open(HERE / "screen-startup.png") as screenshot:
        assert screenshot.size == (1280, 800)
    sim = (HERE / "copter.log").read_text()
    assert sim.rstrip().endswith("Waiting for connection ....")
    assert "start AutoConnect" in release
    return dict(release_files=1317, startup_marker=False, requested_page_openings=0,
                samples=0, telemetry_retained=False)


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
