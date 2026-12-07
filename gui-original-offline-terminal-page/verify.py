"""Verify the disconnected stock Terminal page from retained local artifacts."""
import hashlib
import json
from pathlib import Path
import re
import struct

HERE = Path(__file__).resolve().parent
RUN = HERE / "disconnected"


def verify():
    manifest = json.loads((HERE / "reviewed-hashes.json").read_text())
    for name, expected in manifest.items():
        data = (RUN / name).read_bytes()
        assert hashlib.sha256(data).hexdigest() == expected, name
        if name.endswith(".png"):
            assert data.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II",data[16:24]) == (1280,800), name
    archive = json.loads((RUN / "archive-comparison.json").read_text())
    assert archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    assert archive["matching"] == archive["release_files"] == 1317 and not archive["changed"] and not archive["missing"]
    actions = (RUN / "observation.log").read_text()
    assert re.findall(r"(?m)^\s*(\w+):\s+\d+", actions) == ["lo"]
    assert not re.search(r"(?m)\b(?:ttyUSB|ttyACM|video)\d+\s*$", actions)
    assert re.findall(r"(?m)^\S+Z click (.+)$", actions) == ["SETUP","sidebar Advanced","sidebar Terminal"]
    log = (RUN / "release.log").read_text(encoding="utf8", errors="replace")
    history = re.findall(r"(?m)^Open MissionPlanner\.GCSViews\.(\S+) (.+)$", log)
    assert history[-3:] == [("InitialSetup","HWConfig"),("ConfigurationView.ConfigAdvanced","Advanced"),
                            ("ConfigurationView.ConfigTerminal","Terminal")]
    assert "TotalReceived 0 TotalReported 0" in log
    assert "Terminal Start - " not in log
    assert manifest["screen-terminal.png"] == manifest["screen-terminal-settled.png"]
    for name in ["windows-terminal.txt","windows-terminal-settled.txt"]:
        tree = (RUN / name).read_text()
        for value in ["APM","Connect","Disconnect","Show Settings","Setup Radio","Tests","Log Download","Log Browse"]:
            assert '"' + value + '"' in tree, (name,value)
        assert "*NOTE* Please click connect above" in tree
    return {"page":history[-1][0], "navigation_clicks":3, "matching_terminal_screens":2, "release_members":1317}


if __name__ == "__main__":
    print(json.dumps(verify(),indent=2))
