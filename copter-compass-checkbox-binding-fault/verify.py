"""Verify recorded control trees, pixels, runtime counters and original SITL row."""
import csv
from io import StringIO
import json
from pathlib import Path
from zipfile import ZipFile

from PIL import Image
from run import HERE, ROOT, ZIP_SHA, sha


def verify():
    data = json.loads((HERE / "results.json").read_text())
    assert data["zip_sha256"] == ZIP_SHA
    with ZipFile(ROOT / "mission-planner-portable.zip") as zipped:
        for name, expected in data["release_members"].items():
            assert sha(zipped.read(name)) == expected, name
    with (ROOT / "sitl-evidence/page-controls-2/page-controls.csv").open(newline="", encoding="utf-8-sig") as file:
        assert ["ConfigHWCompass2", "mavlinkCheckBoxUseCompass3", "COMPASS_USE3", "checkbox",
                "1", "False", "0", "", "0", "applied", "1", "restored"] in list(csv.reader(file))
    expected = {
        "present": ("True", "True", "Checked", "COMPASS_USE3"),
        "removed_reused": ("False", "True", "Checked", "COMPASS_USE3"),
        "absent_fresh": ("False", "False", "Unchecked", ""),
        "restored_reused": ("True", "True", "Checked", "COMPASS_USE3"),
    }
    assert [row["case"] for row in data["rows"]] == list(expected)
    images = {}
    for row in data["rows"]:
        name = row["case"]
        assert (row["primary_present"], row["enabled"], row["check_state"], row["param_name"]) == expected[name]
        assert row["alias_present"] == "False" and row["text"] == "Use Compass 3" and row["visible"] == "True"
        assert row["reference_enabled"] == "True" and row["reference_state"] == "Checked"
        assert row["reference_param"] == "COMPASS_USE2" and row["memory_open"] == "True"
        for field in ("input_bytes", "packets_received", "packets_sent", "transport_write_calls"):
            assert row[field] == "0", (name, field)
        tree = (HERE / (name + ".tsv")).read_text()
        assert sha(tree.encode()) == data["artifacts"][name + ".tsv"]
        controls = {line[0]: line[1:] for line in csv.reader(StringIO(tree), delimiter="\t")}
        page = "/ConfigHWCompass2"
        assert controls[page][:3] == ["ConfigHWCompass2", "True", "True"]
        assert controls[page + "/mavlinkCheckBoxUseCompass3"] == [
            "MavlinkCheckBox", "True", row["enabled"], row["check_state"], row["param_name"], "Use Compass 3"]
        assert controls[page + "/mavlinkCheckBoxUseCompass2"] == [
            "MavlinkCheckBox", "True", "True", "Checked", "COMPASS_USE2", "Use Compass 2"]
        image = HERE / (name + ".png")
        assert sha(image.read_bytes()) == data["artifacts"][image.name]
        with Image.open(image) as png:
            assert png.size == (103, 18)
            images[name] = png.convert("RGB").tobytes()
    assert images["present"] == images["removed_reused"] == images["restored_reused"]
    changed = sum(images["present"][i:i + 3] != images["absent_fresh"][i:i + 3]
                  for i in range(0, len(images["present"]), 3))
    assert changed == 678, changed
    print("Verified the exact studied checkbox, four trees, four pixel crops and zero traffic.")


if __name__ == "__main__":
    verify()
