"""Check the stock Compass display capture and scripted command exchange."""
import gzip
import hashlib
import json
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STOCK = HERE / "stock"
CAPTURES = {
    "compass.png": "979e0f33ec5543d84df6b10af6124f5bff74d2c52762917d4a5fee662aff9140",
    "progress.png": "daead9f20e1cb59cd34cec877bf21b84966bd8f6b678ea072601f891f9d0affe",
    "failed.png": "0b167119d1deb436a72d023f8e82956dc0266b237339ac71cc4e373c708adff9",
    "successful.png": "1e344793d1689a3878d3453fcaef6f253b06a1cae7773002e0a90d29c0a0358e",
    "accepted.png": "828e4ca35d61fb886113c6fae17ef3badd8d39e2e6626fd2c5b3ae361310831a",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(archive_root=None):
    sys.path.insert(0, str(ROOT / "sitl-evidence/python"))
    from pymavlink.dialects.v20 import ardupilotmega

    reports = json.loads((HERE / "reports.json").read_text())
    if archive_root:
        replay = runpy.run_path(str(archive_root / "copter-compass-report-replay/verify.py"))
        archived, progress = replay["report_inputs"]()
        assert reports == {"progress": progress.to_dict(),
                           "failed": archived["case-2-status-10-id-0"][0].to_dict(),
                           "successful": archived["case-2-status-4-id-0"][0].to_dict()}
        suite = runpy.run_path(str(archive_root / "copter-compass-calibration-captures/suite_readbacks.py"))
        assert suite["verify"]() == 81
    observation = (STOCK / "observation.log").read_text()
    for name in ("params.json", "reports.json", "peer.py"):
        assert f"{sha(HERE / name)}  /sim/{name}" in observation
    assert "a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a  MissionPlanner.exe" in observation
    signatures = ("step 4 click 356 566 progress", "step 5 snap - failed", "step 6 click 546 566 canceled",
                  "step 7 click 356 566 successful", "step 8 click 453 566 accepted")
    positions = [observation.index(value) for value in signatures]
    assert positions == sorted(positions)

    events = [json.loads(line) for line in (STOCK / "vehicle-events.jsonl").read_text().splitlines()]
    assert events[0]["interfaces"] == ["lo"] and events[0]["params"] == 1431
    assert events[1]["peer"][0] == "127.0.0.1"
    assert not any(e["kind"] == "ignored-state-change" for e in events)
    assert [e["fixture"] for e in events if e["kind"] == "tx-calibration"] == ["progress", "failed", "successful"]
    archive = json.loads((STOCK / "archive-comparison.json").read_text())
    assert archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    assert archive["matching"] == archive["release_files"] == 1317
    assert not (archive["changed"] or archive["missing"])

    decoder_dir = ROOT / "copter-rally-restart-readback"
    sys.path.insert(0, str(decoder_dir))
    try:
        tlog_records = runpy.run_path(str(decoder_dir / "verify_plan.py"))["tlog_records"]
    finally:
        sys.path.pop(0)
    raw = gzip.decompress((STOCK / "gui.tlog.gz").read_bytes())
    messages = [m for _, m in tlog_records(raw, ardupilotmega)]
    heartbeat = [m for m in messages if m.get_type() == "HEARTBEAT" and m.get_srcSystem() == 1]
    assert len(heartbeat) == 168 and all(not h.base_mode & 128 for h in heartbeat)
    assert not any(m.get_type() in {"PARAM_SET", "PARAM_EXT_SET"} for m in messages)
    exchanges = [
        m for m in messages if m.get_type().startswith("MAG_CAL_")
        or (m.get_type() in {"COMMAND_LONG", "COMMAND_ACK"} and m.command in {42424, 42425, 42426})
    ]
    assert len(exchanges) == 11
    reports_on_wire = [m for m in exchanges if m.get_type().startswith("MAG_CAL_")]
    assert all((m.get_srcSystem(), m.get_srcComponent()) == (1, 1) for m in reports_on_wire)
    assert [m.to_dict() for m in reports_on_wire] == [reports[k] for k in ("progress", "failed", "successful")]
    for index, command in ((0, 42424), (4, 42426), (6, 42424), (9, 42425)):
        req, ack = exchanges[index:index + 2]
        assert req.get_type() == "COMMAND_LONG" and ack.get_type() == "COMMAND_ACK"
        assert req.command == ack.command == command and ack.result == 0
        assert (req.get_srcSystem(), req.get_srcComponent(), req.target_system, req.target_component) == (255, 190, 1, 1)
        assert (ack.get_srcSystem(), ack.get_srcComponent()) == (1, 1)
    after_accept = messages[messages.index(exchanges[9]) + 1:]
    assert not any(m.get_type() in {"PARAM_REQUEST_LIST", "PARAM_REQUEST_READ"} for m in after_accept)
    for name, expected in CAPTURES.items():
        assert sha(STOCK / name) == expected


if __name__ == "__main__":
    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
    print("PASS stock Compass report display, calibration command sequence and fixture provenance")
