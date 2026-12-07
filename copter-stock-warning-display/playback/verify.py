"""Check the archived Copter source log, original playback frames and color samples."""
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import runpy
from xml.etree import ElementTree as ET

from PIL import Image

HERE = Path(__file__).resolve().parent
READ = runpy.run_path(str(HERE / "log_values.py"))
# The HUD clock and integer altitude were read from these original screenshots.
FRAMES = {
    18: ("13:52:22",8, "87333cd52ef4432a9f4d8dde2b372ec577257897ff2729df84482666fec39c04"),
    19: ("13:52:24",13,"ea910e797f9eab3ba1f1258f1e59da7d4344f20282ea9055113aba1b06fc2b20"),
    23: ("13:52:32",30,"a1c2eb2059dc00b8ff63a7cb3670cbc35f19951afe666718a9b5dc14e642ddf1"),
    26: ("13:52:38",14,"707b98010e4a5b4c36094486e7a1de3e0a505a66654cba3494138ba99d77dfb9"),
    27: ("13:52:41",0, "0f45cc2b560fdf1700456152641dcfa2a531f18c5f710817a378f1b7c2014cfa"),
}


def verify():
    edges = READ["crossings"]()
    assert edges == [[50.701428,9.564,50.828432,10.062],[66.63266,10.017,66.833568,7.463]]
    first, values = READ["samples"]()
    start = datetime.fromtimestamp(first/1e6, timezone.utc)
    assert start.isoformat() == "2026-11-22T13:51:32.568324+00:00"
    rule, = ET.parse(HERE/"warnings.xml").getroot()
    assert [rule.findtext(k) for k in ("type","Name","ConditionType","Warning","color","RepeatTime")] == [
        "Coloring","alt","GT","10","Gold","0"]
    tree = (HERE/"windows-started.txt").read_text()
    assert all(f'"{s}"' in tree for s in ("Telemetry Logs","Pause","archive.tlog","Load Log"))
    assert hashlib.sha256((HERE/"telemetry-playing.png").read_bytes()).hexdigest() == "d5a8ce554da65221fe97de69d4a5a093640ad908066ec101e6d94a5700741866"
    rawlog = (HERE/"release-excerpt.log").read_text()
    assert "Open logfile ../../evidence/archive.tlog" in rawlog and "appload time" in rawlog
    obs = (HERE/"observation.log").read_text()
    assert "Playback already reports Pause" in obs and "    lo:" in obs
    assert hashlib.sha256(READ["FILE"].read_bytes()).hexdigest() in obs
    comp = json.loads((HERE/"archive-comparison.json").read_text())
    assert comp["matching"] == comp["release_files"] == 1317 and not comp["changed"] and not comp["missing"]
    with (HERE/"frame-samples.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert [int(x["frame"]) for x in rows] == list(range(52))
    times = [float(x["capture_epoch_s"]) for x in rows]
    assert all(1.9 < b-a < 2.5 for a,b in zip(times,times[1:]))
    for i,r in enumerate(rows):
        assert (int(r["gold_pixels"]),int(r["default_pixels"])) == ((10125,0) if 19<=i<=26 else (0,10125))
    for i,(clock,alt,sha) in FRAMES.items():
        path = HERE / f"frame-{i}.png"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == sha
        with Image.open(path) as image:
            tile = image.convert("RGB").crop((98,424,233,499))
        assert tile.getcolors() == [(10125, (255,215,0) if 19<=i<=26 else (38,39,40))]
        recorded = [v for t,v in values if datetime.fromtimestamp(t/1e6,timezone.utc).strftime("%H:%M:%S") == clock]
        assert recorded and min(recorded)-1 <= alt <= max(recorded)+1
        assert all((v>10) == (19<=i<=26) for v in recorded)
    previous = json.loads((HERE/"attempts/shortcut/frame-hashes.json").read_text())
    assert len(previous) == 52 and len(set(previous)) == 2
    assert "Playback button not identified" in (HERE/"attempts/early-navigation/observation.log").read_text()
    return dict(altitude_records=len(values), frames=len(rows), gold_frames=8, recovery_frame=27)


if __name__ == "__main__":
    print(verify())
