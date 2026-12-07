# Install Firmware and Install Firmware Legacy while disconnected

In the original Mission Planner 1.3.83 release, the two SETUP menu entries opened different pages. The application had a fresh temporary profile, a private display, no connected vehicle and loopback as its only network interface. The operator clicked SETUP, Install Firmware, and Install Firmware Legacy. [SETUP menu](disconnected/screen-setup.png) · [Action log and guest setup](disconnected/observation.log)

| Menu entry | Released page | Visible result |
|---|---|---|
| Install Firmware | `ConfigFirmwareManifest` | Ten vehicle illustrations, an empty status bar and a dim All Options label. The selected menu entry was highlighted. The screen showed no catalogue version labels or error modal during the captured interval. [Screenshot](disconnected/screen-manifest.png) · [Window tree](disconnected/windows-manifest.txt) |
| Install Firmware Legacy | `ConfigFirmware` | Vehicle illustrations and the Flight versions instruction were visible behind an automatic warning. The dialog said “There was an unexpected error (Could not resolve host 'firmware.ardupilot.org')” and offered Details and Close. It remained open through the last capture. [Early screenshot](disconnected/screen-legacy-early.png) · [Settled screenshot](disconnected/screen-legacy-settled.png) · [Window tree](disconnected/windows-legacy-settled.txt) |

The release log identifies both classes. The manifest page tried the catalogues at `firmware.oborne.me` and `firmware.ardupilot.org` and logged name-resolution errors for both. Legacy’s `getFWList` logged name-resolution failures for `github.com` and `firmware.ardupilot.org`. Its visible warning named the second host. [Manifest requests](disconnected/release.log#L543) · [Legacy requests](disconnected/release.log#L568)

An earlier connected Copter SITL observation showed a single menu row and opened `ConfigFirmwareDisabled`. That page displayed a disconnect notice. The pinned SETUP registration selects the page according to connection state. [Connected notice and screenshot](../gui-original-copter-firmware-menu/README.md) · [Registration](../mission-planner-1.3.83-source/GCSViews/InitialSetup.cs#L165)

All 1,317 distributed files matched the portable ZIP after this session. The captures cover page activation and automatic offline catalogue attempts. No vehicle illustration or firmware action was selected, and the guest had no simulator or physical controller. The legacy warning remained in place, obscuring the upper-left portion of that page. [Release comparison](disconnected/archive-comparison.json) · [Inputs](actions.sh)

Run `python -B gui-original-firmware-page-faces/verify.py` from the repository root to check the screenshots, window trees, release-log sequence, archive comparison and connected-page distinction. [Verifier](verify.py)
