"""Replay the completed stock GUI transaction and the independent post-write readback."""
from datetime import datetime
import gzip
import hashlib
import json
from pathlib import Path
import re
import runpy
import struct
from PIL import Image

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "gui-original-copter-plan-download"
SHARED = runpy.run_path(str(PREVIOUS / "verify.py"))
require = SHARED["require"]
MISSION = {37, 38, 39, 40, 41, 43, 44, 45, 47, 51, 73}


def address(m):
    return m.get_srcSystem(), m.get_srcComponent(), m.target_system, m.target_component


def float32(value):
    return struct.unpack("<f", struct.pack("<f", value))[0]


def check_home_source(gui, z_values, coords, observation):
    provenance = json.loads((HERE / "home-source-provenance.json").read_text())
    snapshot = HERE.parent / "ardupilot-source/ardupilot-master"
    for name, digest in provenance["build_checkout_file_sha256"].items():
        require(hashlib.sha256((snapshot / name).read_bytes()).hexdigest() == digest, name)
    require(provenance["copter_binary_sha256"] + "  /sim/arducopter" in observation, "captured binary identity")
    require(provenance["source_archive_commit"] in (HERE.parent / "ArduPilot-Source-Map.md").read_text(encoding="utf8"),
            "archive commit")
    version = provenance["build_checkout_git_head"][:8]
    require(f"ArduCopter V4.8.0-dev ({version})" in (HERE / "release.log").read_text(encoding="utf8", errors="replace"),
            "running firmware revision")
    home = [m for _, m in gui if m.get_type() == "HOME_POSITION" and (m.get_srcSystem(), m.get_srcComponent()) == (1,1)]
    require(len(home) == 2 and all((m.latitude, m.longitude) == coords and m.altitude == 584090 for m in home),
            "home position in millimetres")
    home_cm = home[0].altitude // 10
    require(float32(home_cm * float32(0.01)) == z_values[0] == z_values[2], "home cm-to-m conversion")
    cm_products = [float32(z * 100.0) for z in z_values[:2]]
    require(cm_products == [58408.99609375, 58409.00390625] and
            [int(cm) for cm in cm_products] == [58408, home_cm], "hypothetical and transmitted m-to-cm conversions")


def check_displayed_plan(stored):
    """Reviewed header/row and home panel crops from the four stock screenshots."""
    empty_row = "3ceac174921c8aaa55bb1a1f2d1ead4274453edb7fc51aee54e9f6c18770ab96"
    populated_row = "8bf090c24192f6360f2ffc6079cf446675e9dcca9b385833ae805226e5c8551f"
    home_fields = "e7709fa38764cd325418447c07f1abae38be5ee5513b07478540601f2601b2ca"
    for stage in ("plan", "read", "write", "independent"):
        with Image.open(HERE / (stage + ".png")) as image:
            rgb = image.convert("RGB")
        row = rgb.crop((89, 550, 958, 605))
        home = rgb.crop((1055, 529, 1178, 608))
        require(hashlib.sha256(row.tobytes()).hexdigest() ==
                (empty_row if stage == "plan" else populated_row), stage + " waypoint table")
        require(hashlib.sha256(home.tobytes()).hexdigest() == home_fields, stage + " home panel")
    home, waypoint = stored
    require(f'{home["z"]:.2f}' == "584.09", "visible home ASL")
    require((waypoint["command"], waypoint["frame"], waypoint["z"]) == (16, 3, 25) and
            [waypoint["param" + str(i)] for i in range(1, 5)] == [2, 0, 0, 0] and
            (waypoint["x"] / 1e7, waypoint["y"] / 1e7) == (-35.3625, 149.166),
            "independent item agrees with visible WAYPOINT cells")


