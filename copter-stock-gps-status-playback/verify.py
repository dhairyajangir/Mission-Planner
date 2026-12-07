"""Decode the source TLOG and check its relationship to retained stock HUD frames."""
from datetime import datetime, timezone
from decimal import Decimal
from itertools import groupby
from pathlib import Path
import hashlib
import json
import sys

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TLOG = ROOT / "sitl-evidence/copter-fault-batch-b/um-drift-gps/mavlink.tlog"
sys.path.insert(0, str(ROOT / "sitl-evidence/python"))
from pymavlink.dialects.v20 import ardupilotmega as mav


def telemetry():
    data = TLOG.read_bytes()
    assert hashlib.sha256(data).hexdigest() == "bf409790cf6d352557d4368c71ec36449730259cebdeba695f31c52168cc3186"
    parser = mav.MAVLink(None)
    offset = 0
    gps, messages = [], []
    while offset < len(data):
        start = offset + 8
        timestamp = int.from_bytes(data[offset:start], "big")
        version, length = data[start:start + 2]
        assert version in (253, 254)
        end = start + (12 if version == 253 else 8) + length
        if version == 253 and data[start + 2] & 1:
            end += 13
        packet = parser.decode(bytearray(data[start:end]))
        if (packet.get_srcSystem(), packet.get_srcComponent()) == (1, 1):
            if packet.get_type() == "GPS_RAW_INT":
                gps.append((timestamp, packet.fix_type, packet.satellites_visible))
            elif packet.get_type() == "STATUSTEXT":
                messages.append((timestamp, packet.text))
        offset = end
    assert offset == len(data)
    return gps, messages


def check_playback_clock(frames):
    # The capture script timestamps each framebuffer copy immediately before it starts.
    tree = (HERE / "windows-started.txt").read_text()
    assert all(f'"{caption}"' in tree for caption in ("x 1", "Pause", "6.63%"))
    assert hashlib.sha256((HERE / "player.png").read_bytes()).hexdigest() == (
        "43955521c481becb51ed388b0183e54da6de3aa2804f7120235dcb61f861bcd0"
    )
    assert [frame["frame"] for frame in frames] == [26, 34, 40]
    stamps = [Decimal(frame["capture_epoch"]) for frame in frames]
    clocks = [datetime.strptime(frame["displayed_utc"], "%H:%M:%S") for frame in frames]
    elapsed = [end - start for start, end in zip(stamps, stamps[1:])]
    displayed = [(end - start).total_seconds() for start, end in zip(clocks, clocks[1:])]
    assert elapsed == [Decimal("16.882526158"), Decimal("13.174549225")]
    assert displayed == [17, 13]
    assert sum(elapsed) == Decimal("30.057075383")


def verify():
    gps, messages = telemetry()
    groups = [(fix, list(group)) for fix, group in groupby(gps, key=lambda row: row[1])]
    assert [(k, len(v)) for k, v in groups] == [(0, 14), (1, 1), (6, 131), (1, 50), (6, 52)]
    assert [v[0][0] for _, v in groups[-2:]] == [1795370859993480, 1795370885004180]
    for event, stamp in [("EKF Failsafe: changed to Land Mode", 1795370867296304),
                         ("EKF Failsafe Cleared", 1795370885493424)]:
        assert [t for t, text in messages if text == event] == [stamp]
    frames = json.loads((HERE / "frames.json").read_text())
    assert [x["fix"] for x in frames] == [6, 1, 6]
    check_playback_clock(frames)
    for frame in frames:
        path = HERE / frame["image"]
        with Image.open(path) as image:
            assert image.size == (1280, 800)
            assert hashlib.sha256(image.convert("RGB").tobytes()).hexdigest() == frame["rgb_sha256"]
            area = image.convert("RGB").crop((295, 352, 383, 370))
            red = sum(n for n, color in area.getcolors(area.width * area.height) if color == (255, 0, 0))
            assert red == (40 if frame["fix"] == 1 else 0)
        match = [r for r in gps if datetime.fromtimestamp(r[0] / 1e6, timezone.utc).strftime("%H:%M:%S")
                 == frame["displayed_utc"]]
        assert len(match) == 2 and all(r[1] == frame["fix"] for r in match)
    archive = json.loads((HERE / "archive-comparison.json").read_text())
    assert archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    assert archive["matching"] == archive["release_files"] == 1317
    assert archive["changed"] == archive["missing"] == []
    assert len(archive["added"]) == 2 and all("MissionPlanner.log" in name for name in archive["added"])
    assert "Open logfile ../../evidence/archive.tlog" in (HERE / "release-excerpt.log").read_text()
    assert "Playback already reports Pause" in (HERE / "observation.log").read_text()


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    verify()
    print("Three stock HUD frames match the recorded GPS status in their displayed UTC seconds.")
