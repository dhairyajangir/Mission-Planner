"""Check the pinned prearm comparison against a saved Copter autotest transcript."""
import ast
import csv
import gzip
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SRC = ROOT / "ardupilot-source/ardupilot-master"
EVIDENCE = ROOT / "sitl-evidence/autotest"


def table(path, delimiter=","):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, delimiter=delimiter))


def verify():
    pin = json.loads((ROOT / "ardupilot-source/archive-provenance.json").read_text())
    assert pin["git_tree_response_sha"] == "72b238201f5ea3b556e3809b2ec704fcf701474a"
    assert pin["matched_blobs"] == pin["upstream_blob_count"] == 8461 and not pin["mismatches"]
    source = (SRC / "Tools/autotest/arducopter.py").read_text(encoding="utf-8")
    assert hashlib.sha256(source.encode()).hexdigest() == "db6cd5b1fcc0aeb1614a6034ab0a998c9bba9e966f6cae8a20adff94ea19f614"
    case, = [n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.FunctionDef) and n.name == "BatteryMissing"]
    ground = ast.get_source_segment(source, case).split("self.takeoff(")[0]
    tokens = ["self.wait_ready_to_arm()", "'BATT_VOLT_PIN': -1", 'self.assert_prearm_failure("Battery 1 unhealthy"',
              "self.context_pop()", "self.wait_ready_to_arm()"]
    offset = 0
    for token in tokens:
        offset = ground.index(token, offset) + len(token)
    arming = (SRC / "libraries/AP_Arming/AP_Arming.cpp").read_text(encoding="utf-8")
    battery_check = arming.split("bool AP_Arming::battery_checks(bool report)", 1)[1].split("#endif", 1)[0]
    assert "AP::battery().arming_checks(" in battery_check and "check_failed(Check::BATTERY" in battery_check
    mapping, = [row for row in table(ROOT / "coverage/ap-lib-autotest-map.csv") if row["library"] == "AP_Arming"]
    assert "Copter:BatteryMissing" in mapping["passed_tests"].split()
    index, = [row for row in table(EVIDENCE / "autotest-final.csv") if (row["vehicle"], row["test"]) == ("Copter", "BatteryMissing")]
    assert (index["final_result"], index["runs"]) == ("PASSED", "Copter-speedup8-run1:PASSED")

    log = EVIDENCE / "Copter.log.gz"
    assert hashlib.sha256(log.read_bytes()).hexdigest() == "7c8924813084a1dabc3da69beaf4ee5c6877a740e1cc78480713ae765930ae13"
    retained = table(HERE / "observations.tsv", delimiter="\t")
    wanted = {int(row["log_line"]): row["original_text"] for row in retained}
    markers = ["########## BatteryMissing", "Took 39 seconds to become armable",
               "Received wanted PARAM_VALUE BATT_VOLT_PIN=13.000000", "Received wanted PARAM_VALUE BATT_VOLT_PIN=-1.000000",
               "STATUSTEXT {severity : 2, text : PreArm: Battery 1 unhealthy",
               "Received wanted PARAM_VALUE BATT_VOLT_PIN=13.000000", "Took 2 seconds to become armable", 'PASSED: "BatteryMissing']
    assert list(wanted) == [75885, 76009, 76013, 76016, 76023, 76030, 76045, 76164]
    assert all(marker in line for marker, line in zip(markers, wanted.values()))
    with gzip.open(log, "rt", errors="replace") as stream:
        seen = {}
        for number, line in enumerate(stream, 1):
            if number in wanted:
                seen[number] = line.rstrip("\r\n")
            if number == max(wanted):
                break
    assert seen == wanted
    return {"case": "Copter:BatteryMissing", "library": "AP_Arming", "named_cases_checked": 1,
            "transcript_lines_verified": len(seen), "confirmed_readback": [13, -1, 13],
            "prearm_severity": 2, "ready_before": True, "ready_after_restoration": True, "case_result": "PASSED"}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
