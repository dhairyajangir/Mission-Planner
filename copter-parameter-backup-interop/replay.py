"""Replay actual Mission Planner/prototype parameter-file exchange without a vehicle."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BACKUP = ROOT / "sitl-evidence/custom-gcs-functions/params-baseline.param"
ARCHIVE = ROOT / "mission-planner-portable.zip"
BASELINE_HASH = "d21572f44b22b77646c067954e8f62d58dd8690915fccbc245a2e9ef5848395e"
sys.path.insert(0, str(ROOT / "custom-gcs"))
from customgcs import params


def digest(data):
    return hashlib.sha256(data).hexdigest()


def baseline():
    text = BACKUP.read_text(encoding="utf-8")
    if digest(text.encode()) != BASELINE_HASH:
        raise ValueError("Backup differs")
    return text


def duplicate(text):
    return text.rstrip("\n") + "\nNTF_LED_BRIGHT,1\n"


def rejection(text):
    try:
        params.loads(duplicate(text))
    except ValueError as exc:
        return str(exc)
    raise ValueError("Duplicate unexpectedly accepted")


def compare(text, exported):
    before, after = params.loads(text), params.loads(exported)
    changed = sorted(n for n in before.keys() & after.keys() if struct.pack("<f", before[n]) != struct.pack("<f", after[n]))
    return {"input_count": len(before), "exported_count": len(after), "omitted": sorted(before.keys() - after.keys()),
            "extra": sorted(after.keys() - before.keys()), "changed_float32": changed, "led": after["NTF_LED_BRIGHT"]}


def capture():
    text = baseline()
    result = {"backup_sha256_lf": BASELINE_HASH, "prototype_duplicate": rejection(text), "runs": {}}
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    with tempfile.TemporaryDirectory() as directory, zipfile.ZipFile(ARCHIVE) as archive:
        temp = Path(directory)
        for name in ("MissionPlanner.Utilities.dll", "log4net.dll"):
            (temp / name).write_bytes(archive.read(name))
        result["utility_sha256"] = digest((temp / "MissionPlanner.Utilities.dll").read_bytes())
        subprocess.run([compiler, "/nologo", "/out:probe.exe", "/r:MissionPlanner.Utilities.dll",
                        "/r:" + str(compiler.with_name("netstandard.dll")), HERE / "ParamRoundTrip.cs"], cwd=temp, check=True)
        for culture in ("en-US", "de-DE"):
            for label, content in (("base", text), ("duplicate", duplicate(text))):
                source, output = temp / "input.param", temp / "export.param"
                source.write_text(content, encoding="utf-8")
                run = subprocess.run([temp / "probe.exe", culture, source, output], cwd=temp, check=True,
                                     capture_output=True, text=True, timeout=45)
                rendered = output.read_text(encoding="utf-8")
                stats = compare(text, rendered)
                stats.update({"output_sha256_lf": digest(rendered.encode()), "library_result": run.stdout.strip()})
                result["runs"][culture + "/" + label] = stats
                if (culture, label) == ("en-US", "base"):
                    baseline_export = rendered
    return result, baseline_export


def verify(result, exported):
    source = baseline()
    normal = compare(source, exported)
    if normal["input_count"] != 1431 or normal["changed_float32"] or normal["extra"] or normal["led"] != 3:
        raise ValueError(normal)
    excluded = {"BARO1_GND_PRESS", "BARO2_GND_PRESS", "BARO3_GND_PRESS", "BARO_GND_TEMP", "FENCE_TOTAL", "FORMAT_VERSION"}
    if set(normal["omitted"]) != excluded:
        raise ValueError("Missing expected filter")
    if result["backup_sha256_lf"] != BASELINE_HASH or result["prototype_duplicate"] != rejection(source):
        raise ValueError("Input or prototype result differs")
    with zipfile.ZipFile(ARCHIVE) as z:
        if digest(z.read("MissionPlanner.Utilities.dll")) != result["utility_sha256"]:
            raise ValueError("Release utility identity")
    if set(result["runs"]) != {c + "/" + label for c in ("en-US", "de-DE") for label in ("base", "duplicate")}:
        raise ValueError("Incomplete capture")
    original_led = "NTF_LED_BRIGHT,3\n"
    if exported.count(original_led) != 1:
        raise ValueError("Expected exactly one baseline LED entry")
    changed_export = exported.replace(original_led, "NTF_LED_BRIGHT,1\n")
    for key, run in result["runs"].items():
        ordinary = key.endswith("/base")
        expected_text = exported if ordinary else changed_export
        if run["output_sha256_lf"] != digest(expected_text.encode()):
            raise ValueError((key, "export text differs"))
        actual = {name: run[name] for name in normal}
        want = dict(normal, changed_float32=[] if ordinary else ["NTF_LED_BRIGHT"], led=3 if ordinary else 1)
        if actual != want or run["library_result"] != "roundtrip=%d,led=%d" % (want["exported_count"], want["led"]):
            raise ValueError((key, run))
    return result


def retained():
    return verify(json.loads((HERE / "observations.json").read_text()), (HERE / "release-export.param").read_text())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true")
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    if args.record or args.replay:
        data, exported = capture()
        verify(data, exported)
        if args.record:
            (HERE / "observations.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            (HERE / "release-export.param").write_text(exported, encoding="utf-8", newline="\n")
        elif data != retained():
            raise SystemExit("Fresh result differs")
    print(retained()["runs"]["en-US/base"])
