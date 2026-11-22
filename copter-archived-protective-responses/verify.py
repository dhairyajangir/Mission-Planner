"""Check archived simulator observations. This verifier only reads files."""

import csv
import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parent / "sitl-evidence"
FAULTS = ARCHIVE / "copter-fault-batch-a"
CASES = {
    "zigzag-gps-loss": "ZIGZAG",
    "fence-backup-gps-loss": "BRAKE",
    "fence-giveup-gps-loss": "GUIDED",
}


def review_case(name, initial_mode, digests):
    sources = {}
    for suffix in ("result.json", "notes.txt", "track.csv"):
        filename = f"{name}-{suffix}"
        data = (FAULTS / filename).read_bytes()
        assert hashlib.sha256(data).hexdigest() == digests[filename], filename
        sources[suffix] = data

    result = json.loads(sources["result.json"])
    notes = sources["notes.txt"].decode().splitlines()
    samples = list(csv.DictReader(sources["track.csv"].decode().splitlines()))
    assert result["case"] == name and result["sitl_exit_code"] == 0
    fault_time = result["t_fault"]
    assert any(row["mode"] == initial_mode and row["armed"] == "True"
               and float(row["seconds"]) < fault_time for row in samples)
    assert any(row["mode"] == "LAND" and float(row["seconds"]) > fault_time for row in samples)
    markers = [
        "SIM_GPS1_ENABLE := 0 echo 0",
        "vehicle: EKF Failsafe: changed to ",
        "SIM_GPS1_ENABLE := 1 echo 1",
        "vehicle: EKF Failsafe Cleared",
        "finish: armed=False mode=LAND",
    ]
    offsets = [next(i for i, line in enumerate(notes) if text in line) for text in markers]
    assert sorted(offsets) == offsets and len(set(offsets)) == len(markers), name

    if name == "zigzag-gps-loss":
        assert result["mode_before_fault"] == initial_mode and result["mode_after_fault"] == "LAND"
        assert any("ZigZag: moving to forward" in line for line in notes[:offsets[0]])
        assert any("ZigZag: moving to B (line 1/3)" in line for line in notes[offsets[0]:offsets[1]])
    else:
        assert result["after_gps_restore"]["mode"] == "LAND"
        assert any("Circle fence breached" in line for line in notes)
        assert any("changed to Altitude Hold Mode" in line for line in notes)
    summary = json.loads((HERE / "vehicle-messages.json").read_bytes())[name]
    assert summary["sample_count"] == len(samples)
    assert notes[-1].endswith("finish: " + summary["final_status"])
    for message in summary["messages"]:
        line = notes[message["source_line"] - 1]
        assert line.split("vehicle: ", 1)[1] == message["vehicle_text"]
    return len(samples)


def main():
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    digests = json.loads((HERE / "source-sha256.json").read_text())
    for case, mode in CASES.items():
        count = review_case(case, mode, digests)
        print(f"{case}: {count} archived samples, protective status and terminal disarm verified")
    control = ARCHIVE / "copter-crash-and-modes-zigzag" / "zigzag-summary.json"
    assert hashlib.sha256(control.read_bytes()).hexdigest() == digests["zigzag-summary.json"]
    normal, = (case for case in json.loads(control.read_bytes()) if case["case"] == "ab-east-forward-3lines")
    texts = [text for _, text in normal["texts"]]
    assert normal["finished"] and all(any(f"line {i}/3" in text for text in texts) for i in (1, 2, 3))
    assert texts[-1] == "ZigZag: manual control"


if __name__ == "__main__":
    main()
