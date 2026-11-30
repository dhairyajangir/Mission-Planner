"""Verify archived Copter log tail bytes against both released buffer readbacks."""
import base64
import hashlib
import struct
from pathlib import Path


def verify():
    here = Path(__file__).resolve().parent
    root = here.parent
    data = (root / "sitl-evidence/nonempty-log-probe/downloaded.bin").read_bytes()
    dll = root / "mission-planner-portable/MissionPlanner.Utilities.dll"
    log = (here / "run2/stdout.txt").read_text(encoding="utf-16").splitlines()
    assert f"INPUT {hashlib.sha256(data).hexdigest()} length={len(data)}" in log
    assert "UTILITIES " + hashlib.sha256(dll.read_bytes()).hexdigest() in log
    assert "COUNT 140848" in log
    assert "TOKENS formatted=0x0600032D decoded=0x0600032C" in log
    fmt = next(i for i in range(10000) if data[i:i+9] == b"\xa3\x95\x80\x71\x23MAG\0")
    assert data[fmt+9:fmt+25].rstrip(b"\0") == b"QBhhhhhhhhhBI"
    assert data[fmt+25:fmt+89].rstrip(b"\0").split(b",")[-1] == b"S"
    complete, partial = data[-66:-31], data[-31:]
    assert len(data) - len(partial) == 5660641
    assert complete.startswith(b"\xa3\x95\x71") and partial.startswith(b"\xa3\x95\x71")
    expected_complete = struct.unpack("<QB9hBI", complete[3:])
    partial_fields = struct.unpack("<QB9hB", partial[3:])
    for index, observed in ((140846, expected_complete), (140847, (*partial_fields, 0))):
        for mode, separator in (("formatted", ", "), ("decoded", "|")):
            prefix = f"{mode} {index} "
            encoded = next(line[len(prefix):] for line in log if line.startswith(prefix))
            fields = base64.b64decode(encoded).decode().strip().split(separator)
            assert fields[0] == "MAG" and tuple(map(int, fields[1:])) == observed
    first = (here / "run1/stdout.txt").read_text(encoding="utf-16")
    assert "formatted 140846 " in first and "decoded 140846 " not in first


if __name__ == "__main__":
    verify()
    print("PASS Copter final MAG raw bytes and released buffer readbacks")
