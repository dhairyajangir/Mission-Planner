"""Check retained rally reports and packet captures offline."""

from ast import literal_eval
import argparse
import gzip
import json
import re
import runpy
import sys
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "sitl-evidence"
sys.path.insert(0, str(ARCHIVE / "python"))
from pymavlink.dialects.v20 import ardupilotmega

FIELDS = ("seq", "frame", "command", "current", "autocontinue",
          "param1", "param2", "param3", "param4", "x", "y", "z", "mission_type")


def checked(name, digest, base=ARCHIVE):
    data = (base / name).read_bytes()
    assert sha256(data).hexdigest() == digest, name
    return data


def readback_lists(data):
    decoder = ardupilotmega.MAVLink(None)
    lists = []
    counts = []
    offset = 0
    while offset < len(data):
        start = offset + 8  # Each telemetry frame follows its eight-byte timestamp.
        assert data[start] == 0xfd, start
        size = 12 + data[start + 1] + (13 if data[start + 2] & 1 else 0)
        offset = start + size
        frame = data[start:offset]
        assert len(frame) == size
        msg = decoder.decode(bytearray(frame))
        if getattr(msg, "mission_type", None) != 2:
            continue
        kind = msg.get_type()
        if kind not in ("MISSION_COUNT", "MISSION_ITEM_INT"):
            continue
        assert (msg.get_srcSystem(), msg.get_srcComponent()) == (1, 1)
        assert (msg.target_system, msg.target_component) == (255, 0)
        if kind == "MISSION_COUNT":
            counts.append(msg.count)
            lists.append([])
        else:
            assert lists and msg.seq == len(lists[-1])
            lists[-1].append(tuple(getattr(msg, field) for field in FIELDS))
    assert counts == [len(items) for items in lists]
    return lists


def verify_stock_plan_reads():
    folder = ROOT / "gui-original-copter-plan-download"
    release_messages = runpy.run_path(str(folder / "verify.py"))["release_messages"]
    for capture, digest in [
        (folder, "88e5942c7e7f534555f42c5c2258b9d025d3d450662017dc9cc504eaaa97faab"),
        (ROOT / "gui-original-copter-plan-upload-readback",
         "dcd14155b32e6010e5b550abc4b80f6fb6f46bccc0755cb841bb800215a68fb3"),
    ]:
        recording = checked("vehicle.tlog.gz", digest, base=capture)
        messages = [msg for _, msg in release_messages(gzip.decompress(recording))]
        requests = [m for m in messages if m.get_type() == "MISSION_REQUEST_LIST"]
        assert [(m.get_srcSystem(), m.get_srcComponent(), m.target_system, m.target_component, m.mission_type)
                for m in requests] == [(255, 190, 1, 1, 0)], capture
        replies = [m for m in messages if (m.get_srcSystem(), m.get_srcComponent()) == (1, 1)
                   and m.get_type() in ("MISSION_COUNT", "MISSION_ITEM_INT")]
        assert [m.get_type() for m in replies] == ["MISSION_COUNT", "MISSION_ITEM_INT", "MISSION_ITEM_INT"]
        assert all((m.target_system, m.target_component, m.mission_type) == (255, 190, 0) for m in replies)
        assert replies[0].count == 2 and [m.seq for m in replies[1:]] == [0, 1]


