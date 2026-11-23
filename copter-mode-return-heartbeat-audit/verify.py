"""Read client logs and captured vehicle replies from five archived library calls."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "sitl-evidence"
# case, post-return heartbeat modes, all quadrotor heartbeats, mode ACK result
CASES = [
    ("normal", [0, 0, 4], 7, [0]),
    ("drop_cmd", [0, 0, 4], 7, []),
    ("drop_legacy", [0, 0, 4], 7, [0]),
    ("drop_all", [0] * 7, 14, []),
    ("invalid", [0] * 9, 13, [4]),
]


def verify():
    vendor = str(DATA / "python")
    if vendor not in sys.path:
        sys.path.insert(0, vendor)
    from pymavlink.dialects.v20 import ardupilotmega as mav

    changed = without_ack = reads = 0
    for name, expected_reads, expected_count, expected_acks in CASES:
        folder = DATA / ("flight-mode-" + name)
        log = (folder / "probe.log").read_text(encoding="utf-16").splitlines()
        marker = "INVALID_MODE_CALL_RETURNED" if name == "invalid" else "SET_MODE_RETURNED"
        assert log.count(marker) == 1
        returned = log.index(marker)
        assert "INITIAL_MODE=0 ARMED=False" in log[:returned]
        heartbeats = [int(m[1]) for line in log[returned + 1:]
                      if (m := re.fullmatch(r"HEARTBEAT_MODE=(\d+) ARMED=False", line))]
        assert heartbeats == expected_reads
        assert any(line.startswith(f"FINAL_MODE={heartbeats[-1]} ARMED=False") for line in log[returned + 1:])
        reads += len(heartbeats)

        manifest = json.loads((folder / "relay-result.json").read_text())
        assert manifest["closed_by"] == "client" and not manifest["errors"]
        assert manifest["dropped_acks"] == 0 and manifest["buffered_bytes_at_close"] == 0
        captured = (folder / "to_client_output.bin").read_bytes()
        assert captured == (folder / "to_client_input.bin").read_bytes()
        assert sha256(captured).hexdigest() == manifest["capture_sha256"]["to_client_output.bin"]
        parser = mav.MAVLink(None)
        parser.robust_parsing = True
        replies = [m for m in parser.parse_buffer(captured) if (m.get_srcSystem(), m.get_srcComponent()) == (1, 1)]
        modes = []
        acks = []
        other_acks = Counter()
        for i, m in enumerate(replies):
            if m.get_type() == "HEARTBEAT" and m.type == mav.MAV_TYPE_QUADROTOR:
                assert not m.base_mode & mav.MAV_MODE_FLAG_SAFETY_ARMED
                modes.append((i, m.custom_mode))
            elif m.get_type() == "COMMAND_ACK":
                if m.command == mav.MAV_CMD_DO_SET_MODE:
                    acks.append((i, m.result))
                else:
                    other_acks[m.result] += 1
        expected_mode = heartbeats[-1]
        assert len(modes) == expected_count
        assert [v for _, v in modes] == [0] * (expected_count - 1) + [expected_mode]
        assert [result for _, result in acks] == expected_acks
        assert other_acks[mav.MAV_RESULT_ACCEPTED] > 0
        if expected_mode == 4:
            changed += 1
            if acks:
                assert modes[-2][0] < acks[0][0] < modes[-1][0]
            else:
                without_ack += 1
        if name == "invalid":
            assert any(index > acks[0][0] for index, _ in modes)
    return {"archived_calls": len(CASES), "post_return_heartbeats": reads,
            "calls_with_confirmed_change": changed, "confirmed_changes_without_mode_ack": without_ack}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
