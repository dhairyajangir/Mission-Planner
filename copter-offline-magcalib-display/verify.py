"""Check the saved stock-application result, both capture methods, and the input file."""
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def verify():
    fixture = ROOT / "sitl-evidence/tlog-playback-probe/control.tlog"
    data = fixture.read_bytes()
    digest = sha256(data).hexdigest()
    observation = (HERE / "observation.log").read_text(errors="replace")
    assert len(data) == 25 and digest + "  /evidence/control.tlog" in observation
    decode = runpy.run_path(str(ROOT / "gui-original-copter-plan-download/verify.py"))["release_messages"]
    assert [(m.get_srcSystem(), m.get_srcComponent(), m.get_type()) for _, m in decode(data)] == [(255, 190, "HEARTBEAT")]
    assert re.findall(r"^\s*(\w+):\s+\d+", observation, re.M) == ["lo"]
    assert "Preloaded only DisabledPlugins in the fresh guest profile." in observation
    archive = json.loads((HERE / "archive-comparison.json").read_text())
    assert archive["matching"] == archive["release_files"] == 1317 and not archive["changed"] and not archive["missing"]
    assert archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    log = (HERE / "release.log").read_text(errors="replace")
    markers = ["INFO MissionPlanner.MagCalib - Start log:", "INFO MissionPlanner.MagCalib - Log Processed",
               "Extracted 0 data points", "CustomMessageBox.Show"]
    position = log.index(markers[0])
    for marker in markers[1:]:
        position = log.index(marker, position + 1)
    assert not any(s in log for s in ("Least Sq Done", "New Mag Offsets", "These have been saved for you"))
    tools = (HERE / "windows-tools.txt").read_text()
    assert '"mag calb log"' in tools and '"temp"' in tools
    picker = (HERE / "windows-picker.txt").read_text()
    assert all('"' + text + '"' in picker for text in ("Open", "File name:", "Files of type:"))
    window = (HERE / "windows-result.txt").read_text()
    assert '"Log does not contain enough data": ()  191x17+16+10  +507+343' in window
    assert '"OK": ()  75x23+183+59  +674+392' in window
    script = (HERE / "capture.sh").read_text()
    assert script.endswith((HERE / "actions.sh").read_text())
    assert 'cp /tmp/fb/Xvfb_screen0 "/evidence/screen-$1.xwd"' in script
    assert script.index("snapshot result") < script.index("xwd -silent -root -out /evidence/result-root.xwd")
    with Image.open(HERE / "screen-result.png") as frame, Image.open(HERE / "result-root.png") as direct:
        assert frame.size == direct.size == (1280, 800)
        foreground = frame.convert("RGB").crop((507, 343, 698, 360))
        colors = foreground.getcolors(191*17)
        bright = sum(count for count, color in colors if min(color) > 160)
        area = direct.convert("RGB").crop((491, 333, 784, 442))
        black = area.getcolors(293*109)
        assert bright == 250 and black == [(293*109, (0, 0, 0))]
    return dict(release_files=1317, input_messages=1, magnetometer_messages=0, extracted_points=0,
                result="Log does not contain enough data", framebuffer_label_bright_pixels=bright,
                root_modal_black_pixels=black[0][0])


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
