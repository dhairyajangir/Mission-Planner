"""Verify the retained five disconnected attempts without launching Mission Planner."""
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ZIP = "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
EXE = "a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a"
SCREENSHOTS = {
    "screen-startup.png": "ec9436b03cf459f33cdf8ae4d42807bcfa29a163cf9ab17441a56386f81125cc",
    "screen-tools.png": "aa45543b5f5b21e3d2f748f77a05bec20d09e2a8045e71f35e4b6ffe7e5f19b7",
    "form/screen-startup.png": "aa66b040722be6cd77e0ac2d600d356009e6b08c9fbb66426ca40d2128ce0cfc",
    "verified-profile/screen-startup.png": "aa66b040722be6cd77e0ac2d600d356009e6b08c9fbb66426ca40d2128ce0cfc",
    "plain-raised/screen-tools.png": "59c2d5d5b2ccfc1c15c3e78cfdd829d7dee02dd1b4dfe6fc27f85ecb07305f9e",
    "plain-raised/screen-form.png": "9011802266b7a9b17d2773fdeda5b1ccbe191199e868672bff613e5f65dddee9",
    "plain-raised/root-form.png": "a51ee09a71fbe217606bca15f9ceca732bcfee5215635bc2f5413a5d086ba49a",
    "plain-raised/screen-back.png": "886471a5e6b7a9f6ecd01093afe063b9a98d3d66a6db089e2d179f0d792f172f",
}


def read(folder, name):
    return (folder / name).read_text(encoding="utf-8-sig", errors="replace")


def verify_release():
    archive = ROOT / "mission-planner-portable.zip"
    digest = hashlib.sha256()
    with archive.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    assert digest.hexdigest() == ZIP
    with ZipFile(archive) as z:
        assert hashlib.sha256(z.read("MissionPlanner.exe")).hexdigest() == EXE

    source = ROOT / "mission-planner-1.3.83-source"
    assert "Form frm = new temp();" in read(source, "MainV2.cs")
    assert "this.BUT_swarm_Click" in read(source, "temp.Designer.cs")
    assert "new FormationControl().Show();" in read(source, "temp.cs")
    form = read(source, "Swarm/FormationControl.cs")
    assert re.search(r"if \(mavStates.Count == 0\)\s*return;", form)
    assert form.index("if (mavStates.Count == 0)") < form.index("bindingSource1.DataSource = mavStates;")
    assert "bool threadrun = false;" in form
    assert 'this.Text = "Control";' in read(source, "Swarm/FormationControl.Designer.cs")


def check_run(folder, index):
    comparison = json.loads(read(folder, "archive-comparison.json"))
    assert comparison["archive_sha256"] == ZIP
    assert comparison["matching"] == comparison["release_files"] == 1317
    assert comparison["missing"] == comparison["changed"] == []
    assert len(comparison["added"]) == (0 if index == 2 else 2)
    assert all(name.endswith("MissionPlanner.log") for name in comparison["added"])
    assert read(folder, "exit-code.txt").strip() == ("0" if index == 5 else "1")
    observation = read(folder, "observation.log")
    assert EXE + "  MissionPlanner.exe" in observation
    assert re.findall(r"^\s*(\w+):\s+\d+", observation, flags=re.M) == ["lo"]
    assert (folder / "screen-form.png").is_file() == (index == 5)
    if index == 2:
        assert "unable to open display" in observation and not (folder / "release.log").exists()
        return
    config = ET.parse(folder / "initial-user-config.xml").getroot()
    assert config.findtext("AutoConnect") == "[]" and config.findtext("DisabledPlugins")
    app = read(folder, "release.log")
    assert "start AutoConnect" in app
    assert ("appload time" in app) == (index in (1, 5))
    if index in (3, 4):
        assert "--trace=M:MissionPlanner.temp:BUT_swarm_Click" in read(folder, "capture.sh")
        assert "594x350+340+213" in read(folder, "windows-startup.txt")
        assert not (folder / "entry.txt").exists()
    else:
        assert ' "Swarm"' in read(folder, "entry.txt")
        assert "click empty form menu entry" in observation
        assert ' "temp":' in read(folder, "windows-tools.txt")


def check_screens():
    for name, digest in SCREENSHOTS.items():
        with Image.open(HERE / name) as img:
            rgb = img.convert("RGB")
        assert rgb.size == (1280, 800)
        assert hashlib.sha256(rgb.tobytes()).hexdigest() == digest, name
    rect = (44, 44, 975, 515)
    with Image.open(HERE / "plain-raised/root-form.png") as img:
        assert img.convert("RGB").crop(rect).getbbox() is None
    with Image.open(HERE / "plain-raised/screen-form.png") as img:
        colors = img.convert("RGB").crop(rect).getcolors(931 * 471)
        assert len(colors) > 100


def verify():
    verify_release()
    names = [".", "raised", "form", "verified-profile", "plain-raised"]
    for index, name in enumerate(names, 1):
        check_run(HERE / name, index)
    reference = ROOT / "gui-original-copter-adsb-expose-comparison/comparison/initial-user-config.xml"
    assert reference.read_bytes() == (HERE / "verified-profile/initial-user-config.xml").read_bytes()
    check_screens()
    final = HERE / "plain-raised"
    trees = {phase: read(final, f"windows-{phase}.txt") for phase in ("tools", "form", "back")}
    for tree in trees.values():
        assert '0x200244 "temp":' in tree and '0x2003e4 "Swarm":' in tree
    assert ['0x20043d "Control":' in tree for tree in trees.values()] == [False, True, False]
    tree = read(final, "form-tree.txt")
    assert all(f'"{label}"' in tree for label in ("Control", "Stage 1", "Vertical", "Start"))
    assert "WM_DELETE_WINDOW" in read(final, "form-protocols.txt")
    log = read(final, "observation.log")
    events = ["open local tools", "click empty form menu entry", "close standalone form",
              "Send standard WM_DELETE_WINDOW", "returned to original tools menu"]
    assert [log.index(s) for s in events] == sorted(log.index(s) for s in events)
    assert not read(final, "telemetry-files.txt").strip()
    for phase in trees:
        snapshot = read(final, f"sockets-{phase}.txt")
        peers = re.findall(r"^\s*\d+:\s+[0-9A-F:]+\s+([0-9A-F]+):", snapshot, re.M)
        assert peers and set(peers) <= {"00000000", "0100007F", "0" * 32}
    return {"attempts": 5, "original_files_matching_each": 1317, "application_loads_completed": 2,
            "tools_window_trees": 2, "visible_disconnected_formation_forms": 1, "matched_closes": 1,
            "telemetry_files_in_final_guest_home": 0, "root_form_region_black": True}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
