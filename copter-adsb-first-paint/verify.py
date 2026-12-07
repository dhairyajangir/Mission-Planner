"""Compare retained Mono traces and screenshots without starting a simulator."""
from datetime import datetime, timezone
from decimal import Decimal as D
import hashlib
import json
from pathlib import Path
import re

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
EXPOSE = ROOT / "gui-original-copter-adsb-expose-comparison"
LONG = ROOT / "gui-original-copter-adsb-thread-samples/long-window"
DEBUG = ROOT / "gui-original-copter-adsb-poststartup-connection/target-confirmed"
PANE = (260, 152, 1180, 670)
RENDERED = "29424a102ffd9395e0a2930a27d6bee4ff583907026009f1333182fc949b59aa"
BLANK = "d15576b3015223f7ca3330b9c05cb4441d6dfa0f64091b7137d8bebbe214810f"
GREEN = (143, 187, 30)
STAMP = re.compile(r"^\[(0x[0-9a-f]+): (\d+\.\d+) \d+\] ")
PAGE = "MissionPlanner.GCSViews.ConfigurationView.ConfigADSB"
BUTTON = "MissionPlanner.Controls.BackstageView.BackstageViewButton"


def utc(text):
    date, seconds = text.removesuffix("Z").rsplit(":", 1)
    minute = datetime.strptime(date, "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
    return D(int(minute.timestamp())) + D(seconds)


def clock(value):
    second = int(value)
    return datetime.fromtimestamp(second, timezone.utc).strftime("%H:%M:%S") + format(value - second, ".6f")[1:]


def capture(folder, stage):
    with Image.open(folder / f"screen-{stage}.png") as original:
        im = original.convert("RGB")
    digest = hashlib.sha256(im.crop(PANE).tobytes()).hexdigest()
    assert digest in (BLANK, RENDERED)
    on_adsb = im.getpixel((95, 550)) == GREEN
    on_mandatory = im.getpixel((95, 190)) == GREEN
    assert on_adsb != on_mandatory
    assert on_adsb == (digest == RENDERED)
    return "reference" if on_adsb else "blank"


def compare(folder, stages):
    lines = (folder / "release.log").read_text(errors="replace").splitlines()
    def after(mark, start=0):
        return next(i for i in range(start, len(lines)) if mark in lines[i])
    def time(index):
        return D(STAMP.match(lines[index])[2])
    bind = after("ENTER: " + PAGE + ":BindParamList")
    bound = after("LEAVE: " + PAGE + ":BindParamList", bind)
    activated = after("LEAVE: " + PAGE + ":Activate", bound)
    selected = after("ENTER: " + BUTTON + ":set_IsSelected", activated)
    assert lines[selected].endswith(", 1)")
    pointer = re.search(r"this:(0x[0-9a-f]+)\[", lines[selected])[1]
    switched = after("LEAVE: MissionPlanner.Controls.BackstageView.BackstageView:ActivatePage", selected)
    thread = STAMP.match(lines[switched])[1]
    paints = [i for i in range(switched + 1, len(lines))
              if "ENTER: " + BUTTON + ":OnPaint " in lines[i] and STAMP.match(lines[i])[1] == thread]
    target = [i for i in paints if f"this:{pointer}[" in lines[i]]
    assert all(STAMP.match(lines[i])[1] == thread for i in (bind, bound, activated, selected))
    result = {"selected_object": pointer,
              "switch_to_first_button_s": str(time(paints[0]) - time(switched)) if paints else None,
              "switch_to_selected_button_s": str(time(target[0]) - time(switched)) if target else None,
              "selected_button_trace_count": len(target),
              "sampled_panes": {stage: capture(folder, stage) for stage in stages}}
    if folder not in (EXPOSE, EXPOSE / "comparison"):
        return result
    obs = (folder / "observation.log").read_text()
    times = {event: utc(stamp) for stamp, event in re.findall(
        r"^(\S+Z) ((?:begin|end) uncovered (?:untouched-start|before))$", obs, re.M)}
    start, end = (times[which + " uncovered untouched-start"] for which in ("begin", "end"))
    # Both source timestamps occur between BindParamList entry and exit. They print
    # whole milliseconds from DateTime.Now. Resolve their minute against the guest log.
    markers = re.findall(r"^(Disposed|Sorted) (\d{2}\.\d{3})$", "\n".join(lines[bind:bound]), re.M)
    assert [label for label, _ in markers] == ["Disposed", "Sorted"]
    wall = []
    for _, seconds in markers:
        stamp = start - start % 60 + D(seconds)
        if stamp > start:
            stamp -= 60
        wall.append(stamp)
    assert wall[0] < wall[1] < start
    # Allow one millisecond for wall stamps and ten microseconds for Mono text.
    lo = wall[1] + time(target[0]) - time(bound) - D("0.00001")
    hi = wall[0] + time(target[0]) - time(bind) + D("0.00101")
    result["estimated_selected_button_utc"] = [clock(lo), clock(hi)]
    result["first_capture_utc"] = [clock(start), clock(end)]
    result["next_capture_utc"] = [clock(times["begin uncovered before"]), clock(times["end uncovered before"])]
    client_counts = []
    for key in ("id", "registration"):
        imgs = []
        for stage in ("untouched-start", "before"):
            with Image.open(folder / f"client-{key}-{stage}.png") as image:
                imgs.append(image.convert("RGB"))
        client_counts.append([len(img.getcolors(img.width * img.height)) for img in imgs])
        if folder == EXPOSE / "comparison":
            assert imgs[0].tobytes() == imgs[1].tobytes()
    result["client_colors_first_and_next"] = client_counts
    if folder == EXPOSE / "comparison":
        assert start < lo < hi < end
    else:
        assert end < lo < hi < times["begin uncovered before"]
    return result


def collect():
    expose_stages = ("untouched-start", "before")
    scheduled = ("adsb-15", "adsb-45", "adsb-90")
    cases = {"pilot": compare(EXPOSE, expose_stages),
             "completed": compare(EXPOSE / "comparison", expose_stages),
             "long_window": compare(LONG, scheduled),
             "managed_debugger": compare(DEBUG, scheduled)}
    assert [case["switch_to_selected_button_s"] for case in cases.values()] == [
        "8.69598", "3.39911", "37.86780", None]
    assert cases["pilot"]["client_colors_first_and_next"] == [[1, 202], [2, 228]]
    assert cases["completed"]["client_colors_first_and_next"] == [[202, 202], [228, 228]]
    return cases


def verify():
    result = collect()
    assert result == json.loads((HERE / "observed.json").read_bytes())
    return result


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
