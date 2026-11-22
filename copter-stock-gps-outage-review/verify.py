"""Verify data and pixels in stock post-flight review of the two Copter recordings."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CASES = {
    "outage": ("archive-copter-gps-loss", "94ac496fc55b635c76066af29a3c94a748f2a401a96c3aa4830dc87f4c405536"),
    "control": ("archive-copter-flight-3", "90eab719cd208bb936b498a3e87db3c83f9b5ed96a1d583c74383cc70289e181"),
}
REVIEWED_GRAPHS = {
    "outage": "72aad22d5f3cd45c51a246ffcd25d68895c9fa0cd2e11d7093d98e6e89cba95e",
    "control": "18102b41976bb5df35fdd1576defd67fc61f28b46b4ac65b6b941e199c3a6a29",
}


def samples(binary):
    sys.path.insert(0, str(ROOT / "sitl-evidence/python"))
    from pymavlink import mavutil
    stream = mavutil.mavlink_connection(str(binary))
    values = []
    try:
        while True:
            row = stream.recv_match(type="GPS")
            if row is None:
                break
            if row.I == 0:
                values.append((row.TimeUS, row.Status))
    finally:
        stream.close()
    return values


def verify():
    captures = {}
    for case, (archive, digest) in CASES.items():
        folder = HERE / case
        binary = ROOT / "sitl-evidence" / archive / "logs/00000001.BIN"
        assert hashlib.sha256(binary.read_bytes()).hexdigest() == digest
        build = json.loads((binary.parents[1] / "results.json").read_text())
        assert build["binary_sha256"] == "646e5b5a2d294a200dfeee25558963ca50141b6dc5c08c1dd6880607e0c35a57"
        captures[case] = values = samples(binary)
        comparison = json.loads((folder / "archive-comparison.json").read_text())
        assert comparison["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
        assert comparison["missing"] == comparison["changed"] == []
        assert comparison["matching"] == comparison["release_files"] == 1317
        assert digest + "  /evidence/downloaded.bin" in (folder / "observation.log").read_text()
        assert "Log Browser - downloaded.bin" in (folder / "window.txt").read_text()
        log = (folder / "release-excerpt.log").read_text()
        assert all(s in log for s in ("GraphItem: GPS Status 0", "Graphing GPS - Status", "GraphItem_GetList GPS Status 0"))
        screenshot = folder / "graph.png"
        assert hashlib.sha256(screenshot.read_bytes()).hexdigest() == REVIEWED_GRAPHS[case]
        with Image.open(screenshot) as image:
            graph = image.convert("RGB")
            assert graph.size == (1280, 800)
            red = (255, 0, 0)
            region = graph.crop((80, 82, 1032, 469))
            if case == "outage":
                for point in ((300, 136), (750, 414), (930, 136)):
                    assert graph.getpixel(point) == red
                for point in ((300, 414), (750, 136), (930, 414)):
                    assert graph.getpixel(point) != red
            else:
                rows = {y: region.crop((0, y, region.width, y+1)).getcolors(region.width) for y in range(region.height)}
                red_rows = [(y, count) for y, colors in rows.items() for count, color in colors if color == red]
                assert len(red_rows) == 1 and red_rows[0][1] > 600
    series = captures["outage"]
    transitions = [p for i,p in enumerate(series) if i == 0 or p[1] != series[i-1][1]]
    assert transitions == [(26609352,6), (48809635,1), (74009551,6)]
    assert Counter(q for _,q in series) == {6:121,1:126}
    assert Counter(q for _,q in captures["control"]) == {6:182}
    all_mean = sum(q for _,q in series) / len(series)
    legend_mean = sum(q for _,q in series[1:]) / (len(series)-1)
    assert round(all_mean, 2) == 3.45 and round(legend_mean,2) == 3.44
    return {"stock_graphs": 2, "outage_samples": len(series), "no_fix_samples": 126, "control_samples": 182,
            "outage_s": (transitions[2][0] - transitions[1][0]) / 1e6, "release_files_each": 1317}


if __name__ == "__main__":
    print(verify())
