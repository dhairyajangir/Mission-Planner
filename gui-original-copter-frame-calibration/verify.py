"""Replay original calibration-page and frame-selector evidence offline."""
import argparse
import json
from pathlib import Path
import re
import runpy

ROOT = Path(__file__).resolve().parent
SHARED = runpy.run_path(str(ROOT.parent / "gui-original-copter-peripheral-views/verify.py"))
PAGES = {"esc": "ConfigESCCalibration", "frame": "ConfigFrameClassType", "compass-mot": "ConfigCompassMot"}


def verify():
    SHARED["PAGES"].clear()
    SHARED["PAGES"].update(PAGES)
    result = SHARED["inspect"](ROOT)
    if set(result["pages"]) != set(PAGES) or result["armed_heartbeats"]:
        raise ValueError("Missing disarmed page capture")
    log = (ROOT / "release.log").read_text(errors="replace")
    pattern = r"(?m)^Open MissionPlanner\.GCSViews\.ConfigurationView\.(\S+) (.+)$"
    opened = [(klass, label.strip()) for klass, label in re.findall(pattern, log)]
    result["opened_configuration_pages"] = [f"{klass} {label}" for klass, label in opened]
    if any(klass == "ConfigFrameType" for klass, label in opened):
        raise ValueError("Legacy frame page unexpectedly opened")
    menu = (ROOT / "windows-mandatory.txt").read_text()
    rows = re.findall(r'(?m)^\s*0x\w+ "\s*Frame Type": \(\)  172x30\+0\+\d+  \+86\+\d+\s*$', menu)
    if len(rows) != 1:
        raise ValueError(f"Found {len(rows)} attached Frame Type rows")
    result["frame_rows_in_mandatory_menu"] = len(rows)
    content = {"esc": ("ESC Calibration (AC3.3+)", "Calibrate ESCs"),
               "frame": ("Frame Class", "Other"),
               "compass-settled": ("Compass Motor Calibration", "Start")}
    result["confirmed_renders"] = {}
    for label, cues in content.items():
        tree = ROOT / f"windows-{label}.txt"
        text = tree.read_text()
        if not all(f'"{cue}"' in text for cue in cues):
            raise ValueError(f"Missing page controls in {label}")
        result["confirmed_renders"][label] = {
            "controls": list(cues),
            "image_sha256": SHARED["digest"](ROOT / f"{label}.png"),
            "tree_sha256": SHARED["digest"](tree),
        }
    if any(k in result["all_gcs_ids"] for k in ("23", "323")):
        raise ValueError("Outgoing parameter write found")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = verify()
    expected = ROOT / "verification.json"
    if args.check:
        if result != json.loads(expected.read_text()):
            raise SystemExit("Evidence differs")
    else:
        expected.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"{result['heartbeats']} disarmed heartbeats and {len(result['pages'])} page captures")
