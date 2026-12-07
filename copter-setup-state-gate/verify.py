"""Verify the retained Windows page states, image hashes and original sweep result."""
import csv
import hashlib
import json
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def verify():
    saved = json.loads((HERE / "results.json").read_text())
    runtime = saved["runtime"]
    assert runtime["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    assert runtime["mission_planner_exe_sha256"] == "a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a"
    rows = runtime["rows"]
    expected = [("missing", "2", "False", "0", ""), ("present", "3", "True", "6", "radioButton_X"),
                ("missing_then_present", "3", "False", "0", "radioButton_X")]
    assert [(r["case"], r["cache_count"], r["page_enabled"], r["enabled_radios"], r["checked"]) for r in rows] == expected
    assert all((r["page_visible"], r["visible_radios"], r["packets_sent"]) == ("True", "6", "0") for r in rows)
    assert set(saved["images"]) == {r["case"] + ".png" for r in rows}
    for name, digest in saved["images"].items():
        raw = (HERE / name).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == digest and struct.unpack(">II", raw[16:24]) == (787, 426)
    assert len(set(saved["images"].values())) == 3
    with (ROOT / "sitl-evidence/page-state/page-state.csv").open(newline="") as handle:
        sweep = list(csv.DictReader(handle))
    legacy, = [row for row in sweep if row["page"] == "ConfigFrameType"]
    assert len(sweep) == 54 and (legacy["status"], legacy["enabled"], legacy["controls_enabled"]) == ("ok", "False", "0")
    return {"sweep_pages": len(sweep), "fresh_missing_enabled_radios": 0, "fresh_present_enabled_radios": 6,
            "reused_enabled_radios": 0, "present_checked": "X", "reused_checked": "X", "packets_sent": 0}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
