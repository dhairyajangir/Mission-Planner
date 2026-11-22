"""Compare three local release-loader cases in separate .NET Framework processes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parent / "mission-planner-portable.zip"
RECORD = HERE / "observations.json"
IDENTITIES = ["MissionPlanner.exe", "MissionPlanner.Utilities.dll", "log4net.dll"]
CASES = ["disabled_missing", "enabled_missing", "enabled_complete"]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def capture():
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    with tempfile.TemporaryDirectory() as tmp, ZipFile(ARCHIVE) as archive:
        root = Path(tmp)
        app = root / "app"
        plugins = app / "plugins"
        plugins.mkdir(parents=True)
        for name in archive.namelist():
            if "/" not in name and (name.lower().endswith(".dll") or name in ("MissionPlanner.exe","MissionPlanner.exe.config")):
                (app / name).write_bytes(archive.read(name))
        shutil.copyfile(app / "MissionPlanner.exe.config", app / "probe.exe.config")
        subprocess.run([compiler, "/nologo", "/target:library", "/out:StatusLabels.dll", HERE / "StatusLabel.cs"],
                       cwd=root, check=True)
        subprocess.run([compiler, "/nologo", "/target:library", "/out:plugins/StatusFixture.dll", "/r:MissionPlanner.exe",
                        "/r:" + str(root / "StatusLabels.dll"), HERE / "StatusFixture.cs"], cwd=app, check=True)
        subprocess.run([compiler, "/nologo", "/out:probe.exe", "/r:MissionPlanner.exe", "/r:log4net.dll",
                        HERE / "StatusProbe.cs"], cwd=app, check=True)
        cases = {}
        fixture_hash = digest((plugins / "StatusFixture.dll").read_bytes())
        for name in CASES:
            if name == "enabled_complete":
                shutil.copyfile(root / "StatusLabels.dll", plugins / "StatusLabels.dll")
            disabled = name.startswith("disabled")
            run = subprocess.run([app / "probe.exe", "disabled" if disabled else "enabled"], cwd=app, check=True,
                                 text=True, capture_output=True, timeout=30)
            cases[name] = [line for line in run.stdout.splitlines() if line.startswith(("CALL ", "STATE ", "LOG "))]
            assert digest((plugins / "StatusFixture.dll").read_bytes()) == fixture_hash
        return {"release_sha256": {k: digest((app / k).read_bytes()) for k in IDENTITIES}, "cases": cases}


def verify(data):
    with ZipFile(ARCHIVE) as archive:
        assert data["release_sha256"] == {k: digest(archive.read(k)) for k in IDENTITIES}
    assert list(data["cases"]) == CASES
    for case, rows in data["cases"].items():
        disabled = case == "disabled_missing"
        healthy = case == "enabled_complete"
        assert ("STATE loaded=True" in rows) == (not disabled)
        assert ("STATE loaded=False" in rows) == disabled
        assert ("STATE pending=1" if healthy else "STATE pending=0") in rows
        assert ("STATE active=Status fixture" if healthy else "STATE active=") in rows
        assert "STATE errorInfo=0" in rows
        assert [r for r in rows if r.startswith("CALL ")] == (["CALL Init", "CALL Loaded"] if healthy else [])
        assert any("is disabled in config.xml" in r for r in rows) == disabled
        assert ("LOG INFO Plugin Load <fixture>" in rows) == (not disabled)
        failures = [r for r in rows if r.startswith("LOG ERROR")]
        if case == "enabled_missing":
            assert len(failures) == 2 and "ReflectionTypeLoadException" in failures[0]
            assert "FileNotFoundException" in failures[1] and "StatusLabels" in failures[1]
        else:
            assert not failures


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--record", action="store_true")
    modes.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    if args.record:
        data = capture()
        verify(data)
        RECORD.write_text(json.dumps(data, indent=2) + "\n", encoding="utf8", newline="\n")
    else:
        data = json.loads(RECORD.read_text(encoding="utf8"))
        verify(data)
        if args.replay:
            assert capture() == data
    print({name: [r for r in rows if r.startswith(("CALL", "STATE active"))] for name, rows in data["cases"].items()})
