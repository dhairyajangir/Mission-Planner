"""Exercise only the original rally-list download handler with a memory transport."""
import contextlib
import hashlib
import io
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "custom-gcs"))
from customgcs import __main__ as cli
from customgcs import mission


class Replies:
    """Incoming count and sequential items; only read requests and completion ACK exist."""

    def __init__(self, case):
        self.case = case
        self.target_system = self.target_component = 1
        self.mav = self
        self.elapsed = 0
        self.calls = []
        self.pending = []

    def time(self):
        return self.elapsed

    def mission_request_list_send(self, system, component, kind):
        assert (system, component, kind) == (1, 1, mission.RALLY)
        self.calls.append(("list",))
        if self.case != "missing count":
            self.pending.append(("MISSION_COUNT", SimpleNamespace(mission_type=kind, count=2)))

    def mission_request_int_send(self, system, component, seq, kind):
        assert (system, component, kind) == (1, 1, mission.RALLY)
        self.calls.append(("item", seq))
        if seq == 1 and self.case == "missing item":
            return
        assert seq in (0, 1)
        item = SimpleNamespace(seq=seq, mission_type=kind, frame=3, command=mission.RALLY_POINT,
                               current=0, autocontinue=0, param1=0, param2=0, param3=0, param4=0,
                               x=0, y=0, z=0)
        self.pending.append(("MISSION_ITEM_INT", item))

    def mission_ack_send(self, system, component, ack, kind):
        assert (system, component, ack, kind) == (1, 1, mission.ACK_ACCEPTED, mission.RALLY)
        self.calls.append(("ack",))

    def recv_match(self, type, blocking, timeout):
        assert blocking and timeout == 1
        if not self.pending:
            self.elapsed += timeout
            return None
        kind, reply = self.pending.pop(0)
        assert kind == type
        return reply


def run_case(work, case):
    fixture = Replies(case)
    dest = work / "items.waypoints"
    existing = b"earlier local result\n"
    dest.write_bytes(existing)
    info = SimpleNamespace(kind="copter", frame_class=1, class_param="FRAME_CLASS",
                           frame_type=0, type_param="FRAME_TYPE")
    out = io.StringIO()
    with patch.object(cli.link, "inspect", return_value=(fixture, {}, info)), \
         patch.object(mission, "time", fixture), contextlib.redirect_stdout(out):
        code = cli.main(["mission-download", "--list", "rally", "--file", str(dest)])
    line = out.getvalue().splitlines()[-1]
    assert fixture.calls[0] == ("list",)
    if case == "complete":
        assert code == 0 and line == f"downloaded 2 items to {dest}"
        rows = mission.loads_wpl(dest.read_text())
        assert [(i.seq, i.command) for i in rows] == [(0, 5100), (1, 5100)]
        assert fixture.calls == [("list",), ("item", 0), ("item", 1), ("ack",)]
        print("complete: return 0, two local rows, one completion ACK")
    else:
        progress = "1 of 2" if case == "missing item" else "0 of None"
        assert code == 4 and line == f"error: mission download incomplete ({progress} items)"
        assert dest.read_bytes() == existing and ("ack",) not in fixture.calls
        if case == "missing item":
            assert fixture.calls[:2] == [("list",), ("item", 0)]
            assert len(fixture.calls) > 3 and all(req == ("item", 1) for req in fixture.calls[2:])
        else:
            assert fixture.calls == [("list",)]
        print(f"{case}: return {code}, {line}, previous local file retained")


def main():
    inputs = {
        "custom-gcs/customgcs/mission.py": "56e6e1c54f68cd64948fae56b7d211a120d85ce335902469d86a543c5cc95583",
        "custom-gcs/customgcs/__main__.py": "dc96a6e3e5d5e267a175306cc7db63f7be1294bac4402994005d759a1cf0d4f5",
        "sitl-evidence/custom-gcs-fence-rally/fence-rally-run.txt": "a7013229ddaf887f4cc9909bf874593d31de706cebba39f32c83836f567646fa",
    }
    for name, digest in inputs.items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest
    report = (ROOT / "sitl-evidence/custom-gcs-fence-rally/fence-rally-run.txt").read_text()
    assert "OK   rally points download back equal (2 points)" in report
    assert "RALLY_TOTAL 2   [(6.0, 2.0)]" in report and mission.RALLY == 2
    with tempfile.TemporaryDirectory() as folder:
        for case in ("complete", "missing item", "missing count"):
            run_case(Path(folder), case)


if __name__ == "__main__":
    main()
