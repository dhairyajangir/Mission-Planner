"""Fingerprint portable and MSI payloads by managed metadata without loading any target."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from msi import read_installer
from embedded_fields import verify_fields
from register_component import verify_component


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SOURCE = ROOT / "mission-planner-1.3.83-source"
PORTABLE = ROOT / "mission-planner-portable.zip"
MSI = ROOT / "mission-planner-installer.msi"
LOOSE_CAB = ROOT / "mission-planner-payload.cab"
CECIL = ROOT / "research-tools/Mono.Cecil.dll"
SOURCE_ARCHIVES = [SOURCE / "Lib.zip", SOURCE / "ExtLibs/UsbSerialForAndroid/usb-serial-for-android-3.3.0.zip"]
OUT = HERE / "observations.json"


def sha(path):
    with path.open("rb") as stream:
        digest = sha256()
        for buf in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(buf)
        return digest.hexdigest()


def managed(data):
    if data[:2] != b"MZ" or len(data) < 64:
        return False
    pe = struct.unpack_from("<I", data, 60)[0]
    if data[pe:pe + 4] != b"PE\x00\x00":
        return False
    optional = pe + 24
    magic = struct.unpack_from("<H", data, optional)[0]
    if magic not in {0x10b, 0x20b}:
        return False
    directories = optional + (96 if magic == 0x10b else 112)
    if struct.unpack_from("<I", data, directories - 4)[0] <= 14:
        return False
    rva, size = struct.unpack_from("<II", data, directories + 14 * 8)
    return bool(rva and size)


def sources():
    files = [SOURCE / "SikRadio/SikRadio.csproj", SOURCE / "SikRadio/Program.cs",
             SOURCE / "SikRadio/Config.cs", SOURCE / "SikRadio/Properties/AssemblyInfo.cs",
             SOURCE / "MissionPlanner.csproj", SOURCE / "MissionPlanner.sln"]
    project = ET.parse(files[0]).getroot()
    assert project.get("Sdk") == "Microsoft.NET.Sdk"
    assert project.findtext(".//TargetFramework") == "net472" and project.findtext(".//OutputType") == "Exe"
    assert all(project.find(".//" + k) is None for k in ("AssemblyName", "TargetName", "TargetExt"))
    assert project.find(".//Compile[@Include='..\\Radio\\Sikradio.cs']") is not None
    assert "private static void Main(string[] args)" in files[1].read_text() and "Application.Run(new Config());" in files[1].read_text()
    assert "namespace SikRadio" in files[2].read_text() and "class Config : Form" in files[2].read_text()
    assert 'AssemblyTitle("3DRRadio")' in files[3].read_text(encoding="utf-8-sig")
    assert 'AssemblyProduct("SikRadio")' in files[3].read_text(encoding="utf-8-sig")
    assert '<Compile Remove="SikRadio\\**"' in files[4].read_text() and '<Compile Update="Radio\\Sikradio.cs"' in files[4].read_text()
    assert '"SikRadio", "SikRadio\\SikRadio.csproj"' in files[5].read_text()
    return {p.relative_to(ROOT).as_posix(): sha(p) for p in files}


def scan(tmp):
    cab = tmp / "product.cab"
    cabfiles = tmp / "cabinet"
    candidates = tmp / "metadata"
    cabfiles.mkdir()
    candidates.mkdir()
    installed_files = read_installer(MSI, cab)
    assert sha(cab) == sha(LOOSE_CAB)
    subprocess.run(["expand.exe", "-F:*", str(cab), str(cabfiles)], check=True, stdout=subprocess.DEVNULL)
    extracted = {p.name: p for p in cabfiles.iterdir()}
    assert extracted.keys() == installed_files.keys()
    seen = defaultdict(list)
    reports = {}

    def one_package(label, entries):
        counts = Counter()
        suffixes = Counter()
        by_name = []
        for path, data in entries:
            counts["members"] += 1
            suffix = Path(path).suffix.lower() or "(none)"
            suffixes[suffix] += 1
            if any(token in Path(path).name.lower() for token in ("sikradio", "3drradio")):
                by_name.append(path)
            if data[:2] == b"MZ":
                counts["mz"] += 1
            if managed(data):
                counts["cli"] += 1
                digest = sha256(data).hexdigest()
                if digest not in seen:
                    (candidates / digest).write_bytes(data)
                seen[digest].append([label, path])
        reports[label] = {"counts": dict(counts), "suffix_counts": dict(sorted(suffixes.items())),
                          "filename_hits": sorted(by_name)}

    for package in [PORTABLE, *SOURCE_ARCHIVES]:
        with ZipFile(package) as z:
            one_package(package.relative_to(ROOT).as_posix(),
                        ((p.filename, z.read(p)) for p in z.infolist() if not p.is_dir()))
    one_package(MSI.name, ((installed_files[name], path.read_bytes()) for name, path in sorted(extracted.items())))
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    helper = tmp / "ReadAssemblies.exe"
    shutil.copyfile(CECIL, tmp / CECIL.name)
    subprocess.run([str(compiler), "/nologo", "/out:" + str(helper), "/r:" + str(CECIL),
                    str(HERE / "ReadAssemblies.cs")], check=True)
    lines = subprocess.check_output([str(helper), str(candidates)], text=True).splitlines()
    identities = []
    for line in lines:
        digest, assembly, entry, types = line.split("\t")
        identities.append({"sha256": digest, "assembly": assembly, "entrypoint": entry,
                           "matching_types": types.split("|") if types else []})
    assert sorted(i["sha256"] for i in identities) == sorted(seen)
    entries = []
    hits = []
    for row in identities:
        if row["entrypoint"]:
            entries.append(row["assembly"] + ": " + row["entrypoint"])
        if row["matching_types"] or row["assembly"].casefold() in {"sikradio", "3drradio"}:
            hits.append({**row, "members": sorted(seen[row["sha256"]])})
    return {"packages": reports, "unique_cli": len(seen), "entrypoints": sorted(entries),
            "type_or_assembly_hits": sorted(hits, key=lambda r:r["sha256"])}


def validate(data):
    assert data["sha256"][PORTABLE.name] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    assert data["sha256"][MSI.name] == "b3ac2f65196629514b2059344da37c1e9ccd3fe85a46c3ff88ba67a55b65e4d5"
    release = data["findings"]
    hit, = release["type_or_assembly_hits"]
    assert hit["assembly"] == "MissionPlanner" and hit["entrypoint"] == "MissionPlanner.Program::Main"
    assert hit["matching_types"] == ["MissionPlanner.Radio.Sikradio"]
    assert sorted(hit["members"]) == sorted([[p.name, "MissionPlanner.exe"] for p in (PORTABLE, MSI)])
    assert not any("SikRadio.Program::Main" in e for e in release["entrypoints"])
    assert not any(p["filename_hits"] for p in release["packages"].values())
    assert release["unique_cli"] == 260
    for package, members in [(PORTABLE, 1317), (MSI, 1319)]:
        result = release["packages"][package.name]
        assert result["counts"] == {"members": members, "mz": 332, "cli": 260}
        assert [result["suffix_counts"][key] for key in [".exe", ".dll", "(none)"]] == [15, 315, 5]
    for path, members in zip(SOURCE_ARCHIVES, [514, 77]):
        assert release["packages"][path.relative_to(ROOT).as_posix()]["counts"] == {"members": members}


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--record", action="store_true")
    mode.add_argument("--replay", action="store_true")
    mode.add_argument("--replay-component", action="store_true", help="Repeat only the released helper experiment.")
    args = cli.parse_args()
    if args.replay_component:
        print(json.dumps(verify_component(replay=True), indent=2))
        raise SystemExit(0)
    inputs = {p.relative_to(ROOT).as_posix(): sha(p) for p in [MSI, PORTABLE, LOOSE_CAB, CECIL, *SOURCE_ARCHIVES]}
    inputs.update(sources())
    if args.record or args.replay:
        with tempfile.TemporaryDirectory() as scratch:
            observations = {"sha256": inputs, "findings": scan(Path(scratch))}
        validate(observations)
        if args.record:
            OUT.write_text(json.dumps(observations, indent=2) + "\n", encoding="utf-8")
        else:
            assert observations == json.loads(OUT.read_bytes())
    else:
        observations = json.loads(OUT.read_bytes())
        assert inputs == observations["sha256"]
        validate(observations)
    print(verify_fields(replay=args.replay))
    verify_component(replay=args.replay)
    print("SiK Radio distribution, embedded field attribution and released register behavior verified.")
