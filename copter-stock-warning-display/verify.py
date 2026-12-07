"""Validate the two archived disconnected DATA captures; no application launch."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from PIL import Image, ImageChops


HERE = Path(__file__).resolve().parent
EXPECTED = {"equal": "EQ", "greater": "GT"}
PANEL = (92, 418, 381, 669)
TILE = (98, 424, 233, 499)
GOLD = (255, 215, 0)
DEFAULT = (38, 39, 40)


def verify():
    archive = HERE.parent / "mission-planner-portable.zip"
    archive_hash = hashlib.sha256(archive.read_bytes()).hexdigest()
    with ZipFile(archive) as z:
        exe_hash = hashlib.sha256(z.read("MissionPlanner.exe")).hexdigest()
        files = sum(not i.is_dir() for i in z.infolist())
    assert files == 1317
    screens = {}
    for case, comparison in EXPECTED.items():
        base = HERE / case
        report = json.loads((base / "archive-comparison.json").read_text())
        assert report["archive_sha256"] == archive_hash
        assert report["matching"] == report["release_files"] == files
        assert report["missing"] == report["changed"] == []
        assert len(report["added"]) == 2 and all(n.endswith("MissionPlanner.log") for n in report["added"])
        xml = (base / "warnings.xml").read_bytes()
        rule, = ET.fromstring(xml)
        assert {x.tag: x.text for x in rule} == {
            "Name": "alt", "Warning": "0", "type": "Coloring", "RepeatTime": "0",
            "ConditionType": comparison, "Text": "Altitude display comparison", "color": "Gold",
        }
        log = (base / "observation.log").read_text()
        assert hashlib.sha256(xml).hexdigest() in log and exe_hash in log
        interfaces = re.findall(r"^\s*([a-z0-9]+):\s+\d", log, re.M)
        assert interfaces == ["lo"]
        stamps = re.findall(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$", log, re.M)
        a,b = [datetime.strptime(s,"%Y-%m-%dT%H:%M:%SZ") for s in stamps[-2:]]
        assert (b-a).total_seconds() >= 3
        release = (base / "release-excerpt.log").read_text()
        assert "appload time" in release and "FW Desc Mono 6.8.0.105" in release
        assert "Failed to read Warning" not in release
        assert '"Mission Planner 1.3.83 build 1.3.9384.38258"' in (base / "windows.txt").read_text()
        first, later = [Image.open(base / name).convert("RGB") for name in ("data.png", "data-later.png")]
        assert first.size == later.size == (1280, 800)
        assert ImageChops.difference(first.crop(PANEL), later.crop(PANEL)).getbbox() is None
        screens[case] = first
    yes, no = screens["equal"], screens["greater"]
    assert yes.crop(TILE).getcolors() == [(10125, GOLD)]
    assert no.crop(TILE).getcolors() == [(10125, DEFAULT)]
    assert no.crop(PANEL).getcolors() == [(72539, DEFAULT)]
    assert ImageChops.difference(yes.crop(PANEL), no.crop(PANEL)).getbbox() == (6, 6, 141, 81)
    return dict(release_files=files, frames=4, equal_gold_pixels=10125, greater_gold_pixels=0)


if __name__ == "__main__":
    print(verify())
