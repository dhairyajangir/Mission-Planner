"""Run the archived Copter documentation generator and MAVProxy help reader offline."""
import contextlib
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
MAVPROXY = ROOT / "ardupilot-mavproxy-source"
FIRMWARE = ROOT / "ardupilot-source/ardupilot-master"
HERE = Path(__file__).resolve().parent
INVENTORY = ROOT / "mission-planner-binary-evidence"
TOOLS = FIRMWARE / "Tools/autotest/param_metadata"
NAME = "OSD_TYPE"


def provenance():
    capture = (INVENTORY / "ardupilot-org-repos-2026-11-05.json").read_bytes()
    assert hashlib.sha256(capture).hexdigest() == "2ea1f65a177e6af219e317aee963b648f40f5a52a5f79b4771c7277199c85a31"
    names = {r["name"] for page in json.loads(capture) for r in page}
    table = (ROOT / "ArduPilot-Organization-Inventory.md").read_text(encoding="utf-8")
    listed = re.findall(r"^\| \[([^\]]+)\]\(https://github.com/ArduPilot/", table, re.M)
    assert len(listed) == len(names) == 86 and set(listed) == names
    assert {"MAVProxy", "ardupilot"} <= names
    inventory = json.loads((INVENTORY / "mavproxy-source-inventory.json").read_bytes())
    assert inventory["commit"] == "8258c223d8da58f2db71a1c2eabb6834f35e8d8c"
    files = {item["path"]: item["git_blob"] for item in inventory["files"]}
    for name in ["MAVProxy/modules/lib/param_help.py", "MAVProxy/modules/mavproxy_param.py"]:
        data = (MAVPROXY / name).read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest() == files[name]
    for name, expected in {
        "param_parse.py": "3d4f7808678d72b01800b4a05dc9b351e2c36245bdb2edd7cb1381084c6c7fc9",
        "xmlemit.py": "a87572dc2a0b43600414773fb8923728233ef579104a30d33ba29d3f5312b080",
    }.items():
        assert hashlib.sha256((TOOLS / name).read_bytes()).hexdigest() == expected
    firmware = json.loads((ROOT / "ardupilot-source/archive-provenance.json").read_bytes())
    assert firmware["git_tree_response_sha"] == "72b238201f5ea3b556e3809b2ec704fcf701474a"
    assert firmware["mismatches"] == []
    cache = ROOT / "sitl-evidence/setup-page-disabled-reasons/copter-all-parameters.csv"
    with cache.open(newline="") as stream:
        rows = [row for row in csv.reader(stream) if row[0] == NAME]
    assert len(rows) == 1 and float(rows[0][1]) == 0


def observe(helper, name):
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        helper.param_help([name])
    return output.getvalue().splitlines()


def experiment(work):
    sys.path.insert(0, str(MAVPROXY))
    sys.path.append(str(ROOT / "sitl-evidence/python"))
    from MAVProxy.modules.lib.param_help import ParamHelp

    subprocess.run([sys.executable, "-B", "-X", "utf8", str(TOOLS / "param_parse.py"),
                    "--vehicle", "ArduCopter", "--format", "xml"], check=True, cwd=work, timeout=120)
    xml = work / "apm.pdef.xml"
    copy = work / "held.xml"

    def reader():
        helper = ParamHelp()
        helper.vehicle_name = "ArduCopter"
        helper.param_set_xml_filepath([str(xml)])
        return helper

    warm = reader()
    initial = observe(warm, NAME)
    assert f"{NAME}: OSD type" in initial
    assert warm.last_htree[NAME].get("name") == NAME
    xml.rename(copy)
    warm_after = observe(warm, NAME)
    cold = reader()
    missing = observe(cold, NAME)
    assert f"{NAME}: OSD type" in warm_after
    assert f"Param XML ({xml}) does not exist" in missing
    assert not any(line.startswith(f"{NAME}:") for line in missing)
    assert cold.last_htree is None
    copy.rename(xml)
    restored = observe(cold, NAME)
    assert initial == restored
    assert warm_after == initial[1:] and initial[0] == f"param: using xml_filepath={xml}"
    return {"selected_parameter": NAME, "metadata_entries": len(warm.last_htree),
            "present_heading": f"{NAME}: OSD type", "warm_after_removal": "identical help body",
            "fresh_after_removal": "Param XML (<local path>) does not exist",
            "same_fresh_reader_after_restoration": "identical complete output"}


def main():
    provenance()
    with tempfile.TemporaryDirectory() as tmp:
        result = experiment(Path(tmp))
    if sys.argv[1:] == ["--capture"]:
        (HERE / "observations.json").write_bytes((json.dumps(result, indent=2) + "\n").encode())
    else:
        assert not sys.argv[1:] and result == json.loads((HERE / "observations.json").read_bytes())
    print(json.dumps(result))


if __name__ == "__main__":
    main()
