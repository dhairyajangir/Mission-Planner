"""Read retained logs, observer clocks, packet captures and release metadata offline."""
import argparse
from decimal import Decimal
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RUN = HERE / "visible-hud"


def require(ok, what):
    if not ok:
        raise ValueError(what)


def anchored_text(path, digest):
    text = path.read_text(encoding="utf-8")
    require(sha256(text.encode()).hexdigest() == digest, f"Changed {path.name}")
    return text


def in_order(text, *parts):
    end = 0
    for part in parts:
        pos = text.find(part, end)
        require(pos >= end, f"Missing or out of order: {part}")
        end = pos + len(part)


def metadata(fresh):
    il = anchored_text(HERE / "recovery-methods.il.txt",
                       "987674979403865ed2ab44a12aefd88140a4782488f68f934578e0ea60ed7793")
    if fresh:
        shell = shutil.which("pwsh") or shutil.which("powershell")
        require(shell, "PowerShell required for fresh Mono.Cecil metadata inspection")
        current = subprocess.check_output([shell, "-NoProfile", "-File",
                                           str(HERE / "inspect-recovery-il.ps1")], text=True)
        require(current == il, "Fresh release metadata differs from the retained excerpt")
    comparison = json.loads((RUN / "archive-comparison.json").read_text(encoding="utf-8"))
    require(comparison["archive_sha256"] ==
            "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9" and
            comparison["release_files"] == comparison["matching"] == 1317 and
            comparison["missing"] == comparison["changed"] == [], "Session release integrity")
    with ZipFile(ROOT / "mission-planner-portable.zip") as archive:
        for name, digest in re.findall(r"^ASSEMBLY (\S+) ([0-9a-f]{64})$", il, re.M):
            require(sha256(archive.read(name)).hexdigest() == digest, f"Original release member {name}")
    constructor = il.split("TcpSerial::.ctor()\n", 1)[1].split("METHOD ", 1)[0]
    require("::autoReconnect" not in constructor and
            "0028 ldc.i4.3\n0029 stfld System.Int32 MissionPlanner.Comms.TcpSerial::retrys" in constructor,
            "Default field initialization")
    in_order(il, "TcpSerial::get_IsOpen()", "::autoReconnect", "brfalse.s IL_0056", "::get_Connected()",
             "::inOpen", "::closed", "TcpSerial::doAutoReconnect()", "ldstr doAutoReconnect",
             "::ConnectAsync(", "TcpSerial::VerifyConnected()", "TcpSerial::get_IsOpen()", "::retrys",
             "ldstr tcp reconnect", "TcpClient::Connect(", "sub\n", "::retrys",
             "ldstr The socket/serialproxy is closed", "throw")
    in_order(il, "Utilities.AutoConnect/", "TcpSerial::.ctor()", "TcpSerial::Open()",
             "TcpSerial::Read(", "MavlinkParse::ReadPacket(", "::NewMavlinkConnection", "::BeginInvoke(")
    for method in ("InitTCPClient", "Read", "Write"):
        require(re.search(r"^VERIFY_CALLER [^\n]*TcpSerial::" + method + r"\(", il, re.M),
                f"Missing VerifyConnected caller {method}")
    source = ROOT / "mission-planner-1.3.83-source"
    route = (source / "ExtLibs/Utilities/AutoConnect.cs").read_text(encoding="utf-8-sig")
    in_order(route, "connectionInfo.Direction == Direction.Outbound", "new TcpSerial()", "serial.Open();",
             "parse.ReadPacket(st)", "MAVLink.MAVLINK_MSG_ID.HEARTBEAT", "NewMavlinkConnection?.BeginInvoke")
    tcp = (source / "ExtLibs/Comms/CommsTCPSerial.cs").read_text(encoding="utf-8-sig")
    in_order(tcp, "public bool autoReconnect;", "public int retrys = 3;",
             "if (autoReconnect && client.Client.Connected == false && !inOpen && !closed)",
             "doAutoReconnect();", "private void VerifyConnected()", "if (!IsOpen)",
             "if (client != null && retrys > 0)", 'log.Info("tcp reconnect")', "client.Connect(",
             "retrys--;", 'throw new Exception("The socket/serialproxy is closed")')


