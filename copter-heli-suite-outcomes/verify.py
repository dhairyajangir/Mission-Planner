"""Check the historical helicopter suite, the barometer observations, and all retry denominators."""
import ast
from collections import Counter
import csv
import gzip
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = ROOT / "sitl-evidence/autotest-helicopter"
SOURCES = ROOT / "ardupilot-source/ardupilot-master/Tools/autotest"
OUTCOME = re.compile(r'^AT-[\d.]+: (PASSED|FAILED): "([^ (]+)')


def table(path, delimiter=","):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, delimiter=delimiter))


def pinned_file(name, expected):
    raw = (SOURCES / name).read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == expected
    return raw.decode("utf-8")


def verify():
    pin = json.loads((ROOT / "ardupilot-source/archive-provenance.json").read_text())
    assert pin["git_tree_response_sha"] == "72b238201f5ea3b556e3809b2ec704fcf701474a"
    assert "class AutoTestHelicopter(AutoTestCopter)" in pinned_file("helicopter.py", "a6c001efc112e3ee6147d4c34b8bd140b18e0071")
    suite = pinned_file("vehicle_test_suite.py", "466d869763ba950b0f9327bd2717c3b524ec6105")
    method, = [f for f in ast.walk(ast.parse(suite)) if isinstance(f, ast.FunctionDef) and f.name == "ConfigErrorLoop"]
    body = ast.get_source_segment(suite, method)
    assert body.index("old_sim_baro_count = self.get_parameter") < body.index('self.wait_statustext("Config error"') < body.index("old_sim_baro_count)") < body.index("Parameter value did not stick")

    runs = table(HERE / "runs.csv")
    snippets = table(HERE / "case-lines.tsv", "\t")
    assert {r["log"] for r in runs} == {p.name for p in DATA.glob("Helicopter-*.log.gz")}
    results = {}
    cases = {}
    case_bounds = {"Helicopter-rerun2.log.gz": (2128, 2402), "Helicopter-killed-partial.log.gz": (2548, 2827)}
    summary_markers = ["########## ConfigErrorLoop", "AP: AHRS: EKF3 active", "AP: Calibrating barometer",
                       "AP: Config Error: Baro: unable to calibrate", "Received expected text: config error: baro: unable to calibrate",
                       "AP: Barometer 1 calibration complete", "AP: Barometer 2 calibration complete",
                       "AP: ArduPilot Ready", "AP: AHRS: EKF3 active", 'PASSED: "ConfigErrorLoop']
    for r in runs:
        filename = r["log"]
        data = (DATA / filename).read_bytes()
        assert hashlib.sha256(data).hexdigest() == r["sha256"]
        lines = gzip.decompress(data).decode("utf-8", errors="replace").splitlines()
        closed = [(m[1],m[2]) for line in lines if (m := OUTCOME.match(line))]
        results[filename] = closed
        tally = Counter(result for result, name in closed)
        assert (len(closed),tally["PASSED"],tally["FAILED"]) == tuple(int(r[k]) for k in ("closed_cases","passed","failed"))
        if filename not in case_bounds:
            continue
        assert any("/build/sitl/bin/arducopter-heli" in l for l in lines)
        assert any("AP: ArduCopter V4.8.0-dev (15a10bb4)" in l for l in lines)
        selected = [s for s in snippets if s["log"] == filename]
        numbers = [int(s["line"]) for s in selected]
        assert len(numbers) == len(summary_markers) and numbers == sorted(numbers)
        assert (numbers[0],numbers[-1]) == case_bounds[filename]
        for s, marker in zip(selected, summary_markers):
            assert lines[int(s["line"])-1] == s["original_text"] and marker in s["original_text"]
        bounded = lines[numbers[0]-1:numbers[-1]]
        changed = next(i for i,l in enumerate(bounded) if "SIM_BARO_COUNT is now -1." in l)
        failed = next(i for i,l in enumerate(bounded) if summary_markers[3] in l)
        restored = next(i for i,l in enumerate(bounded) if "SIM_BARO_COUNT is now 2." in l)
        healthy = next(i for i,l in enumerate(bounded) if summary_markers[5] in l)
        assert any("arducopter-heli: Config Error: Baro: unable to calibrate" in line for line in bounded)
        assert 0 < changed < failed < restored < healthy
        assert sum('########## ConfigErrorLoop' in x for x in bounded) == 1
        assert sum('PASSED: "ConfigErrorLoop' in x for x in bounded) == 1
        cases[filename] = "PASSED"

    index = table(DATA / "autotest-results.csv")
    for name, label in [("Helicopter-rerun2.log.gz","rerun2"),("Helicopter-killed-partial.log.gz","killed-partial")]:
        indexed = [(r["result"],r["test"]) for r in index if r["label"] == label]
        assert results[name] == indexed
    full = results["Helicopter-rerun2.log.gz"]
    partial = results["Helicopter-killed-partial.log.gz"]
    assert len(full) == len(set(n for _,n in full)) == 37 and len(partial) == 16
    assert {n for _,n in partial}.issubset(n for _,n in full)
    assert len(cases) == 2 and len(snippets) == 20
    assert sum(x == ("FAILED","RotorRunup") for v in results.values() for x in v) == 6
    assert results["Helicopter-rotorrunup-patched-timeout60.log.gz"] == [("PASSED","RotorRunup")]
    assert not results["Helicopter-rerun1-clobbered.log.gz"]
    return {"closed_suite_cases": 37, "complete_suite_passed": 36, "complete_suite_failed": 1,
            "partial_passed": 15, "partial_failed": 1, "clobbered_closed": 0, "verified_fault_recoveries": 2,
            "stock_rotor_runup_failures": 6, "modified_timeout_passes": 1}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
