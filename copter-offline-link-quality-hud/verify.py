"""Verify retained file-reader state and stock HUD pixels offline."""
import csv
from datetime import datetime
import hashlib
import json
import runpy
from pathlib import Path
from zipfile import ZipFile

from PIL import Image

HERE = Path(__file__).resolve().parent
OBS = HERE / "observed"


def verify():
    helpers = runpy.run_path(str(HERE / "capture.py"))
    expected_names = helpers["RELEASE_FILES"]
    assert (OBS / "heartbeat.tlog").read_bytes() == helpers["fixture"]()
    hashes = json.loads((OBS / "release.json").read_text())
    assert set(hashes) == set(expected_names)
    with ZipFile(HERE.parent / "mission-planner-portable.zip") as archive:
        assert hashes == {name: hashlib.sha256(archive.read(name)).hexdigest() for name in expected_names}
    with (OBS / "stages.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert [r["stage"] for r in rows] == ["fresh", "two-seconds", "stale", "resumed"]
    assert [int(r["read_count"]) for r in rows] == [2, 2, 2, 3]
    for key in ("quality", "hud"):
        assert [int(r[key]) for r in rows] == [100, 100, 0, 100]
    assert all((r["log_mode"], r["open"], r["armed"]) == ("True", "False", "False") for r in rows)
    assert len({r["kept"] for r in rows[:3]}) == 1
    assert float(rows[3]["kept"]) > float(rows[0]["kept"]) > 0
    assert all(float(r["lost"]) == 0 for r in rows)
    # .NET's round-trip timestamp has seven fractional digits; Python 3.10 accepts six.
    marks = [datetime.fromisoformat(r["last_valid_utc"][:26] + "+00:00") for r in rows]
    assert marks[0] == marks[1] == marks[2] < marks[3]
    ages = [float(r["age_ms"]) for r in rows]
    assert 0 <= ages[0] < 1000 and 2000 < ages[1] < 10000 < ages[2]
    assert 0 <= ages[3] < 1000 and (marks[3] - marks[2]).total_seconds() >= ages[2] / 1000
    frames = []
    for row in rows:
        with Image.open(OBS / (row["stage"] + ".png")) as image:
            assert image.size == (98, 31)
            rgb = image.convert("RGB")
            frames.append(rgb.tobytes())
            colors = {color: count for count, color in rgb.getcolors(98 * 31)}
            green, red = colors.get((0, 128, 0), 0), colors.get((255, 0, 0), 0)
            assert (green, red) == ((0, 213) if row["stage"] == "stale" else (168, 0))
    assert frames[0] == frames[1] == frames[3] and frames[0] != frames[2]
    return {"stages": 4, "fresh_pct": 100, "stale_pct": 0, "resumed_pct": 100,
            "stale_age_ms": ages[2], "open_transport_stages": 0}


if __name__ == "__main__":
    print(verify())
