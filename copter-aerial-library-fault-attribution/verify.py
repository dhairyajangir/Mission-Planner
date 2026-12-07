"""Verify the scope and archived AP_DAL origin-record ordering comparison."""
import argparse
import ast
import csv
import gzip
import hashlib
import json
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SRC = ROOT / "ardupilot-source/ardupilot-master"
DATA = ROOT / "sitl-evidence/autotest"
CASE = "ReplayOriginFrame"
LIBRARIES = ["AP_Stats", "AP_TECS", "AP_L1_Control", "AP_Landing", "APM_Control",
             "AP_InertialNav", "AP_DAL", "AP_RPM", "AP_GroundEffect", "AP_ICEngine",
             "AP_Quicktune", "AC_InputManager", "AP_Navigation", "AP_ROMFS"]
PIN = "72b238201f5ea3b556e3809b2ec704fcf701474a"


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def collect():
    provenance = json.loads((ROOT / "ardupilot-source/archive-provenance.json").read_bytes())
    assert provenance["git_tree_response_sha"] == PIN and provenance["mismatches"] == []
    trace = (ROOT / "ArduPilot-Aerial-Library-Execution-Trace.md").read_text(encoding="utf-8")
    section = trace.split("## Results by library", 1)[1].split("##", 1)[0]
    assert re.findall(r"^\| `([^`]+)` \|", section, re.M) == LIBRARIES
    modes = ["ModeAcro_Heli", "ModeGuidedCustom"]
    assert all(m in trace for m in modes)
    source = SRC / "Tools/autotest/arducopter.py"
    fn, = [n for n in ast.walk(ast.parse(source.read_text(encoding="utf-8")))
           if isinstance(n, ast.FunctionDef) and n.name == CASE]
    function = ast.unparse(fn)
    for check in ["'GPS1_TYPE': 0", "'LOG_REPLAY': 1", "assert_receive_message('GLOBAL_POSITION_INT')",
                  "set_gps_global_origin_send", "['RFRH', 'RFRF', 'RSO2', 'RSO3']",
                  "if mtype == 'RFRH':\n            frame_open = True",
                  "elif mtype == 'RFRF':\n            frame_open = False",
                  "if frame_open:", "if counts.get(mtype, 0) == 0:", "if len(in_frame):"]:
        assert check in function, check
    writers = SRC / "libraries/AP_DAL/AP_DAL.cpp"
    cpp = writers.read_text(encoding="utf-8")
    end = cpp.split("void AP_DAL::end_frame(void)", 1)[1].split("\n}", 1)[0]
    assert "if (_RFRF.frame_types != 0)" in end and "WRITE_REPLAY_BLOCK(RFRF, _RFRF)" in end
    inputs = [source, writers]
    for n in [2, 3]:
        caller = SRC / f"libraries/AP_NavEKF{n}/AP_NavEKF{n}.cpp"
        inputs.append(caller)
        assert f"log_SetOriginLLH{n}(loc);" in caller.read_text(encoding="utf-8")
        body = cpp.split(f"void AP_DAL::log_SetOriginLLH{n}(const Location &loc)", 1)[1].split("\n}", 1)[0]
        assert body.index("end_frame();") < body.index(f"WRITE_REPLAY_BLOCK(RSO{n}, pkt)")
    final = DATA / "autotest-final.csv"
    records = DATA / "autotest-results.csv"
    log = DATA / "Copter-rerun1.log.gz"
    inputs.extend([final, records, log])
    rows = [r for r in read_csv(final) if r["vehicle"] == "Copter" and r["test"] == CASE]
    assert len(rows) == 1 and rows[0]["runs"] == "Copter-speedup8-rerun1:PASSED"
    assert rows[0]["final_result"] == "PASSED"
    row, = [r for r in read_csv(records) if r["label"] == "Copter-speedup8-rerun1" and r["test"] == CASE]
    assert row["result"] == "PASSED" and row["description"] == ast.get_docstring(fn)
    assert row["log"] == "Copter-rerun1.log"
    with gzip.open(log, "rt", errors="replace") as stream:
        lines = stream.read().splitlines()
    fw = "ArduCopter V4.8.0-dev (15a10bb4)"
    assert any(fw in l for l in lines)
    markers = {
        189210: "########## ReplayOriginFrame (",
        189238: "AP: EKF3 IMU0 origin set",
        189276: "Received wanted PARAM_VALUE GPS1_TYPE=1.000000",
        189292: "GPS1_TYPE is now 0.000000",
        189296: "LOG_REPLAY is now 1.000000",
        189312: "Starting sketch 'ArduCopter'",
        189384: "AP: EKF2 IMU0 origin set",
        189386: "AP: EKF3 IMU0 origin set",
        189468: "Origin messages:",
        189518: "GPS1_TYPE is now 1.000000",
        189522: "LOG_REPLAY is now 0.000000",
        189601: 'PASSED: "ReplayOriginFrame (',
    }
    observations = []
    for i, text in markers.items():
        assert text in lines[i - 1]
        observations.append({"line": i, "text": lines[i - 1]})
    m = re.search(r"Origin messages: (\{.*?\}), logged inside a frame: (\{.*?\})$", lines[189467])
    count, in_frame = (ast.literal_eval(v) for v in m.groups())
    assert count == {"RSO2": 2, "RSO3": 1} and in_frame == {}
    return {"trace_libraries": LIBRARIES, "trace_modes": modes, "source_pin": PIN, "transcript_banner": fw,
            "case": CASE, "library": "AP_DAL", "origin_records": count, "inside_open_frames": in_frame,
            "observations": observations,
            "sha256": {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}}


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--record", action="store_true")
    args = cli.parse_args()
    result = collect()
    path = HERE / "observations.json"
    if args.record:
        path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    else:
        assert result == json.loads(path.read_bytes())
    print("Verified AP_DAL origin records from the retained Copter case: RSO2=2, RSO3=1, inside an open frame=0.")
