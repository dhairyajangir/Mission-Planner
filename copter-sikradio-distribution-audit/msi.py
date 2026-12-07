"""Read the File table and the embedded product cabinet without installing the MSI."""
import ctypes as C
from ctypes import wintypes as W
from contextlib import contextmanager


def read_installer(path, cab_path):
    lib = C.WinDLL("msi")
    handle = W.UINT
    out = C.POINTER(handle)

    def fn(name, *types):
        f = getattr(lib, name)
        f.argtypes = types
        f.restype = W.UINT
        return f

    open_db = fn("MsiOpenDatabaseW", W.LPCWSTR, W.LPCWSTR, out)
    open_view = fn("MsiDatabaseOpenViewW", handle, W.LPCWSTR, out)
    execute = fn("MsiViewExecute", handle, handle)
    fetch = fn("MsiViewFetch", handle, out)
    get_field = fn("MsiRecordGetStringW", handle, W.UINT, W.LPWSTR, C.POINTER(W.DWORD))
    read = fn("MsiRecordReadStream", handle, W.UINT, W.LPVOID, C.POINTER(W.DWORD))
    close = fn("MsiCloseHandle", handle)

    def ok(status):
        if status:
            raise C.WinError(status)

    @contextmanager
    def query(database, sql):
        view = handle()
        ok(open_view(database, sql, C.byref(view)))
        try:
            ok(execute(view, 0))
            yield view
        finally:
            close(view)

    def records(view):
        while True:
            row = handle()
            status = fetch(view, C.byref(row))
            if status == 259:
                return
            ok(status)
            try:
                yield row
            finally:
                close(row)

    database = handle()
    ok(open_db(str(path), None, C.byref(database)))
    files = {}
    try:
        with query(database, "SELECT `File`, `FileName` FROM `File`") as view:
            for row in records(view):
                fields = []
                for column in [1, 2]:
                    value = C.create_unicode_buffer(512)
                    size = W.DWORD(len(value))
                    ok(get_field(row, column, value, C.byref(size)))
                    fields.append(value.value)
                files[fields[0]] = fields[1].split("|")[-1]
        with query(database, "SELECT `Data` FROM `_Streams` WHERE `Name`='product.cab'") as view:
            count = 0
            for row in records(view):
                count += 1
                with cab_path.open("wb") as output:
                    buffer = C.create_string_buffer(1024 * 1024)
                    while True:
                        size = W.DWORD(len(buffer))
                        ok(read(row, 1, buffer, C.byref(size)))
                        if not size.value:
                            break
                        output.write(buffer.raw[:size.value])
            assert count == 1
    finally:
        close(database)
    return files
