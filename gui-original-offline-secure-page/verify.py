"""Verify the two disconnected GUI attempts from their released files, logs and captures."""
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
RELEASE_HASH = "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
SCREEN_HASH = "2e430f4100c0592b20be25ed91b307e5f9d51f978b31a68a0ddad9327212002c"


def verify():
    for run in ("disconnected", "settled"):
        folder = HERE / run
        archive = json.loads((folder / "archive-comparison.json").read_text())
        assert archive["archive_sha256"] == RELEASE_HASH
        assert archive["release_files"] == archive["matching"] == 1317 and not archive["missing"] and not archive["changed"]
        actions = (folder / "observation.log").read_text(encoding="utf8")
        assert re.findall(r"^\s*(\w+):\s+\d+", actions, re.M) == ["lo"]
        clicks = re.findall(r"^\S+Z click (.+)$", actions, re.M)
        app = (folder / "release.log").read_text(encoding="utf8", errors="replace")
        assert "TotalReceived 0 TotalReported 0" in app
        opened = "Open MissionPlanner.GCSViews.ConfigurationView.ConfigSecureAP Secure"
        if run == "disconnected":
            assert clicks == ["SETUP"] and opened not in app and "X_GetImage" in actions
            continue
        assert clicks == ["SETUP", "sidebar Secure"] and opened in app
        labels = ["Do Only Once", "Files", "Generate Key", "Private Key", "BootLoader", "Firmware"]
        for stage in ["secure", "secure-settled"]:
            tree = (folder / f"windows-{stage}.txt").read_text(encoding="utf8")
            assert all(f'"{label}"' in tree for label in labels)
            assert hashlib.sha256((folder / f"screen-{stage}.png").read_bytes()).hexdigest() == SCREEN_HASH
    return {"page": "ConfigSecureAP", "navigation_clicks": 2, "reviewed_screens": 2, "release_files": 1317}


if __name__ == "__main__":
    print(verify())
