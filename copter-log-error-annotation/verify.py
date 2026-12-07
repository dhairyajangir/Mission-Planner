"""Verify retained annotations. --capture runs the original hidden Windows component."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LOG = ROOT / "sitl-evidence/nonempty-log-probe/downloaded.bin"
ZIP = ROOT / "mission-planner-portable.zip"
DLL = ROOT / "mission-planner-portable"
RELEASE = ("MissionPlanner.exe", "MissionPlanner.Utilities.dll", "MissionPlanner.exe.config",
           "GMap.NET.Core.dll", "ZedGraph.dll")
OBS = HERE / "observations.json"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def fixtures():
    data = LOG.read_bytes()
    assert sha(data) == "80f2d22edb979b0e9fc219da3c2dbc3a0ff4b86a7d8611728276bc5732041d6d"
    formats = {128: (89, b"FMT")}
    offset = record_number = 0
    columns = []
    errors = []
    while offset + 3 <= len(data):
        assert data[offset:offset+2] == b"\xa3\x95"
        kind = data[offset+2]
        if kind == 128:
            number, size, name, encoding, fields = struct.unpack_from("<BB4s16s64s", data, offset+3)
            formats[number] = size, name.rstrip(b"\x00")
            if formats[number][1] == b"ERR":
                assert encoding.rstrip(b"\x00") == b"QBB"
                assert fields.rstrip(b"\x00") == b"TimeUS,Subsys,ECode"
                columns.append(data.index(b"Subsys", offset+25, offset+89))
        size, tag = formats[kind]
        if offset + size > len(data):
            assert tag == b"MAG" and offset + size - len(data) == 4
            break
        if tag == b"ERR":
            stamp, system, code = struct.unpack_from("<QBB", data, offset+3)
            errors.append(dict(offset=offset, index=record_number, time_us=stamp, subsystem=system,
                               code=code, record_sha256=sha(data[offset:offset+size])))
        offset += size
        record_number += 1
    column, = columns
    error, = errors
    changed = data[:column] + b"Source" + data[column+6:]
    assert changed[error["offset"]:error["offset"]+13] == data[error["offset"]:error["offset"]+13]
    return changed, dict(original=sha(data), renamed=sha(changed), column_byte_offset=column, error=error)


def identities():
    with ZipFile(ZIP) as archive:
        return {name: sha(archive.read(name)) for name in RELEASE}


def capture():
    changed, inputs = fixtures()
    releases = identities()
    for name in RELEASE:
        assert sha((DLL/name).read_bytes()) == releases[name]
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    cases = {}
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        exe = root / "AnnotationProbe.exe"
        subprocess.run([compiler, "/nologo", "/r:System.Windows.Forms.dll", "/r:Microsoft.CSharp.dll",
                        "/out:" + str(exe), HERE/"AnnotationProbe.cs"], cwd=root, check=True)
        shutil.copyfile(DLL/"MissionPlanner.exe.config", str(exe)+".config")
        alternate = root / "renamed.bin"
        alternate.write_bytes(changed)
        for name, fixture in (("original", LOG), ("renamed", alternate)):
            proc = subprocess.run([exe, DLL, fixture, root], cwd=root, text=True, capture_output=True, timeout=90)
            if proc.returncode:
                raise RuntimeError(proc.stderr)
            lines = [s.split("\t") for s in proc.stdout.splitlines()]
            counts, = [r[1:] for r in lines if r[0] == "COUNTS"]
            cases[name] = dict(before=int(counts[0]), after=int(counts[1]), cache=int(counts[2]),
                               labels=[r[1:] for r in lines if r[0] == "LABEL"])
    return dict(inputs=inputs, release=releases, cases=cases)


def verify(data=None):
    if data is None:
        data = json.loads(OBS.read_text())
    _, inputs = fixtures()
    assert data["inputs"] == inputs and data["release"] == identities()
    normal, missing = (data["cases"][key] for key in ("original", "renamed"))
    assert normal["before"] == 0 and normal["after"] == normal["cache"] == 1
    (text, coordinate, color), = normal["labels"]
    assert text == "Err: COMPASS-0" and color == "Red"
    assert int(coordinate) == inputs["error"]["index"]
    assert missing == dict(before=0, after=0, cache=0, labels=[])
    return dict(label=text, record_index=int(coordinate), renamed_annotations=missing["after"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", action="store_true")
    if parser.parse_args().capture:
        observation = capture()
        print(observation["cases"])
        print(verify(observation))
        OBS.write_text(json.dumps(observation, indent=2) + "\n", encoding="utf-8")
    else:
        print(verify())