def verify():
    manifest = json.loads((HERE / "reviewed-hashes.json").read_text())
    for name, expected in manifest.items():
        require(hashlib.sha256((HERE / name).read_bytes()).hexdigest() == expected, name)

    archive = json.loads((HERE / "archive-comparison.json").read_text())
    require(archive["matching"] == archive["release_files"] == 1317 and not archive["changed"] and
            not archive["missing"] and archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9", "archive")
    log = (HERE / "observation.log").read_text()
    require(hashlib.sha256(SHARED["FIXTURE"].read_bytes()).hexdigest() + "  /sim/eeprom.bin" in log, "private simulator seed")
    times = {name: datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp() * 1_000_000
             for ts, name in re.findall(r"(?m)^(\S+Z): click \([\d,]+\) label (\S+)$", log)}
    require(list(times) == ["plan", "read", "write", "independent"], "action order")
    gui = list(SHARED["release_messages"](gzip.decompress((HERE / "vehicle.tlog.gz").read_bytes())))
    transfers = [(ts, m) for ts, m in gui if m.get_msgId() in MISSION]
    read = transfers[:7]
    upload = transfers[7:]
    require([m.get_msgId() for _, m in read] == [43, 44, 51, 73, 51, 73, 47], "GUI read")
    require([m.get_msgId() for _, m in upload] == [44, 40, 73, 40, 73, 47, 47], "GUI write")
    for label, transfer, senders in (("read", read, [255,1,255,1,255,1,255]),
                                     ("write", upload, [255,1,255,1,255,1,255])):
        for (stamp, m), sender in zip(transfer, senders):
            expected = (255, 190, 1, 1) if sender == 255 else (1, 1, 255, 190)
            require(address(m) == expected and m.mission_type == 0, label + " address/type")
            require(times[label] <= stamp < times[label] + 5_000_000, label + " time")
            if m.get_msgId() == 47:
                require(m.type == 0, label + " acceptance")
        require([m.seq for _, m in transfer if m.get_msgId() in (40, 51)] == [0, 1], label + " requested sequence")

    independent = SHARED["MAV"].MAVLink(None).parse_buffer((HERE / "independent.bin").read_bytes())
    require(independent and all(m.get_type() != "BAD_DATA" for m in independent), "independent framing")
    post = [m for m in independent if m.get_msgId() in MISSION]
    require([m.get_msgId() for m in post] == [44,73,73] and all(address(m) == (1,1,245,190) for m in post), "independent response")
    require(read[1][1].count == upload[0][1].count == post[0].count == 2, "item counts")
    fields = SHARED["fields"]
    before = [fields(m) for _, m in read if m.get_msgId() == 73]
    sent = [fields(m) for _, m in upload if m.get_msgId() == 73]
    after = [fields(m) for m in post[1:]]
    require(before == after and [m["seq"] for m in after] == [0,1] and [m["command"] for m in after] == [16,16], "stored plan changed")
    check_displayed_plan(after)
    require(upload[-1][0] - upload[-2][0] == 17_401 and
            times["independent"] - upload[-1][0] == 26_032_201, "ACK and observer-label timestamps")
    script = (HERE / "capture.sh").read_text()
    require('sleep 4\n    if [[ "$label" == independent ]]; then mission_read; fi\n    snapshot "$label"' in script,
            "observer was called after the label and before the final screenshot")
    differences = [(i,k) for i in range(2) for k in before[i] if before[i][k] != sent[i][k]]
    require(differences == [(0,"z")], "outgoing differences")
    home_z = [item[0]["z"] for item in [before,sent,after]]
    bits = [int.from_bytes(struct.pack("<f", v), "little") for v in home_z]
    require(bits[1] == bits[0] + 1 and bits[0] == bits[2], "outgoing home altitude")
    check_home_source(gui, home_z, (before[0]["x"], before[0]["y"]), log)
    heartbeats = [(t,m) for t,m in gui if m.get_srcSystem() == m.get_srcComponent() == 1 and m.get_msgId() == 0]
    require(len(heartbeats) == 551 and all(not (m.base_mode & 128) for _,m in heartbeats), "disarmed telemetry")
    require(heartbeats[0][0] < times["read"] and times["independent"] + 16_000_000 < heartbeats[-1][0], "transfer interval")
    outgoing = [m for _,m in gui if m.get_srcSystem() == 255]
    command_ids = sorted({m.command for m in outgoing if m.get_msgId() in (75,76)})
    require(command_ids == [410,511,512,520,42428], "outgoing commands")
    require({m.get_type() for m in outgoing} == {"HEARTBEAT","REQUEST_DATA_STREAM","COMMAND_LONG","TIMESYNC","STATUSTEXT",
            "FILE_TRANSFER_PROTOCOL","MISSION_REQUEST_INT","MISSION_ACK","MISSION_ITEM_INT","TERRAIN_CHECK",
            "AUTOPILOT_VERSION_REQUEST","MISSION_REQUEST_LIST","MISSION_COUNT"}, "outgoing message types")
    return {"vehicle_heartbeats":len(heartbeats),"armed_heartbeats":0,"mission_item_count":2,
            "stored_pre_post_field_match":True,"upload_vehicle_ack":"ACCEPTED","home_altitude_read_sent_readback_m":home_z,
            "outgoing_command_ids":command_ids,"release_matching":archive["matching"]}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
