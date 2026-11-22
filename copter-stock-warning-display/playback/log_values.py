"""Read relative altitude from the archived timestamped Copter downlink."""
from pathlib import Path
import hashlib
import sys

ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / "sitl-evidence/copter-fault-batch-b/mf-X/mavlink.tlog"
sys.path.insert(0,str(ROOT / "sitl-evidence/python"))
from pymavlink.dialects.v20 import ardupilotmega as mav


def samples():
    data = FILE.read_bytes()
    assert hashlib.sha256(data).hexdigest() == "e923c068d4dbf2d398aab283d07d872d2789778b1b3d78dc7b56dad45a323575"
    parser = mav.MAVLink(None)
    offset = 0
    values = []
    while offset < len(data):
        start = offset + 8
        stamp = int.from_bytes(data[offset:start], "big")
        version, length = data[start:start+2]
        assert version in (253,254)
        end = start + (12 if version == 253 else 8) + length
        if version == 253 and data[start+2] & 1:
            end += 13
        msg = parser.decode(bytearray(data[start:end]))
        if msg.get_type() == "GLOBAL_POSITION_INT" and (msg.get_srcSystem(), msg.get_srcComponent()) == (1,1):
            values.append((stamp, msg.relative_alt / 1000))
        offset = end
    assert offset == len(data)
    return int.from_bytes(data[:8],"big"), values


def crossings():
    first, values = samples()
    boundaries = [[(at-first)/1e6, before, (after_at-first)/1e6, after]
                  for (at,before),(after_at,after) in zip(values,values[1:]) if (before>10) != (after>10)]
    assert len(values) == 926 and len(boundaries) == 2
    return boundaries


if __name__ == "__main__":
    print(crossings())
