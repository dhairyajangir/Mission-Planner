"""Verify the stock updater's console identity, no-candidate run and sampled X display."""
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
import zipfile

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def text(name):
    return (HERE / name).read_text(encoding="utf8")


def timestamp(value):
    return datetime.strptime(value[:26], "%Y-%m-%dT%H:%M:%S.%f")


def verify():
    with zipfile.ZipFile(ROOT / "mission-planner-portable.zip") as bundle:
        members = {name: bundle.read(name) for name in ("Updater.exe", "Updater.exe.config")}
    expected = "".join(f"{sha256(raw).hexdigest()}  {name}\n" for name, raw in members.items())
    assert text("before.sha256") == text("after.sha256") == expected
    assert text("before.files") == text("after.files") == "Updater.exe\nUpdater.exe.config\n"
    executable = members["Updater.exe"]
    assert sha256(executable).hexdigest() == "191cb00b3d3aeada878089cbe05d188f6785ffef6b384f2a686a6e788f0e9056"
    pe = struct.unpack_from("<I", executable, 60)[0]
    assert executable[pe:pe+4] == b"PE\0\0"
    subsystem = struct.unpack_from("<H", executable, pe+24+68)[0]
    assert subsystem == 3
    il = text("stock.il")
    assert ".subsystem 0x0003" in il and "WINDOWS_CUI" in il
    assert set(re.findall(r"^\.assembly extern (\S+)", il, re.M)) == {"mscorlib", "System"}
    assert re.search(r"static void\s+Main\(\) cil managed\s*\{\s*\.entrypoint", il)
    assert "System.Console::ReadKey()" in il and "System.Diagnostics.Process::Start()" in il
    assert "System.Windows.Forms" not in il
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
    return dict(pe_subsystem=subsystem, managed_entry="Main()", fixture_files=len(members),
                helper_exit=0, elapsed_seconds=round((last-first).total_seconds(), 3),
                sampled_trees=len(stamps), updater_windows_seen=0, visible_positive_control=True)


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
