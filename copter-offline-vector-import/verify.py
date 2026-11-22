"""Replay the released Windows vector reader or verify its retained evidence offline."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import struct
import subprocess
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PORTABLE = ROOT / "mission-planner-portable.zip"
INVENTORY = ROOT / "mission-planner-binary-evidence/portable-binary-inventory.json"
ZIP_SHA = "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
WGS84 = ('GEOGCS["WGS 84",DATUM["WGS_1984",SPHEROID["WGS 84",6378137,298.257223563]],'
         'PRIMEM["Greenwich",0],UNIT["degree",0.0174532925199433],AUTHORITY["EPSG","4326"]]')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def make_input(path):
    with sqlite3.connect(path) as db:
        db.executescript("""
            PRAGMA application_id = 1196444487;
            PRAGMA user_version = 10200;
            CREATE TABLE gpkg_spatial_ref_sys
              (srs_name TEXT NOT NULL, srs_id INTEGER PRIMARY KEY, organization TEXT NOT NULL,
               organization_coordsys_id INTEGER NOT NULL, definition TEXT NOT NULL, description TEXT);
            CREATE TABLE gpkg_contents
              (table_name TEXT PRIMARY KEY, data_type TEXT NOT NULL, identifier TEXT UNIQUE, description TEXT,
               last_change DATETIME NOT NULL, min_x DOUBLE, min_y DOUBLE, max_x DOUBLE, max_y DOUBLE,
               srs_id INTEGER REFERENCES gpkg_spatial_ref_sys(srs_id));
            CREATE TABLE gpkg_geometry_columns
              (table_name TEXT NOT NULL REFERENCES gpkg_contents(table_name), column_name TEXT NOT NULL,
               geometry_type_name TEXT NOT NULL, srs_id INTEGER NOT NULL REFERENCES gpkg_spatial_ref_sys(srs_id),
               z TINYINT NOT NULL, m TINYINT NOT NULL, PRIMARY KEY (table_name,column_name));
            CREATE TABLE samples (fid INTEGER PRIMARY KEY, geom POINT);
            INSERT INTO gpkg_contents VALUES
              ('samples','features','samples','','2000-01-01T00:00:00.000Z',12.5,-7.25,12.5,-7.25,4326);
            INSERT INTO gpkg_geometry_columns VALUES ('samples','geom','POINT',4326,0,0);
        """)
        db.executemany("INSERT INTO gpkg_spatial_ref_sys VALUES (?,?,?,?,?,?)", [
            ("Undefined Cartesian", -1, "NONE", -1, "undefined", ""),
            ("Undefined geographic", 0, "NONE", 0, "undefined", ""),
            ("WGS 84", 4326, "EPSG", 4326, WGS84, ""),
        ])
        geometry = b"GP\x00\x01" + struct.pack("<iBIdd", 4326, 1, 1, 12.5, -7.25)
        db.execute("INSERT INTO samples VALUES (?,?)", (1, geometry))
        assert db.execute("SELECT COUNT(*) FROM samples").fetchone() == (1,)
    db.close()


def verify_record(record, inventory):
    assert set(record) == {"portable_zip_sha256", "architectures"} and record["portable_zip_sha256"] == ZIP_SHA
    assert set(record["architectures"]) == {"x64", "x86"}
    names = set()
    for arch, result in record["architectures"].items():
        assert set(result) == {"observations", "driver", "without_startup", "loaded_binary_sha256"}, arch
        assert result["observations"] == {
            "bits": "64" if arch == "x64" else "32", "missing_returns_null": "True",
            "point": "12.5,-7.25,0", "events": "1,0,0", "gml": "POINT\t7.25,-3.5,0",
        }, arch
        assert result["driver"] == "GPKG" and result["without_startup"] == "Unable to load DLL 'gdal_wrap'", arch
        managed = {"GDAL.NET.dll", "gdal_csharp.dll", "ogr_csharp.dll", "osr_csharp.dll"}
        native = {f"gdal/{arch}/{dll}.dll" for dll in ("gdal203", "gdal_wrap", "ogr_wrap", "osr_wrap", "sqlite3")}
        assert set(result["loaded_binary_sha256"]) == managed | native, arch
        for name, digest in result["loaded_binary_sha256"].items():
            entry = inventory[name]
            assert digest == entry["sha256"], name
            if name in native:
                assert entry["machine"] == ("0x8664" if arch == "x64" else "0x14c"), name
                assert entry["classification"] == "native-or-other-pe", name
            else:
                assert entry["classification"] == "managed-candidate", name
            names.add(name)
    return names


def verify_retained(record, inventory):
    names = verify_record(record, inventory)
    for name in sorted(names):
        data = (ROOT / "mission-planner-portable" / name).read_bytes()
        assert len(data) == inventory[name]["size"] and sha(data) == inventory[name]["sha256"], name

    index = ROOT / "mission-planner-binary-evidence/rea-main-index.sqlite"
    with sqlite3.connect(index.as_uri() + "?mode=ro", uri=True) as db:
        rows = db.execute("""
            SELECT c.il_offset, c.opcode, c.target_name
            FROM methods m JOIN calls c ON c.caller_token = m.token
            WHERE m.token = '0x06000be8' AND m.declaring_type = 'MissionPlanner.GCSViews.FlightPlanner'
              AND m.name = 'kMLOverlayToolStripMenuItem_Click' AND c.target_declaring_type = 'GDAL.OGR'
            ORDER BY c.il_offset
        """).fetchall()
    db.close()
    assert rows == [(159, "call", "Open"), (178, "callvirt", "add_NewPoint"),
                    (196, "callvirt", "add_NewLineString"), (214, "callvirt", "add_NewPolygon"),
                    (220, "callvirt", "Process")], rows

    archive_status = "portable ZIP absent"
    if PORTABLE.is_file():
        with PORTABLE.open("rb") as stream:
            first = stream.read(1024)
            if first.startswith(b"version https://git-lfs.github.com/spec/v1"):
                assert not stream.read(1) and first.decode("ascii").splitlines() == [
                    "version https://git-lfs.github.com/spec/v1", f"oid sha256:{ZIP_SHA}", "size 116392003",
                ], "unexpected ZIP pointer"
                archive_status = "portable ZIP LFS pointer verified, payload unavailable"
            else:
                digest = hashlib.sha256(first)
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
                assert digest.hexdigest() == ZIP_SHA, "portable ZIP digest mismatch"
                archive_status = "portable ZIP digest verified"
    print(f"Retained evidence verified for x64 and x86, {len(names)} release DLLs, five PLAN call sites, {archive_status}.")


def unpack(destination, inventory):
    assert sha(PORTABLE.read_bytes()) == ZIP_SHA
    with zipfile.ZipFile(PORTABLE) as z:
        for member in z.infolist():
            name = member.filename
            if member.is_dir() or not (("/" not in name and name.lower().endswith(".dll")) or name.startswith("gdal/")):
                continue
            data = z.read(member)
            if name.lower().endswith(".dll"):
                assert inventory[name]["sha256"] == sha(data), name
            target = destination / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)


def run_one(work, arch, inventory):
    csc = Path(os.environ["SystemRoot"]) / "Microsoft.NET" / ("Framework64" if arch == "x64" else "Framework") / "v4.0.30319/csc.exe"
    exe = work / ("VectorProbe-" + arch + ".exe")
    subprocess.run([str(csc), "/nologo", "/platform:" + arch, "/target:exe", "/out:" + str(exe),
                    "/reference:" + str(work / "GDAL.NET.dll"), "/reference:" + str(work / "ogr_csharp.dll"),
                    str(HERE / "VectorProbe.cs")], check=True, cwd=work, timeout=60)
    cold = subprocess.run([str(exe), str(work / "sample.gpkg"), "omit-startup"], cwd=work,
                          capture_output=True, text=True, errors="replace", timeout=40)
    cold_failure = "Unable to load DLL 'gdal_wrap'"
    assert cold.returncode == 1 and cold_failure in cold.stderr, cold.stderr
    assert "OBS\tmissing_returns_null\tTrue" in cold.stdout
    capture = subprocess.run([str(exe), str(work / "sample.gpkg")], cwd=work,
                             capture_output=True, text=True, errors="replace", timeout=40)
    if capture.returncode:
        raise RuntimeError(f"{arch} returned {capture.returncode}\n{capture.stderr}\n{capture.stdout[-2500:]}")
    facts, modules = {}, {}
    for line in capture.stdout.splitlines():
        if not line.startswith("OBS\t"):
            continue
        _, key, value = line.split("\t", 2)
        if key in {"managed", "native"}:
            path = Path(value).resolve()
            rel = path.relative_to(work.resolve()).as_posix()
            assert sha(path.read_bytes()) == inventory[rel]["sha256"], rel
            assert key != "native" or rel.startswith(f"gdal/{arch}/"), rel
            modules[rel] = inventory[rel]["sha256"]
        else:
            assert key not in facts
            facts[key] = value
    assert "Using driver GPKG" in capture.stdout, capture.stdout
    return {"observations": facts, "driver": "GPKG", "without_startup": cold_failure,
            "loaded_binary_sha256": dict(sorted(modules.items()))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--capture", action="store_true")
    mode.add_argument("--retained", action="store_true", help="check archived results and release files without launching Windows code")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Run Python with assertions enabled")
    inventory = {r["path"].replace("\\", "/"): r for r in json.loads(INVENTORY.read_text(encoding="utf-8-sig"))["files"]}
    frozen = HERE / "observations.json"
    if args.retained:
        verify_retained(json.loads(frozen.read_text(encoding="utf-8")), inventory)
        raise SystemExit(0)
    if os.name != "nt":
        parser.error("A fresh replay requires Windows. Use --retained to verify archived evidence.")
    with tempfile.TemporaryDirectory(prefix="mp-vector-") as temp:
        folder = Path(temp)
        unpack(folder, inventory)
        make_input(folder / "sample.gpkg")
        before = sha((folder / "sample.gpkg").read_bytes())
        results = {arch: run_one(folder, arch, inventory) for arch in ("x64", "x86")}
        assert sha((folder / "sample.gpkg").read_bytes()) == before
    record = {"portable_zip_sha256": ZIP_SHA, "architectures": results}
    verify_record(record, inventory)
    if args.capture:
        with frozen.open("x", encoding="utf-8") as f:
            json.dump(record, f, indent=2)
            f.write("\n")
    assert record == json.loads(frozen.read_text(encoding="utf-8"))
    for arch, result in results.items():
        print(arch, result["driver"], result["observations"])
