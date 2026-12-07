# One-point GeoPackage import in the released Windows components

The Mission Planner 1.3.83 vector reader opened a temporary, one-feature GeoPackage on both 64-bit and 32-bit .NET Framework. Both processes identified the driver as GPKG. Each emitted one `NewPoint` with the fixture's fictional coordinates and zero line or polygon events. The file hash was unchanged after both reads. [Recorded results and loaded DLL hashes](observations.json)

| Component observation | x64 | x86 |
|---|---|---|
| Absent pathname, `GDAL.OGR.Open` | Returned null | Returned null |
| GeoPackage, `Open` then `Process` | Point (12.5, −7.25, 0) | Point (12.5, −7.25, 0) |
| Normal `OSGeo.OGR.Ogr.CreateGeometryFromGML` call | POINT (7.25, −3.5, 0) | POINT (7.25, −3.5, 0) |

The GML row addresses the specific export-name question in the managed-reference study. Windows successfully bound the released managed call and returned the expected geometry on each architecture. The earlier export inventory found `CSharp_CreateGeometryFromGML` in the x64 wrapper and `_CSharp_CreateGeometryFromGML@4` in x86. The observed result concerns this call and these two release binaries. [Original export comparison](../Mission-Planner-Managed-References.md#L48)

**Startup mattered.** Mission Planner constructs `GDAL.GDAL` during startup. Its static constructor selects the matching native library directory. The probe constructed that stock type before importing the existing file. In two separate processes that omitted the initializer, the absent-file check still returned null, but opening the valid file stopped with `Unable to load DLL 'gdal_wrap'`. These processes used the same temporary release layout. [Application startup](../mission-planner-1.3.83-source/Program.cs#L377) · [Native-directory selection](../mission-planner-1.3.83-source/ExtLibs/GDAL/GDAL.cs#L28) · [Reader’s absent-file check](../mission-planner-1.3.83-source/ExtLibs/GDAL/Ogr.cs#L22)

In the stock PLAN overlay import handler, the GeoPackage option calls `OGR.Open`, subscribes to `NewPoint`, constructs a marker and adds it to the map overlays, then calls `Process`. The probe called the released reader and observed its event. It did not launch Mission Planner, select a file in the app or observe a map marker. The null result belongs to the component’s absent-file check. [PLAN handler](../mission-planner-1.3.83-source/GCSViews/FlightPlanner.cs#L4162) · [Original point dispatch](../mission-planner-1.3.83-source/ExtLibs/GDAL/Ogr.cs#L94)

### Coordinates in the stock PLAN point callback

The reader returned X = 12.5 and Y = -7.25 from the WGS84 fixture. The original PLAN callback created a marker at **latitude 12.5, longitude -7.25**. An empty PLAN overlay and an empty DATA overlay each gained one entry pointing to the same marker. This probe supplied an uninitialized PLAN form with fresh in-memory overlays and subscribed its released callback to the reader. It measured stored marker coordinates. A subsequent [stock PLAN display comparison](../copter-stock-vector-overlay/README.md) located the pin on the map. [Callback probe](PointCallback.cs) · [Observed coordinates and counts](point-callback.json)

The binary explains the order. Method token `0x06000c54` converted the GDAL point to an array and called the `PointLatLngAlt(double[])` constructor. With the same array, the constructor returned latitude 12.5 and longitude -7.25. The separate implicit array conversion returned latitude -7.25 and longitude 12.5. The compiled callback used the constructor. Both conversions were exercised in the same .NET Framework process. [Constructor and implicit conversion](../mission-planner-1.3.83-source/ExtLibs/Utilities/PointLatLngAlt.cs#L74) · [Released call index](../mission-planner-binary-evidence/rea-main-index.sqlite)

Run `python -B copter-offline-vector-import/point_callback.py` to verify the stored results and six release call sites. Add `--replay` on Windows to repeat the original callback with the synthetic GeoPackage.

On Windows, run `python -B copter-offline-vector-import/verify.py` from the repository root. The verifier checks the pinned portable ZIP against SHA-256 `ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9`, extracts release libraries to a temporary directory, and creates the sample with Python's standard SQLite library. It builds the same probe for both architectures, reads the actual CLR assembly paths and native process module paths, and verifies the recorded binaries against the portable inventory. In both processes the loaded OGR and GDAL wrappers, GDAL core and SQLite came from the corresponding release architecture directory. [Probe](VectorProbe.cs) · [Verifier](verify.py) · [Portable inventory](../mission-planner-binary-evidence/portable-binary-inventory.json)

The release IL index independently identifies the PLAN import handler as method `0x06000be8`. Its five `GDAL.OGR` calls are `Open` at IL offset 159, the point, line and polygon event subscriptions at 178, 196 and 214, and `Process` at 220. These are decimal offsets in the compiled handler. [Release IL index, methods and calls tables](../mission-planner-binary-evidence/rea-main-index.sqlite)

For a cross-platform archive check, run `python -B copter-offline-vector-import/verify.py --retained`. It checks both sets of recorded results, all nine module paths per architecture, the inventory and the bytes of the 14 distinct DLLs in the portable release tree. It also queries the five PLAN call sites. The output states whether the ZIP digest was verified, an LFS pointer was present, or the ZIP was absent. This mode reads files without executing the Windows probe.
