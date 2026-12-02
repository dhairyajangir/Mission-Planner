"""Reconstruct both stock downloads and compare every exported grid and cache entry."""
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
import runpy
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FILES = {
    "vehicle-1.tlog.gz": "6a0076b4222084b74cfaba89f45ed033ace4b8975de03add2560171f9f791ca1",
    "before.param": "ffa15a728e8a7bcdc1e30e5e2d2311cf0dd0f01cb0080c917af7d2be19916018",
    "before-cache.json": "7546575e213e2cb9972237ce0c78fe96caf9fafd709333da38a4ff22bca704f5",
    "vehicle-2.tlog.gz": "a1756e9d57f62bbe1a32725899040bf67056bf6a959c4bfd791824824f774bb0",
    "after.param": "355c5069ac525c78dc39da03849db402f0a63141681739a3973df136338c678f",
    "after-cache.json": "f70ade6006030b96ede686450de410ab1cd41eb1e68fedd2faedc5239a92c9ae",
    "before-saved.png": "d65bdf27334c6195b557a213f577247687ee03ffe31de287bbe2351dc3a6ef6f",
    "after-saved.png": "703322465992f47fa030dc99afd001f0ccc191e7be58babf3358631f23beee4b",
}
FTP = struct.Struct("<HBBBBBBI")


def rounded(value):
    if value == 0:
        return value
    scale = 10 ** (math.floor(math.log10(abs(value))) + 1)
    return scale * round(value / scale, 7)


def same(value, expected):
    return math.isclose(value, expected, rel_tol=1e-15)


def compare(label, index, codec, read_tlog, decode_ftp):
    data = gzip.decompress((HERE / f"vehicle-{index}.tlog.gz").read_bytes())
    records = list(read_tlog(data, codec))
    assert len(records) == (10304 if index == 1 else 13156)
    assert not any(m.get_type() in {"PARAM_SET", "PARAM_EXT_SET"} for _, m in records)
    heartbeats = [m for _, m in records if m.get_type() == "HEARTBEAT" and m.get_srcSystem() == 1]
    assert len(heartbeats) == (134 if index == 1 else 173)
    assert all(not m.base_mode & 128 for m in heartbeats)
    start_times = [m.time_boot_ms for _, m in records if m.get_type() == "GLOBAL_POSITION_INT" and m.get_srcSystem() == 1]
    assert start_times

    packed = bytearray()
    requests, terminal = [], []
    for stamp, msg in records:
        if msg.get_type() != "FILE_TRANSFER_PROTOCOL":
            continue
        payload = bytes(msg.payload)
        _, session, op, length, req, complete, pad, offset = FTP.unpack_from(payload)
        assert session == pad == 0
        if msg.get_srcSystem() == 255:
            requests.append((op, offset))
            if op == 4:
                assert payload[12:12 + length] == b"@PARAM/param.pck?withdefaults=1"
        elif (op, req) == (128, 15):
            assert not complete and len(packed) == offset
            packed.extend(payload[12:12 + length])
        elif (op, req) == (129, 15):
            assert complete == length == 1 and offset == len(packed) and payload[12] == 6
            terminal.append(stamp)
    eof, = terminal
    assert requests == [(2, 0), (4, 0), (15, 0)] and len(packed) == 16010
    assert struct.unpack_from("<HHH", packed) == (0x671C, 1431, 1431)
    decoded = decode_ftp(bytes(packed))
    values = {n.decode(): (v, t) for n, v, t in decoded.params}
    defaults = {n.decode(): v for n, v, _ in decoded.defaults}
    with (HERE / f"{label}.param").open(newline="") as handle:
        rows = list(csv.reader(handle))
    grid = {name: float(value) for name, value in rows}
    entries = json.loads((HERE / f"{label}-cache.json").read_text())
    cache = {row["Name"]: row for row in entries}
    assert len(cache) == len(entries) == len(grid) == len(rows) == len(values) == 1431
    assert grid.keys() == cache.keys() == values.keys() == defaults.keys()

    updates = {}
    for stamp, msg in records:
        if stamp > eof and msg.get_type() == "PARAM_VALUE" and msg.get_srcSystem() == 1 and msg.param_index == 65535:
            updates.setdefault(msg.param_id, []).append(msg.param_value)
    different_grid = {k: grid[k] for k, (v, t) in values.items() if grid[k] != (float(format(v, ".7g")) if t == 4 else v)}
    assert different_grid == ({} if index == 1 else {"STAT_RUNTIME": 251})
    assert all(value in updates[name] for name, value in different_grid.items())
    different_cache = {k: row["Value"] for k, row in cache.items()
                       if not same(row["Value"], rounded(values[k][0]) if values[k][1] == 4 else values[k][0])}
    expected_cache = {"BARO1_GND_PRESS": 101325.1, "BARO2_GND_PRESS": 101326.2, "STAT_RUNTIME": 189}
    if index == 2:
        expected_cache = {"STAT_RUNTIME": 344}
    assert different_cache.keys() == expected_cache.keys()
    for name, value in different_cache.items():
        assert same(value, expected_cache[name])
        assert any(same(value, rounded(wire)) for wire in updates[name])
    assert {k for k, row in cache.items() if row["default_value"] != defaults[k]} == different_cache.keys()
    assert all(cache[k]["default_value"] is None and defaults[k] == 0 for k in different_cache)
    return min(start_times), max(start_times)


def verify():
    sys.path.insert(0, str(ROOT / "sitl-evidence/python"))
    from pymavlink.dialects.v20 import ardupilotmega
    from pymavlink.mavftp import MAVFTP

    decoder = ROOT / "copter-rally-restart-readback"
    sys.path.insert(0, str(decoder))
    try:
        read_tlog = runpy.run_path(str(decoder / "verify_plan.py"))["tlog_records"]
    finally:
        sys.path.pop(0)
    for name, expected in FILES.items():
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == expected
    before = compare("before", 1, ardupilotmega, read_tlog, MAVFTP.ftp_param_decode)
    after = compare("after", 2, ardupilotmega, read_tlog, MAVFTP.ftp_param_decode)
    assert before[1] < after[0]
    observation = (HERE / "observation.log").read_text()
    actions = ("label before-saved", "label disconnect", "label reconnect-port", "click (872,545) label after-saved")
    offsets = [observation.index(action) for action in actions]
    assert offsets == sorted(offsets)
    assert (HERE / "copter.log").read_text().count("Starting sketch 'ArduCopter'") == 1
    archive = json.loads((HERE / "archive-comparison.json").read_text())
    assert archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    assert archive["matching"] == archive["release_files"] == 1317
    assert archive["changed"] == archive["missing"] == []


if __name__ == "__main__":
    verify()
    print("PASS full stock Copter grid export and cache census across reconnect")
