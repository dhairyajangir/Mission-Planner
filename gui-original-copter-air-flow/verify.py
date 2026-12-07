"""Verify a retained, original-release Copter SETUP session from GUI and MAVLink records."""
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import re
import runpy
import struct

ROOT = Path(__file__).resolve().parent
RUN = ROOT / "settled"
PAGES = {"airspeed":"ConfigHWAirspeed Airspeed","px4flow":"ConfigHWPX4Flow PX4Flow"}

def require(condition, label):
    if not condition:
        raise ValueError(label)

def extract():
    archive = json.loads((RUN/"archive-comparison.json").read_text())
    require(archive["matching"] == archive["release_files"] == 1317 and not archive["missing"] and not archive["changed"],"release files")
    require(archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9","release SHA")
    raw = gzip.decompress((RUN/"vehicle.tlog.gz").read_bytes())
    shared = runpy.run_path(str(ROOT.parent/"gui-original-copter-sensors/verify.py"))
    shared["CRC_EXTRA"].update({110:84,130:29,131:223})
    heartbeats, writes, chunks, eof = [], [], bytearray(), None
    images = {"DATA_TRANSMISSION_HANDSHAKE":0, "ENCAPSULATED_DATA":0}
    for stamp,sy,co,msg,payload in shared["packets"](raw):
        if (sy,co,msg) == (1,1,0):
            require(payload[4:6] == bytes((2,3)) and not payload[6] & 128,"unexpected vehicle or arm state")
            heartbeats.append(stamp/1e6)
        elif sy == 1 and msg in (130,131):
            images[{130:"DATA_TRANSMISSION_HANDSHAKE",131:"ENCAPSULATED_DATA"}[msg]] += 1
        elif msg == 23 and sy == 255:
            writes.append([payload[6:22].rstrip(b"\0").decode(),struct.unpack_from("<f",payload)[0]])
        elif (sy,co,msg) == (1,1,110):
            packet = payload.ljust(254,b"\0")
            _,sid,op,length,req,_,_,off = struct.unpack_from("<HBBBBBBI",packet,3)
            if req != 15:
                continue
            require(sid == 0 and off == len(chunks) and eof is None,"data offset")
            if op == 128:
                chunks += packet[15:15+length]
            else:
                require(op == 129 and packet[15:15+length] == bytes((6,)),"end of file")
                eof = off
    require(eof == 15968,"missing parameter file")
    unpack = runpy.run_path(str(ROOT.parent/"research-tools/verify-copter-parameter-views.py"))["unpack_parameters"]
    params = unpack(chunks)
    require(len(params) == 1431,"parameter count")
    release = (RUN/"release.log").read_text(errors="replace")
    actions = (RUN/"observation.log").read_text()
    require("TotalReceived 1431 TotalReported 1431" in release, "setup parameter count")
    require("24afb2e186bcdf66c66d7cb5b88fb7afeaa2a0b89bf63c9d58e4fb2029ac2b54  /sim/arducopter" in actions, "simulator identity")
    labels = {"airspeed":("Airspeed", "Enable", "Pin", "Type"),
              "px4flow":("PX4 Flow", "Focus Mode")}
    intervals = {}
    for label,entry in PAGES.items():
        require("Open MissionPlanner.GCSViews.ConfigurationView."+entry in release,"inactive page "+entry)
        tree = (RUN/(label+"-tree.txt")).read_text()
        require("ArduCopter V4.8.0-dev" in tree,"firmware window")
        require(all(f'"{s}"' in tree for s in labels[label]), "page controls "+label)
        m = re.search(r"(?m)^(\S+Z) click \d+ \d+ "+label+r"$",actions)
        t = datetime.fromisoformat(m.group(1).replace("Z","+00:00")).timestamp()
        before = max(v for v in heartbeats if v <= t)
        after = min(v for v in heartbeats if v >= t+6)
        require(t-before<3 and after-t-6<3,"disarmed capture bracket")
        intervals[label] = [datetime.fromtimestamp(x,timezone.utc).isoformat() for x in (before,t,after)]
    return {"release_files":archive["matching"],"screenshots":{f.name:hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted(RUN.glob("*.png"))},"tlog_sha256":hashlib.sha256(raw).hexdigest(),
            "source_records":{f:hashlib.sha256((RUN/f).read_bytes()).hexdigest() for f in
                              ("release.log","observation.log","airspeed-tree.txt","px4flow-tree.txt")},
            "target_heartbeats":len(heartbeats),"armed_heartbeats":0,"capture_brackets":intervals,"outbound_param_set":writes,
            "incoming_image_messages":images,
            "airspeed_bindings":{key:params.get(key) for key in ("ARSPD_ENABLE","ARSPD_USE","ARSPD_PIN","ARSPD_TYPE")}}

def verify():
    result = json.loads(json.dumps(extract()))
    require(result == json.loads((ROOT/"verification.json").read_text()),"retained verification")
    return result

if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["--record"]:
        (ROOT/"verification.json").write_text(json.dumps(extract(),indent=2)+"\n",encoding="utf-8")
    print(json.dumps(verify(),indent=2))
