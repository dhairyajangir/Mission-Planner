"""Regenerate the Copter file-to-observation map from existing captures; no vehicle connection."""
import argparse
import csv
import gzip
import io
import json
from pathlib import Path
import re
import runpy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
AP = ROOT / "ardupilot-source/ardupilot-master/ArduCopter"
SIM = ROOT / "sitl-evidence"
C = "autotest/Copter.log.gz"
R = "autotest/Copter-rerun1.log.gz"
H = "autotest-helicopter/Helicopter-rerun2.log.gz"


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def load(path):
    return json.loads((SIM / path).read_text(encoding="utf8"))


def collect():
    source_files = {p.stem for p in AP.glob("mode_*.cpp")}
    # Reuse the maintained enum/heartbeat/suite reconciliation for all public mode numbers.
    sections = runpy.run_path(str(ROOT / "research-tools/build-copter-scope.py"))["mode_observations"]()
    numbered = {}
    for line in sections:
        match = re.match(r"^\| (\d+) \| ([A-Z0-9_]+) \| ([^|]+) \|", line)
        if match:
            n, name, ground = match.groups()
            numbered[name] = (int(n), ground.strip())
    assert len(numbered) == 26 and any("26 were reported active" in s for s in sections)
    assert sum(v[1] == "Refused" for v in numbered.values()) == 8
    assert sum(v[1] == "Already active" for v in numbered.values()) == 1
    ground = [r for r in csv_rows(SIM / "mode-sweep/mode-sweep.csv") if r["vehicle"] == "ArduCopter" and r["mode_name"] in numbered]
    assert len(ground) == 26
    assert sum(r["ack_result"] == "0" and r["heartbeat_mode_after"] == r["mode"] != r["initial_mode"] for r in ground) == 17
    assert sum(r["ack_result"] == "4" and r["heartbeat_mode_after"] != r["mode"] for r in ground) == 8
    paths = {name: (SIM / name).relative_to(ROOT).as_posix() for name in (C, R, H)}
    logs = {name: gzip.decompress((SIM / name).read_bytes()).decode("utf8", errors="replace").splitlines() for name in paths}
    rows = {}

    def put(file, mode, level, detail, evidence, limit):
        assert file not in rows
        rows[file] = {"file": file + ".cpp", "mode": mode,
                      "id": numbered[mode][0] if mode in numbered else 100,
                      "ordinary_quad_ground": numbered[mode][1] if mode in numbered else "Separate scripted ID",
                      "observation": level, "observed": detail, "evidence": evidence, "remaining": limit}

    def suite(file, mode, log, marks, detail, limit):
        for n, marker in marks:
            assert marker in logs[log][n-1], (log, n, marker)
        put(file, mode, "scenario outcome", detail, paths[log] + " lines " + ",".join(str(n) for n, _ in marks), limit)

    # Source and transcript both matter. A named suite pass alone is insufficient.
    suite("mode_auto", "AUTO", C, [(151504,"Got mode AUTO"),(151534,"Reached command #2"),(151587,"Reached command #9"),(151674,'PASSED: "CopterMission ')],
          "AUTO reported, mission commands advanced in the same test.", "Other command branches and failures.")
    suite("mode_rtl", "RTL", C, [(182944,"Got mode RTL"),(182958,"Attained groundspeed"),(183040,'PASSED: "RTLSpeed ')],
          "RTL reported and the test measured ground speed.", "Other return branches and environments.")
    suite("mode_throw", "THROW", R, [(229391,"Got mode THROW"),(229464,"throw detected"),(229467,"uprighted"),(229654,'PASSED: "ThrowMode ')],
          "The vehicle reported THROW and the detection and upright phases.", "The phase messages are firmware observations.")
    suite("mode_flowhold", "FLOWHOLD", C, [(86398,"Got mode FLOWHOLD"),(86436,"Attained Altitude"),(86446,"Attained groundspeed"),(86891,'PASSED: "ModeFlowHold ')],
          "FLOWHOLD reported with measured altitude and ground speed.", "Other optical-flow conditions.")
    suite("mode_follow", "FOLLOW", C, [(208774,"Got mode FOLLOW"),(208784,"position delta=31.629415"),(208815,"position delta=2.309166"),(209011,'PASSED: "ModeFollow ')],
          "The test compared measured and expected position after FOLLOW entry.", "Other tracking conditions.")
    suite("mode_autorotate", "AUTOROTATE", H, [(7431,"AROT: Entry Phase"),(7432,"Got mode AUTOROTATE"),(7441,"Received expected text: arot: glide phase")],
          "Helicopter reported AUTOROTATE and progressed from entry to glide.", "No general touchdown or recovery claim.")
    suite("mode_autotune", "AUTOTUNE", R, [(9607,"Got mode AUTOTUNE"),(9837,"AutoTune: Success"),(9863,"original gains have been re-instated"),(10058,'PASSED: "AutoTune '),(10877,"tuned gains"),(10882,"set-original gains"),(10903,"Saved gains"),(10906,"post-disarm gains"),(10965,"post-reboot gains"),(11199,'PASSED: "AutoTuneAux ')],
          "Separate tests verified discard and persistence of the tuned roll gains.", "No real-aircraft performance or universal tuning quality.")
    gain = lambda n: re.search(r"P:([\d.]+) I:([\d.]+) D:([\d.]+)", logs[R][n-1]).groups()
    assert gain(10864) == gain(10882) and gain(10877) == gain(10906) == gain(10965) != gain(10882)
    tests = (AP.parent / "Tools/autotest/arducopter.py").read_text(encoding="utf8")
    assert all(s in tests for s in ("AUTOTUNE gains not discarded", "AUTOTUNE original gains not restored", "AUTOTUNE gains not present on reboot"))

    regular = "archive-copter-flight-3/results.json"
    flight = load(regular)
    assert flight["passed"] and all(v["passed"] for v in flight["checks"].values())
    assert flight["checks"]["guided_mode"]["mode"] == 4 and flight["checks"]["takeoff"]["peak_relative_alt_m"] > 3
    assert flight["checks"]["land_mode"]["mode"] == 9 and flight["checks"]["landed_and_disarmed"]["passed"]
    put("mode_guided","GUIDED","scenario outcome","GUIDED was confirmed and takeoff altitude was measured.","sitl-evidence/"+regular,"Other GUIDED command branches.")
    put("mode_land","LAND","scenario outcome","LAND was confirmed; the run ended landed and disarmed.","sitl-evidence/"+regular,"Other landing conditions.")

    flip = "copter-crash-and-modes-flip/flip-summary.json"
    cases = load(flip)
    assert any(r["flip_mode_seen"] and r["mode_after"] == r["from_mode"] and abs(r["peak_roll_rate_dps"]) > 0 for r in cases)
    assert any(not r["flip_mode_seen"] for r in cases)
    put("mode_flip","FLIP","scenario outcome","Attitude response and return to the prior mode in accepted cases; declined cases retained.","sitl-evidence/"+flip,"Scope is the recorded simulation.")
    zig = "copter-crash-and-modes-zigzag/zigzag-summary.json"
    legs = load("copter-crash-and-modes-zigzag/zigzag-legs.json")
    assert any(x["finished"] and any(z["case"] == x["case"] and z["legs"] for z in legs) for x in load(zig))
    put("mode_zigzag","ZIGZAG","scenario outcome","The run recorded completion and matched position samples for the legs.","sitl-evidence/"+zig+";sitl-evidence/copter-crash-and-modes-zigzag/zigzag-legs.json","Other mission variants.")

    air_path = "copter-air-modes/copter-air-modes.csv"
    air = csv_rows(SIM / air_path)
    for r in air:
        mode = r["mode"]
        assert r["reported_mode"] == mode and r["entered"] == "True" and float(r["sim_seconds"]) >= 8
        detail = f'{r["sim_seconds"]} s after entry; altitude {r["alt_min_m"]} to {r["alt_max_m"]} m, endpoint displacement {r["drift_start_to_end_m"]} m.'
        limit = "Short window; no full response envelope."
        if mode == "SMART_RTL":
            assert "FAILED:" in logs[R][211808-1] and "SMART_RTL_Repeat" in logs[R][211808-1]
            limit = "Repeat test separately failed its mode wait (Copter-rerun1 line 211808)."
        stem = "mode_althold" if mode == "ALT_HOLD" else "mode_" + mode.lower()
        put(stem,mode,"measured window",detail,"sitl-evidence/"+air_path,limit)

    for file, mode in (("mode_acro","ACRO"),("mode_guided_nogps","GUIDED_NOGPS"),("mode_systemid","SYSTEMID")):
        data = load("copter-untested-modes/modes-results.json")
        item, = [r for r in data["modes"] if r["mode"] == mode]
        assert item["accepted"] and item["armed_after"] and item["mode_after"] == mode and item["class"]+"::run" in data["hit"]
        put(file,mode,"entry or execution","Armed transition from "+item["mode_before"]+"; mode-specific run method hit.","sitl-evidence/copter-untested-modes/modes-results.json","Handling effect unmeasured in this capture.")
    heli = load("heli-flight/heli-results.json")
    for file, mode, symbol in (("mode_acro_heli","ACRO","ModeAcro_Heli"),("mode_stabilize_heli","STABILIZE","ModeStabilize_Heli")):
        assert symbol+"::run" in heli["hit"]
        assert any(r["mode"] == mode and r["mode_before"] == "AUTO" and r["accepted"] and r["armed_after"] for r in heli["modes"])
        put(file,mode,"entry or execution","Armed helicopter transition from AUTO; helicopter-specific run method hit.","sitl-evidence/heli-flight/heli-results.json","Helicopter handling effect unmeasured here.")
        rows[file]["ordinary_quad_ground"] = "Helicopter implementation"
    # Ground default and a named suite test are deliberately weaker than a measured behavior for this mode.
    assert numbered["STABILIZE"][1] == "Already active" and "Got mode STABILIZE" in logs[C][513]
    put("mode_stabilize","STABILIZE","entry or execution","Already active at ground sweep start; later suite confirms active state.","sitl-evidence/mode-sweep/mode-sweep.csv;"+paths[C]+" line 514","The starting state alone cannot establish a transition or its handling.")
    assert "Got mode AVOID_ADSB" in logs[C][2231] and "Arm: ADSB threat detected" in logs[C][215231]
    put("mode_avoid_adsb","AVOID_ADSB","entry or execution","Mode reported in the sweep; the separate AP_Avoidance test recorded an arming rejection.","sitl-evidence/mode-sweep/mode-sweep.csv;"+paths[C]+" lines 2232,215232,215416","That arming rejection does not establish an airborne avoidance response.")
    turtle = csv_rows(SIM / "copter-turtle-entry-recheck/turtle-entry.csv")
    assert [(r["ack_result"],r["custom_mode"]) for r in turtle] == [("4","0")]*3+[("0","28")]
    put("mode_turtle","TURTLE","entry or execution","Three deliberate ground rechecks recorded rejection, then one reported mode 28.","sitl-evidence/copter-turtle-entry-recheck/turtle-entry.csv","Self-righting outcome unmeasured.")
    custom = (SIM / "aerial-library-evidence/mode-messages.txt").read_text()
    assert "(79.6, 100, 100, 2), (82.2, 2, 2, 32)" in custom
    put("mode_guided_custom","Scripted custom","entry or execution","DataFlash logged custom ID 100, then mode 2; individual script output unmeasured.","sitl-evidence/aerial-library-evidence/custom-mode.json;sitl-evidence/aerial-library-evidence/mode-messages.txt","No generalization to other scripts.")
    assert set(rows) == source_files and len(rows) == 28 and numbered["AUTO_RTL"][0] == 27
    assert "Got mode AUTO_RTL" in logs[R][7981] and "Landing sequence start" in logs[R][7978]
    return [rows[k] for k in sorted(rows)]


def render(rows):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def verify():
    rows = collect()
    assert (HERE / "mode-audit.csv").read_text(encoding="utf8") == render(rows)
    counts = {label: sum(r["observation"] == label for r in rows)
              for label in ("scenario outcome","measured window","entry or execution")}
    assert list(counts.values()) == [11, 8, 9]
    return {"source_files":len(rows),"public_mode_ids":26,"public_modes_reported":26,"ground_refused":8,
            "ground_transitioned":17,"ground_already_active":1,"evidence_groups":counts}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true")
    if parser.parse_args().record:
        (HERE / "mode-audit.csv").write_text(render(collect()),encoding="utf8",newline="\n")
    print(json.dumps(verify(),indent=2))
