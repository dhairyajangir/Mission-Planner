"""Read the paired existing class-15 recordings and their effective scripting defaults."""
import csv
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import re
import struct


ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / "sitl-evidence"
FIRMWARE = ROOT / "ardupilot-source/ardupilot-master"
FRAMES = ("dotriaconta_octaquad_x", "hexadeca-octa", "hexadeca-octa-cwx")


def scripting_setting(raw):
    # Read from the beginning so the field layout comes from this file's FMT records.
    formats = {128: (89, b"FMT", None, None)}
    with gzip.open(raw, "rb") as stream:
        header = stream.read(1024 * 1024)
    offset = 0
    while offset + 89 <= len(header):
        assert header[offset:offset+2] == b"\xa3\x95", raw
        kind = header[offset+2]
        size, tag, layout, columns = formats[kind]
        if tag == b"FMT":
            number, length, name, types, fields = struct.unpack_from("<BB4s16s64s", header, offset + 3)
            formats[number] = (length, name.rstrip(b"\0"), types.rstrip(b"\0"), fields.rstrip(b"\0"))
        elif tag == b"PARM":
            assert (layout, columns) == (b"QNff", b"TimeUS,Name,Value,Default")
            name, value, default = struct.unpack_from("<16sff", header, offset + 11)
            if name.rstrip(b"\0") == b"SCR_ENABLE":
                return value, default
        offset += size
    raise AssertionError(f"SCR_ENABLE missing from opening packets in {raw}")


def main():
    with (ROOT / "copter-frame-evidence-audit/frames.csv").open(newline="") as stream:
        index = {row["frame"]: row for row in csv.DictReader(stream)}
    archived_times = [[], []]
    for frame in FRAMES:
        prior_defaults = None
        for later, group in enumerate(("copter-variants", "copter-variants-scripted")):
            folder = EVIDENCE / group
            result = json.loads((folder / f"{frame}-logged-flight.json").read_bytes())
            assert frame == result["model"] == result["frame"] and result["missing_default_files"] == []
            assert result["params"]["FRAME_CLASS"] == 15 and result["params"]["FRAME_TYPE"] == 0
            assert result["stat_before"]["STAT_BOOTCNT"] == 1 + later
            assert result["stat_before"]["STAT_FLTCNT"] == 0 and result["stat_after"]["STAT_FLTCNT"] == later
            if later:
                assert prior_defaults == result["defaults"] and result["params_after_restart"]["SCR_ENABLE"] == 1
                assert "arm: armed (ack result 0)" in result["notes"]
            else:
                prior_defaults = result["defaults"]
                for name in prior_defaults:
                    assert not re.search(r"^\s*SCR_ENABLE\b", (FIRMWARE / name).read_text(), re.M)
                assert "arm: not armed after 120 s (last ack result 4)" in result["notes"]
                assert "vehicle: PreArm: Motors: Check frame class and type" in result["notes"]
            log, = result["logs"]
            raw = folder / log["file"]
            with raw.open("rb") as packed:
                first = packed.read(10)
                assert first[:2] == b"\x1f\x8b"
                date = datetime.fromtimestamp(struct.unpack_from("<I", first, 4)[0], timezone.utc)
            digest = hashlib.sha256(raw.read_bytes()).hexdigest()
            reference = "raw_sha256" if later else "first_refused_raw_sha256"
            assert digest == log["gz_sha256"] == index[frame][reference]
            value, default = scripting_setting(raw)
            assert (value, default) == (later, later)
            archived_times[later].append(date)
            print(f"{frame} {group}: SCR_ENABLE value/default {int(value)}/{int(default)}, "
                  f"gzip header {date.isoformat()}")
    assert max(archived_times[0]) < min(archived_times[1])


if __name__ == "__main__":
    main()
