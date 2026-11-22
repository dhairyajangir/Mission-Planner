"""Join six recorded autotests to the pinned test bodies and firmware implementations."""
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
RUNS = ROOT / "sitl-evidence/autotest"
PIN = "72b238201f5ea3b556e3809b2ec704fcf701474a"
RUN = {"Copter": "Copter-speedup8-run1", "Sub": "Sub-speedup8"}
CASES = {
    "Copter": {
        "SurfaceTracking": ("AP_SurfaceDistance", ["set_analog_rangefinder_parameters", "Did not dip in altitude as expected"],
                            [(45449, "abs-alt-delta: 1.390000m")]),
        "SurfaceTracking2": ("AP_SurfaceDistance", ["SURFTRAK_GLDST", "SURFTRAK_GLSAM", "assert_altitude"],
                             [(46154, "SURFTRAK_GLDST is now 4.000000"), (46374, "SURFTRAK_GLSAM is now 0.000000")]),
        "SurfaceTrackingCornerCases": ("AP_SurfaceDistance", ["SURFTRAK_GLDST", "wait_altitude", "underslung tether"],
                                       [(185196, "Fly over building and come back"), (185317, "underslung tether")]),
    },
    "Sub": {
        "Surftrak": ("Sub SURFTRAK", ["change_mode(21)", "rangefinder target is"],
                     [(24399, "rangefinder target is 26.25 meters")]),
        "SimTerrainSurftrak": ("Sub SURFTRAK", ["change_mode(21)", "watch_true_distance_maintained"],
                               [(25100, "15.00 (+/- 1.50)"), (25221, "Max delta:0.64m")]),
        "SurfaceSensorless": ("Sub SURFACE", ["SIM_BARO_DISABLE", "wait_mode(\"SURFACE\")", "Baro-less Surface mode OK"],
                              [(41419, "Vehicle resurfaced"), (41423, "Baro-less Surface mode OK")]),
    },
}
FIRMWARE = {
    "ArduCopter/Copter.h": ["AP_SurfaceDistance rangefinder_state", "AP_SurfaceDistance rangefinder_up_state"],
    "ArduCopter/sensors.cpp": ["rangefinder_state.update();"],
    "ArduCopter/mode_loiter.cpp": ["copter.surface_tracking.update_surface_offset();"],
    "ArduCopter/surface_tracking.cpp": ["AP_SurfaceDistance &rf_state", "-rf_state.terrain_u_m"],
    "libraries/AP_SurfaceDistance/AP_SurfaceDistance.cpp": ["void AP_SurfaceDistance::update()", "parameters->glitch_alt"],
    "ArduSub/Sub.h": ["float rangefinder_terrain_offset_cm;", "} rangefinder_state ="],
    "ArduSub/sensors.cpp": ["void Sub::read_rangefinder()", "rangefinder_state.rangefinder_terrain_offset_cm =",
                            "sub.rangefinder_state.inertial_alt_cm - (sub.rangefinder_state.alt_filt.get() * 100)"],
    "ArduSub/mode.h": ["SURFTRAK =     21"],
    "ArduSub/mode.cpp": ["case Mode::Number::SURFTRAK:", "ret = &mode_surftrak;"],
    "ArduSub/mode_surftrak.cpp": ["void ModeSurftrak::update_surface_offset()", "sub.rangefinder_state.rangefinder_terrain_offset_cm"],
    "ArduSub/mode_surface.cpp": ["nobaro_mode = !sub.control_check_barometer();", "g2.surface_nobaro_thrust"],
}


def read_csv(name):
    with (RUNS / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def collect():
    provenance = json.loads((ROOT / "ardupilot-source/archive-provenance.json").read_bytes())
    assert provenance["git_tree_response_sha"] == PIN and provenance["mismatches"] == []
    final = read_csv("autotest-final.csv")
    executed = read_csv("autotest-results.csv")
    # Reconstruct all matches of the historical, case-sensitive "Surf" rule.
    historical = {(r["vehicle"], r["test"]) for r in final if "Surf" in r["test"]}
    extra = [("Helicopter", "rerun2"), ("Plane", "run1")]
    paths = [RUNS / name for name in ("autotest-final.csv", "autotest-results.csv")]
    for family, label in extra:
        path = RUNS.parent / ("autotest-" + family.lower()) / "autotest-results.csv"
        paths.append(path)
        with path.open(encoding="utf-8-sig", newline="") as stream:
            historical.update((family, r["test"]) for r in csv.DictReader(stream)
                              if r["label"] == label and "Surf" in r["test"])
    assert historical == {(v, t) for v, tests in CASES.items() for t in tests}
    seen = []
    runtime = {}
    for vehicle, cases in CASES.items():
        suite = SRC / "Tools/autotest" / ("ardu" + vehicle.lower() + ".py")
        log = RUNS / (vehicle + ".log.gz")
        paths += [suite, log]
        source = suite.read_text(encoding="utf-8")
        tree = ast.parse(source)
        source_lines = source.splitlines()
        with gzip.open(log, "rt", errors="replace") as stream:
            transcript = stream.read().splitlines()
        banner = "Ardu" + vehicle + " V4.8.0-dev (15a10bb4)"
        assert any(banner in line for line in transcript)
        runtime[vehicle] = banner
        for name, (owner, test_markers, scalar_markers) in cases.items():
            fn, = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == name]
            doc = ast.get_docstring(fn)
            body = "\n".join(source_lines[fn.lineno - 1:fn.end_lineno])
            assert all(marker in body for marker in test_markers), name
            result, = [r for r in executed if r["test"] == name and r["label"] == RUN[vehicle]]
            assert (result["log"], result["result"], result["description"]) == (vehicle + ".log", "PASSED", doc)
            summary, = [r for r in final if r["vehicle"] == vehicle and r["test"] == name]
            assert summary["final_result"] == "PASSED"
            assert summary["runs"] == RUN[vehicle] + ":PASSED"
            opening = f"########## {name} ({doc})"
            closing = f'PASSED: "{name} ({doc})"'
            first, = [i for i, line in enumerate(transcript, 1) if opening in line]
            last, = [i for i, line in enumerate(transcript, 1) if closing in line]
            observed = []
            for line_number, marker in scalar_markers:
                line = transcript[line_number - 1]
                assert first < line_number < last and marker in line
                observed.append({"line": line_number, "text": line})
            seen.append({"vehicle": vehicle, "case": name, "run": RUN[vehicle], "result": result["result"],
                         "attributed_path": owner, "test_source_line": fn.lineno,
                         "transcript_start": first, "transcript_pass": last, "observations": observed})
    for relative, markers in FIRMWARE.items():
        path = SRC / relative
        paths.append(path)
        assert all(marker in path.read_text(encoding="utf-8") for marker in markers), relative
    for path in (SRC / "ArduSub").rglob("*"):
        if path.suffix in {".cpp", ".h"}:
            assert re.search(r"\bAP_SurfaceDistance\b", path.read_text(encoding="utf-8")) is None
    hashes = {path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
    return {"pinned_source": PIN, "transcript_firmware_banners": runtime, "cases": seen, "sha256": hashes}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    findings = collect()
    target = HERE / "observations.json"
    if args.record:
        target.write_text(json.dumps(findings, indent=2) + "\n", encoding="utf-8")
    else:
        assert findings == json.loads(target.read_bytes())
    print("Verified six passed cases: three Copter AP_SurfaceDistance, two Sub SURFTRAK and one Sub SURFACE.")
