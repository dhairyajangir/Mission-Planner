"""Compare the release report reader with the archived Copter analysis XML."""
from collections import Counter
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SAMPLE = ROOT / "sitl-evidence/loganalyzer-run/analysis.xml"
ARCHIVE = ROOT / "mission-planner-portable.zip"
RECORD = HERE / "observations.json"


def inputs():
    original = SAMPLE.read_bytes()
    files = {"original.xml": original}
    tree = ET.fromstring(original)
    results = tree.find("results")
    last = results[-1]
    results.remove(last)
    results.insert(0, last)
    files["last-moved-first.xml"] = ET.tostring(tree, encoding="utf-8")
    for row in list(results)[1:]:
        results.remove(row)
    files["single.xml"] = ET.tostring(tree, encoding="utf-8")
    return files


def capture():
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    with tempfile.TemporaryDirectory() as tmp, ZipFile(ARCHIVE) as archive:
        work = Path(tmp)
        for name in archive.namelist():
            if "/" not in name and (name.lower().endswith(".dll") or name in ("MissionPlanner.exe", "MissionPlanner.exe.config")):
                (work / name).write_bytes(archive.read(name))
        shutil.copyfile(work / "MissionPlanner.exe.config", work / "probe.exe.config")
        subprocess.run([compiler, "/nologo", "/out:probe.exe", "/r:System.Web.Extensions.dll", "/r:System.Windows.Forms.dll", HERE / "ReportProbe.cs"],
                       cwd=work, check=True)
        files = inputs()
        for name, raw in files.items():
            (work / name).write_bytes(raw)
        run = subprocess.run([work / "probe.exe", *files], cwd=work, check=True, capture_output=True, text=True, timeout=45)
        rows = [json.loads(line) for line in run.stdout.splitlines() if line.startswith("{")]
        assert len(rows) == len(files)
        return {"assembly_sha256": hashlib.sha256(archive.read("MissionPlanner.exe")).hexdigest(),
                "input_sha256": hashlib.sha256(SAMPLE.read_bytes()).hexdigest(), "cases": {r["input"]: r for r in rows}}


def verify():
    data = json.loads(RECORD.read_text(encoding="utf8"))
    with ZipFile(ARCHIVE) as archive:
        assert data["assembly_sha256"] == hashlib.sha256(archive.read("MissionPlanner.exe")).hexdigest()
    assert data["input_sha256"] == hashlib.sha256(SAMPLE.read_bytes()).hexdigest()
    files = inputs()
    original = ET.fromstring(files["original.xml"])
    statuses = Counter(row.findtext("status") for row in original.findall("results/result"))
    assert statuses == {"GOOD": 4, "FAIL": 2, "UNKNOWN": 10, "NA": 1}
    assert set(files) == set(data["cases"])
    for name, raw in files.items():
        tree = ET.fromstring(raw)
        expected = [{"name": r.findtext("name"), "status": r.findtext("status")} for r in tree.findall("results/result")]
        actual = data["cases"][name]
        assert actual["input"] == name and actual["firmware"] == tree.findtext("header/firmwarehash")
        assert actual["rows"] == actual["formRows"] == expected[:-1], name
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--record", action="store_true")
    mode.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    if args.record:
        RECORD.write_text(json.dumps(capture(), indent=2) + "\n", encoding="utf8", newline="\n")
    data = verify()
    if args.replay:
        assert capture() == data
    print({name: len(item["rows"]) for name, item in data["cases"].items()})
