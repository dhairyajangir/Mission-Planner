"""Verify retained offscreen ConfigFrameClassType control states and image identities."""
import hashlib
import json
import struct
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ARCHIVE = "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
RELEASE = "a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a"


def verify():
    saved = json.loads((HERE / "results.json").read_text())
    runtime = saved["runtime"]
    assert runtime["archive_sha256"] == ARCHIVE
    assert runtime["mission_planner_exe_sha256"] == RELEASE
    archive = ROOT / "mission-planner-portable.zip"
    with archive.open("rb") as handle:
        digest = hashlib.sha256()
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    assert digest.hexdigest() == ARCHIVE
    with ZipFile(archive) as package:
        assert hashlib.sha256(package.read("MissionPlanner.exe")).hexdigest() == RELEASE
    fields = "case frame_class frame_type enabled enabled_radios checked".split()
    quad_plus = "radioButton_Plus,radioButtonQuad"
    rows = runtime["rows"]
    assert [tuple(row[key] for key in fields) for row in rows] == [
        ("baseline", "1", "0", "True", "14", quad_plus),
        ("missing_class", "absent", "0", "False", "0", "radio_type_other"),
        ("restored_same_instance", "1", "0", "False", "0", quad_plus),
        ("missing_type", "1", "absent", "False", "0", "radio_type_other"),
        ("restored_fresh", "1", "0", "True", "14", quad_plus),
    ]
    assert all((row["visible"], row["visible_radios"], row["packets_sent_cumulative"]) ==
               ("True", "15", "0") for row in rows)
    images = saved["images"]
    assert set(images) == {r["case"] + ".png" for r in rows}
    for name, expected in images.items():
        raw = (HERE / name).read_bytes()
        assert raw[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", raw[16:24]) == (787, 532)
        assert hashlib.sha256(raw).hexdigest() == expected
    assert images["baseline.png"] == images["restored_fresh.png"]
    assert images["missing_class.png"] == images["missing_type.png"]
    assert len(set(images.values())) == 3
    return {"cases": 5, "visible_radios": 15, "fresh_enabled_radios": 14,
            "missing_class_enabled_radios": 0, "missing_type_enabled_radios": 0,
            "restored_same_instance_enabled_radios": 0, "restored_fresh_enabled_radios": 14,
            "packets_sent": 0}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
