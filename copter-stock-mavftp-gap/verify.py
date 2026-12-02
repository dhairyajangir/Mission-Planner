"""Verify the isolated stock parameter retry and reconstructed MAVFTP payload."""
import gzip
import hashlib
import json
from pathlib import Path
import runpy
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FTP = struct.Struct("<HBBBBBBI")
FILES = {
    "recovered-grid.png": "0ffffcb02e7e202614e509341d98a317f3f6aeb1b078d5cba63add5fab9c72f0",
    "vehicle-1.tlog.gz": "3ee2c77c826f2987464c9e71ef71dceb41460cdd582802c1267d828f62c00224",
    "from-simulator.bin": "235eb9979c69bb000c931aab3c946ac14df8be70cff0bece999352497eb2c42b",
    "to-stock.bin": "86c12863c6f1febbd1425ee6fdf62a1b2750af7dac819bfb0abc2c17f7e2d603",
    "from-stock.bin": "4fc9f6d75075c790fd2e39710db06b83d0131130189aefffc62a72edd56e7da2",
    "dropped.bin": "04adcd82dcd302fdcdc9ad43e6f4f834fac8b5d7283674ca137a9c22f976ec77",
}


def unpack(message):
    payload = bytes(message.payload)
    sequence, session, op, size, req, complete, pad, offset = FTP.unpack_from(payload)
    assert message.get_msgId() == 110 and session == pad == 0
    return sequence, op, size, req, complete, offset, payload[12:12 + size]


def verify():
    sys.path.insert(0, str(ROOT / "sitl-evidence/python"))
    from pymavlink.dialects.v20 import ardupilotmega as mavlink
    from pymavlink.mavftp import MAVFTP

    for name, expected in FILES.items():
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == expected
    source = (HERE / "from-simulator.bin").read_bytes()
    destination = (HERE / "to-stock.bin").read_bytes()
    dropped = (HERE / "dropped.bin").read_bytes()
    assert len(source) == 244848 and len(destination) == 244711
    assert source.count(dropped) == 1 and source.replace(dropped, b"", 1) == destination
    original = mavlink.MAVLink(None).decode(bytearray(dropped))
    assert (original.get_srcSystem(), original.get_srcComponent(), original.target_system) == (1, 1, 255)
    dropped_header = unpack(original)
    assert dropped_header[:6] == (23, 128, 110, 15, 0, 2200)
    events = [json.loads(line) for line in (HERE / "relay-events.jsonl").read_text().splitlines()]
    assert [e["event"] for e in events] == ["listening", "accepted", "withheld-one-burst-reply", "disconnected"]
    assert events[0]["interfaces"] == ["lo"] and events[1]["peer"] == "127.0.0.1"
    assert (events[2]["offset"], events[2]["length"], events[2]["sha256"]) == (2200, 110, FILES["dropped.bin"])

    parser = mavlink.MAVLink(None)
    outbound = parser.parse_buffer((HERE / "from-stock.bin").read_bytes())
    assert outbound and parser.buf_len() == 0
    requests = [unpack(msg) for msg in outbound if msg.get_type() == "FILE_TRANSFER_PROTOCOL"]
    assert [(seq, op, off) for seq, op, _, _, _, off, _ in requests] == [
        (0, 2, 0), (1, 4, 0), (2, 15, 0), (149, 5, 2200), (150, 5, 2200), (152, 5, 4294967295),
    ]
    assert requests[1][-1] == b"@PARAM/param.pck?withdefaults=1"
    assert not any(msg.get_type() in {"PARAM_REQUEST_LIST", "PARAM_SET", "PARAM_EXT_SET"} for msg in outbound)

    decoder = ROOT / "copter-rally-restart-readback"
    sys.path.insert(0, str(decoder))
    try:
        read_tlog = runpy.run_path(str(decoder / "verify_plan.py"))["tlog_records"]
    finally:
        sys.path.pop(0)
    data = gzip.decompress((HERE / "vehicle-1.tlog.gz").read_bytes())
    messages = [msg for _, msg in read_tlog(data, mavlink)]
    assert len(messages) == 7980
    heartbeats = [m for m in messages if m.get_type() == "HEARTBEAT" and m.get_srcSystem() == 1]
    assert len(heartbeats) == 99 and all(not h.base_mode & 128 for h in heartbeats)
    replies = [unpack(m) for m in messages if m.get_type() == "FILE_TRANSFER_PROTOCOL" and m.get_srcSystem() == 1]
    burst = [r for r in replies if (r[1], r[3]) == (128, 15)]
    repair = [r for r in replies if (r[1], r[3]) == (128, 5)]
    assert len(burst) == 145 and all(r[5] != 2200 for r in burst)
    assert [(r[0], r[2], r[5]) for r in repair] == [(150, 110, 2200), (151, 110, 2200)]
    assert all(r[-1] == dropped_header[-1] for r in repair)
    assert [r for r in replies if r[1] == 129] == [
        (149, 129, 1, 15, 1, 15972, b"\x06"), (153, 129, 1, 5, 0, 0, b"\x0a"),
    ]
    packed = bytearray()
    for _, _, size, _, _, offset, chunk in sorted([*burst, repair[0]], key=lambda r: r[5]):
        assert offset == len(packed) and size == len(chunk)
        packed.extend(chunk)
    assert len(packed) == 15972
    assert hashlib.sha256(packed).hexdigest() == "9b3aaa27f4db4ddbd37316d0f912858cc1a9eb482f908fe9f4736c5bb92ee813"
    decoded = MAVFTP.ftp_param_decode(bytes(packed))
    assert len(decoded.params) == len(decoded.defaults) == 1431
    assert {row[0] for row in decoded.params} == {row[0] for row in decoded.defaults}

    release = (HERE / "release.log").read_text(encoding="utf-8", errors="replace")
    markers = ("Missing Part 2200", "Done 0 2310", "Missing Part 4294967295")
    positions = [release.index(marker) for marker in markers]
    assert positions == sorted(positions)
    archive = json.loads((HERE / "archive-comparison.json").read_text())
    assert archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    assert archive["matching"] == archive["release_files"] == 1317
    assert archive["changed"] == archive["missing"] == []


if __name__ == "__main__":
    verify()
    print("PASS stock Copter MAVFTP one-block recovery and full decoded parameter file")
