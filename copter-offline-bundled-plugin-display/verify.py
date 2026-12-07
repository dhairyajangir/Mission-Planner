"""Match the bundled HUD source, stock loader route, matched profile control and screen crops."""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import re
import runpy
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from PIL import Image


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
NAME = "example9-hudonoff.cs"
LABELS = ["Heading", "Speed", "Alt", "Connection", "X-Track", "Roll/Pitch", "GPS",
          "Battery", "Battery2", "EKF", "Vibe", "Prearm Status", "AOA"]


def inspect(out, il):
    route = (HERE / "release-route.txt").read_text()
    if il:
        reader = runpy.run_path(str(ROOT / "gui-original-copter-osd/read_registration.py"))["inspect"]
        reader.__globals__["HERE"] = HERE
        assert reader() == route
    assert all(s in route for s in ["::get_FDMenuHud()", "FlightData::contextMenuStripHud", "CodeGenRoslyn::BuildCode(", "Plugin::Loaded()"])
    with ZipFile(ROOT / "mission-planner-portable.zip") as archive:
        code = archive.read("plugins/" + NAME)
        executable = hashlib.sha256(archive.read("MissionPlanner.exe")).hexdigest()
        assert executable in route
    assert code == (ROOT / "mission-planner-1.3.83-source/Plugins" / NAME).read_bytes()
    assert hashlib.sha256(code).hexdigest() == "f1cfaa0c2ce26cd03522c142a52eb648e32185f9d25144016ba4178e293e6b4f"
    source = code.decode("utf-8-sig")
    assert 'new ToolStripMenuItem("HUD Items")' in source and "Host.FDMenuHud.Items" in source
    assert re.findall(r'\{"\w+", "(.*?)"\}', source) == LABELS
    with (ROOT / "coverage/plugin-catalogue.csv").open(encoding="utf-8-sig", newline="") as stream:
        catalogue = list(csv.DictReader(stream))
    assert len(catalogue) == 39 and sum(r["kind"] == "project" for r in catalogue) == 5
    entry, = [r for r in catalogue if r["plugin"] == "example9-hudonoff"]
    assert entry["host_calls"] == "FDMenuHud"
    disabled = {}
    results = {}
    for case in ("enabled", "disabled"):
        base = out / case
        for stage in ("before", "after"):
            stock = json.loads((base / f"archive-{stage}.json").read_text())
            assert stock["release_files"] == stock["matching"] == 1317 and not stock["changed"] and not stock["missing"]
        settings = ET.parse(base / "initial-user-config.xml").getroot()
        assert [el.tag for el in settings] == ["DisabledPlugins"]
        disabled[case] = set(settings.findtext("DisabledPlugins").split(";"))
        interfaces = (base / "interfaces.txt").read_text().splitlines()[2:]
        assert [s.split(":")[0].strip() for s in interfaces] == ["lo"]
        log = gzip.open(base / "release.log.gz", "rt", errors="replace").read()
        initialized = "Plugin Init HUD 0.2 by Michael Oborne" in log
        assert initialized == (case == "enabled")
        if initialized:
            assert "CodeGenRoslyn: /opt/mp/plugins/" + NAME in log
        else:
            assert "Plugin " + NAME + " is disabled in config.xml" in log
        rows = {}
        for stage in ("hud-menu", "hud-items", "hud-settled"):
            with Image.open(base / (stage + ".png")) as image:
                assert image.size == (1280, 800)
                img = image.convert("RGB")
                rows[stage] = hashlib.sha256(img.crop((235, 236, 700, 730)).tobytes()).hexdigest()
        tree = (base / "windows-hud-settled.txt").read_text(errors="replace")
        assert ("194x290+469+415" in tree) == initialized
        if initialized:
            with Image.open(base / "hud-settled.png") as image:
                popup = image.convert("RGB")
                # Each row has the same 14 black pixels in its visible checkmark.
                ticks = []
                for i in range(len(LABELS)):
                    crop = popup.crop((474, 420 + 22*i, 491, 436 + 22*i))
                    ticks.append(sum(n for n, rgb in crop.getcolors(272) if rgb == (0, 0, 0)))
                assert ticks == [14] * len(LABELS)
            rows["row_checkmark_pixels"] = ticks
        results[case] = rows
    assert disabled["disabled"] - disabled["enabled"] == {NAME}
    assert not disabled["enabled"] - disabled["disabled"]
    assert results["enabled"]["hud-settled"] != results["disabled"]["hud-settled"]
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=HERE)
    parser.add_argument("--replay-il", action="store_true")
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    result = inspect(args.out, args.replay_il)
    manifest = HERE / "observations.json"
    if args.record:
        manifest.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    else:
        assert result == json.loads(manifest.read_text())
    print("Stock source and loader, matched menus, profiles and release checks passed.")
