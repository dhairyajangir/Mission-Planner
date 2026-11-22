"""Compare reported packet indices and vehicle text using only archived reader output."""
import ast
import hashlib
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "sitl-evidence/custom-gcs-copter-missions"
SOURCES = {
    "custom-gcs/customgcs/mission.py": "56e6e1c54f68cd64948fae56b7d211a120d85ce335902469d86a543c5cc95583",
    "custom-gcs/integration/run_copter_missions.py": "a3f9e9bc750301572a51421bfd2ca869567ec6c8f635d4d7a694a9c069f2f4da",
    "ardupilot-source/ardupilot-master/libraries/AP_Mission/AP_Mission.cpp": "f1af9c9a70a0ad623f99fc272775e2d12a22c71b7cd88342ddbcc02e68f47c30",
    "ardupilot-source/ardupilot-master/ArduCopter/mode_auto.cpp": "7e29f5b3af66e83c479184f2589418615de754226172749c1a04a442d0fd7ee7",
    "ardupilot-source/ardupilot-master/libraries/GCS_MAVLink/GCS_Common.cpp": "345233ce691a29f21e66d50b81ce75db9672eb29e9d39ac2d0e9e139e92836ec",
}
CASES = {
    "loiter-speed-run1-reached-numbering-and-rewritten-fields": ([2, 3, 5, 6], [3, 4, 6]),
    "loiter-speed": ([2, 3, 5, 6], [3, 4, 6]),
    "jump-loop": ([1, 2, 3, 2, 3, 2, 3, 5], [2, 3, 2, 3, 2, 3]),
    "spline": ([1, 2, 3, 4, 5], [2, 3, 4]),
}


def original_parser():
    for filename, digest in SOURCES.items():
        data = (ROOT / filename).read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha256(data).hexdigest() == digest, filename
    name = "custom-gcs/customgcs/mission.py"
    source = (ROOT / name).read_text(encoding="utf8")
    func, = [n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == "reached_command"]
    namespace = {}
    # Load only the pure text parser, never the integration runner.
    exec(compile(ast.get_source_segment(source, func), name, "exec"), namespace)
    return namespace["reached_command"]


def read_events(name, parse_text):
    packet, text, announcements = [], [], []
    report = (REPORTS / f"{name}.txt").read_text(encoding="utf8")
    for line in report.splitlines():
        row = re.fullmatch(r"t=\s*([0-9]+\.[0-9]) s (.*)", line)
        if not row:
            continue
        # Use tenths as printed. Sub-tenth order is unavailable from the timestamps.
        tick = int(row[1].replace(".", ""))
        item = re.match(r"item (\d+) reached at ", row[2])
        if item:
            packet.append((tick, int(item[1])))
        if row[2].startswith("vehicle: "):
            raw = row[2].removeprefix("vehicle: ")
            value = parse_text(raw)
            if value is not None:
                text.append((tick, value))
            else:
                announcements.append(raw)
    return packet, text, announcements, report


def verify():
    if sys.flags.optimize:
        raise ValueError("Keep assertions enabled")
    parse = original_parser()
    for name, (expected_packet, expected_text) in CASES.items():
        packet, text, other, report = read_events(name, parse)
        assert [value for _, value in packet] == expected_packet
        assert [value for _, value in text] == expected_text
        # Validate each text observation against the nearest reported numeric event.
        # The archive prints timestamps to one decimal place; no finer pairing is claimed.
        pairs = []
        for stamp, text_index in text:
            near = [(time, index) for time, index in packet if abs(time - stamp) <= 1]
            assert len(near) == 1
            pairs.append((near[0][1], text_index))
        if name.startswith("loiter-speed"):
            assert pairs == [(3, 3), (5, 4), (6, 6)]
            assert "Mission: 5 ChangeSpeed" in other and "Mission: 4 LoitTime" in other
            assert ("RESULT 2 checks failed" in report) == ("run1-" in name)
        else:
            assert all(received == printed for received, printed in pairs)
        if name == "jump-loop":
            assert [line for line in other if "Jump " in line] == ["Mission: 4 Jump 1/2", "Mission: 4 Jump 2/2"]
            assert [t for t, n in packet if n == 2] == [158, 331, 512]
            assert [t for t, n in packet if n == 3] == [240, 421, 622]
        print(name, "packet indices", expected_packet, "text indices", expected_text)


if __name__ == "__main__":
    verify()
