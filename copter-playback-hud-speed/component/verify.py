"""Validate stock HUD images and release identity without rerunning the component."""
import csv
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
OBS = HERE/"observed"


def verify():
    expected = {"zero-air": (0,17), "near-zero-air": (0.01,17),
                "positive-reference": (17,3), "zero-reference": (0,0)}
    with (OBS/"inputs.csv").open(newline="") as f:
        values = {r["case"]: (float(r["airspeed_mps"]),float(r["groundspeed_mps"])) for r in csv.DictReader(f)}
    assert values == expected
    hashes = json.loads((OBS/"release.json").read_text())
    assert set(hashes) == {"MissionPlanner.Controls.dll","MissionPlanner.Utilities.dll","MissionPlanner.exe.config"}
    with ZipFile(HERE.parents[1]/"mission-planner-portable.zip") as z:
        assert hashes == {name:hashlib.sha256(z.read(name)).hexdigest() for name in hashes}
    images = {}
    for name in expected:
        with Image.open(OBS/(name+".png")) as image:
            assert image.size == (140,195)
            images[name] = image.convert("RGB")
    numeral = (0,14,56,34)
    captions = (0,150,140,195)
    def diff(left, right, box):
        return ImageChops.difference(images[left].crop(box),images[right].crop(box)).getbbox()
    assert diff("zero-air","positive-reference",numeral) is None
    assert diff("near-zero-air","zero-reference",numeral) is None
    assert diff("zero-air","near-zero-air",numeral) == (0,4,45,18)
    assert diff("zero-air","near-zero-air",captions) is None
    assert diff("zero-air","positive-reference",captions) is not None
    assert diff("near-zero-air","zero-reference",captions) is not None
    return dict(component_frames=len(images), groundspeed_mps=17, zero_air_tape_mps=17, near_zero_air_tape_mps=0)


if __name__ == "__main__":
    print(verify())
