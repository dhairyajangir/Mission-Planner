"""Offline evidence check for two stock, initially opened Copter setup displays."""
from collections import Counter
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import re
import runpy
import struct

HERE = Path(__file__).resolve().parent
RUN = HERE / "capture"
PAGES = {"mount": "MissionPlanner.GCSViews.ConfigurationView.ConfigMount Camera Gimbal",
         "tracker": "MissionPlanner.Antenna.TrackerUI Antenna Tracker"}


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def all_frames(raw):
    pos = 0
    while pos < len(raw):
        stamp = int.from_bytes(raw[pos:pos+8], "big")
        start = pos+8
        magic, size = raw[start:start+2]
        if magic == 253:
            header = 10
            system, component = raw[start+5:start+7]
            message = int.from_bytes(raw[start+7:start+10],"little")
            signature = 13 if raw[start+2] & 1 else 0
        else:
            check(magic == 254, "unknown frame")
            header, signature = 6, 0
            system, component, message = raw[start+3:start+6]
        body = start+header
        pos = body+size+2+signature
        check(pos <= len(raw), "incomplete frame")
        yield stamp, system, component, message, raw[body:body+size]


def collect():
    archive = json.loads((RUN/"archive-comparison.json").read_text())
    check(archive["release_files"] == archive["matching"] == 1317 and not archive["missing"] and not archive["changed"], "release comparison")
    check(archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9", "archive hash")
    events = (RUN/"observation.log").read_text()
    release = (RUN/"release.log").read_text(errors="replace")
    check("24afb2e186bcdf66c66d7cb5b88fb7afeaa2a0b89bf63c9d58e4fb2029ac2b54  /sim/arducopter" in events, "firmware identity")
    check("TotalReceived 1431 TotalReported 1431" in release, "download incomplete")
    clicks = {}
    labels = {"mount":("Tilt","Roll","Pan","Shutter","Neutral Angles","Retract Angles"),
              "tracker":("Interface","Connect","Pan","Tilt","Trim")}
    for label, typename in PAGES.items():
        check("Open "+typename in release, typename)
        tree = (RUN/(label+"-tree.txt")).read_text()
        check("ArduCopter V4.8.0-dev (15a10bb4)" in tree, "wrong vehicle")
        check(all(f'"{s}"' in tree for s in labels[label]), "expected page controls")
        match = re.search(r"(?m)^(\S+Z) click \d+ \d+ "+label+"$", events)
        clicks[label] = datetime.fromisoformat(match[1].replace("Z","+00:00")).timestamp()
    raw = gzip.decompress((RUN/"vehicle.tlog.gz").read_bytes())
    decoder = runpy.run_path(str(HERE.parent/"gui-original-copter-sensors/verify.py"))
    decoder["CRC_EXTRA"][110] = 84
    heartbeats, readback = [], bytearray()
    eof = None
    for us, sy, co, msg, payload in decoder["packets"](raw):
        if (sy,co,msg) == (1,1,0):
            check(payload[4:6] == bytes((2,3)) and not payload[6] & 128, "unexpected Copter state")
            heartbeats.append(us/1e6)
        elif (sy,co,msg) == (1,1,110):
            p = payload.ljust(254, b"\0")
            _,sid,op,length,request,_,_,off = struct.unpack_from("<HBBBBBBI",p,3)
            if request != 15:
                continue
            check(sid == 0 and off == len(readback) and eof is None, "packed parameter sequence")
            if op == 128:
                readback.extend(p[15:15+length])
            else:
                check(op == 129 and p[15:15+length] == b"\x06","packed parameter termination")
                eof = off
    params = runpy.run_path(str(HERE.parent/"research-tools/verify-copter-parameter-views.py"))["unpack_parameters"](readback)
    check(eof == 15968 and len(params) == 1431 and "CAM_TRIGG_TYPE" not in params,"mount availability")
    brackets = {}
    for label, t in clicks.items():
        lo = max(q for q in heartbeats if q <= t)
        hi = min(q for q in heartbeats if q >= t+6)
        check(t-lo<3 and hi-t-6<3, "screenshot not bracketed")
        brackets[label] = [datetime.fromtimestamp(q,timezone.utc).isoformat() for q in (lo,t,hi)]
    traffic = Counter()
    commands = Counter()
    writes = 0
    for us, sy, co, msg, payload in all_frames(raw):
        if sy != 255:
            continue
        writes += msg == 23
        if us/1e6 >= clicks["mount"]:
            traffic[msg] += 1
            if msg == 76:
                commands[struct.unpack_from("<H",payload,28)[0]] += 1
    check(writes == 0, "outbound parameter change")
    check(set(traffic) == {0, 66, 76, 111} and set(commands) == {511,512}, "unexpected GCS traffic during page observation")
    records = ["release.log", "observation.log", "mount-menu.png", "tracker-menu.png",
               "mount.png","tracker.png","mount-tree.txt","tracker-tree.txt"]
    return {"release_members":archive["matching"], "vehicle_heartbeats":len(heartbeats), "armed_heartbeats":0,
            "parameter_count":len(params), "CAM_TRIGG_TYPE_present":False, "CAM1_TYPE":list(params["CAM1_TYPE"]),
            "capture_brackets":brackets,"outbound_param_set":writes,
            "gcs_message_counts_after_mount_selection":{str(k):v for k,v in sorted(traffic.items())},
            "gcs_command_counts_after_mount_selection":{str(k):v for k,v in sorted(commands.items())},
            "tlog_sha256":hashlib.sha256(raw).hexdigest(),
            "files_sha256":{f:hashlib.sha256((RUN/f).read_bytes()).hexdigest() for f in records}}


def verify():
    data = collect()
    check(data == json.loads((HERE/"verification.json").read_text()), "changed retained record")
    return data


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["--record"]:
        (HERE/"verification.json").write_text(json.dumps(collect(),indent=2)+"\n",encoding="utf-8")
    print(json.dumps(verify(),indent=2))
