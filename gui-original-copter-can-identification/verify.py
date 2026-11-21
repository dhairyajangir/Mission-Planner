"""Replay the original Copter Optional Hardware menu and two page captures."""
import argparse
import json
from pathlib import Path
import re
import runpy

ROOT = Path(__file__).resolve().parent
TOOLS = runpy.run_path(str(ROOT.parent / "gui-original-copter-peripheral-views/verify.py"))
PAGES = {"cube": "ConfigCubeID", "can": "ConfigDroneCAN"}

def inspect():
    TOOLS["PAGES"].clear()
    TOOLS["PAGES"].update(PAGES)
    result = TOOLS["inspect"](ROOT)
    if set(result["pages"]) != set(PAGES) or result["armed_heartbeats"]:
        raise ValueError("Missing connected disarmed selection")
    menu = (ROOT / "windows-optional.txt").read_text()
    labels = re.findall(r'(?m)^\s*0x\w+ "\s*(CubeID Update|DroneCAN/UAVCAN)": \(\)  172x30\+0\+\d+  \+86\+\d+\s*$', menu)
    if labels != ["CubeID Update", "DroneCAN/UAVCAN"]:
        raise ValueError(f"Unexpected attached Optional Hardware rows: {labels}")
    result["optional_menu_rows"] = labels
    cues = {"cube": ("Upload Custom Firmware", "Force 57600 baud", "Upload Firmware"),
            "can": ("Node ID / Name", "Hardware version/UID", "Inspector", "Exit SLCAN on leave?")}
    for label, names in cues.items():
        tree = (ROOT / f"windows-{label}.txt").read_text()
        if not all(f'"{name}"' in tree for name in names):
            raise ValueError(f"Missing identifying controls in {label}")
    if set(result["all_gcs_ids"]) & {"23", "323", "386", "387"}:
        raise ValueError("Parameter write or CAN data frame recorded")
    return result

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    observations = inspect()
    expected = ROOT / "verification.json"
    if args.check:
        if json.loads(expected.read_text()) != observations:
            raise SystemExit("Evidence differs")
    else:
        expected.write_text(json.dumps(observations, indent=2) + "\n", encoding="utf-8")
    print(observations["heartbeats"], "disarmed heartbeats;", observations["optional_menu_rows"])
