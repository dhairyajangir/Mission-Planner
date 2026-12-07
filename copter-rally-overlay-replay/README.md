# Rally points in the Mission Planner map overlay

Mission Planner 1.3.83's map component created one rally marker and one linked border for each of two archived Copter replies. All four objects kept the returned coordinates. The component tagged the two pairs `1` and `2`, corresponding to wire sequences 0 and 1. Both rally markers had altitude 0 and no tooltip text. The decoded mission items still carried their original altitudes. [Recorded component values](observations.json) · [Rally marker construction](../mission-planner-1.3.83-source/ExtLibs/Maps/WPOverlay.cs#L340)

| Wire sequence | Latitude | Longitude | Returned altitude relative to home | Marker tag | Marker altitude |
| --- | ---: | ---: | ---: | --- | ---: |
| 0 | −35.3628568 | 149.1655274 | 20 m | 1 | 0 |
| 1 | −35.3635574 | 149.1649326 | 25 m | 2 | 0 |

The input consists of the two original `MISSION_ITEM_INT` wire frames following the first rally count of two. The offline probe passed the frames through the released packet decoder and its `Locationwp` conversion. It then called `WPOverlay.CreateOverlay` with an empty home, zero radii and a unit altitude multiplier. The marker and border values above were read from fresh objects in that probe. The stock window showing rally points after an operator read remains unverified. [Original telemetry](../sitl-evidence/custom-gcs-fault/fence-rally-bad.tlog) · [Input conversion](../mission-planner-1.3.83-source/ExtLibs/Utilities/locationwp.cs#L94) · [Probe](OverlayReplay.cs) · [Stock PLAN call site](../mission-planner-1.3.83-source/GCSViews/FlightPlanner.cs#L1589)

Run `python -B copter-rally-overlay-replay/verify.py` to compare the retained result against the archived reply fields. On Windows, add `--fresh` to compile the console probe in a temporary directory from the pinned portable release and compare the new result with the retained one. [Verifier](verify.py)
