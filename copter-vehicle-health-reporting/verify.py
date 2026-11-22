"""Replay archived DataFlash and client observations without connecting to a vehicle."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
EVIDENCE = ROOT / "sitl-evidence"
SOURCES = ROOT / "ardupilot-source/ardupilot-master/libraries"
SNAPSHOT = HERE / "observations.json"
BUILD = "646e5b5a2d294a200dfeee25558963ca50141b6dc5c08c1dd6880607e0c35a57"
CASES = {
    "nominal": "archive-copter-flight-3",
    "brief": "archive-copter-gps-short-loss",
    "extended": "archive-copter-gps-loss",
}


def change(series, microseconds, value):
    if not series or series[-1][1] != value:
        series.append([microseconds, value])


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_checks():
    directory = SOURCES / "AP_NavEKF3"
    core = (directory / "AP_NavEKF3_core.h").read_text(encoding="utf8")
    field_list = core.split("// flags indicating which GPS quality checks are failing")[1].split("} gpsCheckStatus;")[0]
    assert re.findall(r"bool (\w+):1;", field_list).index("bad_fix") == 9
    measurements = (directory / "AP_NavEKF3_Measurements.cpp").read_text(encoding="utf8")
    branch = measurements.split("if (gps.status(selected_gps) < AP_GPS_FixType::FIX_3D) {")[1]
    bad, acceptable = branch.split("return;", 1)
    assert "gpsCheckStatus.bad_fix = true;" in bad
    assert "gpsCheckStatus.bad_fix = false;" in acceptable.split("// store fix time", 1)[0]
    logging = (directory / "AP_NavEKF3_Logging.cpp").read_text(encoding="utf8")
    assert all(field in logging for field in ("faults : _faultStatus", "gps : gpsCheckStatus.value", "solution : solutionStatus.value"))
    reasons = (SOURCES / "AP_Vehicle/ModeReason.h").read_text(encoding="utf8")
    assert "GCS_COMMAND = 2" in reasons and "EKF_FAILSAFE = 6" in reasons


def decode(label, directory):
    # This archive vendors its DataFlash decoder under sitl-evidence/python.
    sys.path.insert(0, str(EVIDENCE / "python"))
    try:
        from pymavlink import mavutil
    finally:
        sys.path.pop(0)
    binary = directory / "logs/00000001.BIN"
    client_file = directory / "results.json"
    client = json.loads(client_file.read_text(encoding="utf8"))
    assert client["passed"] and not client["errors"] and client["binary_sha256"] == BUILD
    assert all(check["passed"] for check in client["checks"].values())
    stream = mavutil.mavlink_connection(str(binary))
    parameter, fixes, arm, modes, versions = [], [], [], [], set()
    gps_samples = Counter()
    estimator = defaultdict(list)
    masks = defaultdict(Counter)
    faults = defaultdict(Counter)
    try:
        while True:
            item = stream.recv_match(type=["PARM", "VER", "ARM", "MODE", "GPS", "XKF4"])
            if item is None:
                break
            kind = item.get_type()
            if kind == "PARM" and item.Name == "SIM_GPS1_ENABLE":
                change(parameter, item.TimeUS, int(item.Value))
            elif kind == "VER":
                versions.add(item.FWS)
                assert item.GH == int("72b23820", 16)
            elif kind == "ARM":
                change(arm, item.TimeUS, item.ArmState)
            elif kind == "MODE":
                change(modes, item.TimeUS, [item.Mode, item.Rsn])
            elif kind == "GPS" and item.I == 0:
                change(fixes, item.TimeUS, [item.Status, item.NSats])
                gps_samples[str(item.Status)] += 1
            elif kind == "XKF4":
                core = str(item.C)
                change(estimator[core], item.TimeUS, item.GPS)
                masks[core][str(item.GPS)] += 1
                faults[core][str(item.FS)] += 1
    finally:
        stream.close()
    assert versions == {"ArduCopter V4.8.0-dev (72b23820)"}
    assert set(estimator) == {"0", "1"} and estimator["0"] == estimator["1"]
    assert masks["0"] == masks["1"] and faults["0"] == faults["1"]
    assert set(faults["0"]) == {"0"} and [s for _, s in arm][:1] == [1]
    assert [s[0] for _, s in modes] == [4, 9]
    events = client.get("events", [])
    result = {
        "archive": directory.name, "bin_sha256": file_hash(binary),
        "client_json_sha256": file_hash(client_file), "firmware": sorted(versions)[0],
        "gps_enable_changes": parameter, "gps_fix_satellite_changes": fixes,
        "gps_status_counts": dict(gps_samples), "arm_state_changes": arm,
        "mode_reason_changes": modes, "xkf4_gps_changes_by_core": dict(estimator),
        "xkf4_gps_counts_by_core": dict(masks), "xkf4_fs_counts_by_core": dict(faults),
        "client_ekf_status_report_counts": dict(Counter(str(e["flags"]) for e in events if e["type"] == "EKF_STATUS_REPORT")),
    }
    if label == "nominal":
        assert [v for _, v in parameter] == [1] and list(gps_samples) == ["6"]
        assert set(masks["0"]) == {"0"} and modes[-1][1] == [9, 2]
        return result
    assert [v for _, v in parameter] == [1, 0, 1]
    assert [v for _, v in fixes] == [[6, 10], [1, 3], [6, 10]]
    flag = estimator["0"]
    assert [v for _, v in flag] == [0, 512, 0]
    assert arm[0][0] < parameter[1][0] <= fixes[1][0] <= flag[1][0]
    assert flag[1][0] < parameter[2][0] <= fixes[2][0] <= flag[2][0]
    disabled = next(e["seconds"] for e in events if e["type"] == "gps_disable_confirmed")
    restored = next(e["seconds"] for e in events if e["type"] == "gps_restore_confirmed")
    assert any(e["type"] == "HEARTBEAT" and e["armed"] and e["mode"] == 4 and e["seconds"] < disabled for e in events)
    assert any(e["type"] == "GPS_RAW_INT" and e["fix_type"] == 1 and disabled <= e["seconds"] <= restored for e in events)
    assert any(e["type"] == "GPS_RAW_INT" and e["fix_type"] == 6 and restored <= e["seconds"] for e in events)
    assert all(e["type"] != "SYS_STATUS" for e in events)
    if label == "extended":
        assert modes[-1][1] == [9, 6] and flag[1][0] < modes[-1][0] < arm[-1][0] < parameter[2][0]
        assert arm[-1][1] == 0
    else:
        assert modes[-1][1] == [9, 2] and flag[2][0] < modes[-1][0] < arm[-1][0]
        assert arm[-1][1] == 0
    return result


def collect():
    source_checks()
    return {label: decode(label, EVIDENCE / archive) for label, archive in CASES.items()}


def verify():
    observations = collect()
    assert observations == json.loads(SNAPSHOT.read_text(encoding="utf8")), "archived inputs or observations differ"
    return {
        "build_sha256": BUILD,
        "bad_fix_samples_per_core": {label: case["xkf4_gps_counts_by_core"]["0"].get("512", 0) for label, case in observations.items()},
        "total_samples_per_core": {label: sum(case["xkf4_fs_counts_by_core"]["0"].values()) for label, case in observations.items()},
        "nonzero_internal_fault_samples": 0,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true", help="write a snapshot from the three local input archives")
    if parser.parse_args().record:
        SNAPSHOT.write_text(json.dumps(collect(), sort_keys=True, indent=2) + "\n", encoding="utf8")
    print(json.dumps(verify(), indent=2))
