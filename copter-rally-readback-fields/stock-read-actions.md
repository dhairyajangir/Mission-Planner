# What the two stock PLAN read actions do

With Rally selected, the **Read** button gets the selected mission type from the form. On the ordinary mission-protocol path it downloads that list and passes the result to `WPtoScreen`. That method invokes the grid update on the UI thread, enables Read again and calls `writeKML` to update the map. This is the path that can connect a completed rally download to populated PLAN rows in a capture. [Read worker](../mission-planner-1.3.83-source/GCSViews/FlightPlanner.cs#L3988) · [Grid and map update](../mission-planner-1.3.83-source/GCSViews/FlightPlanner.cs#L1354)

The map menu has a separate **Rally Points → Download** action. In the 1.3.83 executable its handler masks the capability word with 32768, then compares the result with zero using unsigned less-than. Neither possible masked value takes that branch. On a closed stream the handler requests the “Please connect” message. On an open stream it requests mission type 2, waits for the list and discards the returned value. It makes no direct call to update the grid. The older per-point marker loop in the source lies behind the unreachable branch. The compiled instructions establish only the work done directly by this handler. [Menu handler](../mission-planner-1.3.83-source/GCSViews/FlightPlanner.cs#L920) · [Release metadata check](inspect-stock-read-paths.ps1)

The retained stock PLAN downloads requested type 0. A stock capture attributing a type-2 request to a specific control and showing the returned rally rows remains missing. [Readback evidence](README.md)

To repeat the assembly check from the repository root, use `pwsh -NoProfile -File copter-rally-readback-fields/inspect-stock-read-paths.ps1`. The inspection reads release metadata without opening a vehicle link.
