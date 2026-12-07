"""Check the archived fixture, original executable, report content and Xvfb captures."""
import argparse
import hashlib
from pathlib import Path
import runpy
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from PIL import Image


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
EXE_SHA = "a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a"
XML_SHA = "d21dd0501d4b458358ddf85aaffae006417fab43e463243b559c50be0bf3ecb3"


def verify(out, replay_il):
    with ZipFile(ROOT / "mission-planner-portable.zip") as release:
        assert hashlib.sha256(release.read("MissionPlanner.exe")).hexdigest() == EXE_SHA
        assert not any("loganalyzer" in n.lower() or n.lower().endswith("runner.exe") for n in release.namelist())
    fixture = (ROOT / "sitl-evidence/loganalyzer-run/analysis.xml").read_bytes()
    assert hashlib.sha256(fixture).hexdigest() == XML_SHA
    rows = ET.fromstring(fixture).findall("./results/result")
    report = (out / "report-text.txt").read_bytes().decode("utf-8-sig")
    shown = [line for line in report.splitlines() if line.startswith("Test: ")]
    assert len(report) == 1086 and "Firmware Hash 72b23820" in report
    assert len(rows) == 17 and len(shown) == 16 and rows[-1].findtext("name") == "VCC"
    for row, line in zip(rows, shown):
        assert line.startswith(f"Test: {row.findtext('name')} = {row.findtext('status')} - ")
    assert "MissionPlanner, Version=1.3.9384.38250" in (out / "runtime.txt").read_text()
    assert (out / "runtime.txt").read_text().splitlines()[3] == "x64"
    assert "6.8.0.105" in (out / "mono-version.txt").read_text()
    assert [l.split(":")[0].strip() for l in (out / "interfaces.txt").read_text().splitlines()[2:]] == ["lo"]
    nonwhite = {}
    for stage in ("top", "bottom", "selected", "plain"):
        pos = (out / f"{stage}-position.txt").read_text().strip().split("\t")
        assert pos[:3] == ["LogAnalyzer", "1086", "1086" if stage == "bottom" else "0"]
        assert pos[7:9] == ["622", "434"] and pos[11] == "0"
        expected_foreground = "FF000000" if stage == "plain" else "FFFFFFFF"
        assert pos[9:11] == [expected_foreground, "FFFFFFFF"]
        assert "IsViewable" in (out / f"{stage}-geometry.txt").read_text()
        x, y, w, h = map(int, pos[5:9])
        assert x <= 40 < 642 <= x + w and y <= 40 < 449 <= y + h
        with Image.open(out / f"{stage}.png") as shot:
            assert shot.size == (1024, 768)
            colors = shot.convert("RGB").crop((40, 40, 642, 449)).getcolors(246218)
        white = next(count for count, color in colors if color == (255, 255, 255))
        ink = 246218 - white
        assert ink > 20000 if stage == "plain" else ink == 0
        nonwhite[stage] = ink
    il = (HERE / "release-il.txt").read_text()
    handler, helper = il.split("\nSystem.String MissionPlanner.Utilities.LogAnalyzer::CheckLogFile(")
    assert "SHA256 " + EXE_SHA in handler and "*.log;*.bin|*.log;*.bin;*.BIN;*.LOG" in handler
    order = [handler.index(name) for name in ("::CheckLogFile(", "File::Exists(", "::Results(", "Controls.LogAnalyzer::.ctor(", "::ApplyThemeTo(", "Control::Show()")]
    assert order == sorted(order)
    assert "Failed to download LogAnalyzer" in helper and "Process::WaitForExit()" in helper
    assert 'ldstr ".xml"' in helper.split("Failed to start LogAnalyzer")[-1]
    assert "::get_ExitCode(" not in helper and "File::Delete(" not in helper
    if replay_il:
        reader = runpy.run_path(str(ROOT / "gui-original-copter-osd/read_registration.py"))["inspect"]
        reader.__globals__["HERE"] = HERE
        assert reader() == il
    return nonwhite


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=HERE)
    parser.add_argument("--replay-il", action="store_true", help="rebuild and compare release disassembly on Windows")
    args = parser.parse_args()
    print(verify(args.out, args.replay_il))
