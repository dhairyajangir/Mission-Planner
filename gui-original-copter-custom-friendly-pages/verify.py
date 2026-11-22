"""Inspect the two private original-application sessions and their retained wire records."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import re
import runpy
from xml.etree import ElementTree

from PIL import Image


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WIRE = runpy.run_path(str(ROOT / "gui-original-copter-peripheral-views/verify.py"))


def stamp_file(path):
    return {stage: int(stamp) for stamp, stage in (line.split() for line in path.read_text().splitlines())}


def pixel_digest(path, rect):
    with Image.open(path) as shot:
        assert shot.size == (1280, 800)
        data = shot.convert("RGB").crop(rect).tobytes()
        return hashlib.sha256(data).hexdigest()


def menus(tree):
    return re.findall(r'^\s*0x[\da-f]+ "([^"]+)": \(\)  172x30\+0\+\d+\s+\+86\+\d+\s*$', tree, re.M)


def stock(folder):
    stages = stamp_file(folder / "stages.txt")
    for tag in ("before", "after"):
        archive = json.loads((folder / f"archive-{tag}.json").read_text())
        assert archive["matching"] == archive["release_files"] == 1317
        assert not archive["missing"] and not archive["changed"]
        assert archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    assert "custom.displayview" in archive["added"]
    assert "displayview" not in [node.tag for node in ElementTree.parse(folder / "initial-user-config.xml").getroot()]
    assert [l.split(":")[0].strip() for l in (folder / "interfaces.txt").read_text().splitlines()[2:]] == ["lo"]
    log = gzip.open(folder / "release.log.gz", "rt", errors="replace").read()
    assert "ENTER: MissionPlanner.Utilities.DisplayViewExtensions:Custom" in log
    assert "LEAVE: MissionPlanner.Utilities.DisplayViewExtensions:Custom" in log
    assert stages["planner"] <= stages["choices"] <= stages["custom"]
    region = (365, 597, 500, 617)
    combo = {name: pixel_digest(folder / (name + ".png"), region) for name in ("planner", "choices", "custom")}
    assert combo["planner"] != combo["custom"]
    return log, stages, combo


def wire(folder, stages):
    payload = gzip.decompress((folder / "vehicle.tlog.gz").read_bytes())
    outgoing = Counter(kind for _, kind in WIRE["outbound_frames"](payload))
    heartbeats, commands, ftp_ops = [], Counter(), Counter()
    for stamp, sid, cid, kind, body in WIRE["TOOLS"]["packets"](payload):
        if sid == 1 and cid == 1 and kind == 0:
            assert body[4:6] == bytes((2, 3)) and not body[6] & 128
            heartbeats.append(stamp / 1e6)
        if sid == 255 and kind in (75, 76):
            commands[int.from_bytes(body[28:30], "little")] += 1
        if sid == 255 and kind == 110:
            ftp_ops[body[3:].ljust(12, b"\0")[3]] += 1
    assert heartbeats and all(any(abs(t - v) <= 5 for t in heartbeats) for v in stages.values())
    assert not {11, 23, 38, 39, 41, 44, 45, 69, 70, 73, 126, 323}.intersection(outgoing)
    assert set(commands).issubset({511, 512, 520, 42428})
    assert set(ftp_ops).issubset({1, 2, 3, 4, 5, 14, 15})
    return {"disarmed_heartbeats": len(heartbeats), "outbound_ids": dict(outgoing), "command_ids": dict(commands), "ftp_opcodes": dict(ftp_ops)}


def inspect():
    fixture = ElementTree.parse(HERE / "custom.displayview").getroot()
    assert all(fixture.findtext(field) == "true" for field in ("displayStandardParams", "displayAdvancedParams", "isAdvancedMode"))
    _, _, offline = stock(HERE / "offline")
    assert not (HERE / "offline/vehicle.tlog.gz").exists()
    connected = HERE / "connected"
    log, stages, combo = stock(connected)
    assert "TotalReceived 1431 TotalReported 1431" in log
    before = menus((connected / "windows-config.txt").read_text())
    after = menus((connected / "windows-custom-menu.txt").read_text())
    assert all(page not in before and after.count(page) == 1 for page in ("Standard Params", "Advanced Params"))
    assert 'ConfigFriendlyParams Standard Params' in log and 'ConfigFriendlyParamsAdv Advanced Params' in log
    result = {"offline_combo_crops":offline, "connected_combo_crops":combo, "menu_before":before, "menu_after":after,
              "wire":wire(connected, stages), "pages":{}}
    for page in ("standard", "advanced"):
        if page + "-early" not in stages:
            result["pages"][page] = {"observed": False}
            continue
        assert stages[page + "-final"] - stages[page + "-early"] >= 90
        detail = {}
        for stage in (page + "-early", page, page + "-final"):
            tree = (connected / ("windows-" + stage + ".txt")).read_text(errors="replace")
            detail[stage] = {"timestamp": stages[stage], "content_crop": pixel_digest(connected / (stage + ".png"), (260,150,1180,670)),
                             "tree_has_write_button": '"Write Params"' in tree, "tree_has_refresh_button": '"Refresh Params"' in tree}
        final_tree = (connected / ("windows-" + page + "-final.txt")).read_text(errors="replace")
        assert '"Write Params"' in final_tree and '"Refresh Params"' in final_tree
        with Image.open(connected / (page + "-final.png")) as image:
            body = image.convert("RGB").crop((260, 182, 1140, 610))
            near_white = sum(n for n, rgb in body.getcolors(body.width * body.height) if min(rgb) > 190 and max(rgb) - min(rgb) < 12)
            assert near_white > 2500
        detail["final_body_light_pixels"] = near_white
        result["pages"][page] = detail
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    result = json.loads(json.dumps(inspect()))
    target = HERE / "verification.json"
    if args.record:
        target.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    else:
        assert result == json.loads(target.read_text(encoding="utf-8"))
    print(json.dumps({"wire": result["wire"], "menu_after": result["menu_after"]}))
