"""Check the pinned GPS logger metadata against two Copter DataFlash recordings."""
import argparse
import hashlib
import json
import math
import re
import struct
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SOURCE = ROOT / "ardupilot-source/ardupilot-master/libraries"
COMMIT = "72b238201f5ea3b556e3809b2ec704fcf701474a"
LOGS = ["sitl-evidence/nonempty-log-probe/downloaded.bin",
        "sitl-evidence/archive-copter-flight-3/logs/00000001.BIN"]
OBSERVATION = HERE / "observations.json"


def text(value):
    return value.split(b"\0", 1)[0].decode("ascii")


def source_contract():
    provenance = json.loads((ROOT / "ardupilot-source/archive-provenance.json").read_text())
    assert provenance["candidate_commit_from_zip_comment"] == COMMIT
    assert not provenance["mismatches"] and not provenance["tree_truncated"]
    names = ["AP_GPS/LogStructure.h", "AP_GPS/AP_GPS.cpp", "AP_Logger/LogStructure.h",
             "AP_Logger/LoggerMessageWriter.cpp", "AP_Logger/LogFile.cpp"]
    source = {n: (SOURCE / n).read_text(encoding="utf8") for n in names}
    schema = re.search(r'"GPS",\s*"([^"]+)",\s*"([^"]+)",\s*"([^"]+)",\s*"([^"]+)"',
                       source[names[0]])
    assert schema
    fmt, columns, unit_ids, mult_ids = schema.groups()
    assert len(fmt) == len(columns.split(",")) == len(unit_ids) == len(mult_ids)
    writer = source[names[1]].split("void AP_GPS::Write_GPS", 1)[1].split("/* write auxiliary", 1)[0]
    for token in ("LOG_PACKET_HEADER_INIT(LOG_GPS_MSG)", "time_week_ms(i)", "loc.alt",
                  "AP::logger().WriteBlock(&pkt, sizeof(pkt))"):
        assert token in writer
    defs = source[names[2]]
    assert "LOG_STRUCTURE_FROM_GPS" in defs
    units = dict(re.findall(r"\{\s*'(.?)',\s*\"([^\"]*)\"", defs))
    mults = dict(re.findall(r"\{\s*'(.?)',\s*([-+.\deE]+)\s*\}", defs))
    fields = {}
    for field in ("GMS", "Alt"):
        index = columns.split(",").index(field)
        u, m = unit_ids[index], mult_ids[index]
        fields[field] = dict(format=fmt[index], unit_id=u, mult_id=m, unit=units[u], multiplier=float(mults[m]))
    assert fields["GMS"]["unit"] == "s" and fields["Alt"]["unit"] == "m"
    stages = source[names[3]]
    calls = [stages.index("_logger_backend->" + m + "(") for m in
             ("Write_Format", "Write_Unit", "Write_Multiplier", "Write_Format_Units")]
    assert calls == sorted(calls)
    packer = source[names[4]]
    for term in ("pkt.format_type = s->msg_type;", "strncpy_noterm(pkt.units, s->units",
                 "strncpy_noterm(pkt.multipliers, s->multipliers", "multiplier   : s->multiplier",
                 "strncpy_noterm(pkt.unit, s->unit"):
        assert term in packer
    return dict(commit=COMMIT, format=fmt, columns=columns, unit_ids=unit_ids, mult_ids=mult_ids,
                fields=fields, source_lf_sha256={n: hashlib.sha256(v.encode()).hexdigest() for n, v in source.items()})


def decode(path, source):
    data = path.read_bytes()
    lengths, names = {128: 89}, {128: "FMT"}
    fmt_offset = gps_id = mapping = None
    unit_defs, mult_defs, versions = {}, {}, set()
    first = last = None
    gps_count = pos = 0
    tail = None
    while pos < len(data):
        assert data[pos:pos+2] == b"\xa3\x95" and len(data) - pos >= 3, (path, pos)
        kind = data[pos+2]
        name, size = names[kind], lengths[kind]
        if pos+size > len(data):
            tail = {"record": name, "available": len(data)-pos, "declared": size}
            break
        at = pos + 3
        if name == "FMT":
            k, length, raw, fmt, cols = struct.unpack_from("<BB4s16s64s", data, at)
            typ = text(raw)
            names[k], lengths[k] = typ, length
            if typ == "MSG":
                assert text(fmt) == "QBHZ"
            if typ == "GPS":
                assert text(fmt) == source["format"] and text(cols) == source["columns"]
                gps_id, fmt_offset = k, pos
        elif name == "UNIT":
            _, key, label = struct.unpack_from("<QB64s", data, at)
            unit_defs[chr(key)] = (text(label), pos)
        elif name == "MULT":
            _, key, scale = struct.unpack_from("<QBd", data, at)
            mult_defs[chr(key)] = (scale, pos)
        elif name == "FMTU":
            _, target, u, m = struct.unpack_from("<QB16s16s", data, at)
            if target == gps_id:
                assert mapping is None
                assert text(u) == source["unit_ids"] and text(m) == source["mult_ids"]
                mapping = pos
        elif name == "GPS":
            row = struct.unpack_from("<QBBIHBhiiiffffB", data, at)
            sample = {"offset": pos, "TimeUS": row[0], "I": row[1], "GMS": row[3], "Alt_raw": row[9]}
            first = first if first is not None else sample
            last = sample
            gps_count += 1
        elif name == "MSG":
            message = text(data[at+11:pos+size])
            if message.startswith("ArduCopter "):
                versions.add(message)
        pos += size
    assert versions == {"ArduCopter V4.8.0-dev (" + COMMIT[:8] + ")"}, (path, versions)
    assert first and mapping is not None and fmt_offset is not None
    fields = {}
    for field, definition in source["fields"].items():
        label, u_pos = unit_defs[definition["unit_id"]]
        factor, m_pos = mult_defs[definition["mult_id"]]
        assert label == definition["unit"] and math.isclose(factor, definition["multiplier"], rel_tol=1e-7)
        assert fmt_offset < u_pos < m_pos < mapping < first["offset"]
        fields[field] = {"unit": label, "multiplier": factor, "UNIT_offset": u_pos, "MULT_offset": m_pos}
    return dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), firmware_messages=sorted(versions),
                GPS_type=gps_id, GPS_FMT_offset=fmt_offset, GPS_FMTU_offset=mapping, fields=fields,
                GPS_count=gps_count, first_GPS=first, last_GPS=last, incomplete_tail=tail)


def collect():
    source = source_contract()
    runs = {name: decode(ROOT / name, source) for name in LOGS}
    a, b = runs.values()
    assert a["sha256"] != b["sha256"] and a["GPS_count"] != b["GPS_count"]
    return dict(source=source, runs=runs)


def verify():
    observations = collect()
    assert observations == json.loads(OBSERVATION.read_text(encoding="utf8"))
    return observations


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--record", action="store_true")
    if cli.parse_args().record:
        OBSERVATION.write_text(json.dumps(collect(), indent=2) + "\n", encoding="utf8")
    for filename, run in verify()["runs"].items():
        print(filename, run["GPS_count"], run["GPS_FMT_offset"], run["GPS_FMTU_offset"], run["first_GPS"]["offset"])
