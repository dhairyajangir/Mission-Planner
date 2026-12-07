"""Replay the two idle setup displays and reject vehicle writes or actuator commands."""
import argparse
import json
from pathlib import Path
import re
import runpy

ROOT = Path(__file__).resolve().parent
SHARED = runpy.run_path(str(ROOT.parent / "gui-original-copter-peripheral-views/verify.py"))
PAGES = {"motor": "ConfigMotorTest", "parachute": "ConfigHWParachute"}

def inspect():
    SHARED["PAGES"].clear()
    SHARED["PAGES"].update(PAGES)
    result = SHARED["inspect"](ROOT)
    if set(result["pages"]) != set(PAGES) or result["armed_heartbeats"] or not result["heartbeats"]:
        raise ValueError("Missing disarmed vehicle or selection evidence")
    menu = (ROOT / "windows-optional.txt").read_text()
    rows = re.findall(r'(?m)^\s*0x\w+ "\s*(Motor Test|Parachute)": \(\)  172x30\+0\+\d+  \+86\+\d+\s*$', menu)
    if rows != ["Motor Test", "Parachute"]:
        raise ValueError("Expected optional hardware menu items")
    if set(result["all_gcs_ids"]) & {"23", "323", "139", "140"}:
        raise ValueError("Parameter write or actuator target recorded")
    if set(result["gcs_commands"]) & {"176", "179", "183", "184", "185", "208", "209", "211", "400"}:
        raise ValueError("Unexpected control command")
    result["optional_menu"] = rows
    cues = {"motor": ("Test motor A", "Test motor D", "Stop all motors"),
            "parachute": ("Enable (AC3.3+)", "Min Alt (m)", "Resting PWM")}
    for label, names in cues.items():
        tree = (ROOT / f"windows-{label}.txt").read_text()
        if not all(f'"{name}"' in tree for name in names):
            raise ValueError(f"Missing identifying controls in {label}")
    result["settled_parachute_selection_sha256"] = SHARED["digest"](ROOT / "lower-again.png")
    return result

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = inspect()
    expected = ROOT / "verification.json"
    if args.check:
        if json.loads(expected.read_text()) != result:
            raise SystemExit("Evidence differs")
    else:
        expected.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(result["heartbeats"], "disarmed heartbeats;", result["optional_menu"])
