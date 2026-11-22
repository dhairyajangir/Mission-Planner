"""Verify the stock updater's console identity, no-candidate run and sampled X display."""
from datetime import datetime
from hashlib import sha256
import argparse
import json
from pathlib import Path
import re
import runpy
import struct
import zipfile

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def text(name):
    return (HERE / name).read_text(encoding="utf8")


def timestamp(value):
    return datetime.strptime(value[:26], "%Y-%m-%dT%H:%M:%S.%f")


def inspect_pe(data):
    """Read PE32 fields directly from the pinned in-memory ZIP member."""
    def u16(offset):
        return struct.unpack_from("<H", data, offset)[0]

    def u32(offset):
        return struct.unpack_from("<I", data, offset)[0]

    pe = u32(60)
    assert data[:2] == b"MZ" and data[pe:pe + 4] == b"PE\0\0"
    optional = pe + 24
    assert u16(optional) == 0x10b and u32(optional + 92) >= 15
    sections = optional + u16(pe + 20)

    def file_offset(rva):
        for section in range(sections, sections + 40 * u16(pe + 6), 40):
            delta = rva - u32(section + 12)
            if 0 <= delta < u32(section + 16):
                return u32(section + 20) + delta
        raise ValueError(f"No file bytes for RVA {rva:#x}")

    def directory(index):
        return file_offset(u32(optional + 96 + index * 8))

    def name(rva):
        start = file_offset(rva)
        return data[start:data.index(b"\0", start)].decode("ascii")

    imports = []
    desc = directory(1)
    while data[desc:desc + 20] != bytes(20):
        symbols = []
        thunk = file_offset(u32(desc) or u32(desc + 16))
        while u32(thunk):
            target = u32(thunk)
            assert not target & 0x80000000, "Expected named CLR bootstrap import"
            symbols.append(name(target + 2))
            thunk += 4
        imports.append((name(u32(desc + 12)), symbols))
        desc += 20
    resources = directory(2)
    assert u16(resources + 12) == 0, "Expected numeric resource types"
    types = [u32(resources + 16 + 8 * i) for i in range(u16(resources + 14))]
    clr = directory(14)
    return dict(pe_subsystem=u16(optional + 68), native_imports=imports, resource_types=types,
                clr_flags=u32(clr + 16), clr_entry_token=f"0x{u32(clr + 20):08x}")


def host_il():
    reader = runpy.run_path(str(ROOT / "gui-original-copter-osd/read_registration.py"))["inspect"]
    reader.__globals__["HERE"] = HERE
    return reader()


def verify(replay_il=False):
    with zipfile.ZipFile(ROOT / "mission-planner-portable.zip") as bundle:
        members = {name: bundle.read(name) for name in ("Updater.exe", "Updater.exe.config")}
        assert {n for n in bundle.namelist() if "updater" in n.lower()} == set(members)
        host_hash = sha256(bundle.read("MissionPlanner.exe")).hexdigest()
    expected = "".join(f"{sha256(raw).hexdigest()}  {name}\n" for name, raw in members.items())
    assert text("before.sha256") == text("after.sha256") == expected
    assert text("before.files") == text("after.files") == "Updater.exe\nUpdater.exe.config\n"
    executable = members["Updater.exe"]
    source_copy = ROOT / "mission-planner-1.3.83-source/Updater/bin/Release/Updater.exe"
    assert source_copy.read_bytes() == executable, "Updater in the source tree differs from the portable helper"
    assert sha256(executable).hexdigest() == "191cb00b3d3aeada878089cbe05d188f6785ffef6b384f2a686a6e788f0e9056"
    pe = inspect_pe(executable)
    assert pe == dict(pe_subsystem=3, native_imports=[("mscoree.dll", ["_CorExeMain"])],
                      resource_types=[16, 24], clr_flags=1, clr_entry_token="0x06000001")
    il = text("stock.il")
    assert ".subsystem 0x0003" in il and "WINDOWS_CUI" in il
    assert set(re.findall(r"^\.assembly extern (\S+)", il, re.M)) == {"mscorlib", "System"}
    assert re.search(r"static void\s+Main\(\) cil managed\s*\{\s*\.entrypoint", il)
    assert "System.Console::ReadKey()" in il and "System.Diagnostics.Process::Start()" in il
    assert "System.Windows.Forms" not in il
    host = text("host-update-il.txt")
    assert host.splitlines()[0] == "SHA256 " + host_hash
    assert host_hash == "a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a"
    dialog, launch = host.split("System.Void MissionPlanner.Utilities.Update::updateCheckMain(")
    assert "MissionPlanner.Utilities.Update::DoUpdate()" in dialog
    assert "ProgressReporterDialogue::.ctor()" not in launch
    assert "ProgressReporterDialogue::.ctor()" in dialog and "::RunBackgroundOperationAsync()" in dialog
    assert 'ldstr "Check for Updates"' in dialog
    assert launch.index('ldstr "Updater.exe"') < launch.index('ldstr "Starting Updater"') < launch.index("System.Diagnostics.Process::Start()")
    if replay_il:
        assert host_il() == host
    assert text("updater-exit.txt").strip() == "0"
    assert text("stdout.txt").splitlines()[1:] == ["dir: /opt/mp", 'Start mono with  "/opt/mp/MissionPlanner.exe"']
    assert text("stderr.txt").strip() == "Cannot open assembly '/opt/mp/MissionPlanner.exe': No such file or directory."
    assert re.findall(r"^\s*(\w+):\s+\d+", text("observation.log"), re.M) == ["lo"]
    assert '"Updater audit display control": ("xmessage" "Xmessage")' in text("control-tree.txt")
    assert "0 children." in text("before-tree.txt") and "0 children." in text("after-tree.txt")
    samples = re.split(r"(?m)^SAMPLE (\d+) (\S+)$", text("sampled-trees.txt"))[1:]
    stamps = []
    for expected_index, (index, recorded_at, tree) in enumerate(zip(samples[::3], samples[1::3], samples[2::3])):
        assert int(index) == expected_index and tree.count("0 children.") == 1
        stamps.append(timestamp(recorded_at))
    first, last = (timestamp(text(f).strip()) for f in ("start.txt", "end.txt"))
    assert len(stamps) >= 20 and first <= stamps[0] < stamps[-1] <= last and stamps == sorted(set(stamps))
    assert (stamps[-1]-stamps[0]).total_seconds() >= 5
    with Image.open(HERE / "control.png") as reference, Image.open(HERE / "updater-active.png") as during:
        assert reference.size == during.size == (700, 300)
        assert len(reference.convert("RGB").getcolors(700*300)) > 1
        assert during.convert("RGB").getcolors(700*300) == [(700*300, (0, 0, 0))]
    return dict(**pe, managed_entry="Main()", fixture_files=len(members),
                helper_exit=0, elapsed_seconds=round((last-first).total_seconds(), 3),
                sampled_trees=len(stamps), updater_windows_seen=0, visible_positive_control=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay-il", action="store_true", help="repeat the static host IL read on Windows")
    print(json.dumps(verify(parser.parse_args().replay_il), indent=2))
