"""Check the firmware notice, menus in both connection states, and recorded traffic."""
import argparse
import json
from pathlib import Path
import re
import runpy

ROOT = Path(__file__).resolve().parent
DISCONNECTED = ROOT.parent / "gui-original-mono-evidence-20261122/disconnected"
SHARED = runpy.run_path(str(ROOT.parent / "gui-original-copter-peripheral-views/verify.py"))

def menu(directory):
    tree = (directory / "windows-setup.txt").read_text()
    return re.findall(r'(?m)^\s*0x\w+ "(Install Firmware[^"]*)": \(\)  172x30\+0\+\d+  \+86\+\d+\s*$', tree)

def verify():
    SHARED["PAGES"].clear()
    SHARED["PAGES"]["firmware"] = "ConfigFirmwareDisabled"
    result = SHARED["inspect"](ROOT)
    result["menus"] = {"connected": menu(ROOT), "disconnected": menu(DISCONNECTED)}
    if result["menus"] != {"connected": ["Install Firmware"], "disconnected": ["Install Firmware", "Install Firmware Legacy"]}:
        raise ValueError("Firmware menus differ")
    for run in (ROOT, DISCONNECTED):
        log = (run / "release.log").read_text(errors="replace")
        entries = re.findall(r"(?m)^Open MissionPlanner\.GCSViews\.ConfigurationView\.(ConfigFirmware\w*) ", log)
        if entries != (["ConfigFirmwareDisabled"] if run == ROOT else []):
            raise ValueError(f"Unexpected firmware page activations in {run.name}")
    if not result["pages"].get("firmware") or result["armed_heartbeats"]:
        raise ValueError("Missing disarmed page evidence")
    if "You cannot load new firmware while connected via MAVLink" not in (ROOT / "windows-firmware.txt").read_text():
        raise ValueError("Connected notice missing")
    result["prior_disconnected_evidence_sha256"] = {
        name: SHARED["digest"](DISCONNECTED / name) for name in ("setup.png", "windows-setup.txt", "release.log")}
    return result

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = verify()
    expected = ROOT / "verification.json"
    if args.check:
        if json.loads(expected.read_text()) != data:
            raise SystemExit("Evidence differs")
    else:
        expected.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(data["heartbeats"], "disarmed heartbeats;", data["menus"])
