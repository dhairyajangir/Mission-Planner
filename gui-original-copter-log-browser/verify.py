"""Verify the retained original GUI session and compare its input with the component trace."""
import csv
from datetime import datetime
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import struct

from PIL import Image

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parent / "sitl-evidence"
SAMPLE = "80f2d22edb979b0e9fc219da3c2dbc3a0ff4b86a7d8611728276bc5732041d6d"
ZIP = "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
PNG = {
    "clean-time-graph": "e9d8f8fd039796d889fe720ae6cbdb95301391e9a6febf744550817097bfd617",
    "dataflash-logs": "fa83c51e30949e5d5e6b88288947e666c08bbc15d6c632c0140455b1d8a82e3e",
    "file-name": "25a2df48143149b6f11fb401e0ee25074a309c42cb968f1412141894a0789b8b",
    "gps-alt-time": "f525aa15b4eb86515eb09fa9be447d85c566d97361ff3e3dfeee88995e67f89d",
    "parsed": "17d5789c0707d7a83d6716ea700f054563ca7baf601e320331ad4813db605e4c",
}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def verify():
    for name, digest in PNG.items():
        data = (HERE / (name + ".png")).read_bytes()
        require(hashlib.sha256(data).hexdigest() == digest, name)
        require(struct.unpack(">II", data[16:24]) == (1280, 800), name)
    comparison = json.loads((HERE / "archive-comparison.json").read_text())
    require(comparison["archive_sha256"] == ZIP, "Archive mismatch")
    require(comparison["matching"] == comparison["release_files"] == 1317 and
            not comparison["missing"] and not comparison["changed"], "Original release files")
    capture = EVIDENCE / "nonempty-log-probe"
    data = (capture / "downloaded.bin").read_bytes()
    require(hashlib.sha256(data).hexdigest() == SAMPLE, "Retained log input")
    require(data == (capture / "logs/00000001.BIN").read_bytes(), "Original simulator log")
    # Locations in the SHA-256-pinned simulator log.
    format_offset, record_offset = 3568, 5660641
    header, kind, declared, name = struct.unpack_from("<3sBB4s", data, format_offset)
    require(header == bytes.fromhex("a39580") and name == b"MAG\0", "MAG format definition")
    require(data[record_offset:record_offset + 3] == header[:2] + bytes([kind]), "Final MAG header")
    available = len(data) - record_offset
    require((declared, available) == (35, 31), "Final MAG record lengths")
    observation = (HERE / "observation.log").read_text()
    require(re.findall(r"^\s*(\w+):\s+\d+", observation, re.M) == ["lo"], "Guest interfaces")
    require(SAMPLE + "  /evidence/downloaded.bin" in observation, "Guest log input")
    actions = re.findall(r"^\S+Z \d+ \S+ \d+ \d+ ([\w-]+)$", observation, re.M)
    require(actions[3:] == ["dataflash-logs", "choose-log", "file-name", "open-log", "parsed",
            "gps-instance", "gps-fields", "gps-alt-time", "hide-errors", "hide-events",
            "clean-time-graph", "finish"], "Observed GUI operations")
    stages = re.findall(r"^(\S+Z) ([789]) (\w+) (\d+) (\d+) (\S+)$", observation, re.M)
    require([stage[1:] for stage in stages] == [
        ("7", "click", "867", "531", "open-log"),
        ("8", "observe", "0", "0", "parsed"),
        ("9", "click", "1106", "304", "gps-instance"),
    ], "File open, passive observation, first GPS selection")
    opened, observed, selected = [datetime.fromisoformat(stage[0].replace("Z", "+00:00")) for stage in stages]
    require((observed - opened).total_seconds() == 18 and (selected - observed).total_seconds() == 24,
            "Observer action intervals")
    # One horizontal row through the plateau, excluding the axes and annotations.
    plateau_counts = []
    for stage in ("parsed", "gps-alt-time", "clean-time-graph"):
        with Image.open(HERE / (stage + ".png")) as frame:
            colors = frame.convert("RGB").crop((166, 125, 949, 126)).getcolors(783)
        plateau_counts.append(sum(count for count, color in colors if color == (255, 0, 0)))
    require(plateau_counts == [0, 782, 782], "GPS curve before and after field selection")
    log = (HERE / "release-excerpt.log").read_text()
    require(all(s in log for s in ("appload time", "/evidence/downloaded.bin", "GraphItem: GPS Alt 0",
            "Graphing GPS - Alt", "GraphItem_GetList GPS Alt 0")), "Graph trace")
    require("Log Browser - downloaded.bin" in (HERE / "window-titles.log").read_text(), "Window title")
    component = EVIDENCE / "copter-log-gps-graph"
    meta = json.loads((component / "verification.json").read_text())
    require(meta["input_sha256"] == SAMPLE, "Component sample")
    raw = (component / "points.csv").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == meta["points_sha256"], "Component points")
    with (component / "points.csv").open(newline="") as stream:
        rows = [row for row in csv.DictReader(stream) if row["axis"] == "x_time"]
    heights = [Decimal(row["y"]) for row in rows]
    require(heights == [Decimal("578.12")] + [Decimal("584.09")] * 390, "GPS altitude sequence")
    times = [Decimal(row["x"]) for row in rows]
    require(all(a < b for a, b in zip(times, times[1:])), "GPS time ordering")
    return {"release_files_matching": 1317, "screenshots": len(PNG), "gps_samples": len(rows),
            "open_to_observe_action_seconds": int((observed - opened).total_seconds()),
            "plateau_red_pixels_before_selected_clean": plateau_counts,
            "final_mag_offset": record_offset, "declared_bytes": declared, "available_bytes": available,
            "all_sample_min_m": str(min(heights)), "all_sample_mean_m": str(round(sum(heights) / len(heights), 2)),
            "all_sample_max_m": str(max(heights)), "observed_legend_min_m": "584.09"}

if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
