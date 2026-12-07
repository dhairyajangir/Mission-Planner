# AP_JSON settings file availability

The pinned `AP_JSON::load_json(const char *)` returned an object containing `theme=blue` when a settings file was present. With the same path missing, the loader printed `No such json file settings.json` and returned `nullptr`. Renaming the original file back restored the same value on the next call in the same process. The loader supplies no default object on that branch. [File loader](../ardupilot-source/ardupilot-master/libraries/AP_JSON/AP_JSON.cpp#L47)

| Local host input | Returned value | Loader diagnostic |
| --- | --- | --- |
| Local `settings.json` contains `{"theme":"blue"}` | Object containing the string `blue` | None |
| File renamed out of the way | Null pointer | `No such json file settings.json` |
| Original file restored at the same path | Object containing the string `blue` | None |

The separate archived Copter sweep recorded one hit on breakpoint 6, `AP_JSON::load_json(char const*)`, and one on breakpoint 7, `AP_JSON::parse(...)`. The debugger captured function entry counts. It did not record the filename, returned value, or response to a missing file. Those results above come from the host test. [Original GDB output, lines 69–74](../sitl-evidence/aerial-gdb-library-sweep-all-functions/copter-gdb.txt#L69) · [Archived hit table](../sitl-evidence/aerial-gdb-library-sweep-all-functions/copter-hits.csv)

The host test compiled the archive's unchanged `AP_JSON.cpp` and `AP_JSON.h` from source snapshot `72b238201f5ea3b556e3809b2ec704fcf701474a` with LLVM-MinGW Clang 22.1.8 for Windows x86-64. A small adapter delegates filesystem operations to the host C runtime. The build uses the archive's zero-filled nonthrowing allocation bodies and a math compatibility header. It exercises the parser and its direct return value. Downstream vehicle settings, hardware storage and the firmware build identity of the older debugger run are outside this comparison. [Archive provenance](../ardupilot-source/archive-provenance.json) · [Original allocation routines](../ardupilot-source/ardupilot-master/libraries/AP_Common/c++.cpp#L40)

Run `python -B copter-json-file-availability/verify.py` from the repository root. The [verifier](verify.py) checks the original parser hashes, the historical breakpoint transcript and CSV, all four lines of host output, and the bytes of the restored file. It creates its executable and fixture in a temporary directory. Set `CXX` to select a compatible C++11 compiler.
