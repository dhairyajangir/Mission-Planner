# Motor Test and Parachute displays

Mission Planner 1.3.83 displayed both pages under SETUP → Optional Hardware in a temporary Linux/Mono profile connected to disarmed ArduCopter 4.8.0-dev SITL. Source requires an open connection and a complete parameter list for both rows. Each also has a separate display flag. The recorded menu and application log identify both selections. [Menu screenshot](lower-menu.png) · [Application log](release.log) · [Registration gates](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L315)

**Parachute.** The selected page showed a parachute icon, an unchecked enable box and fields for the output type and minimum altitude. The first capture shows the page content. After the navigation list scrolled, a second image shows the same page alongside its highlighted menu row. The log identifies `ConfigHWParachute`. [Page](parachute.png) · [Selected page and menu](lower-again.png) · [Control tree](windows-parachute.txt)

**Motor Test.** The page identified the simulator as a Quad with Plus layout and displayed four motor rows labeled A through D. The log identifies `ConfigMotorTest`. The observation covered the idle display. No test, enable, calibration or setting control was used. [Page](motor.png) · [Control tree](windows-motor.txt) · [Navigation record](observation.log)

The guest used a private X server and a private loopback simulator connection. All 1,317 archived release files matched at exit, and all 277 recorded vehicle heartbeats were disarmed. The first six seconds after each selection contained six outgoing heartbeats. The parachute window also contained one time-sync packet. The full trace contains no parameter write, motor-test, parachute, arming or actuator-output command. Physical devices and actuator behavior remain untested. [Archive comparison](archive-comparison.json) · [Raw telemetry](vehicle.tlog.gz) · [Replay results](verification.json)

From the repository root, run `python -B gui-original-copter-actuator-displays/verify.py --check` for offline verification. The [guest launcher](launch.py) and [review helper](observe.py) record the display under the prepared Ubuntu-E environment.
