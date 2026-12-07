"""Offline replay of the pane observations and paired stock method timestamps."""
import argparse
import csv
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import runpy

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = HERE / "observed"
EXPOSE = ROOT / "gui-original-copter-adsb-expose-comparison"
METHOD = re.compile(r"^\[(0x[0-9a-f]+): (\d+\.\d+) \d+\] (ENTER|LEAVE): (\S+)", re.M)
BLANK = "d15576b3015223f7ca3330b9c05cb4441d6dfa0f64091b7137d8bebbe214810f"
REFERENCE = "29424a102ffd9395e0a2930a27d6bee4ff583907026009f1333182fc949b59aa"


def seconds(stamp):
    return datetime.fromisoformat(stamp[:26]).replace(tzinfo=timezone.utc).timestamp()


def pane(path):
    with Image.open(path) as im:
        assert im.size == (1280, 800)
        return hashlib.sha256(im.convert("RGB").crop((260, 152, 1180, 670)).tobytes()).hexdigest()


def marker(text, label):
    return float(re.search(r"^" + label + r" (\d{2}\.\d{3})$", text, re.M)[1])


def group_stamp(text, label):
    return seconds(next(line.split()[0] for line in text.splitlines() if line.endswith(label)))


def historic(path):
    log = (path / "observation.log").read_text()
    release = (path / "release.log").read_text(errors="replace")
    first = group_stamp(log, "begin uncovered untouched-start")
    last = group_stamp(log, "end uncovered before")
    sorted_at = first // 60 * 60 + marker(release, "Sorted")
    assert sorted_at <= first < last < sorted_at + 60
    assert pane(path / "root-untouched-start.png") == BLANK
    assert pane(path / "root-before.png") == REFERENCE
    # Sorted truncates to milliseconds. Camera groups include the root acquisition.
    return {"blank_after_sort_at_least_s": math.floor((first-sorted_at-.001)*1000)/1000,
            "paint_after_sort_by_s": math.ceil((last-sorted_at+.000001)*1000)/1000}


