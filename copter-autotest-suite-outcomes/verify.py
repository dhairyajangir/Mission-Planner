"""Reconstruct the supplied Copter suite counts and the archived sensor-health comparison."""
import argparse
import ast
from collections import Counter, defaultdict
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = ROOT / "sitl-evidence/autotest"
SUITE = ROOT / "ardupilot-source/ardupilot-master/Tools/autotest/arducopter.py"
PIN = "72b238201f5ea3b556e3809b2ec704fcf701474a"
BUILD = "ArduCopter V4.8.0-dev (15a10bb4)"
START = re.compile(r"^AT-[\d.]+: ########## (\S+) \(")
END = re.compile(r'^AT-[\d.]+: (PASSED|FAILED): "(\S+) \(')
GROUPS = [
    ("Copter-speedup8-run1", "Copter", 199, 0),
    ("Copter-speedup8-rerun1", "Copter-rerun1", 221, 4),
    ("Copter-speed1-rerun2", "Copter-rerun2-speed1", 0, 2),
    ("Copter-speed1-rerun3", "Copter-rerun3-speed1", 0, 1),
    ("Copter-nodebug-speed1-rerun4", "Copter-rerun4-nodebug-speed1", 1, 2),
]


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def case_slice(lines, name):
    first, = [i for i, line in enumerate(lines) if (m := START.match(line)) and m[1] == name]
    last, = [i for i, line in enumerate(lines) if (m := END.match(line)) and m[2] == name]
    assert first < last
    return lines[first:last + 1], first + 1, last + 1


def sensor(lines, method):
    case, start, finish = case_slice(lines, "SensorErrorFlags")
    assert (start, finish) == (214736, 215031) and 'PASSED: "SensorErrorFlags' in case[-1]
    sequence, = [n for n in method.body if isinstance(n, ast.For)]
    requirements = ast.literal_eval(sequence.iter)
    assert [(subsys, code) for _, _, subsys, code, _ in requirements] == [(18, 4), (18, 0), (3, 4), (3, 0)]
    rendered = ast.unparse(method)
    assert "m.Subsys == expected_subsys and m.ECode == expected_ecode" in rendered
    assert "recv_match(type='ERR')" in rendered and "dfreader_for_current_onboard_log()" in rendered
    visits = [i for i, line in enumerate(case) if "log list:" in line]
    assert len(visits) == 4
    records = []
    prev = 0
    for (parameters, value, subsystem, ecode, state), visit in zip(requirements, visits):
        stage = case[prev:visit]
        baseline = {}
        verified = {}
        for field in parameters:
            expected = f"{field} is now {value:.6f}"
            i, = [i for i, line in enumerate(stage) if line.endswith(expected)]
            verified[field] = start + prev + i
            before = f"Received wanted PARAM_VALUE {field}={1-value:.6f}"
            hits = [start + prev + j for j, line in enumerate(stage[:i]) if line.endswith(before)]
            if hits:
                baseline[field] = hits[0]
        assert len(baseline) == len(parameters)
        records.append({"source_expected_subsystem": subsystem, "source_expected_error": ecode,
                        "source_expected_state": state, "previous_value": 1-value, "confirmed_value": value,
                        "previous_value_lines": baseline, "confirmed_value_lines": verified,
                        "log_list_line": start + visit})
        prev = visit + 1
    assert not any(re.search(r"\bERR\s*[\{,]", line) for line in case)
    return {"case": "SensorErrorFlags", "start": start, "pass": finish, "stages": records}