def upstream_continuity():
    sys.path.insert(0, str(ROOT / "sitl-evidence/python"))
    from pymavlink.dialects.v20 import ardupilotmega as mav

    lines = (RUN / "copter.log").read_text(encoding="utf-8").splitlines()
    events = ["Starting sketch 'ArduCopter'", "Connection on serial port 5760", "Closed connection on SERIAL0"]
    require([line for line in lines if line in events] == events, "Simulator start and SERIAL0 connection history")
    expected = [
        ("down-1", 878, 0, 109, [0, 0]),
        ("during-1", 2424, 110, 229, []),
        ("down-2", 1515, 230, 208, [0, 0]),
    ]
    previous = None
    for name, count, first, last, expected_uids in expected:
        parser = mav.MAVLink(None)
        parser.robust_parsing = True
        frames = parser.parse_buffer(gzip.decompress((RUN / f"{name}.bin.gz").read_bytes()))
        vehicle = [frame for frame in frames if frame.get_type() != "BAD_DATA"
                   and (frame.get_srcSystem(), frame.get_srcComponent()) == (1, 1)]
        require(len(vehicle) == count, f"{name} vehicle frame count")
        require((vehicle[0].get_seq(), vehicle[-1].get_seq()) == (first, last), f"{name} sequence endpoints")
        for frame in vehicle:
            sequence = frame.get_seq()
            require(previous is None or sequence == (previous + 1) % 256, f"{name} sequence {previous} -> {sequence}")
            previous = sequence
        uids = [frame.uid for frame in vehicle if frame.get_type() == "AUTOPILOT_VERSION"]
        require(uids == expected_uids, f"{name} AUTOPILOT_VERSION UIDs")
        print(f"{name}: {count} vehicle frames, sequence {first} through {last} modulo 256.")


def observations():
    data = gzip.decompress((RUN / "full-release.log.gz").read_bytes())
    require(sha256(data).hexdigest() == "60151ec15520716b7bc800307260438b169865f88cce6f4b828cd278fb406021",
            "Original full stdout changed")
    log = data.decode("utf-8", errors="replace").splitlines()
    tcp = "INFO MissionPlanner.Comms.TcpSerial - "
    host = "INFO MissionPlanner.MainV2 - "
    markers = {
        tcp + "TCP Open 127.0.0.1 5775": [981, 2166],
        host + "AutoConnect.NewMavlinkConnection TCP5775": [1127],
        host + "We are connecting to preset TCP5775": [1128],
        host + "MenuConnect Start": [1928], host + "Cleanup last logfiles": [1929],
        host + "We are connecting to TCP 115200": [1930],
        tcp + "TCP Close 127.0.0.1 5775": [1931],
    }
    for marker, positions in markers.items():
        require([i for i, line in enumerate(log, 1) if line == marker] == positions, marker)
    require(not any("doAutoReconnect" in line or "tcp reconnect" in line for line in log),
            "A transport retry marker occurred in full stdout")
    profile = ET.parse(RUN / "initial-user-config.xml").getroot()
    configured = [entry for entry in json.loads(profile.findtext(".//AutoConnect")) if entry["Enabled"]]
    require(len(configured) == 1 and configured[0]["Direction"] == "Outbound" and
            configured[0]["Protocol"] == "Tcp" and configured[0]["Format"] == "MAVLink" and
            configured[0]["Port"] == 5775, "Initial outbound AutoConnect profile")
    relay = anchored_text(RUN / "link.log", "d9fe08fd79dc6218b71d59e18381c1128e2cf0414523c0419a662a8a193b3acf")
    actions = anchored_text(RUN / "actions.log", "54436da9d161a6b43875cec89d9cfeef91facc2a587f333a9a4382d981bb4ac5")

    def time_for(text, event):
        rows = [stamp for stamp, name in (line.split(" ", 1) for line in text.splitlines()) if name == event]
        require(len(rows) == 1, f"Expected one {event!r} record")
        return Decimal(rows[0])

    first, close, available, second = (time_for(relay, label) for label in
                                      ("GUI_SESSION 1", "CLOSE_GUI 1", "ENABLE_NEW_GUI 2", "GUI_SESSION 2"))
    healthy, closed, toolbar, restored = (time_for(actions, label) for label in
                                         ("capture healthy", "capture closed", "click connection toolbar", "capture restored"))
    require(first < healthy < close < closed < available < toolbar < second < restored, "Observer chronology")
    require(relay.count(" GUI_SESSION ") == 2 and toolbar - available == Decimal("10.970862927") and
            second - toolbar == Decimal("5.171682073"), "Accepted-session attribution")
    print(f"Availability to toolbar {toolbar - available} s. Toolbar to second accepted session {second - toolbar} s.")
    print("Two stock TCP opens. Logged TCP Close follows the toolbar handler's cleanup. "
          "Neither retry marker occurs in retained full stdout.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fresh-il", action="store_true", help="read the release DLLs again with Mono.Cecil")
    metadata(parser.parse_args().fresh_il)
    observations()
    upstream_continuity()
