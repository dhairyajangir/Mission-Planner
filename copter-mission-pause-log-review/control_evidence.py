"""Read the two archived DataFlash files and compare the pause input and vertical targets."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parent / "sitl-evidence"
sys.path.insert(0, str(ARCHIVE / "python"))
from pymavlink import mavutil

CASES = {"rejected": "archive-copter-mission-resume", "resumed": "archive-copter-mission-loiter-centered"}
TYPES = ["MODE", "MSG", "EV", "ERR", "PARM", "CTUN", "RCIN"]


def measure(case, directory, previous):
    path = ARCHIVE / directory
    log = path / "logs/00000001.BIN"
    assert hashlib.sha256(log.read_bytes()).hexdigest() == previous["log_sha256"]
    client_bytes = (path / "results.json").read_bytes()
    assert hashlib.sha256(client_bytes).hexdigest() == previous["client_sha256"]
    client = json.loads(client_bytes)
    start, end = previous["start_us"], previous["end_us"]
    params, input_values, control, events = {}, [], [], []
    stream = mavutil.mavlink_connection(str(log))
    try:
        while True:
            msg = stream.recv_match(type=TYPES)
            if msg is None:
                break
            kind, time = msg.get_type(), msg.TimeUS
            if kind == "PARM" and time <= start:
                params[msg.Name] = msg.Value
            if not start <= time <= end:
                continue
            if kind == "RCIN":
                input_values.append((time, msg.C3))
            elif kind == "CTUN":
                control.append({"time_us": time, "target_m": msg.DAlt, "estimate_m": msg.Alt,
                                "target_climb_mps": msg.DCRt, "climb_mps": msg.CRt})
            elif kind == "MODE":
                events.append([time, kind, msg.ModeNum, msg.Rsn])
            elif kind == "MSG":
                events.append([time, kind, msg.Message])
            elif kind == "EV":
                events.append([time, kind, msg.Id])
            elif kind == "ERR":
                events.append([time, kind, msg.Subsys, msg.ECode])
    finally:
        stream.close()
    assert params["RCMAP_THROTTLE"] == 3 and params["RC3_REVERSED"] == 0
    assert len(input_values) == len(control) == previous["samples"]
    assert [x[0] for x in input_values] == [row["time_us"] for row in control]
    counts = Counter(str(v) for _, v in input_values)
    near = min(control, key=lambda x: abs(x["time_us"] - start - 2_000_000))
    assert events[0] == [start, "MODE", 5, 2]
    if case == "rejected":
        assert counts == {"1000": 53} and near["target_m"] < 2.1 and near["target_climb_mps"] < -2.3
        land, = [r[0] for r in events if r[1:] == ["EV", 18]]
        assert previous["ground_contact_us"] < land < end < previous["disarm_us"]
        assert any(r == [end, "MSG", "Auto: Missing Takeoff Cmd"] for r in events)
        assert not any(r[1:3] == ["MODE", 3] for r in events)
    else:
        assert counts == {"1500": 52}
        assert client["checks"]["throttle_override_observed"]["samples_pwm"] == [1500] * 20
        assert all(4.9899 < r["target_m"] < 4.9901 for r in control)
        assert events[-1] == [end, "MODE", 3, 2] and end < previous["ground_contact_us"]
    return params, {"rc3_histogram": counts, "first_sample": control[0], "nearest_two_seconds": near,
                    "last_sample": control[-1],
                    "target_altitude_range_m": [min(r["target_m"] for r in control), max(r["target_m"] for r in control)],
                    "mode_status_and_events": events}


def review():
    previous = json.loads((HERE / "observations.json").read_text())
    params, cases = {}, {}
    for key, name in CASES.items():
        params[key], cases[key] = measure(key, name, previous[key])
    assert params["rejected"] == params["resumed"] and len(params["rejected"]) == 1431
    canonical = json.dumps(params["rejected"], sort_keys=True, separators=(",", ":")).encode()
    return {"distinct_pre_pause_parameter_names": len(params["rejected"]),
            "identical_pre_pause_parameters_sha256": hashlib.sha256(canonical).hexdigest(), "cases": cases}


if __name__ == "__main__":
    if sys.flags.optimize:
        raise ValueError("Keep assertions enabled")
    data = review()
    dest = HERE / "control-evidence.json"
    if sys.argv[1:] == ["--capture"]:
        with dest.open("x", encoding="utf-8") as f:
            f.write(json.dumps(data, indent=2) + "\n")
    assert data == json.loads(dest.read_text(encoding="utf-8"))
    print("PASS: identical 1,431 pre-pause parameters, 105 paired input/target samples, mode reasons and landing events")
