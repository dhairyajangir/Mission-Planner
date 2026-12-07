# Windows driver package in Mission Planner 1.3.83

Windows SetupAPI read twelve AMD64 model rows from three INFs in the archived portable release. The Windows Installer database reader also returned the packaged conditions for starting driver setup during a fresh installation. Both checks read files offline. The tool opened no devices, performed no installation actions and showed no installer or Mission Planner UI.

## What ships

The [source Drivers directory](../mission-planner-1.3.83-source/Drivers) has 64 files. The portable ZIP has 63 files under `Drivers/`, including 25 INFs and 25 catalogs. All 61 shared paths have identical contents. The ZIP adds `DriverCleanup.exe` and its configuration. The source adds `inf2cat.bat`, `uninstall_drivers.bat` and `yourconf.cnf`. The [recorded observations](observations.json) include SHA-256 for each of the 63 ZIP members and both release packages.

## Model entries and missing inputs

The probe gave SetupAPI a temporary byte-for-byte copy of each selected INF and read the `DeviceList.NTamd64` section named by its manufacturer declaration. Fields below are the returned display name, primary hardware ID and install section. The row count covers the complete AMD64 section in that file.

| INF | Rows | Returned label | Primary hardware ID | Install section |
| --- | ---: | --- | --- | --- |
| CubeOrangePlus.inf | 4 | Cube Orange+ Mavlink | `USB\VID_2DAE&PID_1058&MI_00` | DriverInstall |
| ubloxusb.inf | 7 | u-blox 7 GPS/GNSS Receiver | `USB\VID_1546&PID_01A7` | DriverInstallU5 |
| CubeComp.inf | 1 | Cube Composite Device | `USB\VID_2DAE&PID_1016&REV_0200` | CCGPDriverInstall |

The Cube composite row also carries `USB\VID_2DAE&PID_1026&REV_0200` in its compatible-ID field. The Orange+ row for `REV_0101` returned the literal label `%DESCRIPTIONORANGEMAVPX4%`. This observation concerns the returned text. Device matching and naming on a Windows machine with that hardware remain untested.

For all three files, asking SetupAPI for the nonexistent section `ResearchFixture.NoSuchModelSection` returned a line count of −1. Finding its first line returned false with error `0xe0000102`. Separately, the verifier's exact, case-insensitive lookup of an invented ID across the returned hardware and compatible-ID fields found zero matches. This comparison did not invoke Windows Plug and Play candidate ranking. Catalog signatures, driver loading and interactions with a device remain untested.

## How the stock package starts driver setup

The read-only `CustomAction` and `InstallExecuteSequence` tables in the archived MSI place `CreateShortcuts` at 4500 and `Drivercleanup` at 4503 under `NOT Installed`. At 4504, `Install_signed_Driver64` selects `DPInstx64.exe` when the product is uninstalled and `VersionNT64` is set. The x86 action at 4505 selects `DPInstx86.exe` with the opposite architecture condition. All three driver actions have type 3170 and a source directory of `Drivers`. The [WiX source](../mission-planner-1.3.83-source/wix/Program.cs) declares deferred, non-impersonated execution with ignored return status. These rows describe installer scheduling. The separate “driver clean” button in the [Temp form](../mission-planner-1.3.83-source/Temp.cs) calls the [cleanup routine](../mission-planner-1.3.83-source/ExtLibs/Utilities/CleanDrivers.cs).

## Verification and coverage

Run `python -B copter-offline-driver-package-audit/audit.py` from the archive root to check release hashes, the source/ZIP comparison and the recorded findings. Add `--replay` on Windows to repeat the SetupAPI reads and read-only MSI queries and compare the returned data. The recorded Windows build is in the JSON.

The [coverage rubric](../coverage/README.md) reserves L3 for original-library or simulator execution. This evidence supports retaining `mp-module:Drivers` at L1. The code executed here belongs to Windows. Installer presentation and a working hardware binding remain open.
