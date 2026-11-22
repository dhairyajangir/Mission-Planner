"""Check the archived Plane Basic Tuning display without launching an application."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]
CAPTURE = ROOT / "gui-original-plane-basic-tuning" / "connected"


def verify():
    for stage in ("before", "after"):
        report = json.loads((CAPTURE / f"archive-{stage}.json").read_text())
        assert report["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
        assert report["release_files"] == report["matching"] == 1317
        assert not report["missing"] and not report["changed"]
    assert (CAPTURE / "sitl-sha256.txt").read_text().split() == [
        "4581ed8026aa3498ac02735a0958b302c4af69c47848d565acdcc2cc7da99c79", "arduplane"]
    assert (CAPTURE / "action-1").read_text().strip() == "click 256 120 config"
    assert (CAPTURE / "action-2").read_text().strip() == "wait 40 basic-tuning"

    log = gzip.decompress((CAPTURE / "release.log.gz").read_bytes()).decode("utf-8", "replace")
    page = "MissionPlanner.GCSViews.ConfigurationView.ConfigArduplane"
    order = [log.index(marker) for marker in (
        "TCP Open 127.0.0.1 5900", "HB Selection 1-1 seen 2", "ArduPlane V4.8.0-dev (15a10bb4)",
        "TotalReceived 1462 TotalReported 1462", f"Open {page} Basic Tuning", f"ENTER: {page}:Activate ()")]
    assert order == sorted(order)
    tree = (CAPTURE / "windows-basic-tuning.txt").read_text()
    for title in ("TCP5900-1-FIXED WING", "Basic Tuning", "Servo Roll Pid", "Pitch Dampening", "Throttle 0-100%"):
        assert f'"{title}"' in tree
    assert sha256((CAPTURE / "basic-tuning.png").read_bytes()).hexdigest() == (
        "4e2f722231a2d4913c22eb86584d62f27e23d764d782f53876d2b93b190dcbab")

    packets = runpy.run_path(str(ROOT / "gui-original-copter-sensors/verify.py"))["packets"]
    wire = gzip.decompress((CAPTURE / "vehicle.tlog.gz").read_bytes())
    beats = [payload for _, sysid, compid, msgid, payload in packets(wire) if (sysid, compid, msgid) == (1, 1, 0)]
    assert len(beats) == 612
    assert all(p[4:6] == bytes((1, 3)) and not p[6] & 128 for p in beats)
    return {"page": "ConfigArduplane", "matching_release_files": 1317, "reported_parameters": 1462,
            "received_parameters": 1462, "disarmed_fixed_wing_heartbeats": len(beats)}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
