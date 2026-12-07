"""Verify the retained original-app observation without launching Wine or a vehicle."""
import hashlib
import json
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OBS = HERE / "observation"
# The result names and status labels were read from report-clicked.png.
VISIBLE = [
    ("Autotune", "UNKNOWN"), ("Brownout", "GOOD"), ("Compass", "GOOD"),
    ("Dupe Log Data", "GOOD"), ("Empty", "FAIL"), ("Event/Failsafe", "GOOD"),
    ("GPS", "FAIL"), ("IMU Mismatch", "NA"), ("Motor Balance", "UNKNOWN"),
    ("NaNs", "FAIL"), ("OpticalFlow", "FAIL"), ("Parameters", "FAIL"),
    ("PM", "UNKNOWN"), ("Pitch/Roll", "GOOD"), ("Thrust", "GOOD"), ("VCC", "UNKNOWN"),
]
FRAMES = {
    "dataflash-logs.png": "ad2ebcfc59b028a326326e88d374dfbcdcc141c4c8287ee7d86c02a0d38a38a2",
    "typed-log.png": "6fc56653c5a91f8ea0d5ca1ffd4ea73ec149dc7b8865e7207aa0479287164c0c",
    "report-untouched.png": "36238f16221003775b26f3fd3861e4ceae44e8ab34eb01bf85773c7edbaed0c2",
    "report-clicked.png": "36108a3201f17febcdec3785e4e958ef932abc08c510838b09ee567b8fe812bb",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify():
    sample = ROOT / "sitl-evidence/nonempty-log-probe/converted.log"
    sample_hash = sha(sample.read_bytes())
    assert sample_hash == "2a09825386071ec0a636c61edbf6296d10e189fe440835ef253c21063b1d7576"
    identities = [s.split()[0] for s in (OBS / "inputs.sha256").read_text().splitlines()]
    assert identities[:3] == [
        "90af7b084947ccc4d2d231f9abdeca83956a87434a887ef58f906b1bc32d5ca5",
        "4e3e8a40729e4c9e3e9e651cebe4f1aed8f9a4d22e991e6cd24608687f0eedd4",
        "7c42fd81ed2d5794d0e719195ed99203cbac635a3363c9eb27fc25f6f1ca8a72",
    ]
    archive = ROOT / "mission-planner-portable.zip"
    comparison = json.loads((OBS / "archive-comparison.json").read_text())
    assert sha(archive.read_bytes()) == comparison["archive_sha256"]
    with ZipFile(archive) as z:
        assert len([i for i in z.infolist() if not i.is_dir()]) == comparison["release_files"] == 1317
        assert sha(z.read("MissionPlanner.exe")) == identities[3]
    assert comparison["matching"] == 1317
    assert not any(comparison[k] for k in ("missing", "changed", "added"))
    actions = (OBS / "actions.log").read_text()
    flow = ["Before start: clean XML path", "click dataflash-logs", "click picker", "input typed-log",
            "click submitted", "snap report-untouched", "click report-clicked"]
    assert [actions.index(s) for s in flow] == sorted(actions.index(s) for s in flow)
    assert sample_hash in actions and identities[2] in actions and "wine-9.0" in actions
    assert '"LogAnalyzer": ("missionplanner.exe" "missionplanner.exe")' in (OBS / "report-window.txt").read_text()
    log = (OBS / "release-excerpt.log").read_text()
    startup = log.splitlines()
    runtime_line = ("INFO MissionPlanner.Program - 64bit os True, 64bit process True, OS Arch X64, "
                    "OS Desc Microsoft Windows NT 10.0.19043.0, FW Desc Mono 6.13.0 (tarball)")
    detection_line = "INFO MissionPlanner.Utilities.Speech - TTS: init, mono = True"
    app_loaded = "INFO MissionPlanner.MainV2 - appload time"
    assert startup.index(runtime_line) < startup.index(detection_line) < startup.index(app_loaded)
    for marker in ("appload time", "Downloading LogAnalyzer", "Running LogAnalyzer",
                   r"XML output written to file: Z:\evidence\copter.log.xml"):
        assert marker in log
    timeline = json.loads((OBS / "timeline.json").read_text())
    names = ("action-5", "action-6", "copter.log.xml", "action-7", "screen-report-untouched.xwd",
             "action-8", "screen-report-clicked.xwd")
    stamps = [datetime.fromisoformat(timeline["stamps_utc"][n]) for n in names]
    assert all(a < b for a,b in zip(stamps, stamps[1:]))
    xml = (OBS / "report.xml").read_bytes()
    assert len(xml) == 69827 and sha(xml) == timeline["xml_sha256"] == "d788ccf7de77dbcc5cb0f50414b603da3587fc2d16b5dc625f934071df98ebde"
    root = ET.fromstring(xml)
    assert root.findtext("header/logfile") == r"Z:\evidence\copter.log"
    assert root.findtext("header/sizelines") == "140847" and root.findtext("header/firmwarehash") == "72b23820"
    assert root.findtext("header/vehicletype") == "ArduCopter" and root.findtext("header/firmwareversion") == "V4.8.0-dev"
    rows = [(r.findtext("name"), r.findtext("status")) for r in root.findall("results/result")]
    assert rows == VISIBLE + [("Vibration", "UNKNOWN")]
    for filename, digest in FRAMES.items():
        data = (HERE / filename).read_bytes()
        assert sha(data) == digest
        assert int.from_bytes(data[16:20], "big") == 1280 and int.from_bytes(data[20:24], "big") == 800
    return dict(release_files=1317, xml_results=len(rows), visible_results=len(VISIBLE),
                visible_last=VISIBLE[-1][0], omitted=rows[-1][0])


if __name__ == "__main__":
    print(verify())
