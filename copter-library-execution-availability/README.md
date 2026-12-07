# Availability of Copter defaults in AP_ROMFS

The pinned `AP_ROMFS` reader returned all 1,957 bytes of the archived `default_params/copter.parm` from a compressed embedded table. Omitting that member from a second table made `find_size` return false and `find_decompress` return a null pointer for the same pathname. Each call left its caller-supplied size at the initial value of 123456. Both builds still returned an unrelated 14-byte file exactly.

| Host component run | Copter defaults | Independent member |
| --- | --- | --- |
| Target present | Size 1,957 and exact byte match | Exact byte match |
| Target omitted | Size lookup failed and read returned null | Exact byte match |
| Original present build run again | Size 1,957 and exact byte match | Already checked in first run |

The earlier Copter debugger transcript includes `Loaded defaults from @ROMFS/default_params/copter.parm` at lines 16, 22 and 26. The library was one of 14 in that execution trace. Its filesystem backend passes the member name to `AP_ROMFS::find_decompress`. The simulator transcript observes an ordinary startup and records neither a missing file nor a breakpoint in the decompressor. The host comparison covers the library response only. It does not establish how Copter would start after a defaults-file failure. [Original Copter transcript](../sitl-evidence/aerial-gdb-hits/copter-gdb.txt#L16) · [Library trace](../ArduPilot-Aerial-Library-Execution-Trace.md) · [Filesystem caller](../ardupilot-source/ardupilot-master/libraries/AP_Filesystem/AP_Filesystem_ROMFS.cpp#L47)

The test compiled the original ROMFS, inflater and CRC sources at `72b238201f5ea3b556e3809b2ec704fcf701474a` with LLVM-MinGW Clang 22.1.8 on Windows x86-64. The stock embed tool generated the compressed tables. The host provides the board macros and zero-filled allocation used by this component. The target lookup, decompression, CRC check and size returns all run in the archived code. The full parameter file is compared byte for byte without applying any settings. [Build tool](../ardupilot-source/ardupilot-master/Tools/ardupilotwaf/embed.py) · [ROMFS reader](../ardupilot-source/ardupilot-master/libraries/AP_ROMFS/AP_ROMFS.cpp#L53)

Run `python -B copter-library-execution-availability/verify.py` from the repository root. The [verifier](verify.py) checks the source pin and file hashes, builds both tables in a temporary directory, and checks the results in the table above. Set `CXX` to select another compatible C++11 compiler.
