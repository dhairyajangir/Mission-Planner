"""Replay two recorded parameter streams through the prototype's read-only info command."""
import contextlib
import gzip
import hashlib
import io
import json
from pathlib import Path
import sys
from unittest.mock import patch


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PROTOTYPE = ROOT / "custom-gcs"
RUN = ROOT / "gui-original-copter-param-loading/handshake"
sys.path.insert(0, str(PROTOTYPE))
sys.path.append(str(ROOT / "sitl-evidence/python"))

from customgcs import __main__ as cli, link
from pymavlink.dialects.v20 import ardupilotmega as dialect


def captured_parameters(name, expected_hash):
    data = (RUN / name).read_bytes()
    assert hashlib.sha256(data).hexdigest() == expected_hash
    messages = dialect.MAVLink(None).parse_buffer(gzip.decompress(data))
    heartbeats = [m for m in messages if m.get_type() == "HEARTBEAT"]
    assert {(m.type, m.base_mode & 128, m.get_srcSystem(), m.get_srcComponent())
            for m in heartbeats} == {(2, 0, 1, 1)}
    values = [m for m in messages if m.get_type() == "PARAM_VALUE"]
    assert {(m.get_srcSystem(), m.get_srcComponent()) for m in values} == {(1, 1)}
    assert {m.param_count for m in values} == {1418, 1431}
    return heartbeats[0].type, values


class FileReceiver:
    target_system = target_component = 1

    def __init__(self, messages):
        self.messages = iter(messages)
        self.mav = self
        self.requests = []
        self.timeouts = 0

    def param_request_list_send(self, system, component):
        self.requests.append((system, component))

    def time(self):
        return self.timeouts

    def recv_match(self, *, type, blocking, timeout):
        assert (type, blocking, timeout) == ("PARAM_VALUE", True, 1)
        packet = next(self.messages, None)
        if packet is None:
            self.timeouts += 1
        return packet


def replay(heartbeat, packets):
    reader = FileReceiver(packets)
    output = io.StringIO()
    with patch.object(link, "connect", return_value=(reader, heartbeat)), patch.object(link, "time", reader):
        with contextlib.redirect_stdout(output):
            status = cli.main(["info"])
    assert reader.requests == [(1, 1)]
    return {"exit": status, "quiet_intervals": reader.timeouts, "output": output.getvalue().strip()}


def verify():
    for name, digest in {
        "link.py": "0938904ab401e0eb1395e6b92c1daac538cc97a138bf69a459dabf84a310e38c",
        "vehicle.py": "5d34181e5742492c71cb0b96c3942c2562ffb0bb153e15e360740339ef6f9579",
        "__main__.py": "dc96a6e3e5d5e267a175306cc7db63f7be1294bac4402994005d759a1cf0d4f5",
    }.items():
        assert hashlib.sha256((PROTOTYPE / "customgcs" / name).read_bytes()).hexdigest() == digest
    heartbeat, complete = captured_parameters("simulator-wire.bin.gz",
        "589d0d5d97616734067eee773ca9d30d386ff93a4b4ec4278516d8c2007371e2")
    other_heartbeat, filtered = captured_parameters("to-client.bin.gz",
        "92bb10e4fd21723d990ec3fa5aa9cc5c6897de2c79648ee4869955b16fa2d266")
    assert heartbeat == other_heartbeat
    # Prove the restricted view is a byte-identical subsequence of the simulator's replies.
    source = iter(bytes(m.get_msgbuf()) for m in complete)
    assert all(bytes(m.get_msgbuf()) in source for m in filtered)
    assert (len(complete), len(filtered)) == (4401, 52)
    assert len({m.param_id for m in complete}) == 1431
    names = {m.param_id for m in filtered}
    assert len(names) == 12 and names.isdisjoint({"FRAME_CLASS", "FRAME_TYPE"})
    missing_type = [m for m in complete if m.param_id != "FRAME_TYPE"]
    cases = {}
    for label, packets, cls, frame_type, count, timeouts in [
        ("complete", complete, "1", "0", 1431, 0),
        ("recorded_twelve", filtered, "None", "None", 12, 8),
        ("only_type_withheld", missing_type, "1", "None", 1430, 8),
    ]:
        result = replay(heartbeat, packets)
        expected = f"vehicle: copter, frame class {cls} (FRAME_CLASS), type {frame_type} (FRAME_TYPE), {count} parameters"
        assert result == {"exit": 0, "quiet_intervals": timeouts, "output": expected}, result
        cases[label] = result
    return cases


if __name__ == "__main__":
    observed = verify()
    if sys.argv[1:] == ["--capture"]:
        with (HERE / "observations.json").open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(observed, stream, indent=2)
            stream.write("\n")
    else:
        assert not sys.argv[1:]
        assert observed == json.loads((HERE / "observations.json").read_bytes())
    print(json.dumps(observed, indent=2))
