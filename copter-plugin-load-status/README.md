# Disabled plugin and missing dependency in Mission Planner 1.3.83

The stock Windows loader kept both the disabled and dependency-incomplete fixture out of the active plugin list. Its application log distinguishes the two. Restoring the dependency made the same fixture active. Each case ran in a fresh .NET Framework process. [Captured states and logs](observations.json)

| Selected state | Assembly present in process | Fixture callbacks | Stock loader result |
|---|---|---|---|
| Disabled, dependency absent | No | None | One informational message said the filename was disabled. |
| Enabled, dependency absent | Yes | None | Logged a type-loading exception and a file-not-found exception naming `StatusLabels`. Nothing was queued. |
| Enabled, dependency present | Yes | Init, Loaded | One pending plugin after Load, then one active plugin after PluginInit. |

The local fixture contains a plugin whose lifecycle methods only print their names, plus an ordinary data type that inherits from a class in `StatusLabels.dll`. The plugin type itself has no direct reference to that class. In the incomplete case, the loader's `GetTypes()` call could not enumerate the whole assembly. Initialization stopped before the plugin's own callback. An informational “Plugin Load” entry appeared in both enabled cases. That entry establishes assembly loading only. [Fixture](StatusFixture.cs) · [Dependency](StatusLabel.cs) · [Disabled check](../mission-planner-1.3.83-source/Plugin/PluginLoader.cs#L109) · [Type enumeration](../mission-planner-1.3.83-source/Plugin/PluginLoader.cs#L151) · [Error logging](../mission-planner-1.3.83-source/Plugin/PluginLoader.cs#L192)

The loader's `ErrorInfo` dictionary had zero entries in all three processes, including the one with two application-log errors. The pinned manager's Show Errors handler reads that dictionary. The probe did not open the manager. The separate original GUI capture shows configured disabled filenames and the built-in Grid plugin. [Manager handler](../mission-planner-1.3.83-source/Plugin/PluginUI.cs#L142) · [Original plugin manager](../gui-original-plugin-manager/README.md)

The probe sets the released loader’s disabled-name list in memory, calls `Load` with this fixed DLL, then invokes the private `PluginInit` method and records the resulting lists. It does not scan a directory or test user settings persistence, restart behavior, the loop scheduler, bundled plugins, or script compilation. All application assemblies came from the portable ZIP. The recorded hashes cover the main executable, utility assembly, and logger. The temporary fixture had the same bytes across the three cases. No Copter connection was needed for this application-wide startup behavior. The memory appender was read after the callbacks, so log records are ordered within their own group. [Probe](StatusProbe.cs) · [Earlier lifecycle experiment](../Plugin-Lifecycle-Trace.md)

Run `python -B copter-plugin-load-status/verify.py` to check the retained state and release hashes. Add `--replay` on Windows with the .NET Framework compiler to repeat the three processes. The repeat matched the retained observations. [Verifier](verify.py)