def run():
    obs = (DATA / "observation.log").read_text()
    release = (DATA / "release.log").read_text(errors="replace")
    close = group_stamp(obs, "passive display sampling ended")
    lower = group_stamp(obs, "adsb target " + re.search(r" adsb target (\d+)", obs)[1])
    start_minute = lower // 60 * 60
    ui = next(m[1] for m in METHOD.finditer(release) if m[4].endswith("ConfigADSB:Activate"))
    edges = [(float(m[2]), m[3], m[4].split(".")[-1]) for m in METHOD.finditer(release) if m[1] == ui]
    def edge(name, direction, earliest=0):
        return next(t for t, event, method in edges if t >= earliest and event == direction and method == name)

    bind = edge("ConfigADSB:BindParamList", "ENTER")
    sort = edge("ConfigADSB:SortParamList", "ENTER")
    sorted_trace = edge("ConfigADSB:SortParamList", "LEAVE")
    bound = edge("ConfigADSB:BindParamList", "LEAVE")
    activated = edge("ConfigADSB:Activate", "LEAVE")
    selected = edge("BackstageViewButton:set_IsSelected", "LEAVE", activated)
    switched = edge("BackstageView:ActivatePage", "LEAVE", selected)
    assert bind < sort < sorted_trace < bound < activated < selected < switched
    disposed, sorted_at, done = [start_minute + marker(release, x) for x in ("Disposed", "Sorted", "Activate Done")]
    # Each stock wall-clock marker occurs between the two trace edges. Account for
    # its 1ms truncation and 10us trace resolution on both sides.
    brackets = [(disposed, bind, sort), (sorted_at, sorted_trace, bound), (done, bound, activated)]
    origin_lo = max(w-t2-.00001 for w, t1, t2 in brackets)
    origin_hi = min(w+.001-t1+.00001 for w, t1, t2 in brackets)
    assert 0 < origin_hi-origin_lo < .003
    end = switched + 60

    with (DATA / "samples.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    readings = [(int(r["utc_start_ns"])/1e9, int(r["utc_end_ns"])/1e9, r["pane_sha256"]) for r in rows]
    assert all(a<=b and b<c for (a,b,_),(c,_,_) in zip(readings,readings[1:]))
    before = pane(DATA / "sample-preclick.png")
    assert before not in (REFERENCE, BLANK)
    assert pane(DATA / "sample-blank.png") == pane(DATA / "screen-final.png") == BLANK
    first_blank = next(i for i,r in enumerate(readings) if r[2]==BLANK)
    assert all(d == before for _,_,d in readings[:first_blank])
    assert all(d == BLANK for _,_,d in readings[first_blank:])
    live_blank = [(a,b) for a,b,d in readings if d == BLANK and b < close]
    studied = [(a,b) for a,b in live_blank if a >= switched+origin_hi and b <= end+origin_lo]
    assert len(studied)>200 and live_blank[0][0] < switched+origin_lo < end+origin_hi < live_blank[-1][0]

    calls = [(t,d) for t,d,m in edges if m == "FlightData:updateBindingSourceWork"]
    assert all(d == ("ENTER" if i%2==0 else "LEAVE") for i,(_,d) in enumerate(calls))
    clipped = [min(end,y)-max(switched,x) for (x,_),(y,_) in zip(calls[::2],calls[1::2]) if min(end,y)>max(switched,x)]
    paints = Counter(m for t,d,m in edges if switched <= t <= end and d=="ENTER" and m.endswith(":OnPaint"))
    assert any(t<switched and d=="ENTER" and m=="BackstageViewButton:OnPaint" for t,d,m in edges)
    archive = json.loads((DATA / "archive-comparison.json").read_text())
    assert archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    assert archive["matching"]==archive["release_files"]==1317 and not archive["changed"] and not archive["missing"]
    assert all("MissionPlanner.log" in addition for addition in archive["added"])
    assert re.findall(r"^\s*(\w+):\s+\d+\s+\d+", obs, re.M)==["lo"]
    assert "24afb2e186bcdf66c66d7cb5b88fb7afeaa2a0b89bf63c9d58e4fb2029ac2b54  /sim/arducopter" in obs
    assert "Aircraft Registration" in (DATA/"windows-final.txt").read_text()
    assert (DATA/"capture.sh").read_text() == runpy.run_path(str(HERE/"capture.py"))["script"]()
    wire = runpy.run_path(str(ROOT/"gui-original-copter-adsb-poststartup-connection/verify.py"))["read_wire"](DATA)
    return {"same_thread":ui,"sort_s":round(sorted_trace-sort,5),"sort_end_to_switch_exit_s":round(switched-sorted_trace,5),
            "wall_to_trace_origin_range_ms":round((origin_hi-origin_lo)*1000,3),
            "all_samples":len(rows),"before_blank":first_blank,"blank_samples":len(rows)-first_blank,
            "last_pre_finish_blank_after_sort_at_least_s":round(live_blank[-1][0]-sorted_at-.001,4),
            "post_switch_window_s":60,"blank_reads_wholly_inside_window":len(studied),
            "largest_start_gap_inside_window_s":round(max(b[0]-a[0] for a,b in zip(studied,studied[1:])),4),
            "overlapping_paired_callbacks":len(clipped),"inside_callback_wall_s":round(sum(clipped),5),
            "outside_callback_wall_s":round(60-sum(clipped),5),"traced_paint_enters_in_window":dict(paints),
            "prior_root_frame_brackets":{k:historic(d) for k,d in (("first",EXPOSE),("second",EXPOSE/"comparison"))},
            "wire":wire}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--record", action="store_true")
    result = run()
    path = HERE / "result.json"
    if parser.parse_args().record:
        path.write_text(json.dumps(result, indent=2) + "\n")
    else:
        assert result == json.loads(path.read_text())
    print(json.dumps(result, indent=2))