def verify_stock_inventory():
    shared = runpy.run_path(str(ROOT / "gui-original-copter-plan-download/verify.py"))
    records = shared["SHARED"]["records"]
    captures = sorted(ROOT.glob("gui-original*/**/*.tlog.gz"))
    assert len(captures) == 43 and len({p.relative_to(ROOT).parts[0] for p in captures}) == 31
    transfer_names = ("MISSION_REQUEST_PARTIAL_LIST", "MISSION_WRITE_PARTIAL_LIST", "MISSION_REQUEST_LIST",
                      "MISSION_COUNT", "MISSION_REQUEST", "MISSION_REQUEST_INT", "MISSION_ITEM", "MISSION_ITEM_INT")
    transfer_ids = {getattr(ardupilotmega, "MAVLINK_MSG_ID_" + name) for name in transfer_names}
    legacy_ids = {ardupilotmega.MAVLINK_MSG_ID_RALLY_POINT, ardupilotmega.MAVLINK_MSG_ID_RALLY_FETCH_POINT}
    transfers = set()
    total_frames = 0
    for capture in captures:
        for _, _, _, kind, _ in records(gzip.decompress(capture.read_bytes())):
            total_frames += 1
            assert kind not in legacy_ids, capture
            if kind in transfer_ids:
                transfers.add(capture.relative_to(ROOT).as_posix())
    assert transfers == {"gui-original-copter-plan-download/vehicle.tlog.gz",
                         "gui-original-copter-plan-upload-readback/vehicle.tlog.gz"}, transfers
    assert total_frames == 809807
    for name in transfers:
        for _, msg in shared["release_messages"](gzip.decompress((ROOT / name).read_bytes())):
            if msg.get_msgId() in transfer_ids:
                assert msg.mission_type == 0, (name, msg)
    verify_stock_plan_reads()
    print(f"{len(captures)} stock GUI telemetry files, {total_frames} decoded frames. "
          "Only the two ordinary PLAN recordings contain list requests, counts or items. "
          "No legacy rally point requests or replies.")


def verify_restart_storage():
    firmware = ROOT / "ardupilot-source/ardupilot-master/libraries"
    layout = (firmware / "StorageManager/StorageManager.cpp").read_text()
    # The first StorageRally entry is for non-Copter builds.
    copter_branch = layout.split("#if !APM_BUILD_COPTER_OR_HELI", 1)[1].split("#else", 1)[1]
    regions = [(int(start), int(length)) for start, length in
               re.findall(r"\{\s*StorageRally,\s*(\d+),\s*(\d+)\s*\}", copter_branch)]
    assert regions == [(3958, 90), (5376, 300), (9472, 300)]
    config = (firmware / "StorageManager/StorageManager.h").read_text()
    assert "#elif HAL_STORAGE_SIZE >= 16384\n#define STORAGE_NUM_AREAS 15" in config
    assert "ASSERT_STORAGE_SIZE(RallyLocation, 15)" in (firmware / "AP_Rally/AP_Rally.cpp").read_text()
    snapshots = [
        ("fence-mission-reboot/eeprom-before.bin", "bd3c86405bd3377425bd88e7f1e2171b4e615e03beca503766f5f528db4faa4b"),
        ("fence-mission-reboot/eeprom.bin", "e18033c71bda6182c78c30d85000dbb840dc63186b12cbf6a696ce575897ff7e"),
        ("fence-mission-reboot-stable/eeprom-before.bin", "ad7578018a907ce4ff8a898cc106efb686d2084f26eda8bbcf62133ff0b4613b"),
        ("fence-mission-reboot-stable/eeprom.bin", "d9db020a79cf684c21898a6941b1fb587e28229a5703314fe894ce3d471c9fde"),
    ]
    for path, digest in snapshots:
        data = checked(path, digest)
        assert len(data) == 16384
        assert all(data[start:start + size] == bytes(size) for start, size in regions), path
        assert any(data[1536:3958]) and any(data[4048:4096]), path  # Mission and fence each held data.


