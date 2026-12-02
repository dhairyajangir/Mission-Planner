"""Verify the interrupted stock download capture without opening a network socket."""
from datetime import datetime
import gzip
import hashlib
import json
from pathlib import Path
import re
import struct
import sys

HERE = Path(__file__).resolve().parent
CAPTURES = {
    "download-list.png": "01059b07f84d1c8f6c91c5d13a73bfc2d9a32768f13a4ffec42b8c3f08275edd",
    "before-interruption.png": "def45b631ddede374472d45879ae08241025ec3ebdb0f88eb0297e4add1c2936",
    "start-and-interrupt.png": "be677f48d0e6c09361ca42abe0b691d0730c42a35c37aac3d588ae6e6c3f44bd",
    "settled.png": "1b4d0c5caf628819368e8f36a5751f52d04d98292136c20eeaec5562ef1293e8",
    "vehicle.tlog.gz": "ca42565b451ccd89bd1b40909a3c66f7cd4052d0737c2be73022c036a21fe715",
}


def read_tlog(mavlink):
    compressed = (HERE / "vehicle.tlog.gz").read_bytes()
    data = gzip.decompress(compressed)
    decoder = mavlink.MAVLink(None)
    records = []
    offset = 0
    while offset < len(data):
        stamp = struct.unpack_from(">Q", data, offset)[0]
        start = offset + 8
        version, payload, flags = data[start:start + 3]
        frame_overhead = {254: 8, 253: 12 + (13 if flags & 1 else 0)}
        end = start + frame_overhead[version] + payload
        if end > len(data):
            assert end - offset == 117
            assert data[offset:] == bytes.fromhex("0006619eb52f1824fd610000aa01017800009a290f00")
            break
        records.append((stamp, decoder.decode(bytearray(data[start:end]))))
        offset = end
    assert len(records) == 15528 and offset < len(data)
    return records


def verify(root):
    evidence = root / "sitl-evidence"
    sys.path.insert(0, str(evidence / "python"))
    from pymavlink.dialects.v20 import ardupilotmega

    for name, digest in CAPTURES.items():
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == digest
    sample = (evidence / "nonempty-log-probe/downloaded.bin").read_bytes()
    digest = hashlib.sha256(sample).hexdigest()
    assert len(sample) == 5660672 and digest == "80f2d22edb979b0e9fc219da3c2dbc3a0ff4b86a7d8611728276bc5732041d6d"
    observation = (HERE / "observation.log").read_text()
    assert f"{digest}  /sim/logs/00000001.BIN" in observation
    assert "a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a  MissionPlanner.exe" in observation
    archive = json.loads((HERE / "archive-comparison.json").read_text())
    assert archive["matching"] == archive["release_files"] == 1317
    assert archive["changed"] == archive["missing"] == []
    release = (HERE / "release.log").read_text(encoding="utf-8", errors="replace")
    markers = ("GetLogEntry 0-65535", "LogDownloadMavLink - GetLog 1", "GetLog Retry 3", "GetLog Retry 2", "GetLog Retry 1")
    indices = [release.index(marker) for marker in markers]
    assert indices == sorted(indices)

    records = read_tlog(ardupilotmega)
    heartbeats = [msg for _, msg in records if msg.get_type() == "HEARTBEAT" and msg.get_srcSystem() == 1]
    assert len(heartbeats) == 47 and all(not msg.base_mode & 128 for msg in heartbeats)
    logs = [(stamp, msg) for stamp, msg in records if msg.get_type().startswith("LOG_")]
    assert [msg.get_type() for _, msg in logs[:3]] == ["LOG_REQUEST_LIST", "LOG_ENTRY", "LOG_REQUEST_DATA"]
    entry = logs[1][1]
    assert (entry.id, entry.num_logs, entry.size) == (1, 1, len(sample))
    begin, request = logs[2]
    assert (request.get_srcSystem(), request.target_system, request.id, request.ofs) == (255, 1, 1, 0)
    times = re.findall(r"(?m)^(\S+Z): (?:starting download|stopping the fixture Copter)", observation)
    click, stop = (int(datetime.fromisoformat(utc.replace("Z", "+00:00")).timestamp() * 1_000_000) for utc in times)
    assert click <= begin < stop
    parts = logs[3:]
    assert len(parts) == 11041 and parts[0][0] < stop < parts[-1][0]
    next_offset = 0
    for _, part in parts:
        assert part.get_type() == "LOG_DATA" and part.get_srcSystem() == 1
        assert part.id == 1 and part.ofs == next_offset and part.count == 90
        next_offset += part.count
        assert bytes(part.data[:part.count]) == sample[part.ofs:next_offset]
    assert next_offset == 993690 < len(sample)


if __name__ == "__main__":
    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent)
    print("PASS stock Copter log-download interruption capture and partial wire readback")
