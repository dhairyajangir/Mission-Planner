"""Check the release call path, REAL32 comparison and the original navigation capture offline."""
from collections import Counter
from datetime import datetime
import gzip
import hashlib
import re
from xml.etree import ElementTree
import runpy
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
SENSORS = REPO / "gui-original-copter-sensors"
WIRE = runpy.run_path(str(SENSORS / "verify.py"))
RUN = WIRE["RUN"]

def ordered(text, phrases):
    end = 0
    for phrase in phrases:
        try:
            end = text.index(phrase, end) + len(phrase)
        except ValueError as error:
            raise ValueError("Missing or out of order: " + phrase) from error

def section(text, name):
    return next(block for block in text.split("\n\n") if name in block.splitlines()[0])

def check_battery_pages(raw, storage_time):
    records = runpy.run_path(str(REPO / "gui-original-copter-plan-download/verify.py"))["release_messages"]
    action_log = (RUN / "observation.log").read_text()
    starts = {}
    for stamp, label in re.findall(r"^(\S+Z): click [^\n]+ label (battery|battery-two|final-hud)$", action_log, re.M):
        starts[label] = int(datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()) * 1_000_000
    assert starts["battery"] < starts["battery-two"] < starts["final-hud"]

    settings = {}
    page_counts = Counter()
    batteries = Counter()
    storage_acks = []
    for stamp, message in records(raw):
        if (message.get_srcSystem(), message.get_srcComponent()) != (1, 1):
            continue
        kind = message.get_type()
        if kind == "PARAM_VALUE" and stamp < starts["battery"]:
            settings[message.param_id] = message.param_value
        if kind == "COMMAND_ACK" and message.command == 245:
            storage_acks.append((stamp, message.result, message.target_system, message.target_component))
        if kind == "BATTERY_STATUS":
            batteries[message.id] += 1
        assert kind != "BATTERY2"
        if not starts["battery"] <= stamp < starts["final-hud"]:
            continue
        if kind in ("SYS_STATUS", "BATTERY_STATUS"):
            page = "battery" if stamp < starts["battery-two"] else "battery-two"
            page_counts[page, kind] += 1
            millivolts = message.voltage_battery if kind == "SYS_STATUS" else message.voltages[0]
            assert millivolts == 12600 and message.current_battery == 0

    assert storage_acks == [(storage_time + 4132, 2, 255, 190)]
    assert batteries == {0: 1031}
    assert page_counts == {("battery", "SYS_STATUS"): 134, ("battery", "BATTERY_STATUS"): 134,
                           ("battery-two", "SYS_STATUS"): 68, ("battery-two", "BATTERY_STATUS"): 68}
    assert len(settings) == 1431
    assert settings["BATT_CAPACITY"] == 3300 and settings["BATT_MONITOR"] == 4
    assert {name: v for name, v in settings.items() if name.startswith("BATT2_")} == {"BATT2_MONITOR": 0}

    captures = (("battery.png", "734eb7a55ce9efbad997d9e02558ecea06cb4b9cf88b6f1cb2e93785a4116755"),
                ("battery-two.png", "03d96ae28ca52eeed0d87d1107e7d321a28f54645694f02d17e1641b2f95880e"))
    for name, digest in captures:
        assert hashlib.sha256((RUN / name).read_bytes()).hexdigest() == digest
    tree = (RUN / "windows-battery-two.txt").read_text()
    assert '"Battery Capacity": ()  97x17+344+44  +602+193' in tree
    assert '"2200": ()  50x13+434+41  +692+190' in tree
    resources = REPO / "mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigBatteryMonitoring2.resx"
    assert ElementTree.parse(resources).findtext("data[@name='TXT_battcapacity.Text']/value") == "2200"


def check():
    il = (HERE / "release-il.txt").read_text(encoding="utf-8")
    ordered(section(il, "::Activate()"), ["ldc.i4.0","::startup","::CMB_batmontype_SelectedIndexChanged",
                                         "::CMB_batmonsensortype_SelectedIndexChanged","::Start()"])
    ordered(section(il, "::CMB_batmonsensortype_SelectedIndexChanged("),
            ["::TXT_ampspervolt_Validated","::TXT_divider_Validated"])
    ordered(section(il, "::TXT_divider_Validated("),
            ["::startup","::get_Enabled","VOLT_DIVIDER","BATT_VOLT_MULT","System.Single::Parse","conv.r8","::setParam"])
    ordered(section(il, "::InitializeComponent()"), ["::TXT_divider_Validated","::add_Validated"])
    tick = section(il, "::timer1_Tick")
    assert "setParam" not in tick and "TXT_divider_Validated" not in tick and "::set_Text" in tick
    assert "publicValue=10.100000000000001 text=10.1 promotedParsed=10.100000381469727 equalDouble=False outgoingWire=9A-99-21-41" in il
    assert "publicValue=17 text=17 promotedParsed=17 equalDouble=True" in il
    guard = section(il, "<setParamAsync>d__177::MoveNext()")
    ordered(guard, ["::get_Value()", "System.Double", "::value", "bne.un", "::force"])
    storage = next(b for b in il.split("\n\n") if "ldc.i4 245" in b)
    ordered(storage, ["::lastparamset","ldc.r8 10","::AddSeconds","::lastparamset","ldc.i4 245"])
    log = (RUN / "release.log").read_text(encoding="utf-8",errors="replace")
    ordered(log, ["ConfigBatteryMonitoring Battery Monitor","BATT_MONITOR not modified as same",
                  "BATT_AMP_PERVLT not modified as same", "VOLT_DIVIDER=10.1000003814697",
                  "setParam 'BATT_VOLT_MULT'", "gotback BATT_VOLT_MULT", "doCommand cmd PREFLIGHT_STORAGE",
                  "ConfigBatteryMonitoring2 Battery Monitor 2"])
    raw = gzip.decompress(next(RUN.glob("*.tlog.gz")).read_bytes())
    packets = WIRE["packets"](raw)
    received, sent, commit = [], [], []
    hbs = []
    for micros, sysid, compid, msg, payload in packets:
        if (sysid, compid) == (1,1):
            if msg == 22 and payload[8:24].rstrip(b"\0") == b"BATT_VOLT_MULT":
                received.append((micros,payload[:4]))
            if msg == 0:
                hbs.append(payload[6] & 128)
        elif sysid == 255:
            if msg == 23:
                assert payload[6:22].rstrip(b"\0") == b"BATT_VOLT_MULT"
                assert payload[4:6] == bytes([1,1])
                sent.append((micros,payload[:4]))
            if msg == 76 and int.from_bytes(payload[28:30],"little") == 245:
                assert payload[:4] == bytes.fromhex("0000803f")
                commit.append(micros)
    assert len(received) == 2 and len(sent) == len(commit) == 1 and len(hbs) == 518 and not any(hbs)
    assert received[0][1] == sent[0][1] == received[1][1] == bytes.fromhex("9a992141")
    assert received[0][0] < sent[0][0] < received[1][0] < commit[0]
    assert commit[0] - received[1][0] == 10172525
    check_battery_pages(raw, commit[0])
    print("Same-value write echoed. Storage request denied 4.132 ms later. "
          "Primary and secondary page intervals matched 134 and 68 battery reports, all from ID 0.")

if __name__ == "__main__":
    check()
