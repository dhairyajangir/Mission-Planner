"""Inspect finished archive files only. No MAVLink connection or transmission."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "sitl-evidence"
sys.path.insert(0, str(ARCHIVE / "python"))
from pymavlink.dialects.v20 import ardupilotmega

ORDINARY = ARCHIVE / "command-ack-fence_roundtrip_stable"
REBOOT = ARCHIVE / "fence-mission-reboot-stable"
FAILED = ARCHIVE / "command-ack-fence_mavftp_drop_writes"
SIX = ARCHIVE / "archive-fence-rally-rejection"
KEYS = ("seq", "command", "param1", "param2", "param3", "param4", "x", "y", "z", "mission_type")
ALL = KEYS + ("frame", "current", "autocontinue")


def checked(path, expected):
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"Archive hash mismatch: {path}")
    return data


def items(path, digest, incoming, count):
    # Use only the vehicle's fence item replies or the ordinary baseline item records.
    parser = ardupilotmega.MAVLink(None)
    parser.robust_parsing = True
    messages = parser.parse_buffer(checked(path, digest))
    rows = []
    for m in messages:
        if m.get_type() != "MISSION_ITEM_INT" or m.mission_type != 1:
            continue
        source = (m.get_srcSystem(), m.get_srcComponent())
        destination = (m.target_system, m.target_component)
        expected = ((1, 1), (255, 190)) if incoming else ((255, 190), (1, 1))
        assert (source, destination) == expected, path
        rows.append({key: getattr(m, key) for key in ALL})
    assert [row["seq"] for row in rows] == list(range(count)), path
    return rows


def compare_baseline(folder, up_hash, down_hash):
    sent = items(folder / "to_sitl_output.bin", up_hash, False, 4)
    received = items(folder / "to_client_output.bin", down_hash, True, 4)
    for a, b in zip(sent, received):
        assert [key for key in ALL if a[key] != b[key]] == ["autocontinue"]
        assert (a["autocontinue"], b["autocontinue"]) == (1, 0)
    return received


def verify():
    ordinary = compare_baseline(ORDINARY,
        "b2901064459b1a40c5ac48a7445fcc8f83c7339219c60ac9bfb14a5fba61fd72",
        "08375c1ef8aa801ce9973970aded583933439bcd17c8659c807f8ddc7a0ada80")
    provenance = json.loads(checked(REBOOT / "result.json",
        "19a092c8039954b691c7b6d3a749cf397ed004f0b76402f3504e024deaad2af4"))
    assert provenance["source_storage_sha256"] == provenance["copied_storage_sha256"]
    assert checked(ORDINARY / "eeprom.bin", provenance["source_storage_sha256"]) == checked(
        REBOOT / "eeprom-before.bin", provenance["copied_storage_sha256"])
    checked(ORDINARY / "summary.json", provenance["source_summary_sha256"])
    assert not provenance["errors"]
    assert items(REBOOT / "downlink.bin", provenance["downlink_sha256"], True, 4) == ordinary
    items(ARCHIVE / "fence-mission-reboot/downlink.bin",
          "38006c537236464b9c9d990eadf4e6b79866abcf820e19c4193aa6b8c5a6fdab", True, 0)

    returned = compare_baseline(FAILED,
        "f9511623f906deefa7dded6c2aae5cc61c3410623c2b073b32f6bf8a3ab530ec",
        "2215d695fd81a94a1721570c019df4f037b9fe56eda8aaf7510306447cb3e0e7")
    report = json.loads(checked(FAILED / "summary.json",
        "fffe9f010cb7e0611657d1bdda2d39422c87f4c3e85869e1a262fdd2402315f0"))
    assert tuple(report["compared_fields"]) == KEYS
    assert [{k: row[k] for k in ALL} for row in report["readback"]] == returned
    assert report["relay"]["dropped_ftp_writes"] and not report["relay"]["errors"]
    probe = checked(FAILED / "probe.log",
        "11b80258ed34d4cff0bff4f6332ec3c24c95c34dedb983578f623350b5e74f26").decode(errors="replace")
    before, after = probe.split("FTP_UPLOAD_RETURNED=True", 1)
    assert before.count("BASELINE_UPLOAD=") == 4 and "MISSION_ITEM=" not in before
    assert "MISSION_COUNT=4" in after and re.findall(r"(?m)^MISSION_ITEM=(\d+):", after) == list("0123")

    report = json.loads(checked(SIX / "results.json",
        "44c20a7216d82c04cbb8c77a5033142a55c17129305b59d4bb2a4756a5eaa05e"))
    base, later = (report["checks"][name] for name in ("fence_baseline", "fence_rejection"))
    assert base["upload"]["ack"] == 0 and later["upload"]["ack"] != 0
    assert base["readback"] == later["readback"]
    assert [x["seq"] for x in later["readback"]] == [0, 1]
    assert all(set(x) == {"seq", "command", "lat", "lon", "alt", "param1"} for x in later["readback"])
    print("Four items: 12/13 upload-to-return fields match in each separate capture. "
          "All 13 pre/post-reboot fields match. The separate rejected list has six recorded fields per item.")


if __name__ == "__main__":
    verify()
