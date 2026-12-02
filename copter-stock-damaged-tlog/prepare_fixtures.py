"""Derive both playback files from the archived and verified simulator capture."""
import gzip
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parent / "copter-rally-restart-readback/stock-plan/vehicle.tlog.gz"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fixtures():
    compressed = ARCHIVE.read_bytes()
    control = gzip.decompress(compressed)
    magic, length = control[8:10]
    assert magic == 254
    crc_offset = 8 + length + 8 - 1
    damaged = bytearray(control)
    damaged[crc_offset] ^= 1
    return compressed, control, bytes(damaged), crc_offset


if __name__ == "__main__":
    _, control, damaged, _ = fixtures()
    for name, data in (("control", control), ("damaged", damaged)):
        with (HERE / (name + ".tlog")).open("xb") as handle:
            handle.write(data)
