"""Cross-check release input, linked frame records, control trees, pixels and transport state."""
import csv
import json
from pathlib import Path
import re
from zipfile import ZipFile

from PIL import Image, ImageChops, ImageDraw
from run import ARCHIVE, FRAMES, HERE, PHASES, ROOT, ZIP_SHA, fixture, sha


def read_tree(case):
    with (HERE / (case + ".tsv")).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file, delimiter="\t"))


def is_row(row):
    return row["type"] == "Label" and row["text"].startswith("Motor Number:")


def read_image(case):
    with Image.open(HERE / (case + ".png")) as image:
        return image.convert("RGB")


def verify():
    results = json.loads((HERE / "results.json").read_text())
    assert results["archive_sha256"] == ZIP_SHA == sha(ARCHIVE.read_bytes())
    with ZipFile(ARCHIVE) as release:
        original = release.read("APMotorLayout.json")
        for member, recorded in results["members"].items():
            assert recorded == sha(release.read(member)), member
    table = json.loads(original)
    assert table["Version"] == "AP_Motors library test ver 1.2"
    assert set(results["cases"]) == {phase + "-" + frame for frame in FRAMES for phase in PHASES}
    prior_path = ROOT / "sitl-evidence/live-gui-vehicles/vehicles-summary.csv"
    with prior_path.open(encoding="utf-8-sig", newline="") as file:
        previous_gui = {row["label"]: row for row in csv.DictReader(file)}
    for frame, value in FRAMES.items():
        entry, = [row for row in table["layouts"] if (row["Class"], row["Type"]) == (value, 0)]
        motors = sorted(entry["motors"], key=lambda x: x["TestOrder"])
        texts = [f'Motor Number: {m["Number"]}, {m["Rotation"]}' for m in motors]
        count = len(texts)
        assert count == (6 if frame == "hexa" else 8)
        prior = (ROOT / f"sitl-evidence/motor-layout-page/layout-{frame}.txt").read_text(encoding="utf-8-sig")
        assert f"BEFORE-ACTIVATE vehicle FRAME_CLASS={value} FRAME_TYPE=0" in prior
        assert f"PAGE enabled=True motormax={count}" in prior
        assert re.findall(r"LABEL y=\d+ x=\d+ text=(Motor Number:[^\r\n]+)", prior) == texts
        gui = previous_gui["copter-" + frame]
        assert re.findall(r"Motor Number: \d+, C?CW", gui["motor_test_page_texts"]) == texts
        assert int(gui["buttons_named_test_motor"]) == count

        baseline = read_tree("baseline-" + frame)
        healthy = read_image("baseline-" + frame)
        assert healthy.size == (920, 640)
        for phase in PHASES:
            case = phase + "-" + frame
            row = results["cases"][case]
            assert row["firmware"] == "ArduCopter2" and row["frame_class"] == str(value)
            assert row["mav_type"] == ("HEXAROTOR" if frame == "hexa" else "OCTOROTOR")
            assert row["frame_type"] == "0" and row["page_enabled"] == row["page_visible"] == "True"
            assert row["stream_open"] == "False" and row["packets_sent"] == row["packets_received"] == "0"
            assert row["layout_sha256"] == sha(fixture(original, phase))
            assert row["png_sha256"] == sha((HERE / (case + ".png")).read_bytes())
            assert row["tsv_sha256"] == sha((HERE / (case + ".tsv")).read_text(encoding="utf-8").encode())
            tree = read_tree(case)
            omitted = phase == "without_" + frame
            assert tree == ([r for r in baseline if not is_row(r)] if omitted else baseline)
            assert [r["text"] for r in tree if is_row(r)] == ([] if omitted else texts)
            captions = {r["text"] for r in tree if r["type"] == "Label"}
            assert {"Class: " + frame.capitalize(), "Type: Plus"} <= captions
            buttons = [r for r in tree if re.fullmatch(r"Test motor [A-Z]", r["text"])]
            assert [r["text"] for r in buttons] == ["Test motor " + chr(65 + i) for i in range(count)]
            assert all(r["enabled"] == r["visible"] == "True" for r in buttons)
            image = read_image(case)
            if not omitted:
                assert healthy.tobytes() == image.tobytes()
                continue
            diff = ImageChops.difference(healthy, image)
            assert diff.getbbox()
            for r in baseline:
                if not is_row(r):
                    continue
                x, y, w, h = [int(r[k]) for k in ("x", "y", "width", "height")]
                bounds = (x, y, x + w, y + h)
                assert len(image.crop(bounds).getcolors(w * h)) == 1
                assert diff.crop(bounds).getbbox()
                ImageDraw.Draw(diff).rectangle((x, y, x + w - 1, y + h - 1), fill=0)
            assert diff.getbbox() is None, "Unexpected pixels changed outside row labels"
    print("Verified both archived frames, eight release component cases, exact selective pixel loss and zero packets.")


if __name__ == "__main__":
    verify()
