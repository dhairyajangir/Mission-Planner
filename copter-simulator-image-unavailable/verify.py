"""Verify the retained released GUI capture without launching Mission Planner."""
import hashlib
import json
from pathlib import Path
from xml.etree import ElementTree


HERE = Path(__file__).resolve().parent
OBS = HERE / "observed"
ERROR = "Failed to download and start sitl"
FRAME_HASHES = {
    "before": "47545fcbf1d18479b71accefbf335372bfec6905f6c253c86a76c6d30cb74fa1",
    "result": "17947296bab41dca16dda2ecc3869aea38892f666606be1cee37ae7d9a509725",
    "dismissed": "6636bbd051907ef6413cca5d3f3178ca8e472e81d0496ae690b0da1670c777b1",
}


def verify():
    config = ElementTree.parse(OBS / "initial-user-config.xml").getroot()
    assert config.findtext("AutoConnect") == "[]"
    assert config.findtext("sitl_download_version") == "3"
    archive = json.loads((OBS / "archive-comparison.json").read_bytes())
    assert archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    assert archive["release_files"] == archive["matching"] == 1317
    assert not archive["changed"] and not archive["missing"]
    assert len(archive["added"]) == 2 and all(p.endswith("MissionPlanner.log") for p in archive["added"])
    normal = (HERE.parent / "gui-original-simulator-selection/controls.txt").read_text()
    assert '"Latest (Dev)"' in normal and '"Multirotor"' in normal
    log = (OBS / "release.log").read_text(encoding="utf-8", errors="replace")
    fetch = log.index("INFO MissionPlanner.ArduPilot.APFirmware - https://firmware.ardupilot.org/manifest.json.gz")
    failure = log.index("No such host is known", fetch)
    method = log.index("MissionPlanner.ArduPilot.APFirmware.GetList", failure)
    assert log.index("INFO MissionPlanner.ArduPilot.APFirmware - device:", method) > method
    for stage, digest in FRAME_HASHES.items():
        frame = (OBS / f"screen-{stage}.png").read_bytes()
        assert hashlib.sha256(frame).hexdigest() == digest
        tree = (OBS / f"windows-{stage}.txt").read_text(encoding="utf-8")
        assert '"Multirotor"' in tree and '"Skip Download"' in tree
        if stage == "result":
            markers = [ERROR, "System.NullReferenceException", "APFirmware.GetOptions",
                       "SITL.CheckandGetSITLImage", "SITL.pictureBoxquad_Click"]
            offsets = [tree.index(marker) for marker in markers]
            assert offsets == sorted(offsets) and '"OK"' in tree
        else:
            assert ERROR not in tree
    for stage in ["before", "result"]:
        assert (OBS / f"{stage}-cache.txt").read_bytes() == b""
        assert set((OBS / f"{stage}-processes.txt").read_text().splitlines()) == {
            "bwrap", "bash", "Base Thread", "Xvfb"}
    print("Stock Multirotor selector, handled options lookup error, and return to selector verified.")


if __name__ == "__main__":
    verify()
