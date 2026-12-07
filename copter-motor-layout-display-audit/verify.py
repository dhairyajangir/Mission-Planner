"""Compare preserved Quad/Plus display rows with the release archive and vehicle replies."""
import csv
import gzip
import json
from pathlib import Path
import re
import runpy
import zipfile

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
GUI = ROOT / "gui-original-copter-actuator-displays"
PROBES = ROOT / "sitl-evidence/motor-layout-page"


def csv_rows(path):
    with path.open(encoding="utf8", newline="") as stream:
        return list(csv.DictReader(stream))


def verify():
    prior = runpy.run_path(str(GUI / "verify.py"))["inspect"]()
    assert prior == json.loads((GUI / "verification.json").read_text())
    decoder = runpy.run_path(str(ROOT / "gui-original-copter-plan-download/verify.py"))
    params = {"FRAME_CLASS": set(), "FRAME_TYPE": set()}
    for _, msg in decoder["release_messages"](gzip.decompress((GUI / "vehicle.tlog.gz").read_bytes())):
        if (msg.get_srcSystem(), msg.get_srcComponent(), msg.get_type()) == (1, 1, "PARAM_VALUE") and msg.param_id in params:
            params[msg.param_id].add(msg.param_value)
    assert params == {"FRAME_CLASS": {1}, "FRAME_TYPE": {0}}
    with zipfile.ZipFile(ROOT / "mission-planner-portable.zip") as archive:
        layout = json.loads(archive.read("APMotorLayout.json"))
    assert layout["Version"] == "AP_Motors library test ver 1.2"
    by_pair = {(row["Class"], row["Type"]): row for row in layout["layouts"]}
    motors = sorted(by_pair[(1, 0)]["motors"], key=lambda motor: motor["TestOrder"])
    tree = (GUI / "windows-motor.txt").read_text()
    assert '"Class: Quad"' in tree and '"Type: Plus"' in tree
    controls = re.findall(r'"(Test motor [A-Z]|Motor Number: [^"]+)": \(\)\s+(\d+)x(\d+)\+\d+\+\d+\s+\+(\d+)\+(\d+)$', tree, re.M)
    assert len(motors) == 4 and len(controls) == 8
    bright = []
    with Image.open(GUI / "motor.png") as original:
        image = original.convert("RGB")
        for i, motor in enumerate(motors):
            button, label = controls[2*i:2*i+2]
            assert motor["TestOrder"] == i+1 and button[0] == "Test motor " + chr(65+i)
            assert label[0] == f'Motor Number: {motor["Number"]}, {motor["Rotation"]}'
            width, height, x, y = map(int, label[1:])
            assert y == int(button[-1])+5 and x == int(button[-2])+85
            crop = image.crop((x, y, x+width, y+height))
            colors = crop.getcolors(width*height)
            bright.append(sum(count for count, color in colors if min(color)>160))
    assert bright == [187, 198, 188, 201]
    table = csv_rows(ROOT / "sitl-evidence/motor-layout-compare/layout-vs-source.csv")
    assert len(table) == 78 and sum(r["verdict"] == "agree" for r in table) == 56
    tri = [r for r in table if r["verdict"].startswith("JSON only")]
    assert len(tri) == 19 and {r["frame_class"] for r in tri} == {"7"}
    missing = {(int(r["frame_class"]), int(r["frame_type"])) for r in table if r["verdict"].startswith("source only")}
    cases = {(1, 19): ("extra-y4", 4, "Y4"), (4, 20): ("extra-octaquad-xcor", 8, "unknown"),
             (4, 21): ("extra-octaquad-cwxcor", 8, "unknown")}
    assert missing == set(cases) and not missing.intersection(by_pair)
    for (cls, typ), (name, count, caption) in cases.items():
        log = (PROBES / (name+".txt")).read_text()
        assert f"FRAME_CLASS={cls} FRAME_TYPE={typ}" in log and f"FrameType = Type: {caption}" in log
        assert len(re.findall(r"BUTTON .*text=Test motor [A-Z] tag=", log)) == count
        assert "text=Motor Number:" not in log and "STATUS ok" in log
    baseline = csv_rows(PROBES / "page-vs-sweep.csv")
    matched = [r for r in baseline if r["verdict"].startswith("labels match")]
    assert len(baseline) == 14 and len(matched) == 11
    assert all(r["page_motor_numbers_in_button_order"] == r["servos_that_moved_in_sequence_order"] for r in matched)
    return dict(stock_gui_frames=1, stock_rendered_rows=4, label_bright_pixels=bright,
                static_shared_pairs=56, static_tri_pairs=19, component_frames=len(baseline),
                component_label_matches=len(matched), component_source_only_fallbacks=len(cases))


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