def collect():
    assert json.loads((ROOT / "ardupilot-source/archive-provenance.json").read_bytes())["git_tree_response_sha"] == PIN
    functions = {n.name: n for n in ast.walk(ast.parse(SUITE.read_text(encoding="utf-8")))
                 if isinstance(n, ast.FunctionDef)}
    disabled = ast.literal_eval(functions["disabled_tests"].body[0].value)
    assert len(disabled) == 7
    source_osd = ast.unparse(functions["ScriptingOSD"])
    assert "OSD scripting not functional (SFML not enabled), skipping test" in source_osd
    raw_csv = DATA / "autotest-results.csv"
    final_csv = DATA / "autotest-final.csv"
    rows = [r for r in read(raw_csv) if r["label"].startswith("Copter-")]
    final = [r for r in read(final_csv) if r["vehicle"] == "Copter"]
    assert len(rows) == 430 and len(final) == 424
    assert {r["label"] for r in rows} == {group[0] for group in GROUPS}
    paths = [raw_csv, final_csv, SUITE]
    histories = defaultdict(list)
    runs = []
    for label, filename, passes, failures in GROUPS:
        path = DATA / (filename + ".log.gz")
        paths.append(path)
        with gzip.open(path, "rt", errors="replace") as stream:
            lines = stream.read().splitlines()
        outcomes = [(m[2], m[1]) for line in lines if (m := END.match(line))]
        assert outcomes == [(r["test"], r["result"]) for r in rows if r["label"] == label]
        assert Counter(r for _, r in outcomes) == Counter({"PASSED": passes, "FAILED": failures})
        for name, result in outcomes:
            histories[name].append(label + ":" + result)
        runs.append({"label": label, "passed": passes, "failed": failures})
        if filename == "Copter":
            progress = DATA / "Copter.progress"
            paths.append(progress)
            assert "13:07:13 UTC 2026" in progress.read_text() and "exit=1 Sun Nov  8 14:37:15" in progress.read_text()
            opened = {m[1] for line in lines if (m := START.match(line))}
            assert opened - {name for name, _ in outcomes} == {"ArmSwitchAfterReboot"}
            assert "Alarm handler called" in lines and any(BUILD in s for s in lines)
        if filename == "Copter-rerun1":
            progress = DATA / "Copter-rerun1.progress"
            paths.append(progress)
            targets = re.findall(r"(?:^|\s|=)test\.Copter\.(\S+)", progress.read_text())
            assert len(targets) == len(set(targets)) == 225
            assert set(targets) == {name for name, _ in outcomes}
            assert any(BUILD in line for line in lines)
            observed = sensor(lines, functions["SensorErrorFlags"])
            osd, first, last = case_slice(lines, "ScriptingOSD")
            skip, = [first + i for i, line in enumerate(osd) if "SFML not enabled), skipping test" in line]
            assert (first, skip, last) == (214352, 214454, 214572)
            periph, p_first, p_last = case_slice(lines, "PeriphMultiUARTTunnel")
            assert (p_first, p_last) == (161981, 162094)
            assert any("bin/AP_Periph" in line and "returned non-zero exit status 1" in line for line in periph)
            assert set(disabled) <= {name for name, _ in outcomes}
    by_name = {r["test"]: r for r in final}
    assert set(histories) == set(by_name)
    for name, history in histories.items():
        assert by_name[name]["runs"] == " | ".join(history)
        assert by_name[name]["final_result"] == history[-1].split(":")[-1]
    final_counts = dict(Counter(r["final_result"] for r in final))
    assert final_counts == {"PASSED": 421, "FAILED": 3}
    nongreen = sorted(r["test"] for r in final if r["final_result"] == "FAILED")
    assert nongreen == ["FlyMissionTwice", "PeriphMultiUARTTunnel", "SMART_RTL_Repeat"]
    assert by_name["ArmSwitchAfterReboot"]["runs"] == "Copter-speedup8-rerun1:PASSED"
    retries = {k: v for k, v in histories.items() if len(v) > 1}
    assert set(retries) == {"FlyMissionTwice", "SMART_RTL_EnterLeave", "SMART_RTL_Repeat"}
    return {"source_pin": PIN, "first_and_second_transcript_firmware": BUILD,
            "terminal_records": len(rows), "unique_cases": len(final), "final_counts": final_counts,
            "runs": runs, "retry_histories": retries, "final_failed": nongreen,
            "first_run_opened_without_terminal_result": "ArmSwitchAfterReboot",
            "listed_disabled": {k: by_name[k]["final_result"] for k in sorted(disabled)},
            "scripting_osd_reported_skip_line": skip, "peripheral_build_failure_lines": [p_first, p_last],
            "sensor_case": observed,
            "input_sha256": {p.relative_to(ROOT).as_posix(): sha256(p.read_bytes()).hexdigest() for p in paths}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    result = collect()
    path = HERE / "observations.json"
    if args.record:
        path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    else:
        assert result == json.loads(path.read_bytes())
    print("Verified 430 terminal outcomes, 424 final cases, and two sensor fault/recovery pairs.")
