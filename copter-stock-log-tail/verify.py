"""Check the retained stock Log Browser capture and input provenance."""
import hashlib
import json
import struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = HERE / "run6-final-row"
SAMPLE = HERE.parent / "sitl-evidence/nonempty-log-probe/downloaded.bin"
SCREENSHOTS = {
    "max-offset.png": "7ba52eaede9de43834254175919e1b82094148b0544d4a6be389c5feb760c077",
    "final-mag.png": "f50c333bbdf6d04c798a192872f46f35faa3bb7110648fc4c844c80147803034",
    "mag-right-columns.png": "d887fe57c980319cbcf93575f7027ec5f6a726ff91d7bf0612db44d57fcca4b8",
}


def verify():
    observation = (RUN / "observation.log").read_text()
    sample_hash = hashlib.sha256(SAMPLE.read_bytes()).hexdigest()
    assert sample_hash == "80f2d22edb979b0e9fc219da3c2dbc3a0ff4b86a7d8611728276bc5732041d6d"
    assert f"{sample_hash}  /evidence/downloaded.bin" in observation
    assert "a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a  MissionPlanner.exe" in observation
    archive = json.loads((RUN / "archive-comparison.json").read_text())
    assert archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    assert archive["matching"] == archive["release_files"] == 1317
    assert archive["missing"] == archive["changed"] == []
    release = (RUN / "release.log").read_text(encoding="utf-8", errors="replace")
    markers = ("appload time", "Seen MAG count 2565", "DFLogBuffer-linecount: 140848", "LoadLog Done", "LoadLog2 Done")
    positions = [release.index(marker) for marker in markers]
    assert positions == sorted(positions)
    action_steps = {9: "tail-drag 29 343 max-offset", 10: "click 440 532 final-mag",
                    12: "click 250 550 mag-right-columns", 13: "done 0 0 finish"}
    for step, action in action_steps.items():
        assert (RUN / f"action-{step}").read_text().strip() == action
        assert f" {step} {action}\n" in observation
    for name, digest in SCREENSHOTS.items():
        data = (HERE / name).read_bytes()
        assert data.startswith(b"\x89PNG\r\n\x1a\n")
        assert struct.unpack(">II", data[16:24]) == (1280, 800)
        assert hashlib.sha256(data).hexdigest() == digest


if __name__ == "__main__":
    verify()
    print("PASS stock Copter log tail playback capture and provenance")
