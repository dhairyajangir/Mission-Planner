"""Summarise two archived telemetry files without opening a vehicle connection."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile
import re
import runpy
import struct

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SOURCE = ROOT / "mission-planner-1.3.83-source"
LEGACY = ROOT / "ardupilot-source/ardupilot-master/modules/mavlink/pymavlink/generator/swift/Tests/MAVLinkTests/Testdata/flight.tlog"
MODERN = ROOT / "gui-original-copter-frame-calibration/vehicle.tlog.gz"
CRC = runpy.run_path(str(ROOT / "gui-original-copter-sensors/verify.py"))["crc16"]
# Standard CRC extras for the four decoded message types.
EXTRA = {0: 50, 22: 220, 148: 178, 253: 83}
KEYS = ("FRAME", "FRAME_CLASS", "FRAME_TYPE", "COMPASS_PRIO1_ID", "OSD_TYPE")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def collect(path):
    archive = path.read_bytes()
    data = gzip.decompress(archive) if path.suffix == ".gz" else archive
    pos = 0
    rows = 0
    counts = Counter()
    hb = Counter()
    param_rows = defaultdict(list)
    texts = Counter()
    autopilot_versions = Counter()
    trailing = None
    while pos < len(data):
        head = pos + 8
        magic, size = data[head:head + 2]
        if magic == 254:
            body = head + 6
            sysid, compid, message = data[head + 3:head + 6]
            sign = 0
        elif magic == 253:
            body = head + 10
            sysid, compid = data[head + 5:head + 7]
            message = int.from_bytes(data[head + 7:head + 10], "little")
            sign = 13 if data[head + 2] & 1 else 0
        else:
            raise ValueError(f"Unknown framing at {head}")
        last = body + size
        end = last + 2 + sign
        if end > len(data):
            trailing = {"offset": pos, "message": message, "available": len(data) - pos, "missing": end - len(data)}
            break
        rows += 1
        payload = data[body:last]
        if message in EXTRA:
            assert CRC(data[head + 1:last] + bytes([EXTRA[message]])) == int.from_bytes(data[last:last + 2], "little")
            counts[message] += 1
        ident = f"{sysid}/{compid}"
        padded = payload.ljust(64, b"\0")
        if message == 0:
            hb[ident, padded[4], padded[5], bool(padded[6] & 128)] += 1
        elif message == 22:
            value, total, idx, field, _ = struct.unpack_from("<fHH16sB", padded)
            param_rows[ident].append((idx, total, field.split(b"\0")[0].decode("ascii"), value))
        elif message == 253:
            text = padded[1:51].split(b"\0")[0].decode("utf8", errors="replace")
            if re.search(r"(?:APM:Copter|ArduCopter) V\d+\.\d+", text):
                texts[ident, text] += 1
        elif message == 148:
            version = struct.unpack_from("<I", padded, 16)[0]
            autopilot_versions[ident, ".".join(str(n) for n in version.to_bytes(4, "big"))] += 1
        pos = end

    sources = {}
    for ident, entries in param_rows.items():
        idxs = Counter(row[0] for row in entries)
        names = Counter(row[2] for row in entries)
        reported = sorted({row[1] for row in entries})
        indexed = sorted(k for k in idxs if k != 65535)
        by_idx = defaultdict(set)
        observed = defaultdict(set)
        for idx, _, name, value in entries:
            by_idx[idx].add(name)
            if name in KEYS:
                observed[name].add(value)
        sources[ident] = {"records": len(entries), "reported_totals": reported, "unique_indices": len(indexed),
                          "first_index": indexed[0] if indexed else None, "last_index": indexed[-1] if indexed else None,
                          "missing_index_count": len(set(range(reported[-1])) - set(indexed)),
                          "unindexed_records": idxs.get(65535, 0), "repeated_index_records": sum(idxs[i]-1 for i in indexed),
                          "conflicting_index_name_counts": {str(i): len(v) for i,v in by_idx.items() if i != 65535 and len(v)>1},
                          "unique_names": len(names), "repeated_name_records": sum(n-1 for n in names.values()),
                          "selected_values": {k: sorted(observed[k]) for k in KEYS}, "osd_key_count": sum(k.startswith("OSD") for k in names)}
    return {"file": path.relative_to(ROOT).as_posix(), "file_bytes": len(archive), "file_sha256": digest(archive),
            "raw_bytes": len(data), "raw_sha256": digest(data), "complete_packets": rows, "incomplete_tail": trailing,
            "crc_checked_counts": dict(sorted((str(k), v) for k,v in counts.items())),
            "heartbeats": [{"source": s, "vehicle_type": t, "autopilot": a, "armed_bit": b, "count": n}
                           for (s,t,a,b),n in sorted(hb.items())],
            "version_text": [{"source": k[0], "text": k[1], "count": v} for k,v in sorted(texts.items())],
            "version_messages": [{"source": k[0], "version": k[1], "count": v} for k,v in sorted(autopilot_versions.items())],
            "parameters": sources}


def check(results):
    old = results["legacy"]
    assert old["file_sha256"] == "16c79fedb900a61e9f67bca6133dd49a40a66f6b431e75138c8d9023c9a31523"
    p = old["parameters"]["1/1"]
    assert p["reported_totals"] == [491] and p["records"] == p["unique_indices"] == p["unique_names"] == 491
    assert not any((p["missing_index_count"], p["conflicting_index_name_counts"], p["repeated_name_records"],
                    p["repeated_index_records"], p["unindexed_records"]))
    assert (p["first_index"], p["last_index"]) == (0, 490)
    assert p["selected_values"] == {"FRAME": [1.0], "FRAME_CLASS": [], "FRAME_TYPE": [], "COMPASS_PRIO1_ID": [], "OSD_TYPE": []}
    assert old["version_text"][0]["text"] == "APM:Copter V3.4-dev (bdddfae5)" and not old["version_messages"]
    assert sum(r["count"] for r in old["heartbeats"] if r["source"] == "1/1" and r["vehicle_type"] == 2 and r["autopilot"] == 3) == 2273
    assert old["incomplete_tail"]["missing"] == 17
    modern = results["modern"]["parameters"]["1/1"]
    assert modern["reported_totals"] == [1431] and modern["unique_names"] == 1431
    assert modern["unique_indices"] == 1 and modern["unindexed_records"] == 39
    assert modern["conflicting_index_name_counts"] == {"0": 1431}
    assert modern["selected_values"]["COMPASS_PRIO1_ID"] == [97539.0] and modern["selected_values"]["OSD_TYPE"] == [0.0]
    assert results["modern"]["version_messages"] == [{"source": "1/1", "version": "4.8.0.0", "count": 2}]
    assert results["modern"]["version_text"][0]["text"] == "ArduCopter V4.8.0-dev (15a10bb4)"
    with ZipFile(ROOT / "mission-planner-portable.zip") as release:
        release_il = (HERE / "playback-il.txt").read_text(encoding="utf8")
        for member in ("MissionPlanner.exe", "MissionPlanner.ArduPilot.dll"):
            assert member + " SHA256 " + digest(release.read(member)) in release_il
    load = release_il.split("METHOD System.Void MissionPlanner.GCSViews.FlightData::LoadLogFile(System.String)",1)[1].split("METHOD ",1)[0]
    assert all(token in load for token in ("::set_logreadmode(", "File::OpenRead(", "::set_logplaybackfile(", "::getHeartBeat()"))
    assert "ICommsSerial::Open(" not in load and "MAVLinkInterface::set_BaseStream" not in load
    connected = release_il.split("METHOD System.Boolean MissionPlanner.GCSViews.InitialSetup::get_isConnected()",1)[1].split("METHOD ",1)[0]
    assert "::get_BaseStream()" in connected and "ICommsSerial::get_IsOpen()" in connected and "logreadmode" not in connected
    assert "Mavlink.MAVList::Clear()" in release_il and "MAVLinkInterface::_logplaybackfile" in release_il
    with (ROOT / "sitl-evidence/setup-page-disabled-reasons/copter-all-parameters.csv").open() as file:
        backup = {name: float(val) for name,val in csv.reader(file)}
    assert len(backup) == 1431 and "FRAME" not in backup
    assert backup["COMPASS_PRIO1_ID"] == 97539 and backup["OSD_TYPE"] == 0
    setup = (SOURCE / "GCSViews/InitialSetup.cs").read_text(encoding="utf-8-sig")
    assert 'get { return MainV2.comPort.BaseStream.IsOpen; }' in setup
    assert 'isCopter && gotAllParams && !isCopter35plus' in setup
    assert 'if (MainV2.comPort.MAV.param.ContainsKey("COMPASS_PRIO1_ID"))' in setup
    assert 'MainV2.comPort.MAV.cs.version >= Version.Parse("3.5")' in setup
    body = (SOURCE / "GCSViews/FlightData.cs").read_text(encoding="utf-8-sig").split("public void LoadLogFile(string file)",1)[1].split("private void",1)[0]
    assert 'logreadmode = true;' in body and 'logplaybackfile = new BinaryReader(File.OpenRead(file));' in body
    assert 'getHeartBeat()' in body and 'BaseStream.Open' not in body
    assert "LoadLogFile(file);" in (SOURCE / "GCSViews/FlightData.cs").read_text(encoding="utf-8-sig")
    il = (ROOT / "copter-page-applicability-audit/release-il.txt").read_text()
    assert all(k in il for k in ("PAGE ConfigFrameType", "PAGE ConfigHWCompass", "::get_isCopter35plus()", "::get_isConnected()"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--record", action="store_true")
    data = {"legacy": collect(LEGACY), "modern": collect(MODERN)}
    file = HERE / "profiles.json"
    if ap.parse_args().record:
        file.write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")
    check(data)
    assert data == json.loads(file.read_text(encoding="utf8"))
    print("Verified both recorded profiles, their separate index patterns, compiled playback path and registration gates.")
