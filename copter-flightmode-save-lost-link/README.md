# Flight Modes Save feedback with a closed link

In Mission Planner 1.3.83, the stock **Save Modes** button ended with the caption **Complete** even after the first changed slot timed out. The handler requested an **Error** box with the text **Error setting parameter**. The slot 1 combo retained the proposed value 9 while the cached value remained 7. The closed memory transport recorded zero writes in either case. [Captured results](observations.json)

| Offscreen case | Slot 1 selected | Slot 1 cached after click | Requested error box | Final button |
| --- | ---: | ---: | --- | --- |
| All slots match cache | 7 | 7 | None | Complete |
| Slot 1 differs | 9 | 7 | Error setting parameter | Complete |

The two cases ran in separate processes with the six cached values `7,9,6,3,5,0` from the [connected release observation](../gui-original-mono-flight-modes-save-restore-20261122/README.md). Each populated six ordinary combo controls and raised the button's WinForms Click event. Mission Planner's designer connected that event to its own save handler. In the changed case a first-chance exception observer recorded `Timeout on read - setParam FLTMODE1`. The released handler catches the exception, requests the error box and then sets the caption to Complete. In the unchanged case the library returns early when a requested value equals its cache. [Designer wiring](../mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigFlightModes.Designer.cs) · [Save handler](../mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigFlightModes.cs#L354) · [Parameter setter](../mission-planner-1.3.83-source/ExtLibs/ArduPilot/Mavlink/MAVLinkInterface.cs#L1636)

The memory transport began closed with no incoming bytes, and all three write overloads counted calls. The locale was en-US. The harness captured the title and message through the same message-box event used by the application, returned OK, and then read the button caption. No dialog pixels were measured. This models saving a cached page with an unavailable transport; it does not reproduce a network disconnection or demonstrate that a disconnected operator can navigate to this page. The comparison run used the live simulator and independently read back all six slots after saving and restoring. In that run only FLTMODE1 generated a parameter write on each save.

Run `python -B copter-flightmode-save-lost-link/replay.py` from the repository root to verify the recorded results against the release assembly hashes. Add `--replay` on Windows with .NET Framework to compile the temporary probe and repeat both cases. The probe uses the repository's existing memory transport with write counters and creates a temporary application profile. [Probe](SaveFeedback.cs) · [Verifier](replay.py)
