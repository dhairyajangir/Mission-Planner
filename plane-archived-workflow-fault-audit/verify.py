"""Read archived Plane records only. No test driver or firmware is executed."""
import ast
import csv
from decimal import Decimal
import gzip
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "sitl-evidence"
TRANSITION = EVIDENCE / "quadplane-vtol-failsafe-trans-fail"


def protected_write():
    suite = EVIDENCE / "autotest-plane"
    with (suite / "autotest-results.csv").open(newline="") as f:
        match, = [r for r in csv.DictReader(f) if r["test"] == "ParametersMIS_TOTAL" and r["label"] == "run1"]
    assert match["result"] == "PASSED" and match["log"] == "Plane-run1.log"
    with gzip.open(suite / "Plane-run1.log.gz", "rt", errors="replace") as f:
        section = []
        for line in f:
            if not section:
                if "########## ParametersMIS_TOTAL (" in line:
                    section.append(line)
                continue
            section.append(line)
            if 'PASSED: "ParametersMIS_TOTAL (' in line:
                break
    assert section and 'PASSED: "ParametersMIS_TOTAL (' in section[-1]
    changes = [i for i, l in enumerate(section) if "set_parameters:" in l and "'MIS_TOTAL'" in l]
    attempt, = changes
    reads = [(i, float(m[1])) for i, l in enumerate(section)
             if (m := re.search(r"get_parameter\(MIS_TOTAL\).*?param_value : ([\d.]+)", l))]
    before, after = reads
    attempted = re.search(r"'MIS_TOTAL':\s*([\d.]+)", section[attempt])
    assert before[0] < attempt < after[0] and before[1] == after[1] != float(attempted[1])
    print("Plane suite: deliberate protected write, unchanged readback, named test passed")


def vehicle_event(lines, fragment):
    line, = [l for l in lines if fragment in l]
    return Decimal(line.split()[0])


def normalized_scenario(prefix):
    notes = (TRANSITION / f"{prefix}-notes.txt").read_text().splitlines()
    matched = re.fullmatch(r"scenario \S+: pre (\{.*?\}) route (\w+) slow-after-done (\S+) slow-params (\{.*\})", notes[0])
    assert matched
    request = ast.literal_eval(matched[1])
    applied = ast.literal_eval(next(l.removeprefix("read back: ") for l in notes if l.startswith("read back: ")))
    assert request == applied
    return notes, request, matched.groups()[1:]


def transitions():
    ordinary, control, shape = normalized_scenario("trans-control10")
    adverse, test, other_shape = normalized_scenario("trans-3-qland")
    assert shape == other_shape and shape[0] == "land"
    assert set(control) == set(test)
    assert [k for k in control if control[k] != test[k]] == ["Q_TRANS_FAIL"]
    assert control["Q_TRANS_FAIL"] > test["Q_TRANS_FAIL"]
    ordinary = "\n".join(ordinary)
    adverse = "\n".join(adverse)
    assert "vehicle: Transition done" in ordinary and "Transition failed" not in ordinary
    assert "vehicle: Transition failed, exceeded time limit" in adverse
    assert "mode QLAND armed=True" in adverse and "disarmed, stopping watch" in adverse
    a = (TRANSITION / "trans-control10-dflog.txt").read_text().splitlines()
    b = (TRANSITION / "trans-3-qland-dflog.txt").read_text().splitlines()
    for lines in [a, b]:
        assert any("ArduPlane V4.8.0-dev (15a10bb4)" in l for l in lines)
        assert any("QuadPlane Frame: QUAD/X" in l for l in lines)
    completed = vehicle_event(a, "MSG  Transition done") - vehicle_event(a, "MSG  Transition started")
    outcome = vehicle_event(b, "MSG  Transition failed, exceeded time limit")
    interrupted = outcome - vehicle_event(b, "MSG  Transition started")
    assert outcome == vehicle_event(b, "MODE mode=20 modenum=20 reason=23")
    assert outcome < vehicle_event(b, "MSG  Throttle disarmed")
    assert (completed, interrupted) == (Decimal("9.302"), Decimal("3.003"))
    enum = ROOT / "ardupilot-source/ardupilot-master/libraries/AP_Vehicle/ModeReason.h"
    assert "VTOL_FAILED_TRANSITION = 23" in enum.read_text()
    baseline = (EVIDENCE / "plane-gaps/quadplane-summary.txt").read_text()
    assert "vehicle: Transition done" in baseline and "functions hit (15)" in baseline
    print(f"Onboard elapsed time: ordinary completion {completed} s, protective transition failure {interrupted} s")


if __name__ == "__main__":
    if sys.flags.optimize:
        raise ValueError("Keep assertions enabled")
    protected_write()
    transitions()