def verify():
    verify_restart_storage()
    library_log = checked("mission-types-probe/library-list.log",
                          "ee8aee1d93de42edf37700454f323961a3556ea43e968b71eb779e3e2e84566e").decode()
    assert "Init ArduCopter V4.7.2 (fb773567)" in library_log
    assert [line for line in library_log.splitlines() if line.startswith("TYPE_COUNT=")] == [
        "TYPE_COUNT=MISSION:0", "TYPE_COUNT=FENCE:0", "TYPE_COUNT=RALLY:0",
    ]
    verify_stock_plan_reads()
    transcripts = [
        ("custom-gcs-fence-rally-run1-fence-total-expectation-was-4",
         "75e68cbe2169ad01a50eab559ad2ed9c99aa72b2530284498e5ec76018bdd2db",
         "FAIL vehicle reports FENCE_TOTAL 4 and RALLY_TOTAL 2   [(6.0, 2.0)]"),
        ("custom-gcs-fence-rally",
         "a7013229ddaf887f4cc9909bf874593d31de706cebba39f32c83836f567646fa",
         "OK   vehicle reports FENCE_TOTAL 6 (4 vertices + return and closing point) and RALLY_TOTAL 2   [(6.0, 2.0)]"),
    ]
    for folder, digest, totals_line in transcripts:
        lines = checked(folder + "/fence-rally-run.txt", digest).decode().splitlines()
        assert lines[0] == "== lists"
        list_checks = lines[1:lines.index("== fence breach in flight")]
        rally_checks = [line for line in list_checks if "rally" in line.lower()]
        assert rally_checks == [
            "OK   rally points uploaded (ack 0)",
            "OK   rally points download back equal (2 points)   [[]]",
            totals_line,
            "OK   rally clear accepted and list empty",
            "OK   rally points re-uploaded",
        ], folder
        assert list_checks[-1] == rally_checks[-1]

    data = checked("custom-gcs-fault/fence-rally-bad.tlog",
                   "23f36022502dc92d4f8c854d6d86251d44eda3f46f2ea34800583a2db23f8279")
    lists = readback_lists(data)
    baseline = [(0, 3, 5100, 0, 0, 0, 0, 0, 0, -353628568, 1491655274, 20, 2),
                (1, 3, 5100, 0, 0, 0, 0, 0, 0, -353635574, 1491649326, 25, 2)]
    assert lists == [baseline] * 4 + [baseline[:1]] * 2
    log = checked("custom-gcs-fault/fence-rally-bad-mission-protocol.log",
                  "7bc44ec2cfdfac7db9a13364e6f1776c1a8c7c597ce4638b50d1f647a058984d").decode()
    initial_uploads = log.split("--- prototype check:", 1)[0]
    calls = [literal_eval(args) for args in re.findall(r"TX mission_item_int_send(\([^\n]+\))", initial_uploads)]
    rally_calls = [args for args in calls if args[-1] == 2]
    assert all(args[:2] == (1, 0) for args in rally_calls)
    assert [args[2:] for args in rally_calls] == lists[0]

    checks = json.loads(checked("archive-fence-rally-rejection/results.json",
                                "44c20a7216d82c04cbb8c77a5033142a55c17129305b59d4bb2a4756a5eaa05e"))["checks"]
    before, after = (checks["rally_baseline"], checks["rally_rejection"])
    assert (before["upload"]["ack"], after["upload"]["ack"]) == (0, 2)
    old, new = before["readback"], after["readback"]
    assert [r["seq"] for r in old] == [r["seq"] for r in new] == [0, 1]
    assert all(set(r) == {"seq", "command", "lat", "lon", "alt", "param1"} for r in old + new)
    differences = [{k for k in a if a[k] != b[k]} for a, b in zip(old, new)]
    assert differences == [{"lat"}, set()]
    assert new[0]["lat"] - old[0]["lat"] == 5000

    for folder, digest in [
        ("fence-mission-reboot", "38006c537236464b9c9d990eadf4e6b79866abcf820e19c4193aa6b8c5a6fdab"),
        ("fence-mission-reboot-stable", "3b38b366d1ced2289db33e5c55f28dc05269bdb48542ef4a0faa67711307c129"),
    ]:
        data = checked(folder + "/downlink.bin", digest)
        decoder = ardupilotmega.MAVLink(None)
        decoder.robust_parsing = True  # The downlinks interleave boot text with protocol frames.
        messages = decoder.parse_buffer(data)
        assert all(bytes(msg.data).isascii() for msg in messages if msg.get_type() == "BAD_DATA")
        assert messages and not any(getattr(msg, "mission_type", None) == 2 for msg in messages)
    print("Two prototype transcripts each report two matching rally points, an empty list after clear, "
          "and an accepted re-upload. Rally list counts in the telemetry capture: 2, 2, 2, 2, 1, 1. "
          "Thirteen fields checked per returned point. "
          "Separate report: one of twelve field values changed. No rally replies in either fence restart. "
          "Released library reported an empty rally list. Both stock PLAN reads requested mission type 0.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock-inventory", action="store_true",
                        help="scan all compressed gui-original telemetry for mission and rally transfers")
    if parser.parse_args().stock_inventory:
        verify_stock_inventory()
    else:
        verify()
