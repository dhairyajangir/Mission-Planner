"""Check the Mission Planner radio control and distinguish its standalone host."""
import argparse
from collections import Counter
from datetime import datetime
import gzip
import json
from pathlib import Path, PurePosixPath
import re
import runpy
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
SHARED = runpy.run_path(str(ROOT.parent / "gui-original-copter-peripheral-views/verify.py"))

def inspect():
    SHARED["PAGES"].clear()
    result = SHARED["inspect"](ROOT)
    if result.get("armed_heartbeats") != 0 or not result.get("heartbeats"):
        raise ValueError("Missing disarmed vehicle evidence")
    if "Open MissionPlanner.Radio.Sikradio Sik Radio" not in (ROOT / "release.log").read_text(errors="replace"):
        raise ValueError("Embedded radio page activation missing")
    menu = (ROOT / "windows-optional.txt").read_text()
    if not re.search(r'"\s*Sik Radio": \(\)  172x30\+0\+\d+  \+86\+\d+', menu):
        raise ValueError("Missing radio menu row")
    ts = re.search(r"(?m)^(\S+Z): click \([^)]*\) label sik$", (ROOT / "observation.log").read_text()).group(1)
    start = datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    data = gzip.decompress((ROOT / "vehicle.tlog.gz").read_bytes())
    result["outgoing_first_6s"] = dict(Counter(str(k) for t,k in SHARED["outbound_frames"](data) if start <= t < start+6))
    with ZipFile(ROOT.parent / "mission-planner-portable.zip") as archive:
        result["archive_sik_named_executables_or_dlls"] = [p for p in archive.namelist()
            if "sik" in PurePosixPath(p.lower()).name and p.lower().endswith((".exe", ".dll"))]
    result["reviewed_sha256"] = {name: SHARED["digest"](ROOT / name) for name in
        ("sik.png", "windows-sik.txt", "sik-settled.png", "windows-sik-settled.txt", "optional.png", "windows-optional.txt")}
    settled = (ROOT / "windows-sik-settled.txt").read_text()
    for cue in ("Load Settings", "Save Settings", "Net ID", "Air Speed", "Upload Firmware (custom)"):
        if f'"{cue}"' not in settled:
            raise ValueError(f"Missing settled control {cue}")
    return result

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = inspect()
    expected = ROOT / "verification.json"
    if args.check:
        if json.loads(expected.read_text()) != data:
            raise SystemExit("Evidence differs")
    else:
        expected.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(data["heartbeats"], "disarmed heartbeats;", data["outgoing_first_6s"])
