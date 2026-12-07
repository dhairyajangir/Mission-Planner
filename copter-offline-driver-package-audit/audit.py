"""Read the archived INF files through SetupAPI and query the MSI database read-only."""
import argparse
from collections import Counter
from contextlib import ExitStack
import ctypes as C
from ctypes import wintypes as W
import hashlib
import json
import platform
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PORTABLE = ROOT / "mission-planner-portable.zip"
MSI = ROOT / "mission-planner-installer.msi"
SOURCES = ROOT / "mission-planner-1.3.83-source/Drivers"
SAMPLES = {
    "CubeOrangePlus.inf": r"USB\VID_2DAE&PID_1058&MI_00",
    "ubloxusb.inf": r"USB\VID_1546&PID_01A7",
    "CubeComp.inf": r"USB\VID_2DAE&PID_1016&REV_0200",
}


def sha(path):
    with path.open("rb") as source:
        h = hashlib.sha256()
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            h.update(chunk)
        return h.hexdigest()


def inventory():
    local = {p.relative_to(SOURCES).as_posix().lower(): p for p in SOURCES.rglob("*") if p.is_file()}
    with ZipFile(PORTABLE) as archive:
        members = {name.split("/", 1)[1].lower(): name for name in archive.namelist()
                   if name.lower().startswith("drivers/") and not name.endswith("/")}
        hashes = {name: hashlib.sha256(archive.read(member)).hexdigest() for name, member in members.items()}
    return {
        "source_file_count": len(local), "zip_file_count": len(members),
        "identical_common_files": sum(sha(local[name]) == hashes[name] for name in local.keys() & hashes.keys()),
        "source_only": sorted(local.keys() - hashes.keys()), "zip_only": sorted(hashes.keys() - local.keys()),
        "zip_suffix_counts": dict(Counter(Path(name).suffix for name in hashes)),
        "zip_member_sha256": hashes, "portable_sha256": sha(PORTABLE), "msi_sha256": sha(MSI),
    }


class InfContext(C.Structure):
    _fields_ = [("Inf", C.c_void_p), ("CurrentInf", C.c_void_p),
                ("Section", C.c_uint), ("Line", C.c_uint)]


def api(dll, name, result, *parameters):
    function = getattr(dll, name)
    function.restype = result
    function.argtypes = parameters
    return function


def inf_records(path, hardware_id):
    setup = C.WinDLL("setupapi", use_last_error=True)
    context_ptr = C.POINTER(InfContext)
    open_inf = api(setup, "SetupOpenInfFileW", W.HANDLE, W.LPCWSTR, W.LPCWSTR, W.DWORD, C.POINTER(W.UINT))
    close_inf = api(setup, "SetupCloseInfFile", None, W.HANDLE)
    first = api(setup, "SetupFindFirstLineW", W.BOOL, W.HANDLE, W.LPCWSTR, W.LPCWSTR, context_ptr)
    next_line = api(setup, "SetupFindNextLine", W.BOOL, context_ptr, context_ptr)
    count = api(setup, "SetupGetFieldCount", W.DWORD, context_ptr)
    line_count = api(setup, "SetupGetLineCountW", W.LONG, W.HANDLE, W.LPCWSTR)
    get = api(setup, "SetupGetStringFieldW", W.BOOL, context_ptr, W.DWORD, W.LPWSTR, W.DWORD, C.POINTER(W.DWORD))
    error_line = W.UINT()
    handle = open_inf(str(path), None, 2, C.byref(error_line))  # INF_STYLE_WIN4
    if handle == C.c_void_p(-1).value:
        raise C.WinError(C.get_last_error())
    try:
        def field(ctx, index):
            value = C.create_unicode_buffer(2048)
            if not get(C.byref(ctx), index, value, len(value), None):
                raise C.WinError(C.get_last_error())
            return value.value

        def rows(section):
            ctx = InfContext()
            if not first(handle, section, None, C.byref(ctx)):
                raise C.WinError(C.get_last_error())
            output = []
            while True:
                output.append([field(ctx, i) for i in range(count(C.byref(ctx)) + 1)])
                successor = InfContext()
                if not next_line(C.byref(ctx), C.byref(successor)):
                    break
                ctx = successor
            assert len(output) == line_count(handle, section)
            return output

        manufacturer, = rows("Manufacturer")
        assert "ntamd64" in [x.lower() for x in manufacturer[2:]]
        section = manufacturer[1] + ".NTamd64"
        models = rows(section)
        version = dict((r[0], r[1:]) for r in rows("Version"))
        found = [r for r in models if len(r) >= 3 and r[2].casefold() == hardware_id.casefold()]
        assert len(found) == 1
        sentinel = r"RESEARCH_FIXTURE\NO_SUCH_IDENTIFIER"
        assert not any(sentinel.casefold() == v.casefold() for row in models for v in row[2:])
        missing = "ResearchFixture.NoSuchModelSection"
        C.set_last_error(0)
        missing_count = line_count(handle, missing)
        ctx = InfContext()
        C.set_last_error(0)
        missing_first = bool(first(handle, missing, None, C.byref(ctx)))
        missing_first_error = C.get_last_error()
        assert missing_count == -1 and not missing_first and missing_first_error
        return {"version": version, "manufacturer": manufacturer, "model_section": section,
                "model_rows": models, "requested_primary_id": hardware_id, "matching_row": found[0],
                "missing_id": sentinel, "missing_id_matches": 0, "missing_section": missing,
                "missing_section_count": missing_count, "missing_section_first_line": missing_first,
                "missing_section_first_line_error_hex": f"0x{missing_first_error & 0xffffffff:08x}"}
    finally:
        close_inf(handle)


