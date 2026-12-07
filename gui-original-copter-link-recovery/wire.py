"""Summarize CRC-checked frames from the two GUI sessions and the intervening gap."""
from collections import Counter
import gzip
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def decode(path):
    sys.path.insert(0, str(ROOT / "sitl-evidence/python"))
    from pymavlink.dialects.v20 import ardupilotmega as mav
    parser = mav.MAVLink(None)
    parser.robust_parsing = True
    counts = Counter()
    commands = Counter()
    heartbeats = []
    up_times = []
    system_times = []
    errors = 0
    with gzip.open(path, "rb") as stream:
        while raw := stream.read(65536):
            for m in parser.parse_buffer(raw) or []:
                name = m.get_type()
                if name == "BAD_DATA":
                    errors += 1
                    continue
                counts[name] += 1
                if (m.get_srcSystem(), m.get_srcComponent()) == (1,1):
                    if name == "HEARTBEAT" and m.type == mav.MAV_TYPE_QUADROTOR:
                        heartbeats.append(bool(m.base_mode & mav.MAV_MODE_FLAG_SAFETY_ARMED))
                    if name == "SYSTEM_TIME":
                        system_times.append(m.time_unix_usec)
                    if name == "ATTITUDE":
                        up_times.append(m.time_boot_ms)
                if name in ("COMMAND_INT", "COMMAND_LONG"):
                    commands[int(m.command)] += 1
    return {"vehicle_system_time_us": system_times, "counts": dict(counts), "commands": dict(commands), "vehicle_heartbeats": len(heartbeats),
            "armed_heartbeats": sum(heartbeats), "attitude_first_ms": min(up_times,default=None),
            "attitude_last_ms": max(up_times,default=None), "bad_data": errors}


if __name__ == "__main__":
    import json
    folder = Path(sys.argv[1])
    print(json.dumps({f.name:decode(f) for f in sorted(folder.glob("*.bin.gz"))},indent=2))
