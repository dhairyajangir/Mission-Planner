"""Check the two original SETUP displays, their activation and the bridge parameter request."""
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import re
import runpy

HERE = Path(__file__).resolve().parent
CAPTURE = HERE / "screens"
PAGES = {
    "bluetooth": ("ConfigHWBT Bluetooth Setup", ("Bluetooth", "Name", "Baud", "Pin", "Save Settings")),
    "esp8266": ("ConfigHWESP8266 ESP8266 Setup", ("ESP8266", "SSID", "Channel", "Client Mode", "Save Settings")),
}


def require(value, description):
    if not value:
        raise ValueError(description)


def utc(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat()


def collect():
    il = (HERE/"registration.txt").read_text()
    bt, esp = il.split(" / ConfigHWESP8266\n")
    require("a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a" in bt and "get_displayBluetooth()" in bt and "IL_0848: ldc.i4.1" in bt, "Bluetooth registration")
    require(all(token in esp for token in ("get_displayEsp()", "get_isConnected()", "get_gotAllParams()", "AddBackstageViewPage")), "ESP8266 registration")
    archive = json.loads((CAPTURE / "archive-comparison.json").read_text())
    require(archive["release_files"] == archive["matching"] == 1317 and not archive["missing"] and not archive["changed"], "release comparison")
    require(archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9", "release archive")
    raw = gzip.decompress((CAPTURE / "vehicle.tlog.gz").read_bytes())
    decoder = runpy.run_path(str(HERE.parent / "gui-original-copter-sensors/verify.py"))
    decoder["CRC_EXTRA"][21] = 159
    heartbeats, bridge_requests = [], []
    bridge_parameters = bridge_heartbeats = writes = 0
    for us, system, component, kind, data in decoder["packets"](raw):
        if (system, component, kind) == (1, 1, 0):
            require(data[4:6] == bytes((2,3)) and not data[6] & 128, "vehicle heartbeat")
            heartbeats.append(us/1e6)
        if component == 240 and kind in (0, 22):
            bridge_heartbeats += kind == 0
            bridge_parameters += kind == 22
        if system == 255 and kind == 21 and data[:2] == bytes((0, 240)):
            bridge_requests.append(us/1e6)
        if system == 255 and kind == 23:
            writes += 1
    require(heartbeats and not bridge_parameters and not bridge_heartbeats and not writes, "unexpected device or parameter traffic")
    release = (CAPTURE / "release.log").read_text(errors="replace")
    actions = (CAPTURE / "observation.log").read_text()
    require("TotalReceived 1431 TotalReported 1431" in release, "incomplete Copter setup")
    require("24afb2e186bcdf66c66d7cb5b88fb7afeaa2a0b89bf63c9d58e4fb2029ac2b54  /sim/arducopter" in actions, "simulator identity")
    require("Try baud " not in release, "unexpected Bluetooth serial action")
    brackets = {}
    records = ["release.log", "observation.log", "link-menu.png"]
    page_times = {}
    for name, (selected, labels) in PAGES.items():
        require("Open MissionPlanner.GCSViews.ConfigurationView."+selected in release, selected)
        tree = (CAPTURE / (name+"-tree.txt")).read_text()
        require("ArduCopter V4.8.0-dev (15a10bb4)" in tree and all(f'"{label}"' in tree for label in labels), name+" controls")
        click = re.search(r"(?m)^(\S+Z) click \d+ \d+ "+name+"$", actions)
        when = datetime.fromisoformat(click[1].replace("Z","+00:00")).timestamp()
        before = max(n for n in heartbeats if n <= when)
        after = min(n for n in heartbeats if n >= when+6)
        require(when-before < 3 and after-when-6 < 3, name+" heartbeat bracket")
        brackets[name] = [utc(v) for v in (before,when,after)]
        page_times[name] = when
        records.extend((name+".png",name+"-tree.txt"))
    require(any(page_times["esp8266"] <= n < page_times["esp8266"]+7 for n in bridge_requests), "activation request to absent bridge")
    return {"release_files":archive["matching"], "target_heartbeats":len(heartbeats), "armed_heartbeats":0,
            "capture_brackets":brackets, "bridge_list_requests_utc":[utc(n) for n in bridge_requests],
            "bridge_heartbeats":bridge_heartbeats,"bridge_parameter_replies":bridge_parameters,"outbound_param_set":writes,
            "tlog_sha256":hashlib.sha256(raw).hexdigest(),"sha256":{f:hashlib.sha256((CAPTURE/f).read_bytes()).hexdigest() for f in records}}


def verify():
    actual = collect()
    require(actual == json.loads((HERE/"verification.json").read_text()), "retained evidence")
    return actual


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["--record"]:
        (HERE/"verification.json").write_text(json.dumps(collect(), indent=2)+"\n", encoding="utf-8")
    print(json.dumps(verify(), indent=2))