def msi_driver_actions():
    dll = C.WinDLL("msi")
    out_handle = C.POINTER(W.UINT)
    open_db = api(dll, "MsiOpenDatabaseW", W.UINT, W.LPCWSTR, W.LPCWSTR, out_handle)
    open_view = api(dll, "MsiDatabaseOpenViewW", W.UINT, W.UINT, W.LPCWSTR, out_handle)
    execute = api(dll, "MsiViewExecute", W.UINT, W.UINT, W.UINT)
    fetch = api(dll, "MsiViewFetch", W.UINT, W.UINT, out_handle)
    get_field = api(dll, "MsiRecordGetStringW", W.UINT, W.UINT, W.UINT, W.LPWSTR, C.POINTER(W.DWORD))
    close = api(dll, "MsiCloseHandle", W.UINT, W.UINT)
    def ok(status):
        if status:
            raise C.WinError(status)

    def read_table(database, table, columns):
        query = "SELECT " + ", ".join("`" + c + "`" for c in columns) + " FROM `" + table + "`"
        view = W.UINT()
        ok(open_view(database, query, C.byref(view)))
        with ExitStack() as handles:
            handles.callback(close, view)
            ok(execute(view, 0))  # execute the SELECT view only
            rows = []
            while True:
                record = W.UINT()
                status = fetch(view, C.byref(record))
                if status == 259:  # ERROR_NO_MORE_ITEMS
                    break
                ok(status)
                try:
                    item = {}
                    for i, col in enumerate(columns, 1):
                        value = C.create_unicode_buffer(4096)
                        size = W.DWORD(len(value))
                        ok(get_field(record, i, value, C.byref(size)))
                        item[col] = value.value
                    if item[columns[0]] in {"Install_signed_Driver86", "Install_signed_Driver64", "Drivercleanup", "CreateShortcuts"}:
                        rows.append(item)
                finally:
                    close(record)
            return sorted(rows, key=lambda r:r[columns[0]])

    database = W.UINT()
    ok(open_db(str(MSI), None, C.byref(database)))  # MSIDBOPEN_READONLY
    try:
        return {"custom_actions": read_table(database, "CustomAction", ["Action", "Type", "Source", "Target"]),
                "execute_sequence": read_table(database, "InstallExecuteSequence", ["Action", "Condition", "Sequence"])}
    finally:
        close(database)


