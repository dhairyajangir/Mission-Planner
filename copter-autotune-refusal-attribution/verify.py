"""Check archived AutoTune entry comparisons without executing the simulator runner."""
import ast
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "sitl-evidence/copter-crash-and-modes-autotune"
FIRST = BASE.with_name(BASE.name + "-run1-ground-1100-accepted-then-disarmed")
REFUSED = "Mode change to Autotune failed: init failed"


def results(folder):
    rows = json.loads((folder / "autotune-summary.json").read_bytes())
    notes = (folder / "autotune-notes.txt").read_text().splitlines()
    assert [json.loads(line.split(" RESULT ", 1)[1]) for line in notes if " RESULT " in line] == rows
    return {r["case"]: r for r in rows}, notes


def design():
    source = (ROOT / "research-tools/sitl-copter-autotune-entry.py").read_text()
    tree = ast.parse(source)
    matched, = [node for node in ast.walk(tree) if isinstance(node, ast.For) and
                ast.unparse(node.iter) == "('ALT_HOLD', 'LOITER')"]
    changed = [ast.unparse(n) for n in matched.body]
    assert changed.index("r.rc['thr'] = 1000") < next(i for i, s in enumerate(changed) if "tune_request(" in s)
    for marker in ("elif k == 'RC_CHANNELS':", "self.rc3_seen = msg.chan3_raw",
                   "elif k == 'COMMAND_ACK' and msg.command == 176:", "self.mode, self.armed = m, flight.is_armed(msg)",
                   "'rc3_seen_by_vehicle': r.rc3_seen", "self.rc['thr'], self.landed, self.vfr_thr"):
        assert marker in source


def main():
    design()
    rows, _ = results(BASE)
    with (BASE / "autotune-track.csv").open(newline="") as stream:
        track = list(csv.DictReader(stream))
    for mode, expected_altitudes, span in (("ALT_HOLD", (25.001, 24.293), 1.981),
                                          ("LOITER", (25.649, 22.868), 1.980)):
        prefix = "air-from-" + mode.lower()
        normal, low = rows[prefix], rows[prefix + "-thr1000-1.5s"]
        assert (normal["alt_before"], low["alt_before"]) == expected_altitudes
        for row, readback in ((normal, 1500), (low, 1000)):
            assert row["from_mode_actual"] == row["requested_from"] == mode
            assert row["thr_pwm"] == row["rc3_seen_by_vehicle"] == readback
            assert row["armed_before"] and row["armed_after_request_2s"]
            assert row["landed_state_before(1=ground,2=air)"] == 2
        assert normal["accepted"] and normal["acks"] == [0] and normal["mode_after"] == "AUTOTUNE"
        assert "AutoTune: Started" in normal["texts"] and "AutoTune: Stopped" in normal["exit_texts"]
        assert not low["accepted"] and low["acks"] == [4] and low["texts"] == [REFUSED] and low["mode_after"] == mode
        samples = [r for r in track if r["case"] == low["case"]]
        assert len(samples) == 100 and all(r["mode"] == mode and r["landed_state"] == "2" for r in samples)
        assert round(float(samples[-1]["seconds"]) - float(samples[0]["seconds"]), 3) == span
        print(f"{mode}: normal accepted, negative refused, {len(samples)} collector samples over {span:.3f} s")

    first, notes = results(FIRST)
    labels = {k for k in first if k.startswith("air-")}
    assert labels == {"air-from-alt_hold-thr1000-1.5s", "air-from-loiter-thr1000-1.5s",
                      "air-reentry-1", "air-reentry-2"}
    assert all(first[k]["alt_before"] == -0.006 and first[k]["acks"] == [4] for k in labels)
    assert len([n for n in notes if "skipping " in n and "armed=False alt=-0.006" in n]) == 9
    print("First run: nine regular airborne cases skipped; four air-labelled requests recorded near zero altitude")


if __name__ == "__main__":
    main()
