"""Read the stock ZIP's managed methods and the MSI's authoring tables offline."""
import argparse
import ctypes as C
from ctypes import wintypes as W
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ZIP = ROOT / "mission-planner-portable.zip"
MSI = ROOT / "mission-planner-installer.msi"
PACKAGE_AUDIT = ROOT / "copter-offline-driver-package-audit"
TOOLS = ROOT / "copter-offline-swarm-form-display/plain-raised"

TABLES = {
    "Dialog": ("Dialog", "Title"),
    "Control": ("Dialog_", "Control", "Text", "Property"),
    "ControlEvent": ("Dialog_", "Control_", "Event", "Argument"),
    "Feature": ("Feature", "Title", "Description"),
    "InstallUISequence": ("Action", "Condition", "Sequence"),
}


def read_ui_tables():
    dll = C.WinDLL("msi")
    handle = W.UINT
    def api(name, *arguments):
        entry = getattr(dll, name)
        entry.argtypes = arguments
        entry.restype = W.UINT
        return entry
    open_database = api("MsiOpenDatabaseW", W.LPCWSTR, W.LPCWSTR, C.POINTER(handle))
    open_view = api("MsiDatabaseOpenViewW", handle, W.LPCWSTR, C.POINTER(handle))
    execute = api("MsiViewExecute", handle, handle)
    fetch = api("MsiViewFetch", handle, C.POINTER(handle))
    get_text = api("MsiRecordGetStringW", handle, W.UINT, W.LPWSTR, C.POINTER(W.DWORD))
    close = api("MsiCloseHandle", handle)

    def check(status):
        if status:
            raise C.WinError(status)

    def text(record, index):
        size = W.DWORD(0)
        status = get_text(record, index, None, C.byref(size))
        if status not in (0, 234):
            check(status)
        value = C.create_unicode_buffer(size.value + 1)
        size.value = len(value)
        check(get_text(record, index, value, C.byref(size)))
        return value.value

    database = handle()
    check(open_database(str(MSI), None, C.byref(database)))  # MSIDBOPEN_READONLY
    try:
        findings = {}
        for table, columns in TABLES.items():
            query = "SELECT " + ", ".join(f"`{c}`" for c in columns) + f" FROM `{table}`"
            view = handle()
            check(open_view(database, query, C.byref(view)))
            try:
                check(execute(view, 0))
                count = 0
                matches = []
                keys = []
                while True:
                    record = handle()
                    status = fetch(view, C.byref(record))
                    if status == 259:  # ERROR_NO_MORE_ITEMS
                        break
                    check(status)
                    try:
                        row = [text(record, i) for i in range(1, len(columns) + 1)]
                    finally:
                        close(record)
                    count += 1
                    if table in ("Feature", "Dialog"):
                        keys.append(row[0])
                    if any(re.search(r"driver|dpinst|pnputil", value, re.I) for value in row):
                        matches.append(row)
                findings[table] = {"row_count": count, "keyword_rows": sorted(matches)}
                if keys:
                    findings[table]["keys"] = sorted(keys)
            finally:
                close(view)
        return findings
    finally:
        close(database)


def inspect():
    names = ("MissionPlanner.exe", "MissionPlanner.Utilities.dll", "Drivers/DriverCleanup.exe")
    with tempfile.TemporaryDirectory() as work, ZipFile(ZIP) as archive:
        directory = Path(work)
        for name in names:
            (directory / Path(name).name).write_bytes(archive.read(name))
        shutil.copyfile(ROOT / "research-tools/Mono.Cecil.dll", directory / "Mono.Cecil.dll")
        compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
        subprocess.run([compiler, "/nologo", "/r:Mono.Cecil.dll", "/out:inspect.exe",
                        HERE / "InspectDriverEntry.cs"], cwd=directory, check=True)
        return subprocess.check_output([directory / "inspect.exe"], cwd=directory, text=True)


def verify(replay=False):
    retained = json.loads((HERE / "ui-tables.json").read_bytes())
    methods = (HERE / "methods.txt").read_text(encoding="utf-8")
    package = json.loads((PACKAGE_AUDIT / "observations.json").read_bytes())
    for path, key in ((ZIP, "portable_sha256"), (MSI, "msi_sha256")):
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        assert digest.hexdigest() == package["package"][key]
    if replay:
        assert retained == read_ui_tables()
        assert methods == inspect()
    expected = {"Dialog": 22, "Control": 215, "ControlEvent": 129,
                "Feature": 1, "InstallUISequence": 18}
    assert {k: result["row_count"] for k, result in retained.items()} == expected
    assert all(result["keyword_rows"] == [] for result in retained.values())
    assert retained["Feature"]["keys"] == ["Complete"]
    assert "VerifyReadyDlg" in retained["Dialog"]["keys"]
    menu, utilities = methods.split("MissionPlanner.Utilities.dll | ")
    utilities, standalone = utilities.split("DriverCleanup.exe | ")
    assert menu.splitlines()[1:] == [
        "  IL_0000: call System.Void MissionPlanner.Utilities.CleanDrivers::Clean()", "  IL_0005: ret"]
    assert "IL_0031: callvirt System.Boolean System.Diagnostics.Process::Start()" in utilities
    assert "IL_0069: callvirt System.Boolean System.Diagnostics.Process::Start()" in standalone
    assert "MessageBox" not in methods
    assert "Process::Start(" not in utilities.split('ldstr "DPInstx64.exe"')[1]
    msi = package["native"]["msi"]
    actions = {row["Action"]: row["Target"] for row in msi["custom_actions"]}
    assert actions == {"Drivercleanup": "[Drivers]DriverCleanup.exe",
                       "Install_signed_Driver64": "[Drivers]DPInstx64.exe",
                       "Install_signed_Driver86": "[Drivers]DPInstx86.exe"}
    tree = (TOOLS / "windows-back.txt").read_text(encoding="utf-8")
    assert all(f'"{label}"' in tree for label in ("temp", "driver clean", "remove installed drivers"))
    assert hashlib.sha256((TOOLS / "screen-back.png").read_bytes()).hexdigest() == (
        "b8da2379714eae1133be3e772d9db550ef4992eeefd378d26ba7905446294c54")
    return {"msi_ui_table_rows": expected, "driver_keyword_rows": 0,
            "msi_driver_actions": len(actions), "observed_tools_label": True,
            "driver_module_gui_observed": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true")
    parser.add_argument("--replay", action="store_true")
    options = parser.parse_args()
    if options.record:
        (HERE / "methods.txt").write_text(inspect(), encoding="utf-8", newline="\n")
        (HERE / "ui-tables.json").write_text(json.dumps(read_ui_tables(), indent=2) + "\n",
                                            encoding="utf-8", newline="\n")
    print(json.dumps(verify(options.replay), indent=2))
