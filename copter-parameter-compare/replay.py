"""Read the released comparison grid without opening a connection or applying a row."""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "custom-gcs"))
from customgcs import params

BACKUP = ROOT / "sitl-evidence/custom-gcs-functions/params-baseline.param"
ARCHIVE = ROOT / "mission-planner-portable.zip"
RELEASE = ROOT / "mission-planner-portable"
OBS = HERE / "rows.json"


def prototype(mode):
    wanted = params.loads(BACKUP.read_text())
    current = {name: params.f32(value) for name, value in wanted.items()}
    if mode == "controls":
        wanted = {"SAME": 1, "ROUND": 0.1, "CHANGE": 3, "FILE_ONLY": 2}
        current = {"SAME": 1, "ROUND": params.f32(0.1), "CHANGE": 1, "CURRENT_ONLY": 7}
    return [change.name for change in params.diff(current, wanted)]


def capture():
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    result = {}
    with tempfile.TemporaryDirectory() as scratch, zipfile.ZipFile(ARCHIVE) as archive:
        exe = Path(scratch) / "CompareRows.exe"
        subprocess.run([compiler, "/nologo", "/out:" + str(exe), HERE / "CompareRows.cs"], check=True)
        for mode in ("controls", "backup"):
            run = subprocess.run([exe, RELEASE, BACKUP, mode], cwd=scratch, capture_output=True, text=True)
            if run.returncode:
                raise RuntimeError(run.stderr[-3500:])
            rows, modules = [], {}
            counts = None
            for line in run.stdout.splitlines():
                kind, *cells = line.split("\t")
                if kind == "ROW":
                    rows.append(cells)
                elif kind == "COUNT":
                    counts = list(map(int, cells))
                elif kind == "MODULE":
                    name, = cells
                    contents = (RELEASE / name).read_bytes()
                    if archive.read(name) != contents:
                        raise ValueError(name)
                    modules[name] = hashlib.sha256(contents).hexdigest()
            result[mode] = dict(rows=rows, counts=counts, modules=modules, prototype=prototype(mode))
    return result


def verify(data):
    assert set(data) == {"controls", "backup"}
    assert hashlib.sha256(BACKUP.read_text().encode()).hexdigest() == "d21572f44b22b77646c067954e8f62d58dd8690915fccbc245a2e9ef5848395e"
    with zipfile.ZipFile(ARCHIVE) as archive:
        for run in data.values():
            for name, digest in run["modules"].items():
                assert hashlib.sha256(archive.read(name)).hexdigest() == digest
    for mode, run in data.items():
        assert run["prototype"] == prototype(mode)
        assert run["counts"][2] == len(run["rows"])
        assert all(row[3] == "True" for row in run["rows"])
        assert {"MissionPlanner.exe", "MissionPlanner.Utilities.dll"} <= run["modules"].keys()
    assert [row[0] for row in data["controls"]["rows"]] == ["CHANGE", "ROUND"]
    assert data["controls"]["counts"] == [4, 4, 2]
    assert data["controls"]["prototype"] == ["CHANGE", "FILE_ONLY"]
    backup = data["backup"]
    assert backup["counts"][:2] == [1425, 1425] and not backup["prototype"]
    values = params.loads(BACKUP.read_text())
    exported = params.loads((ROOT / "copter-parameter-backup-interop/release-export.param").read_text())
    expected = {name for name in exported if format(params.f32(values[name]), ".15g") != format(values[name], ".15g")}
    assert len(backup["rows"]) == len(expected) == 102
    assert {row[0] for row in backup["rows"]} == expected
    for name, previous, proposed, checked in backup["rows"]:
        assert float(previous) != float(proposed)
        assert params.same(float(previous), values[name]) and params.same(float(proposed), values[name])
    return len(backup["rows"])


def retained():
    data = json.loads(OBS.read_text())
    return verify(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--capture", action="store_true")
    parser.add_argument("--replay", action="store_true")
    opts = parser.parse_args()
    if opts.capture or opts.replay:
        result = capture()
        verify(result)
        if opts.capture:
            OBS.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        else:
            assert result == json.loads(OBS.read_text())
    print("Backup comparison rows:", retained())
