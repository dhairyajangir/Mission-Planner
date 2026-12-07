"""Verify archived stock page displays on scripted profiles. Reads files only."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
import zipfile

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
EXE_SHA = "a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a"
ZIP_SHA = "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def file_digest(path):
    digest = sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass(frozen=True)
class Page:
    name: str
    menu: str
    capture: str
    screenshot_sha: str
    selection_y: int
    control_names: tuple
    pane_box: tuple
    pane_sha: str


# Each crop is inside the page body, excluding the selected navigation item.
ATERYX = (
    Page("ConfigAteryx", "Ateryx Pids", "pids-select",
         "8f7e8f6de3680f0ebbb97a1303ed4fa16ef447714e50e5fe2b844c91d8f96825", 284,
         ("Servo Roll Pid", "Servo Pitch Pid", "Heading to Roll"), (274, 165, 536, 328),
         "b52bb2e694bcad2266ffdfefb37e6ad9d5b95b71c564893048660c6f1820ed13"),
    Page("ConfigAteryxSensors", "Ateryx Zero Sensors", "ateryx-sensors",
         "59259f049f403925189ff24fc594fdc870e9114a1eaa3c2ad21b75e26586df44", 254,
         ("Zero Attitude", "Zero Pressure"), (270, 151, 618, 400),
         "b1a128123747824062de91f07e014359b056a6649f3dcebecf0301259825f0ef"),
)
LEGACY = (
    Page("ConfigFrameType", "Frame Type", "frame-type",
         "e2abae9cc854030612966b9dc41089576dd8dd9b9ee0546415100abe741504f0", 224,
         ("'Plus'", "'X' , 'Y6A'", "Default Settings"), (263, 155, 759, 568),
         "73659835b25fe5098c1029782323c48e6a0aa180af044ae1715807e87fc87729"),
    Page("ConfigHWCompass", "Compass", "compass",
         "721fe74d6458d24128b1b9fec99c125eaa29935bb2fe1b249961da55e18464f4", 284,
         ("General Compass Settings", "Compass #1", "Compass #2", "Compass #3"),
         (277, 220, 889, 450), "67786da7b926858e87c821caa522a5065160eb6b03679ada620844324a70a624"),
)


def check_page(session, lines, page):
    context = f"{session.parent.name}/{page.capture}"
    require(f"Open MissionPlanner.GCSViews.ConfigurationView.{page.name} {page.menu}" in lines,
            f"{context}: missing exact stock page activation")
    tree = (session / f"windows-{page.capture}.txt").read_text(encoding="utf-8")
    titles = {item.strip() for item in re.findall(r'0x[0-9a-fA-F]+ "([^"\n]*)":', tree)}
    for title in (page.menu, *page.control_names):
        require(title in titles, f"{context}: missing window title {title!r}")
    require(any("Mission Planner 1.3.83 build 1.3.9384.38258" in title for title in titles),
            f"{context}: stock application window missing")
    shot = session / f"{page.capture}.png"
    require(file_digest(shot) == page.screenshot_sha, f"{context}: screenshot changed")
    with Image.open(shot) as saved:
        rgb = saved.convert("RGB")
    require(rgb.size == (1280, 800), f"{context}: unexpected capture geometry")
    strip = rgb.crop((89, page.selection_y - 2, 240, page.selection_y + 3))
    green = sum(count for count, (r, g, b) in strip.getcolors(755) if g > r and g > b + 30)
    require(green >= 450, f"{context}: selected menu highlight missing")
    pane = rgb.crop(page.pane_box)
    require(sha256(pane.tobytes()).hexdigest() == page.pane_sha,
            f"{context}: changed pixels in the reviewed page controls")
    print(f"  {page.name}: {page.capture}.png | {', '.join(page.control_names)}")


def check_session(folder, profile, profile_sha, expected_count, log_fragments, pages):
    package = ROOT / folder
    session = package / "session"
    comparison = json.loads((session / "archive-comparison.json").read_text(encoding="utf-8"))
    require(comparison["archive_sha256"] == ZIP_SHA and
            comparison["matching"] == comparison["release_files"] == 1317 and
            comparison["changed"] == comparison["missing"] == [], f"{folder}: release comparison")
    observation = (session / "observation.log").read_text(encoding="utf-8", errors="replace")
    require(f"{EXE_SHA}  MissionPlanner.exe" in observation.splitlines(), f"{folder}: release exe SHA")
    text = (package / profile).read_text(encoding="utf-8")
    require(sha256(text.encode()).hexdigest() == profile_sha, f"{folder}: profile digest")
    profile_data = json.loads(text)
    names = {item["name"] for item in profile_data["params"]}
    require(len(names) == len(profile_data["params"]) == expected_count, f"{folder}: profile size")
    lines = (session / "release.log").read_text(encoding="utf-8", errors="replace").splitlines()
    for fragment in (*log_fragments, f"TotalReceived {expected_count} TotalReported {expected_count}"):
        require(any(fragment in line for line in lines), f"{folder}: missing release observation {fragment!r}")
    print(folder)
    for page in pages:
        check_page(session, lines, page)
    return profile_data


def main():
    archive = ROOT / "mission-planner-portable.zip"
    if archive.is_file():
        require(file_digest(archive) == ZIP_SHA, "local portable ZIP digest")
        with zipfile.ZipFile(archive) as source:
            require(sha256(source.read("MissionPlanner.exe")).hexdigest() == EXE_SHA,
                    "original executable inside the ZIP")
    ateryx = check_session(
        "gui-original-scripted-ConfigAteryx", "ateryx-params.json",
        "8a1226cef82ac9173c9728eeb263ab2c22e4aef8e8358a7be8316022fe0863af", 48,
        ("ID sys 1 comp 1 ver3 type FIXED_WING name GENERIC",
         "Ateryx scripted peer (synthetic, not firmware)"), ATERYX)
    designer = ROOT / "mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigAteryx.Designer.cs"
    declared = re.findall(r"this\.([A-Z][A-Z0-9_]+) = new System\.Windows\.Forms\.NumericUpDown\(\)",
                          designer.read_text(encoding="utf-8-sig"))
    require(set(declared) == {item["name"] for item in ateryx["params"]} and
            "invented placeholders" in ateryx["source"], "Ateryx synthetic control profile provenance")

    legacy = check_session(
        "gui-original-scripted-ConfigFrameType", "copter-3.4-params.json",
        "3f4ff7100c29aab71ac50b18cd69a82adb2c2147d005f19548b8b60605105421", 491,
        ("ID sys 1 comp 1 ver3 type QUADROTOR name ARDUPILOTMEGA", "Scripted peer port",
         "APM:Copter V3.4-dev (bdddfae5)"), LEGACY)
    record = json.loads((ROOT / "copter-legacy-profile-applicability/profiles.json")
                        .read_text(encoding="utf-8"))["legacy"]
    require(legacy["source"] == record["file"] and file_digest(ROOT / legacy["source"]) ==
            record["file_sha256"] == "16c79fedb900a61e9f67bca6133dd49a40a66f6b431e75138c8d9023c9a31523",
            "legacy parameter archive identity")
    extract = runpy.run_path(str(ROOT / "gui-original-scripted-ConfigFrameType/extract_params.py"))["extract"]
    require(extract() == legacy, "legacy names, values and types differ from the recorded vehicle parameters")
    values = {item["name"]: item["value"] for item in legacy["params"]}
    require(legacy["version_text"] == "APM:Copter V3.4-dev (bdddfae5)" and
            values.get("FRAME") == values.get("COMPASS_USE") == 1 and
            "FRAME_CLASS" not in values and "COMPASS_PRIO1_ID" not in values,
            "legacy profile identity and configuration")
    print("Verified stock displays on scripted peers. Ateryx values are synthetic. "
          "Legacy Copter values derive from the archived profile. Firmware execution is outside this check.")


if __name__ == "__main__":
    main()
