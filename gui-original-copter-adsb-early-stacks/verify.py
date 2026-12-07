"""Verify the two retained early-handshake captures without starting a guest or a debugger."""
import hashlib
import importlib.util
import json
from pathlib import Path
import re
from zipfile import ZipFile

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ZIP_SHA = "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
EXE_SHA = "a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a"
SIM_SHA = "24afb2e186bcdf66c66d7cb5b88fb7afeaa2a0b89bf63c9d58e4fb2029ac2b54"
RGB_SHA = "aa66b040722be6cd77e0ac2d600d356009e6b08c9fbb66426ca40d2128ce0cfc"


def verify():
    spec = importlib.util.spec_from_file_location("early_stack_capture_builder", HERE / "run.py")
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)
    zip_path = ROOT / "mission-planner-portable.zip"
    digest = hashlib.sha256()
    with zip_path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    assert digest.hexdigest() == ZIP_SHA
    with ZipFile(zip_path) as archive:
        assert hashlib.sha256(archive.read("MissionPlanner.exe")).hexdigest() == EXE_SHA
    extraction_paths = set()
    handshakes = [
        ("2026-11-22T10:56:02.6478780Z", "2026-11-22T10:56:02.6975820Z"),
        ("2026-11-22T11:03:46.0850160Z", "2026-11-22T11:03:46.1058200Z"),
    ]
    signals = [("2026-11-22T11:04:14.036435977Z", "startup-early"),
               ("2026-11-22T11:04:26.092016180Z", "startup-later")]
    for index, folder in enumerate([HERE, HERE / "startup-sampling"]):
        capture, reader = generator.prepare(startup_samples=bool(index))
        for filename, text in [("capture.sh", capture), ("Reader.cs", reader)]:
            assert (folder / filename).read_bytes() == text.encode("utf-8"), filename
        assert "address=127.0.0.1:55873,server=y,suspend=y" in capture
        assert capture.index("wait_log 'appload time'") < capture.index("xdotool mousemove 207 116 click 1")
        transcript = (folder / "stacks.tsv").read_text().splitlines()
        start, resumed = handshakes[index]
        assert transcript == ["startup\tVMStart\t" + start, "connected\t" + resumed] and start < resumed
        assert reader.index("vm.Resume();") < reader.index('Console.WriteLine("connected')
        comparison = json.loads((folder / "archive-comparison.json").read_text())
        assert comparison["archive_sha256"] == ZIP_SHA
        assert comparison["release_files"] == comparison["matching"] == 1317
        assert not comparison["missing"] and not comparison["changed"]
        assert len(comparison["added"]) == 2 and all(path.endswith("MissionPlanner.log") for path in comparison["added"])
        extraction_paths.add(comparison["extraction"])
        obs = (folder / "observation.log").read_text()
        assert re.findall(r"^\s*(\w+):\s+\d+", obs, re.M) == ["lo"]
        assert EXE_SHA + "  MissionPlanner.exe" in obs and SIM_SHA + "  /sim/arducopter" in obs
        assert "Mono JIT compiler version 6.8.0.105" in obs
        requests = re.findall(r"^(\S+) requested (\S+)$", obs, re.M)
        assert requests == (signals if index else [])
        assert all(resumed < time for time, _ in requests)
        release = (folder / "release.log").read_text(errors="replace")
        assert "start AutoConnect" in release
        for marker in ("appload time", "TotalReceived 1431", "ConfigMandatory", "ConfigADSB"):
            assert marker not in release
        assert (folder / "copter.log").read_text().rstrip().endswith("Waiting for connection ....")
        for pattern in ("thread-identity.txt", "vehicle.tlog.gz", "samples-*.tsv", "screen-mandatory*", "screen-adsb*"):
            assert not list(folder.glob(pattern))
        phases = ["startup", "startup-early", "startup-later"] if index else ["startup"]
        assert {p.stem for p in folder.glob("screen-*.png")} == {"screen-" + phase for phase in phases}
        for phase in phases:
            tree = (folder / ("windows-" + phase + ".txt")).read_text()
            assert re.search(r'"Mission Planner 1\.3\.83 build 1\.3\.9384\.38258": \(\) +594x350\+340\+213', tree)
            with Image.open(folder / ("screen-" + phase + ".png")) as image:
                rgb = image.convert("RGB")
            assert rgb.size == (1280, 800) and hashlib.sha256(rgb.tobytes()).hexdigest() == RGB_SHA
            pixels = {(339,214): (0,0,0), (340,213): (24,23,21), (555,281): (170,169,167),
                      (871,274): (75,95,32), (749,326): (236,233,216)}
            assert all(rgb.getpixel(point) == value for point,value in pixels.items())
    assert len(extraction_paths) == 2
    return {"runs": 2, "release_files_matched_per_run": 1317, "debugger_handshakes": 2,
            "requested_startup_samples": 2, "matching_splash_frames": 4, "complete_stack_samples": 0,
            "managed_frames": 0, "observed_page_openings": 0, "telemetry_files": 0}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
