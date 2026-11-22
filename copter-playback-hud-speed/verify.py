"""Correlate three unchanged stock HUD screenshots with CRC-checked archived telemetry."""
import hashlib
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
TLOG = ROOT / "sitl-evidence/copter-fault-batch-b/mf-X/mavlink.tlog"
CAPTURE = ROOT / "copter-stock-warning-display/playback"
sys.path.insert(0, str(ROOT / "sitl-evidence/python"))
from pymavlink.dialects.v20 import ardupilotmega as dialect

# Whole-second HUD clock, rendered tape, AS and GS labels, and original frame SHA-256.
FRAMES = {
    18: ("13:52:22","2","2.5","0.0","87333cd52ef4432a9f4d8dde2b372ec577257897ff2729df84482666fec39c04"),
    19: ("13:52:24","2","2.5","0.0","ea910e797f9eab3ba1f1258f1e59da7d4344f20282ea9055113aba1b06fc2b20"),
    26: ("13:52:38","12","11.7","1.9","707b98010e4a5b4c36094486e7a1de3e0a505a66654cba3494138ba99d77dfb9"),
}


def verify():
    raw = TLOG.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "e923c068d4dbf2d398aab283d07d872d2789778b1b3d78dc7b56dad45a323575"
    parser = dialect.MAVLink(None)
    buckets = defaultdict(list)
    all_rows = []
    offset = 0
    while offset < len(raw):
        start = offset + 8
        stamp = int.from_bytes(raw[offset:start],"big")
        version, length = raw[start:start+2]
        assert version in (253,254)
        end = start + length + (12 if version == 253 else 8)
        if version == 253 and raw[start+2] & 1:
            end += 13
        message = parser.decode(bytearray(raw[start:end]))
        if message.get_type() == "VFR_HUD" and (message.get_srcSystem(),message.get_srcComponent()) == (1,1):
            row = (stamp, message.airspeed, message.groundspeed)
            all_rows.append(row)
            clock = datetime.fromtimestamp(stamp/1e6,timezone.utc).strftime("%H:%M:%S")
            buckets[clock].append(row)
        offset = end
    assert offset == len(raw) and len(all_rows) == 926
    matches = {}
    for number,(clock,tape,air,ground,digest) in FRAMES.items():
        frame = CAPTURE/f"frame-{number}.png"
        assert hashlib.sha256(frame.read_bytes()).hexdigest() == digest
        candidates = buckets[clock]
        assert len(candidates) == 5
        matches[number] = [(stamp,a,g) for stamp,a,g in candidates
                           if f"{a:.1f}" == air and f"{g:.1f}" == ground and f"{a:.0f}" == tape]
        assert matches[number] and all(f"{g:.0f}" != tape for _,a,g in candidates)
    (stamp,air,ground), = matches[26]
    assert (round(air,3),round(ground,3)) == (11.705,1.917)
    zero = [g for _,a,g in all_rows if a == 0]
    assert len(zero) == 196 and round(max(zero),6) == 0.050145
    assert all(f"{g:.0f}" == "0" for g in zero)
    return dict(vfr_hud_records=len(all_rows), matched_frames=len(matches), divergent_tape_mps=12,
                divergent_groundspeed_mps=round(ground,1), zero_airspeed_records=len(zero))


if __name__ == "__main__":
    print(verify())
