"""Read retained files only. No network, subprocesses or SITL launches."""
import csv
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
SITL = ROOT / "sitl-evidence"
SOURCE = ROOT / "ardupilot-source/ardupilot-master"
COMMIT = "72b238201f5ea3b556e3809b2ec704fcf701474a"


def data(path):
    return json.loads(path.read_bytes())


def records(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def builds_and_smokes():
    provenance = data(ROOT / "ardupilot-source/archive-provenance.json")
    assert provenance["candidate_commit_from_zip_comment"] == provenance["git_tree_response_sha"] == COMMIT
    assert provenance["matched_blobs"] == provenance["zip_files"] == 8461
    published = {}
    for name in ("archive-linux-build-status", "archive-linux-variants-build-status", "archive-linux-extras-retry2-build-status"):
        build = data(SITL / (name + ".json"))
        assert (build["commit"], build["status"]) == (COMMIT, "complete")
        for step in build["steps"]:
            if step["step"].startswith("publish") and "sha256" in step:
                assert step["status"] == "complete"
                published[Path(step["path"]).name] = step["sha256"]
    families = [
        ("copter", "arducopter", 2, "FRAME_CLASS"),
        ("plane", "arduplane", 1, "LOG_DISARMED"),
        ("rover", "ardurover", 10, "LOG_DISARMED"),
        ("sub", "ardusub", 12, "LOG_DISARMED"),
        ("blimp", "blimp", 7, "LOG_DISARMED"),
        ("antennatracker", "antennatracker", 5, "YAW_SLEW_TIME"),
    ]
    for family, binary, vehicle_type, parameter in families:
        result = data(SITL / f"archive-{family}-smoke/results.json")
        folder = "archive-built" if family == "copter" else "archive-built-variants"
        assert digest(SITL / folder / binary) == published[binary] == result["binary_sha256"]
        assert result["passed"] and not result["errors"]
        checks = result["checks"]
        assert set(checks) == {"heartbeat", "ATTITUDE", "GLOBAL_POSITION_INT", "SYS_STATUS", "parameter_read", "mission_list"}
        assert all(check["passed"] for check in checks.values())
        assert checks["heartbeat"]["type"] == vehicle_type and checks["parameter_read"]["name"] == parameter
        assert checks["mission_list"]["count"] == 0
        print(f"{family}: {binary} {published[binary][:12]}, heartbeat type {vehicle_type}, {parameter}, empty mission list")
    return len(families)


def family_records():
    for name in ("ArduPlane/quadplane.cpp", "Rover/motor_test.cpp", "ArduSub/mode_motordetect.cpp", "Blimp/Fins.cpp", "AntennaTracker/mode_servotest.cpp"):
        assert (SOURCE / name).is_file(), name
    for frame, q_enable in [("plane", 0), ("quadplane-tri", 1)]:
        report = data(SITL / f"plane-variants/{frame}-logged-flight.json")
        assert report["mav_type"] == 1 and report["params"]["Q_ENABLE"] == q_enable
        log = report["logs"][0]
        assert digest(SITL / "plane-variants" / log["file"]) == log["gz_sha256"]
    plane = records(SITL / "autotest-plane/autotest-results.csv")
    assert Counter(row["result"] for row in plane if row["label"] == "run1") == {"PASSED": 250, "FAILED": 1}
    assert [row["test"] for row in plane if row["result"] == "FAILED"] == ["FlyEachFrame"]
    with gzip.open(SITL / "autotest-plane/ArduPlane-FlyEachFrame-alone1.txt.gz", "rt", errors="replace") as stream:
        assert any('PASSED: "FlyEachFrame' in line for line in stream)
    final = records(SITL / "autotest/autotest-final.csv")
    for name, passes, failures in [("Rover", 137, ["NetworkingWebServerPPP"]), ("Sub", 59, []), ("Blimp", 7, []), ("AntennaTracker", 24, [])]:
        group = [row for row in final if row["vehicle"] == name]
        assert len(group) == len({row["test"] for row in group}) == passes + len(failures)
        assert sum(row["final_result"] == "PASSED" for row in group) == passes
        assert [row["test"] for row in group if row["final_result"] == "FAILED"] == failures
    rover = records(SITL / "rover-frame-motor-sweep/rover-sweep-summary.csv")
    assert len(rover) == 9
    assert [row["frame"] for row in rover if row["all_tests_match_the_vehicles_own_servo_functions"] == "False"] == ["sailboat", "sailboat-motor"]
    assert sum(row["all_tests_match_the_vehicles_own_servo_functions"] == "True" for row in rover) == 7
    with gzip.open(SITL / "autotest/Rover-rerun-remaining.log.gz", "rt", errors="replace") as stream:
        log = stream.read()
    assert "NetworkingWebServerPPP" in log and "'submodule', 'status', '--recursive'" in log
    attempts = records(SITL / "autotest/autotest-results.csv")
    sim_compare = [(row["label"], row["result"]) for row in attempts if row["label"].startswith("Blimp") and row["test"] == "SIMCompare"]
    assert sim_compare == [("Blimp-speedup10", "FAILED"), ("Blimp-SIMCompare-speed1", "PASSED")]
    sub = records(SITL / "sub-frame-motor-sweep/sub-sweep-summary.csv")
    assert {row["frame_config_read_back"] for row in sub} == set(map(str, range(8)))
    blimp = records(SITL / "blimp-frame-outputs/blimp-frame-summary.csv")
    assert [(row["frame"], row["FRAME_CLASS"], row["SERVO4_FUNCTION"]) for row in blimp] == [("blimp", "1.0", ""), ("blimp-motor", "2.0", "36.0")]
    tracker = data(SITL / "tracker-servotest/tracker-servotest.json")
    assert tracker["set_mode_auto"]["mode_after"] == "AUTO"
    assert tracker["invalid_servo_from_auto"]["ack"] == "FAILED" and tracker["invalid_servo_from_auto"]["mode_after"] == "SERVO_TEST"


def software_records():
    files = ROOT / "mission-planner-binary-evidence"
    pages = data(files / "ardupilot-org-repos-2026-11-05.json")
    inventory = [repository for page in pages for repository in page]
    assert len({row["id"] for row in inventory}) == len(inventory) == 86
    assert sum(row["archived"] for row in inventory) == 5 and sum(row["fork"] for row in inventory) == 33
    proxy = data(SITL / "mavproxy-sitl-smoke-3/result.json")
    assert proxy["source_commit"] == data(files / "mavproxy-source-inventory.json")["commit"]
    assert proxy["proxy_exit"] == 1 and not proxy["errors"] and proxy["forwarded_datagrams"] == 2141
    for name, cases in [("auth-tests", 13), ("local-network-tests", 8)]:
        base = ROOT / "supportproxy-evidence"
        entry = data(base / "summary.json")["tests"][name]
        log = base / name / "pytest.log"
        assert entry["exit"] == 0 and digest(log) == entry["log_sha256"]
        assert f"{cases} passed" in log.read_text(errors="replace")
    for name, count in [("sub-vectored",6), ("quadplane-tri",4), ("rover-skid",4)]:
        transcript = (SITL / f"custom-gcs-integration-rerun-after-32-output-reader/{name}.txt").read_text()
        assert transcript.strip().endswith(f"{count} of {count} steps matched\nexit=0")
    assert (ROOT / "custom-gcs/README.md").is_file()


if __name__ == "__main__":
    builds_and_smokes()
    family_records()
    software_records()
    print("Archived secondary-family and related-software checks passed.")
