# Original simulator selection page

Clicking **SIMULATION** in the disconnected Mission Planner 1.3.83 main window opened the embedded firmware selector. It offered **Plane**, **Rover**, **Multirotor** and **Helicopter**. The displayed defaults were **Latest (Dev)**, **Heading 0**, **Sim Speed 1**, blank **Model** and **Extra command line** fields, and an unchecked **Wipe** box. A green home marker appeared over map tiles reporting a hostname error. The vehicle tiles and advanced controls received no input. [Selector](settled.png) · [Control tree](controls.txt) · [Recorded action](observation.log)

The application logged `Open MissionPlanner.GCSViews.SITL Simulation`. The pinned `MainV2.cs` constructs that control at line 856, registers it as the Simulation screen at line 3165 and opens it from the toolbar handler at line 1338. `GCSViews/SITL.cs` declares the embedded control; its constructor lists Latest (Dev), Beta, Stable and Skip Download. Only the default channel was displayed in this run. These observations support original GUI evidence for **mp-module:SITL**. [Application trace](release-excerpt.log)

The guest had only loopback. Its profile contained no SITL payload files before or after the observation. Both process snapshots contained the bubblewrap supervisor, Xvfb, the capture shell and a process whose recorded name was `Base Thread`. No simulator was launched or downloaded. During ordinary application startup, before the toolbar click, the release logged a request for SITL parameter metadata; the map also reported unavailable imagery. [Before processes](before-processes.txt) · [After processes](after-processes.txt) · [Before cache](before-cache.txt) · [After cache](after-cache.txt)

## Capture and replay

The final capture used Mono 6.8.0.105 and Xvfb's private framebuffer. All 1,317 archived release files matched after exit. The fresh guest profile included DisabledPlugins and an empty AutoConnect list. The inherited startup message mentions only DisabledPlugins; the saved XML contains both settings. [Archive comparison](archive-comparison.json) · [Profile](initial-user-config.xml)

An earlier run reached the same screen but the X11 screenshot request failed with BadMatch. A subsequent guest did not reach `appload time` during its readiness wait. The final guest used a longer wait and read the Xvfb framebuffer directly. [First display error](initial-attempt/observation.log) · [Second startup observation](initial-attempt/framebuffer-startup.txt)

Run `python verify.py` to check the saved images, control tree, release identity and guest state. To repeat the UI observation, use `python3 -B run.py` inside Ubuntu-E with the [prepared guest](../gui-original-mono-evidence-20261122/runtime/prepare.sh) and a separate evidence checkout.
