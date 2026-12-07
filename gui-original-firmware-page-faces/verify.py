"""Verify the retained disconnected original firmware-page observation without starting an app."""
import hashlib
import json
from pathlib import Path
import re
import struct

HERE = Path(__file__).resolve().parent
RUN = HERE / "disconnected"
CLASS = "Open MissionPlanner.GCSViews.ConfigurationView."


def verify():
    hashes = json.loads((HERE / "reviewed-hashes.json").read_text())
    for name, expected in hashes.items():
        data = (RUN / name).read_bytes()
        assert hashlib.sha256(data).hexdigest() == expected, name
        if name.endswith(".png"):
            assert data.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II",data[16:24]) == (1280,800), name
    release = json.loads((RUN / "archive-comparison.json").read_text())
    assert release["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    assert release["matching"] == release["release_files"] == 1317 and not release["changed"] and not release["missing"]
    actions = (RUN / "observation.log").read_text()
    assert re.findall(r"(?m)^\s*(\w+):\s+\d+", actions) == ["lo"]
    assert re.findall(r"(?m)^\S+Z click (.+)$", actions) == [
        "SETUP","menu Install Firmware id 2097929","menu Install Firmware Legacy id 2097970"]
    assert not re.search(r"(?m)\b(?:ttyUSB|ttyACM|video)\d+\s*$", actions)
    log = (RUN / "release.log").read_text(encoding="utf8", errors="replace")
    entries = re.findall(r"(?m)^" + re.escape(CLASS) + r"(ConfigFirmware\w*) (.+)$", log)
    assert entries == [("ConfigFirmwareManifest","Install Firmware"),("ConfigFirmware","Install Firmware Legacy")]
    current, legacy = log.split(CLASS + "ConfigFirmware Install Firmware Legacy")
    current = current.split(CLASS + "ConfigFirmwareManifest Install Firmware")[-1]
    assert "firmware.oborne.me/manifest.json.gz" in current and "firmware.ardupilot.org/manifest.json.gz" in current
    assert current.count("ERROR MissionPlanner.ArduPilot.APFirmware - System.Net.Http.HttpRequestException: No such host is known") == 2
    assert "MissionPlanner.Utilities.Firmware - getFWList" in legacy
    assert all("Could not resolve host '" + host + "'" in legacy for host in ("github.com","firmware.ardupilot.org"))
    manifest_tree = (RUN / "windows-manifest.txt").read_text()
    legacy_tree = (RUN / "windows-legacy-settled.txt").read_text()
    assert all('"' + s + '"' in manifest_tree for s in ["All Options","Bootloader Update","Force Bootloader","Status"])
    assert "There was an unexpected error" not in manifest_tree
    assert all(s in legacy_tree for s in ['"Pick previous firmware"','"Beta firmwares"',
        'Please click the images above for "Flight versions"', "Could not resolve host 'firmware.ardupilot.org'",'"Details..."','"Close"'])
    old = HERE.parent / "gui-original-copter-firmware-menu"
    old_log = (old / "release.log").read_text(encoding="utf8", errors="replace")
    assert re.findall(r"(?m)^" + re.escape(CLASS) + r"(ConfigFirmware\w*) ", old_log) == ["ConfigFirmwareDisabled"]
    assert "You cannot load new firmware while connected via MAVLink" in (old / "windows-firmware.txt").read_text()
    return {"disconnected_pages":[name for name,_ in entries],"manifest_failed_catalog_hosts":2,
            "legacy_error_dialog":"Could not resolve host 'firmware.ardupilot.org'","menu_clicks":3,
            "connected_comparison":"ConfigFirmwareDisabled","matching_release_files":1317}


if __name__ == "__main__":
    print(json.dumps(verify(),indent=2))
