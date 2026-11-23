"""Compare the stock playback map pixels with the packaged missing-tile renderer."""
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
SESSION = ROOT / "copter-stock-gps-status-playback"
RENDERER = "GMap.NET.WindowsForms.dll"
EMPTY_TILE = "We are sorry, but we don't\nhave imagery at this zoom\nlevel for this region."


def verify():
    with ZipFile(ROOT / "mission-planner-portable.zip") as release:
        renderer = release.read(RENDERER)
    assert renderer == (ROOT / "mission-planner-portable" / RENDERER).read_bytes()
    assert sha256(renderer).hexdigest() == "c4ad59f05dea6aa83188feae9f41f4ca1c509e61ad86df36df6b59ef929c6d2a"
    assert EMPTY_TILE.encode("utf-16-le") in renderer
    assert "Exception: ".encode("utf-16-le") in renderer

    obs = (SESSION / "observation.log").read_text()
    interfaces = re.findall(r"^\s*([\w.-]+):\s+(?:\d+\s+){15}\d+\s*$", obs, re.M)
    assert interfaces == ["lo"]
    assert "Open logfile ../../evidence/archive.tlog" in obs
    archive = json.loads((SESSION / "archive-comparison.json").read_text())
    assert archive["matching"] == archive["release_files"] == 1317
    assert archive["changed"] == archive["missing"] == []

    frames = json.loads((SESSION / "frames.json").read_text())
    assert [f["image"] for f in frames] == ["before.png", "during.png", "after.png"]
    marker_counts = []
    for frame in frames:
        with Image.open(SESSION / frame["image"]) as image:
            rgb = image.convert("RGB")
        assert sha256(rgb.tobytes()).hexdigest() == frame["rgb_sha256"]
        # One unobscured tile's two text blocks, in the same place in all three frames.
        tile = rgb.crop((436, 280, 680, 432))
        assert sha256(tile.tobytes()).hexdigest() == "9aed09159760258d1ec5fb21d071158c1dc2d21c547579f9645e5a1e269e6e6b"
        # The visible lime-green quadcopter icon occupies this area on the adjacent tile.
        marker = rgb.crop((740, 355, 835, 440))
        marker_counts.append(sum(count for count, color in marker.getcolors(marker.width * marker.height)
                                 if color == (141, 198, 63)))
    assert marker_counts == [652, 666, 675]
    return marker_counts


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    print(f"Three identical missing-tile text blocks; successive marker pixel counts {verify()}.")
