"""Verify the original executable, passive stock route and matched map images."""
import argparse
import hashlib
from pathlib import Path
import runpy
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from PIL import Image, ImageChops


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MAP = (395, 217, 1136, 595)
PURPLE = (128, 0, 128)


def inspect(out, replay_il):
    route = (HERE / "release-route.txt").read_text(encoding="utf-8")
    with ZipFile(ROOT / "mission-planner-portable.zip") as release:
        sha = hashlib.sha256(release.read("MissionPlanner.exe")).hexdigest()
    assert sha == "a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a"
    assert sha in route
    for key in ("::OnLoad(", "::BGNoFly(", "NoFly::Scan(", "NoFly::LoadNoFly(", "::add_NoFlyEvent(",
                "::NoFly_NoFlyEvent(", "::get_NoFlyZones(", "GMapOverlay>::Add(", "GMapPolygon>::Add(",
                "Color::get_Purple()", "Color::get_Blue()"):
        assert key in route, key
    if replay_il:
        reader = runpy.run_path(str(ROOT / "gui-original-copter-osd/read_registration.py"))["inspect"]
        reader.__globals__["HERE"] = HERE
        assert reader() == route
    fixture = ET.parse(HERE / "synthetic.kml")
    polygons = fixture.findall(".//{*}Polygon")
    assert len(polygons) == 1 and polygons[0].get("id") == "fictional-triangle"
    points = polygons[0].findtext(".//{*}coordinates").split()
    assert len(points) == 4 and points[0] == points[-1] and len(set(points)) == 3
    images = {}
    profiles = []
    for case in ("empty", "synthetic"):
        profiles.append((out / (case + "-initial-user-config.xml")).read_bytes())
        methods = (out / (case + "-methods.txt")).read_text()
        assert "ENTER: MissionPlanner.NoFly.NoFly:Scan " in methods
        assert "LEAVE: MissionPlanner.GCSViews.FlightData:NoFly_NoFlyEvent " in methods
        assert "LEAVE: MissionPlanner.NoFly.NoFly:Scan " in methods
        if case == "synthetic":
            order = [methods.index(word) for word in ("NoFly:LoadNoFly ", "SharpKml.Dom.Polygon:", "fictional-triangle", "FlightData:NoFly_NoFlyEvent")]
            assert order == sorted(order)
        else:
            assert "NoFly:LoadNoFly " not in methods and "fictional-triangle" not in methods
        tree = (out / (case + "-windows-flight-data.txt")).read_text()
        assert 'Mission Planner 1.3.83 build 1.3.9384.38258' in tree
        interfaces = (out / (case + "-interfaces.txt")).read_text().splitlines()[2:]
        assert [line.split(":")[0].strip() for line in interfaces] == ["lo"]
        for suffix in ("", "-zoomed"):
            with Image.open(out / (case + suffix + ".png")) as shot:
                assert shot.size == (1280, 800)
                images[case + suffix] = shot.convert("RGB")
    assert profiles[0] == profiles[1]
    config = ET.fromstring(profiles[0])
    assert [config.findtext(key) for key in ("maplast_lat", "maplast_lng", "maplast_zoom")] == ["0.25", "0.25", "12"]
    changes = {}
    for suffix in ("", "-zoomed"):
        empty, test = [images[case + suffix].crop(MAP) for case in ("empty", "synthetic")]
        delta = ImageChops.difference(empty, test)
        colors = {color: count for count, color in test.getcolors(test.width * test.height)}
        change = sum(count for count, color in delta.getcolors(test.width * test.height) if color != (0, 0, 0))
        assert PURPLE not in {color for count, color in empty.getcolors(empty.width * empty.height)}
        if suffix:
            assert delta.getbbox() == (61, 44, 569, 357)
            assert change == 76992 and colors[PURPLE] == 6500
            assert images["synthetic-zoomed"].getpixel((700, 422)) == (113, 113, 143)
        else:
            assert not change and PURPLE not in colors
        changes[suffix.lstrip("-") or "initial"] = change
    return changes


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=HERE)
    parser.add_argument("--replay-il", action="store_true")
    args = parser.parse_args()
    print(inspect(args.out, args.replay_il))
