# Standalone SiK Radio distribution in Mission Planner 1.3.83

The pinned portable ZIP and MSI both contain the embedded radio setup page in `MissionPlanner.exe`. Neither package contains the standalone SiK Radio assembly. A launch of the original standalone application remains open until a version-matched binary with release provenance is available.

## Two applications share one control

The solution lists `SikRadio/SikRadio.csproj` as an SDK-style .NET Framework 4.7.2 executable. The project sets no assembly-name or output-name override, so its expected default output is **SikRadio.exe**. Its assembly title is `3DRRadio` and its product is `SikRadio`. Its entry point, `SikRadio.Program.Main(string[])`, passes a new `SikRadio.Config` form to `Application.Run`. The standalone project links the source file `Radio/Sikradio.cs`. The main Mission Planner project excludes the `SikRadio` project directory while retaining this shared radio control. [Standalone project](../mission-planner-1.3.83-source/SikRadio/SikRadio.csproj) · [Assembly attributes](../mission-planner-1.3.83-source/SikRadio/Properties/AssemblyInfo.cs) · [Standalone entry point](../mission-planner-1.3.83-source/SikRadio/Program.cs) · [Mission Planner project](../mission-planner-1.3.83-source/MissionPlanner.csproj)

## Release payloads checked

| Input | Files | EXEs | DLLs | Extensionless files | MZ headers | Managed PE files |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Portable ZIP | 1,317 | 15 | 315 | 5 | 332 | 260 |
| MSI product cabinet | 1,319 | 15 | 315 | 5 | 332 | 260 |

The verifier reads the MSI File table and extracts its embedded `product.cab` as data. Its SHA-256 matches the loose archived cabinet, and every cabinet member maps to a File table key. Every file in both packages was checked for a managed PE header, regardless of extension. Mono.Cecil read the identities, entry points and selected type definitions from all 260 distinct managed payloads across both release packages.

The only matching assembly was `MissionPlanner.exe` (SHA-256 `a49e30e2cd635836cd737f112f419da2d3c46c59716ee08122e2986013b79f2a`). In both distributions the executable defines `MissionPlanner.Radio.Sikradio` and starts at `MissionPlanner.Program::Main`. No managed payload defined `SikRadio.Program` or `SikRadio.Config`, and none had the assembly name `SikRadio` or `3DRRadio`. The source tree's `Lib.zip` and Android USB serial source ZIP contained 514 and 77 files respectively, with zero managed PE files. No alternate standalone build was found in those two archives. [Package hashes and metadata results](observations.json)

## GUI evidence and scope

The existing original Mission Planner capture shows **SETUP → Optional Hardware → Sik Radio** with Local and Remote panels. It covers the embedded page. This audit read packaged files only. It did not build the standalone program, launch a GUI or open a radio connection. The distribution finding applies to the supplied packages and the two named source archives. Separate releases, third-party builds and opaque resources inside individual assembly manifests were outside this search. [Embedded GUI capture](../gui-original-copter-sik-radio/README.md)

From the archive root, run `python -B copter-sikradio-distribution-audit/verify.py` to verify pinned hashes, project declarations and recorded findings. On Windows, `--replay` repeats the read-only MSI queries, cabinet expansion and metadata checks in a temporary directory. It uses the archive's Mono.Cecil and the Windows .NET Framework C# compiler to build the small metadata reader. Release assemblies are read as data.
