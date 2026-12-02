"""Verify stock clicks, archived replies and the isolated simulator boundary."""
import gzip
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "sitl-evidence/python"))
from pymavlink.dialects.v20 import ardupilotmega as mav

PROMPTS = ("level", "left", "right", "nose-down", "nose-up", "back")
FIXTURES = ("accepted", "1", "2", "3", "4", "5", "6", "success")
CALIBRATION = {mav.MAV_CMD_PREFLIGHT_CALIBRATION, mav.MAV_CMD_ACCELCAL_VEHICLE_POS}


def read(name):
    return (HERE / name).read_bytes()


def parse(data, *, robust=False):
    decoder = mav.MAVLink(None)
    decoder.robust_parsing = robust
    messages = decoder.parse_buffer(data)
    assert messages and decoder.buf_len() == 0
    return messages


def verify():
    stock = parse(read("from-stock.bin"))
    requests = [m for m in stock if m.get_type() == "COMMAND_LONG" and m.command in CALIBRATION]
    assert [m.command for m in requests] == [mav.MAV_CMD_PREFLIGHT_CALIBRATION] + [mav.MAV_CMD_ACCELCAL_VEHICLE_POS] * 6
    start, *confirmations = requests
    assert [getattr(start, f"param{i}") for i in range(1, 8)] == [0, 0, 0, 0, 1, 0, 0]
    assert (start.target_system, start.target_component) == (1, 1)
    assert [m.param1 for m in confirmations] == list(range(1, 7))
    assert all((m.target_system, m.target_component) == (0, 0) for m in confirmations)
    assert all((m.get_srcSystem(), m.get_srcComponent()) == (255, 190) for m in requests)
    assert b"".join(m.get_msgbuf() for m in stock if m not in requests) == read("to-simulator.bin")
    assert not any(m.get_type() == "PARAM_SET" for m in stock)

    raw = read("from-simulator.bin")
    forwarded = read("to-stock.bin")
    tlog = gzip.decompress(read("vehicle-1.tlog.gz"))
    fixture = [read(f"reply-{name}.bin") for name in FIXTURES]
    reconstructed = forwarded
    term = 0
    for frame in fixture:
        assert reconstructed.count(frame) == 1
        index = reconstructed.index(frame, term)
        reconstructed = reconstructed[:index] + reconstructed[index + len(frame):]
        term = index
        assert tlog.count(frame) == 1
    assert reconstructed == raw
    replies = parse(b"".join(fixture))
    assert all((m.get_srcSystem(), m.get_srcComponent()) == (1, 1) for m in replies)
    assert (replies[0].get_type(), replies[0].command, replies[0].result) == (
        "COMMAND_ACK", mav.MAV_CMD_PREFLIGHT_CALIBRATION, mav.MAV_RESULT_ACCEPTED)
    assert [(m.get_type(), m.command, m.param1) for m in replies[1:-1]] == [
        ("COMMAND_LONG", mav.MAV_CMD_ACCELCAL_VEHICLE_POS, i) for i in range(1, 7)]
    assert (replies[-1].get_type(), replies[-1].text) == ("STATUSTEXT", "Calibration successful")
    origin = HERE.parent / "sitl-evidence/command-ack-calibration_full/to_client_output.bin"
    archive = origin.read_bytes()
    assert hashlib.sha256(archive).hexdigest() == "a5fea0976271fc2bdb2125b2b8d999169e6844f421628620fed2298614e09760"
    positions = [archive.index(frame) for frame in fixture]
    assert positions == sorted(positions)

    events = [json.loads(line) for line in read("relay-events.jsonl").splitlines()]
    assert events[0]["interfaces"] == ["lo"] and events[1]["peer"] == "127.0.0.1"
    assert events[2]["event"] == "start-withheld"
    assert [e["name"] for e in events if e["event"] == "reply-replayed"] == list(FIXTURES)
    acks = [e["position"] for e in events if e["event"] == "confirmation-withheld"]
    assert acks == list(range(1, 7))
    assert events[-1]["event"] == "disconnected" and events[-1]["next_position"] == 7
    expected = ["accel-idle", *(f"prompt-{name}" for name in PROMPTS), "success", "done-click"]
    hashes = json.loads(read("screen-sha256.json"))
    assert set(hashes) == {name + ".png" for name in expected}
    for name, expected_hash in hashes.items():
        assert hashlib.sha256(read(name)).hexdigest() == expected_hash
    assert read("action-11").strip() == b"500 232 done-click"
    assert read("action-12").strip() == b"1144 120 disconnect"
    archive = json.loads(read("archive-comparison.json"))
    assert archive["release_files"] == archive["matching"] == 1317
    assert not archive["missing"] and not archive["changed"]
    hearts = [m for m in parse(raw, robust=True) if m.get_type() == "HEARTBEAT"
              and (m.get_srcSystem(), m.get_srcComponent()) == (1, 1)]
    assert hearts and all(not (m.base_mode & mav.MAV_MODE_FLAG_SAFETY_ARMED) for m in hearts)
    print(f"PASS six stock confirmations, eight exact archived frames, {len(hearts)} disarmed heartbeats")


if __name__ == "__main__":
    verify()
