# Secure setup in the disconnected stock application

Two navigation clicks opened SETUP and then Secure in the Linux/Mono release. The highlighted page showed **Generate Key** and three empty file fields labeled **Private Key**, **BootLoader** and **Firmware**. The release log identified `ConfigSecureAP`. Its window tree contained all four labels. Two direct framebuffer captures taken six seconds apart were byte-identical. The two clicks were the only operator inputs. [Selected page](settled/screen-secure-settled.png) · [Control tree](settled/windows-secure-settled.txt) · [Release log](settled/release.log)

The first run stopped on an X_GetImage error while capturing SETUP, before Secure was selected. The repeat copied the private Xvfb framebuffer directly and reached the page. Both runs used a temporary profile, only a loopback interface and no vehicle. All 1,317 original release files matched after each run; the release added two log files. [First attempt](disconnected/observation.log) · [Repeat](settled/observation.log) · [Archive check](settled/archive-comparison.json)

Run `python -B gui-original-offline-secure-page/verify.py` from the repository root to validate the retained sessions. The [launcher](run.py) uses the existing disconnected guest harness and a separate [navigation script](actions.sh).
