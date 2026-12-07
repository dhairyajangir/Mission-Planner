"""Read the captures, release index and GeoPackages. No GUI, Wine or network."""
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
import struct
import zlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CAPTURE = HERE / "capture"


def read_png(path):
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    width, height, depth, kind, compression, filtering, interlace = struct.unpack(">IIBBBBB", data[16:29])
    assert depth == 8 and kind in (2, 6) and not (compression or filtering or interlace)
    channels = 3 if kind == 2 else 4
    compressed = bytearray()
    offset = 8
    while offset < len(data):
        size, name = struct.unpack_from(">I4s", data, offset)
        if name == b"IDAT":
            compressed.extend(data[offset+8:offset+8+size])
        offset += 12 + size
    raw = zlib.decompress(compressed)
    stride = width * channels
    assert len(raw) == height * (stride+1)
    rows = []
    previous = bytes(stride)
    for row in range(height):
        offset = row * (stride+1)
        mode = raw[offset]
        pixels = bytearray(raw[offset+1:offset+1+stride])
        if mode:
            for i, current in enumerate(pixels):
                left = pixels[i-channels] if i >= channels else 0
                above = previous[i]
                corner = previous[i-channels] if i >= channels else 0
                if mode == 1:
                    value = left
                elif mode == 2:
                    value = above
                elif mode == 3:
                    value = (left+above)//2
                else:
                    assert mode == 4
                    predictor = left+above-corner
                    value = min((left, above, corner), key=lambda v: abs(predictor-v))
                pixels[i] = (current+value) & 255
        previous = bytes(pixels)
        rows.append(previous)
    return width, height, rows


def check_files():
    manifest = json.loads((HERE/"hashes.json").read_text())
    for name, digest in manifest.items():
        assert hashlib.sha256((HERE/name).read_bytes()).hexdigest() == digest, name
    for name, count in (("point", 1), ("empty", 0)):
        path = HERE/"control"/(name+".gpkg")
        with sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1", uri=True) as db:
            assert db.execute("SELECT table_name,geometry_type_name,srs_id FROM gpkg_geometry_columns").fetchall() == [
                ("samples","POINT",4326)]
            records = db.execute("SELECT fid,geom FROM samples").fetchall()
            assert len(records) == count
            if count:
                fid, blob = records[0]
                assert fid == 1 and blob[:4] == b"GP\x00\x01"
                assert struct.unpack("<iBIdd",blob[4:]) == (4326,1,1,12.5,-7.25)
        db.close()


def check_pixels():
    before = CAPTURE/"empty-observed.png"
    positive = CAPTURE/"point-observed.png"
    assert (CAPTURE/"restored.png").read_bytes() == before.read_bytes()
    width, height, original = read_png(before)
    w, h, result = read_png(positive)
    assert (w,h) == (width,height) == (1280,800)
    changed = [(x,y) for y,(a,b) in enumerate(zip(original,result)) if a != b
               for x in range(width) if a[3*x:3*x+3] != b[3*x:3*x+3]]
    assert len(changed) == 271
    assert (min(x for x,y in changed),min(y for x,y in changed),
            max(x for x,y in changed),max(y for x,y in changed)) == (502,262,523,281)

    icon = ROOT/"mission-planner-1.3.83-source/ExtLibs/GMap.NET.Drawing/Resources/brown_small.png"
    w,h,sprite = read_png(icon)
    assert (w,h) == (12,20)
    opaque = [(x,y) for y in range(h) for x in range(w) if sprite[y][x*4+3] == 255]
    assert len(opaque) == 99
    for x,y in opaque:
        i = (502+x)*3
        assert result[262+y][i:i+3] == sprite[y][x*4:x*4+3]

    # Manually read from the two hash-pinned readout frames. At zoom 3 a pixel is 360/2048 degrees longitude.
    for screen, location in [((12.5545635,-7.2070313),(12.5,-7.25)),((-7.1881009,12.4804688),(-7.25,12.5))]:
        assert all(abs(a-b) < 360/2048 for a,b in zip(screen, location))
    # Independently project from the conventional readout to the marker-tip pixel using the displayed zoom.
    def mercator_y(lat):
        return (1-math.asinh(math.tan(math.radians(lat)))/math.pi)*1024
    assert round(620+(-7.25-12.4804688)*2048/360) == 508
    assert round(394+mercator_y(12.5)-mercator_y(-7.1881009)) == 281


def check_source_and_run():
    index = ROOT/"mission-planner-binary-evidence/rea-main-index.sqlite"
    with sqlite3.connect(index.as_uri()+"?mode=ro",uri=True) as db:
        def calls(token):
            return db.execute("SELECT il_offset,opcode,target_declaring_type,target_name FROM calls "
                              "WHERE caller_token=? ORDER BY il_offset",(token,)).fetchall()
        a = calls("0x06000be8")
        assert [(off, name) for off,op,owner,name in a if owner=="GDAL.OGR"] == [
            (159,"Open"),(178,"add_NewPoint"),(196,"add_NewLineString"),(214,"add_NewPolygon"),(220,"Process")]
        assert calls("0x06000c54") == [
            (1,"call","GDAL.point","op_Implicit"),(6,"newobj","MissionPlanner.Utilities.PointLatLngAlt",".ctor"),
            (11,"call","MissionPlanner.Utilities.PointLatLngAlt","op_Implicit"),
            (17,"newobj","GMap.NET.WindowsForms.Markers.GMarkerGoogle",".ctor"),
            (34,"callvirt","System.Collections.ObjectModel.Collection`1","Add"),
            (51,"callvirt","System.Collections.ObjectModel.Collection`1","Add")]
    db.close()
    captured = (CAPTURE/"actions.log").read_text()
    assert re.findall(r"^\d{4}-\d\d-\d\dT\S+ (.*)$",captured,re.M) == (HERE/"control/actions.txt").read_text().splitlines()
    assert "wine-9.0 (Ubuntu 9.0~repack-4build3)" in captured
    release = (CAPTURE/"release.log").read_text(errors="replace")
    assert "64bit process True" in release and "FW Desc Mono 6.13.0 (tarball)" in release
    assert re.findall(r"Using driver GPKG\nLayer name: samples\nFeature Count: (\d+)\nExtent: ([^\n]+)", release) == [
        ("0","0,0,0,0"),("1","12.5,12.5,-7.25,-7.25"),("0","0,0,0,0")]
    assert '"Mission Planner 1.3.83 build 1.3.9384.38258": ("missionplanner.exe"' in (CAPTURE/"point-observed.tree").read_text()
    assert json.loads((CAPTURE/"release-comparison.json").read_text()) == {
        "files":1317,"changed_or_missing":[],"zip_sha256":"ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"}


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    check_files()
    check_pixels()
    check_source_and_run()
    print("Verified stock PLAN empty / point / empty, 271 changed pixels, 99 opaque pin matches, and the reversed coordinate readout.")
