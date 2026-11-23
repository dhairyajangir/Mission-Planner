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


def check_lookup_diagnostics(mav):
    results = {}
    for case, request_count, ack_results, warning_count in [
        ("string_invalid", 0, [], 0),
        ("string_verified", 3, [mav.MAV_RESULT_ACCEPTED], 0),
        ("invalid", 3, [mav.MAV_RESULT_FAILED], 3),
    ]:
        folder = DATA / ("flight-mode-" + case)
        manifest = json.loads((folder / "relay-result.json").read_text())
        assert manifest["case"] == "mode_" + case and not manifest["errors"]
        streams = {}
        for direction in ("to_sitl", "to_client"):
            forwarded = (folder / f"{direction}_output.bin").read_bytes()
            assert forwarded == (folder / f"{direction}_input.bin").read_bytes()
            digest = sha256(forwarded).hexdigest()
            for side in ("input", "output"):
                assert digest == manifest["capture_sha256"][f"{direction}_{side}.bin"]
            parser = mav.MAVLink(None)
            parser.robust_parsing = True
            streams[direction] = parser.parse_buffer(forwarded)
        requests = [m for m in streams["to_sitl"] if m.get_type() == "SET_MODE" or
                    (m.get_type() == "COMMAND_LONG" and m.command == mav.MAV_CMD_DO_SET_MODE)]
        assert len(requests) == request_count
        vehicle = [m for m in streams["to_client"] if (m.get_srcSystem(), m.get_srcComponent()) == (1, 1)]
        assert [m.result for m in vehicle if m.get_type() == "COMMAND_ACK"
                and m.command == mav.MAV_CMD_DO_SET_MODE] == ack_results
        warnings = [m for m in vehicle if m.get_type() == "STATUSTEXT" and m.text.startswith("No such mode ")]
        assert len(warnings) == warning_count and all(m.severity == mav.MAV_SEVERITY_WARNING for m in warnings)
        log_file = folder / "probe.log"
        encoding = "utf-16" if log_file.read_bytes().startswith(b"\xff\xfe") else "utf-8-sig"
        log = log_file.read_text(encoding=encoding)
        if case == "invalid":
            after_return = log.split("INVALID_MODE_CALL_RETURNED", 1)[1].split("FINAL_MODE=0 ARMED=False HEARTBEATS=9")[0]
            assert len({m.text for m in warnings}) == 1
            warning = re.escape(warnings[0].text)
            assert len(re.findall(r"MAVLinkInterface .*? 4 " + warning + r"$", after_return, re.M)) == 3
            assert len(re.findall(r"CurrentState .*?messageHigh " + warning + r"$", after_return, re.M)) == 1
        else:
            metadata = folder / "ArduCopter.apm.pdef.xml"
            assert sha256(metadata.read_bytes()).hexdigest() == "546fd71183653babc06ec0e99f9e085345f07e1f908df22528110e299ed120c6"
            assert "PDEF_LOADED=True XML_MATCH=True VALUES_NONEMPTY=True VALUES_MATCH=True" in log
            assert log.count("ERROR MissionPlanner.MAVLinkInterface (null) - No Mode Changed ") == 1
            local_error = log.index("No Mode Changed ")
            assert local_error < log.index("INVALID_STRING_RETURNED")
            if case == "string_verified":
                selected = log.index("setMode gUiDeD (4)")
                valid_return = log.index("\nVALID_STRING_RETURNED\n")
                assert log.index("INVALID_STRING_RETURNED") < selected < valid_return < log.index("FINAL_MODE=4 ARMED=False")
            else:
                assert "FINAL_MODE=0 ARMED=False HEARTBEATS=10" in log
        beats = [m for m in vehicle if m.get_type() == "HEARTBEAT" and m.type == mav.MAV_TYPE_QUADROTOR]
        assert beats and all(not m.base_mode & mav.MAV_MODE_FLAG_SAFETY_ARMED for m in beats)
        if case == "string_verified":
            assert beats[0].custom_mode == 0 and beats[-1].custom_mode == 4
        else:
            assert all(m.custom_mode == 0 for m in beats)
        results[case] = {"mode_requests": len(requests), "vehicle_mode_warnings": len(warnings)}
    return results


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
            "calls_with_confirmed_change": changed, "confirmed_changes_without_mode_ack": without_ack,
            "lookup_diagnostics": check_lookup_diagnostics(mav)}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
