"""Verify the original AUTO pause/continue test from its bounded, offline transcript."""
import ast
import csv
import gzip
import hashlib
from decimal import Decimal
from itertools import groupby
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parent.parent
TRANSCRIPT = ROOT / "sitl-evidence/autotest/Copter-rerun1.log.gz"
SOURCE = ROOT / "ardupilot-source/ardupilot-master/Tools/autotest/arducopter.py"


def case_lines():
    checksum = hashlib.sha256()
    with TRANSCRIPT.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            checksum.update(block)
    assert checksum.hexdigest() == "2d83cea11a741ab1d10c91f9592cbd076ffd1960f21103e279bf6fd8e69fc461"
    lines = []
    with gzip.open(TRANSCRIPT, "rt", encoding="utf-8", errors="replace") as source:
        for line in source:
            if not lines and not line.startswith(">>>> RUNNING STEP: test.Copter.PAUSE_CONTINUE at "):
                continue
            lines.append(line.rstrip())
            if line.startswith(">>>> PASSED STEP: test.Copter.PAUSE_CONTINUE at "):
                return lines
    raise AssertionError("Incomplete named test block")


def transcript_time(line):
    match = re.match(r"^AT-([0-9]+[.][0-9]):", line)
    assert match, line
    return Decimal(match[1])


def verify():
    helper = SOURCE.with_name("vehicle_test_suite.py")
    assert hashlib.sha256(helper.read_bytes()).hexdigest() == "6429c2a91092b00690383c31133beb86e86a42963d8c736c9d7b21d18329d245"
    raw = SOURCE.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "db6cd5b1fcc0aeb1614a6034ab0a998c9bba9e966f6cae8a20adff94ea19f614"
    functions = [n for n in ast.walk(ast.parse(raw)) if isinstance(n, ast.FunctionDef) and n.name == "PAUSE_CONTINUE"]
    assert len(functions) == 1
    calls = sorted((n.lineno, n.func.attr) for n in ast.walk(functions[0])
                   if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                   and n.func.attr in {"send_pause_command", "send_resume_command"})
    source_requests = [label.split("_")[1] for _, label in calls]
    with (ROOT / "sitl-evidence/autotest/autotest-final.csv").open(newline="") as stream:
        assert [row for row in csv.reader(stream) if row[:2] == ["Copter", "PAUSE_CONTINUE"]] == [
            ["Copter", "PAUSE_CONTINUE", "PASSED", "Copter-speedup8-rerun1:PASSED"]]
    lines = case_lines()
    hold_checks = []
    requests = []
    pauses = []
    check_intervals = []
    stages = []
    milestones = []
    for line_no, line in enumerate(lines):
        match = re.search(r"Sending COMMAND_LONG .*?MAV_CMD_DO_PAUSE_CONTINUE=193\) \(p1=([01])\.000000\b", line)
        if match:
            action = {"0": "pause", "1": "resume"}[match.group(1)]
            assert "ACK received: COMMAND_ACK {command : 193, result : 0," in lines[line_no + 1]
            requests.append(action)
            stages.append((line_no, action))
        elif "Attained groundspeed=" in line:
            request_line, action = stages[-1]
            assert action == "pause"
            diagnostic = lines[request_line + 2:line_no]
            hold_checks.append([match.group(1) for entry in diagnostic
                                if (match := re.search(r"got between 0 and 1\) \(maintain=([0-9.]+/5[.]0)\)", entry))])
            ack_time = transcript_time(lines[request_line + 1])
            check_intervals.append(transcript_time(line) - ack_time)
            pauses.append(float(line.split("Attained groundspeed=")[1]))
            stages.append((line_no, "speed met"))
        elif match := re.search(r"AP: Mission: (\d+) ", line):
            milestones.append((line_no, int(match.group(1))))
    assert source_requests == requests == ["pause", "resume", "pause", "resume", "pause", "pause", "resume", "resume"]
    assert [action for _, action in stages] == [
        "pause", "speed met", "resume", "pause", "speed met", "resume",
        "pause", "pause", "speed met", "resume", "resume"]
    assert check_intervals == [Decimal("1.2"), Decimal("1.1"), Decimal("1.0")]
    ordinary = ["1.0/5.0", "2.0/5.0", "3.2/5.0", "4.2/5.0"]
    assert hold_checks == [ordinary, ordinary, ["0.6/5.0", "1.6/5.0", "2.8/5.0", "3.8/5.0", "5.0/5.0"]]
    assert len(pauses) == 3 and all(0 <= speed <= 1 for speed in pauses)
    assert [round(speed, 3) for speed in pauses] == [0.156, 0.119, 0.125]
    setup = "\n".join(lines[:stages[0][0]])
    last = -1
    for event in ["Loading MAV_MISSION_TYPE_MISSION (copter_mission.txt)", "Upload of all 10 items succeeded",
                  "check waypoints upload/download: download items", "Checking 10 items"]:
        last = setup.index(event, last + 1)
    later = [number for line_no, number in milestones if line_no > stages[-1][0]]
    assert [key for key, _ in groupby(later)] == [6, 7, 8, 9]
    assert any("DISARMED after" in l for l in lines[milestones[-1][0] + 1:])
    print("Eight accepted requests, three groundspeed checks, subsequent items 6 through 9 and final disarm.")


if __name__ == "__main__":
    verify()
