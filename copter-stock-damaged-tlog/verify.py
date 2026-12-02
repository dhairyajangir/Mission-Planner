"""Verify the one-bit fixture and both stock GUI observations."""
import json
from pathlib import Path
import sqlite3
import sys

from prepare_fixtures import HERE, digest, fixtures

SCREENSHOTS = {
    "control-loaded.png": "c20a09c573cfe3cc6e70acbd0e9dccb87e92d65bf9136afdc77d0d51a809b9eb",
    "control-end.png": "4a759819b3688fdfdd720a095754b1ecbc0863ad8c6e9d0ddfedba7e18c7d4a9",
    "damaged-loaded.png": "8e29018bf00b19d1e09ba2d08a1e20936f33ce5d0199bc5e095ed6ae885d900c",
    "damaged-later.png": "bbff75afeb693778a6cc7e3722726b9729d487840cdf11d8fd6a3be53ce2b7fd",
    "damaged-end.png": "d5166f4343a0e2a7cd171680789e2e09af4da09ec657effd1826a5ddc575e3ff",
}


def verify():
    compressed, control, damaged, offset = fixtures()
    manifest = json.loads((HERE / "fixtures.json").read_text())
    assert offset == 21 and len(control) == len(damaged) == 539426
    assert manifest == {
        "source_sha256": digest(compressed), "control_sha256": digest(control),
        "damaged_sha256": digest(damaged), "changed_offset": offset, "source_length": len(control),
    }
    assert [(i, a ^ b) for i, (a, b) in enumerate(zip(control, damaged)) if a != b] == [(21, 1)]
    assert digest(compressed) == "981eaa4461b9129accc8f063b48d423742978ab8e5380471044876a9d38091c4"

    root = HERE.parent
    sys.path.insert(0, str(root / "sitl-evidence/python"))
    from pymavlink.dialects.v20 import ardupilotmega

    first = ardupilotmega.MAVLink(None).decode(bytearray(control[8:offset + 1]))
    assert first.get_type() == "REQUEST_DATA_STREAM" and first.get_msgId() == 66
    db_path = root / "mission-planner-binary-evidence/rea-main-index.sqlite"
    with sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True) as db:
        load = db.execute(
            "SELECT token, il_sha256 FROM methods WHERE declaring_type=? AND name=?",
            ("MissionPlanner.GCSViews.FlightData", "BUT_loadtelem_Click"),
        ).fetchone()
    assert load == ("0x06000a7b", "9ae748fd3f10486e614397c3ed119d5c190a95480bef11026068fda0fb72a19d")

    for label, data in (("control", control), ("damaged", damaged)):
        run = HERE / label
        archive = json.loads((run / "archive-comparison.json").read_text())
        assert archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
        assert archive["matching"] == archive["release_files"] == 1317
        assert archive["missing"] == archive["changed"] == []
        log = (run / "observation.log").read_text()
        assert f"{digest(data)}  /evidence/{label}.tlog" in log
        assert f" observe 0 0 {label}-end\n" in log
        release = (run / "release.log").read_text(encoding="utf-8", errors="replace")
        opened = release.index(f"Open logfile /evidence/{label}.tlog")
        failures = [line for line in release.splitlines() if "crc fail" in line]
        if label == "damaged":
            assert len(failures) == 1 and release.index(failures[0]) > opened
            assert "len 14 crc 34845 vs 35101 pkno 66 REQUEST_DATA_STREAM" in failures[0]
        else:
            assert not failures
    for name, sha in SCREENSHOTS.items():
        assert digest((HERE / name).read_bytes()) == sha


if __name__ == "__main__":
    verify()
    print("PASS stock damaged Copter telemetry playback, control and capture provenance")
