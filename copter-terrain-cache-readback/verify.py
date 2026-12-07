"""Compare archived terrain-cache contents with ordinary simulator captures."""
from binascii import crc_hqx
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

EVIDENCE = Path(__file__).resolve().parents[1] / "sitl-evidence"
sys.path.insert(0, str(EVIDENCE / "python"))
from pymavlink.dialects.v20 import ardupilotmega as mav


def packets(path, name, source):
    decoder = mav.MAVLink(None)
    decoder.robust_parsing = True  # The recorded downlink begins with simulator boot text.
    return [msg for msg in decoder.parse_buffer(path.read_bytes())
            if msg.get_type() == name and (msg.get_srcSystem(), msg.get_srcComponent()) == source]


def compare_saved_heights(data, messages):
    assert len(data) == 992 * 2048
    assert not any(data[:-2048])
    record = data[-2048:]
    bitmap, lat, lon, checksum, version, spacing = struct.unpack_from("<QiiHHH", record)
    assert version == 1 and spacing == 100
    # Firmware excludes version_minor onward and checks the record with its CRC field zeroed.
    assert crc_hqx(record[:16] + b"\0\0" + record[18:1821], 0) == checksum
    marked = {bit for bit in range(56) if bitmap & (1 << bit)}
    assert bitmap >> 56 == 0
    assert marked == {msg.gridbit for msg in messages} and len(marked) == len(messages)
    heights = struct.unpack_from("<896h", record, 22)
    for msg in messages:
        assert (msg.lat, msg.lon, msg.grid_spacing) == (lat, lon, spacing)
        row, col = divmod(msg.gridbit, 8)
        block = [heights[(4 * row + i) * 32 + 4 * col + j] for i in range(4) for j in range(4)]
        assert list(msg.data) == block, msg.gridbit
    return len(marked)


def verify():
    cases = [
        ("fixture", "terrain-fixture-data", "321", 0, 0.0),
        ("fixture_stream", "terrain-fixture-data", "321", 40, 321.0),
        ("slope", "terrain-slope-fixture-data", "832.465200000021", 41, 831.994873046875),
    ]
    for name, tile_folder, local_height, expected_blocks, reported_height in cases:
        folder = EVIDENCE / ("command-ack-terrain_" + name)
        tile = (EVIDENCE / tile_folder / "S36E149.hgt").read_bytes()
        summary = json.loads((folder / "summary.json").read_text())
        assert sha256(tile).hexdigest() == summary["fixture_sha256"]
        lines = (folder / "probe.log").read_text(encoding="utf8").splitlines()
        assert "FIXTURE_SHA256=" + summary["fixture_sha256"] in lines
        assert f"SRTM_TYPE=valid HEIGHT={local_height} SOURCE=SRTM" in lines
        uplink = folder / "to_sitl_output.bin"
        downlink = folder / "to_client_output.bin"
        sent = packets(uplink, "TERRAIN_DATA", (255, 190))
        reports = packets(downlink, "TERRAIN_REPORT", (1, 1))
        assert reports and reports[-1].terrain_height == reported_height
        cache = (folder / "terrain/S36E149.DAT").read_bytes()
        if expected_blocks:
            assert compare_saved_heights(cache, sent) == expected_blocks
            assert (reports[-1].loaded, reports[-1].pending) == (40, 16)
        else:
            assert cache == b"" and sent == []
            assert not packets(downlink, "TERRAIN_REQUEST", (1, 1))
            assert all(report.loaded == 0 for report in reports)


if __name__ == "__main__":
    verify()
    print("Matched 640 flat and 656 sloped wire heights to the saved simulator cache. "
          "The no-stream archive had a valid local sample and an empty simulator terrain file.")