def native():
    if sys.platform != "win32":
        raise SystemExit("Native replay requires Windows SetupAPI and Windows Installer.")
    results = {}
    with ZipFile(PORTABLE) as archive, tempfile.TemporaryDirectory() as tmp:
        for name, hardware_id in SAMPLES.items():
            extracted = Path(tmp) / name
            extracted.write_bytes(archive.read("Drivers/" + name))
            results[name] = inf_records(extracted, hardware_id)
    return {"inf": results, "msi": msi_driver_actions()}


def verify(report):
    package = report["package"]
    assert package["portable_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
    assert package["msi_sha256"] == "b3ac2f65196629514b2059344da37c1e9ccd3fe85a46c3ff88ba67a55b65e4d5"
    assert package["source_only"] == ["inf2cat.bat", "uninstall_drivers.bat", "yourconf.cnf"]
    assert package["zip_only"] == ["drivercleanup.exe", "drivercleanup.exe.config"]
    expected = {
        "CubeOrangePlus.inf": (4, "Cube Orange+ Mavlink", "DriverInstall"),
        "ubloxusb.inf": (7, "u-blox 7 GPS/GNSS Receiver", "DriverInstallU5"),
        "CubeComp.inf": (1, "Cube Composite Device", "CCGPDriverInstall"),
    }
    findings = report["native"]["inf"]
    assert set(findings) == set(expected)
    for sample, (size, label, install_section) in expected.items():
        result = findings[sample]
        assert result["model_section"].lower() == "devicelist.ntamd64"
        rows = result["model_rows"]
        assert len(rows) == size
        selected = [row for row in rows if row[2] == SAMPLES[sample]]
        assert selected == [result["matching_row"]]
        assert result["matching_row"][:3] == [label, install_section, result["requested_primary_id"]]
        assert result["missing_id"] == r"RESEARCH_FIXTURE\NO_SUCH_IDENTIFIER"
        matches = sum(v.casefold() == result["missing_id"].casefold() for row in rows for v in row[2:])
        assert matches == result["missing_id_matches"] == 0
        assert result["missing_section"] == "ResearchFixture.NoSuchModelSection"
        assert result["missing_section_count"] == -1 and result["missing_section_first_line"] is False
        assert result["missing_section_first_line_error_hex"] == "0xe0000102"
    assert findings["CubeComp.inf"]["matching_row"][3:] == [r"USB\VID_2DAE&PID_1026&REV_0200"]
    assert ["%DESCRIPTIONORANGEMAVPX4%", "DriverInstall", r"USB\VID_2DAE&PID_1058&REV_0101"] in findings["CubeOrangePlus.inf"]["model_rows"]
    msi = report["native"]["msi"]
    actions = {r["Action"]: (r["Type"], r["Source"], r["Target"]) for r in msi["custom_actions"]}
    targets = {"Drivercleanup": "DriverCleanup.exe", "Install_signed_Driver64": "DPInstx64.exe",
               "Install_signed_Driver86": "DPInstx86.exe"}
    assert actions == {key: ("3170", "Drivers", "[Drivers]" + value) for key, value in targets.items()}
    sequence = {r["Action"]: (int(r["Sequence"]), " ".join(r["Condition"].split())) for r in msi["execute_sequence"]}
    assert sequence == {"CreateShortcuts": (4500, ""), "Drivercleanup": (4503, "NOT Installed"),
                        "Install_signed_Driver64": (4504, "NOT Installed AND VersionNT64"),
                        "Install_signed_Driver86": (4505, "NOT Installed AND NOT VersionNT64")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--record", action="store_true")
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    facts = inventory()
    assert (facts["source_file_count"], facts["zip_file_count"], facts["identical_common_files"]) == (64, 63, 61)
    file = HERE / "observations.json"
    if args.record:
        report = {"package": facts, "native": native(), "host": platform.platform()}
        verify(report)
        file.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    else:
        report = json.loads(file.read_bytes())
        assert facts == report["package"]
        verify(report)
        if args.replay:
            assert native() == report["native"]
    print("Package hashes and inventory verified." + (" Native parser and MSI table queries completed." if args.replay or args.record else ""))
