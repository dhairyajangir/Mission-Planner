"""Regenerate the Copter scope audit from the branch's retained evidence."""
import argparse
import csv
import gzip
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "coverage/copter-scope.md"
VIEWS = "mission-planner-1.3.83-source/GCSViews"
MENU = "sitl-evidence/live-gui-pages/pages-summary.csv"
HARNESS = "sitl-evidence/page-state/page-state.csv"
REGISTRATIONS = "mission-planner-binary-evidence/configuration-page-source-inventory.csv"

REVIEWS = "coverage/copter-menu-capture-review.csv"
OTHER_FIRMWARE = {"ConfigArduplane", "ConfigArdurover", "ConfigAntennaTracker", "ConfigAteryxSensors", "ConfigAteryx"}
SPECIAL = {
    "ConfigTradHeli4": "Helicopter only",
    "ConfigFrameType": "[Legacy selector, archived Copter 3.4-dev profile](../gui-original-scripted-ConfigFrameType/session/frame-type.png)",
    "ConfigHWCompass": "[Legacy compass, archived 491-parameter profile](../gui-original-scripted-ConfigFrameType/session/compass.png)",
    "ConfigOSD": "Non-Mono Onboard OSD editor with connected OSD parameters",
    "ConfigParamLoading": "Parameter download in progress",
    "ConfigFirmware": "[Disconnected Install Firmware Legacy entry](../gui-original-copter-firmware-menu/README.md)",
    "ConfigFirmwareManifest": "[Disconnected Install Firmware entry](../gui-original-copter-firmware-menu/README.md)",
    "ConfigSecureAP": "Disconnected setup",
    "ConfigFirmwareDisabled": "[Connected firmware disconnect notice](../gui-original-copter-firmware-menu/firmware.png)",
}
CORE_MODULES = {
    "MainV2": "Connection and top-level navigation",
    "InitialSetup": "Hardware setup page registration",
    "SoftwareConfig": "Software configuration page registration",
    "FlightData": "HUD and telemetry",
    "FlightPlanner": "Mission read and write",
    "Log": "Offline log browsing",
    "Warnings": "Telemetry warning rules",
}
WORKFLOWS = {
    "connection-telemetry": "Connect and display telemetry",
    "mission-transfer": "Read and write a mission",
    "mission-pause-restart": "Pause and resume a mission",
    "parameters-calibration": "Read and restore parameters",
    "accelerometer-calibration": "Calibrate simulated accelerometers",
    "flight-mode": "Request and observe a mode change",
    "setup-page-action-flightmodes": "Save six switch assignments",
    "fence-workflow": "Read and write a fence",
    "vehicle-internals": "Interpret vehicle state and failsafes",
    "logs": "Retrieve and review flight logs",
    "custom-warnings": "Configure ground-station warnings",
}


def read_csv(name):
    with (ROOT / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def unique(rows, key):
    result = {row[key]: row for row in rows}
    if len(result) != len(rows):
        raise ValueError(f"Duplicate {key} in input")
    return result


def target(row):
    return "met" if row["at_target"] == "yes" else "open"


def original_platforms(row):
    if row["gui_kind"] != "original":
        return []
    return [platform for platform in ("Linux/Mono", "Wine/Wine Mono", "Windows")
            if "Original " + platform + " GUI:" in row["note"]] or ["unspecified runtime"]


def gui_evidence(row):
    platforms = original_platforms(row)
    if platforms:
        return "Original, " + " and ".join(platforms)
    return "Modified copy" if row["gui_kind"] == "modified-copy" else "No GUI claim"


def platform_summary(matrix):
    groups = defaultdict(list)
    for row in matrix.values():
        for platform in original_platforms(row):
            groups[platform].append(row["row_id"])
    lines = ["## Application windows by runtime", "",
             "The matrix’s original-GUI target accepts a recorded window of the unmodified release. "
             "The table lists the runtime identified by each original-GUI claim. Linux/Mono and Wine/Wine Mono are distinct runtimes. Native Windows requires its own capture. "
             "The Windows menu sweep used a modified copy. A harness exercising the release’s original WinForms controls provides component evidence. "
             "A page can have evidence of more than one kind. [Current claims](claims.csv)", "",
             "| Original application runtime | Matrix rows with an explicit claim |",
             "| --- | --- |"]
    for platform in ("Linux/Mono", "Wine/Wine Mono", "Windows", "unspecified runtime"):
        names = ", ".join(f"`{name}`" for name in sorted(groups[platform]))
        if names or platform != "unspecified runtime":
            lines.append(f"| {platform} | {names or 'None recorded'} |")
    return [*lines, ""]


def review_pages(menu):
    reviews = unique(read_csv(REVIEWS), "page")
    if set(reviews) != set(menu):
        raise ValueError("Saved menu and reviewed captures differ")
    folder = (ROOT / MENU).parent
    for record in reviews.values():
        stem = record["capture"]
        jpeg = (folder / (stem + ".jpg")).read_bytes()
        tree = (folder / (stem + "-controls.txt")).read_bytes()
        if (hashlib.sha256(jpeg).hexdigest() != record["jpeg_sha256"] or
                hashlib.sha256(tree).hexdigest() != record["tree_sha256"]):
            raise ValueError(f"Capture changed since adjudication: {stem}")
        if record["cue_source"] == "reviewed screenshot":
            continue
        if record["cue_source"] != "visible content controls":
            raise ValueError(f"Unknown evidence source: {stem}")
        texts = []
        for entry in re.split(r"(?m)(?=^\d+ \| )", tree.decode("utf-8-sig")):
            match = re.fullmatch(r'\d+ \| [^|\n]+ \| "(.*)" \| client \((-?\d+),(-?\d+)\) '
                                 r'\d+x\d+ \| visible=True \| enabled=(?:True|False)\s*', entry, re.S)
            if match and int(match[2]) >= 172 and int(match[3]) >= 47:
                texts.append(match[1])
        for cue in (record["cue_1"], record["cue_2"]):
            if not any(cue in text for text in texts):
                raise ValueError(f"Missing visible content cue {cue!r} in {stem}")
    return reviews


def mode_observations():
    source_path = "ardupilot-source/ardupilot-master/ArduCopter/mode.h"
    source = (ROOT / source_path).read_text(encoding="utf-8")
    body = source.split("enum class Number : uint8_t {", 1)[1].split("};", 1)[0]
    modes = {int(n): name for name, n in re.findall(r"^\s*([A-Z][A-Z0-9_]+)\s*=\s*(\d+),", body, re.M)}
    ground_path = "sitl-evidence/mode-sweep/mode-sweep.csv"
    ground = unique([r for r in read_csv(ground_path) if r["vehicle"] == "ArduCopter"], "mode")
    air_path = "sitl-evidence/copter-air-modes/copter-air-modes.csv"
    focused = defaultdict(list)
    observed = set()
    for row in read_csv(air_path):
        if row["mode"] == row["reported_mode"] and row["entered"] == "True" and float(row["alt_min_m"]) > 0:
            observed.add(row["mode"])
            focused[row["mode"]].append("quad airborne")
    for label, path in [
        ("quad", "copter-untested-modes/modes-results.json"),
        ("heli baseline", "heli-flight/heli-results.json"),
        ("heli configured", "heli-autorotate/heli-results.json"),
    ]:
        rows = json.loads((ROOT / "sitl-evidence" / path).read_text())["modes"]
        for row in rows:
            mode = row["mode"]
            if row["mode_after"] == mode:
                observed.add(mode)
                if row["mode_before"] != mode and row["armed_after"]:
                    focused[mode].append(f"{label} entered from {row['mode_before']}")
            elif not row["accepted"] and row["mode_after"] == row["mode_before"]:
                focused[mode].append(f"{label} refused")
    turtle_path = "sitl-evidence/copter-turtle-entry-recheck/turtle-entry.csv"
    turtle_id = next(n for n, name in modes.items() if name == "TURTLE")
    if any(int(row["custom_mode"]) == turtle_id for row in read_csv(turtle_path)):
        observed.add("TURTLE")
        focused["TURTLE"].append("quad ground recheck active")

    suites = {
        "C": "sitl-evidence/autotest/Copter.log.gz",
        "R": "sitl-evidence/autotest/Copter-rerun1.log.gz",
        "H": "sitl-evidence/autotest-helicopter/Helicopter-rerun2.log.gz",
    }
    first_match = defaultdict(dict)
    for key, path in suites.items():
        with gzip.open(ROOT / path, "rt", encoding="utf-8", errors="replace") as stream:
            for number, line in enumerate(stream, 1):
                match = re.search(r"\bGot mode ([A-Z0-9_]+)\s*$", line)
                if match:
                    token = match[1]
                    name = modes.get(int(token)) if token.isdigit() else token
                    if name in modes.values():
                        first_match[name].setdefault(key, number)
                        observed.add(name)
    lines = ["## Copter mode numbers observed in the simulator", "",
             "The table follows the firmware enum, including AUTO_RTL, which reports an AUTO landing sequence. "
             "The ground sweep requested modes while disarmed. A matching vehicle heartbeat establishes an active state. "
             "STABILIZE was already active at the start. A refusal below required both a rejected request and a different reported state. "
             f"[Firmware enum](../{source_path}) · [Ground sweep](../{ground_path})", "",
             "The focused column uses selected airborne quad, helicopter and ground-recheck captures. A dash means that this selection supplies no further result for that mode. "
             f"[Airborne quad sweep](../{air_path}) · [Instrumented quad](../sitl-evidence/copter-untested-modes/modes-results.json) · "
             f"[Turtle recheck](../{turtle_path}) · [Helicopter baseline](../sitl-evidence/heli-flight/heli-results.json) · "
             "[Configured helicopter](../sitl-evidence/heli-autorotate/heli-results.json)", "",
             "The suite column gives the first matching line in each decompressed transcript. Both upstream test helpers that print "
             "`Got mode` check the vehicle-reported mode first. Those lines prove the mode was reported during the test; some tests request a mode that is already active. "
             "The line by itself gives no airborne or armed-state guarantee. "
             + " · ".join(f"[{key} {Path(path).name}](../{path})" for key, path in suites.items())
             + " · [Upstream heartbeat checks](../ardupilot-source/ardupilot-master/Tools/autotest/vehicle_test_suite.py)", "",
             "| ID | Mode | Disarmed quad sweep | Focused captures | Suite lines |",
             "| ---: | --- | --- | --- | --- |"]
    for number, name in modes.items():
        row = ground[str(number)]
        if row["armed"] != "no" or row["mode_name"] != name:
            raise ValueError(f"Ground sweep identity mismatch for {name}")
        if row["heartbeat_mode_after"] == str(number):
            observed.add(name)
            outcome = "Already active" if row["initial_mode"] == str(number) else "Reported active"
        elif row["heartbeat_mode_after"] and row["ack_result"] == "4":
            outcome = "Refused"
        else:
            outcome = "Inconclusive"
        extra = ", ".join(focused[name]) or "—"
        refs = ", ".join(f"{key} {line}" for key, line in first_match[name].items()) or "—"
        lines.append(f"| {number} | {name} | {outcome} | {extra} | {refs} |")
    if "H" not in first_match["AUTOROTATE"]:
        raise ValueError("Retained helicopter suite no longer verifies AUTOROTATE")
    lines += ["", f"Of {len(modes)} pinned enum values, {len(observed)} were reported active in at least one of these simulator contexts. "
              "This count includes helicopter mode 26 and the reported AUTO_RTL state. Individual refusals still stand for their own configurations. "
              "Successful mode reporting alone establishes neither a completed maneuver nor the behavior of a physical aircraft.", "",
              f"The helicopter suite explicitly records `Got mode AUTOROTATE` at decompressed line {first_match['AUTOROTATE']['H']}. "
              "The same passage records the numeric request for 26, the entry phase and the subsequent glide phase. "
              "The separate baseline helicopter capture shows an in-air refusal; the configured helicopter capture shows an armed transition from AUTO. "
              "These are distinct runs. A manual rotor-interlock event or a passing pre-arm test alone cannot establish a transition into mode 26.", ""]
    return lines


def remaining_scope(matrix):
    """List every open row once, using the observed firmware for legacy ledger IDs."""
    groups = defaultdict(list)
    modules = {
        "Drivers": "The Tools entry starts driver cleanup. The inspected installer tables show no driver-specific confirmation. The packaged [DPInst configuration](../mission-planner-portable/Drivers/dpinst.xml) requests quiet installation. [Installer audit](../copter-driver-entry-attribution/README.md)",
        "LogAnalyzer": "The release defines a report form. The portable archive omits its runner. The [official external runner and release reader](../copter-official-log-analyzer/README.md) were exercised separately. [Report entry and error](../copter-offline-full-log-analyzer/README.md)",
        "SikRadio": "The embedded radio page rendered. Both release packages lack the standalone form assembly. [Distribution audit](../copter-sikradio-distribution-audit/README.md)",
        "Updater": "The helper is a console executable. All 33 window samples were empty. Mission Planner owns the host progress window. [Process observations](../copter-offline-updater-display/README.md)",
    }
    for row in matrix.values():
        if target(row) == "met":
            continue
        area, name = row["area"], row["item"]
        if area == "mp-page":
            if name in OTHER_FIRMWARE:
                group = "Other firmware pages"
            elif name == "ConfigTradHeli4":
                group = "Helicopter page"
            elif name in {"ConfigFrameType", "ConfigHWCompass"}:
                group = "Legacy Copter pages"
            elif name == "ConfigOSD":
                group = "Onboard OSD page"
            else:
                group = "Additional configuration pages"
        elif area == "mp-module":
            group = "Shared Mission Planner modules"
        elif area == "ledger":
            slug = row["row_id"].split(":", 1)[1]
            family = "plane" if slug == "copter-tailsitter-reboot" else slug.split("-", 1)[0]
            group = {"copter": "Multicopter workflows", "heli": "Helicopter workflows",
                     "plane": "Plane and QuadPlane workflows", "rover": "Rover workflows",
                     "sub": "Sub workflows", "blimp": "Blimp workflows"}.get(family, "Shared or other workflows")
        else:
            group = area
        groups[group].append(row)
    lines = ["## Remaining evidence by vehicle and environment", "",
             f"The [matrix](matrix.csv) has {sum(map(len, groups.values()))} open targets across all vehicles. "
             "The groups below retain each row's original target. The [page review](open-target-review-20de60a8.md) identifies the connection profile and archived display evidence for each reviewed page.", ""]
    gates = {
        "Other firmware pages": "The stock menu checks the Tracker, Plane, Rover or Ateryx firmware identity.",
        "Helicopter page": "The menu needs a helicopter identity and a complete parameter cache.",
        "Legacy Copter pages": "Frame Type needs connected Copter below 3.5. Legacy Compass needs a complete cache without COMPASS_PRIO1_ID. The archived 491-key profile plays back with the transport closed.",
        "Onboard OSD page": "Registration needs a non-Mono runtime, an open connection, a complete cache containing OSD parameters, and the OSD display setting. The [stock Wine run](../copter-official-log-analyzer-full-app/README.md) also reported Mono.",
    }
    for group, rows in groups.items():
        ids = ", ".join(f"`{r['row_id']}`" for r in sorted(rows, key=lambda r: r["row_id"]))
        lines.append(f"- **{group} ({len(rows)})**. {ids}.")
        if group in gates:
            lines[-1] += " " + gates[group]
        if group == "Shared Mission Planner modules":
            lines.extend(f"  - {r['item']}. {modules[r['item']]}" for r in sorted(rows, key=lambda r: r["item"]) if r["item"] in modules)
    lines.extend(["", "Page conditions come from the [release registration audit](../copter-page-applicability-audit/README.md) and the [legacy profile comparison](../copter-legacy-profile-applicability/README.md). The [tailsitter collector](../research-tools/sitl-plane-variants.py) ran ArduPlane for the reboot study despite its Copter ledger prefix.", ""])
    return lines


def generate():
    matrix = unique(read_csv("coverage/matrix.csv"), "row_id")
    pages = {r["item"]: r for r in matrix.values() if r["area"] == "mp-page"}
    states = unique(read_csv(HARNESS), "page")
    menu = unique(read_csv(MENU), "page")
    reviewed = review_pages(menu)
    by_type = unique(reviewed.values(), "page_type")
    registrations = defaultdict(list)
    source = {}
    for entry in read_csv(REGISTRATIONS):
        file, line, name = entry["source_file"], int(entry["line"]), entry["page_type"]
        if file not in source:
            source[file] = (ROOT / VIEWS / file).read_text(encoding="utf-8-sig").splitlines()
        if entry["registration_first_line"] != source[file][line - 1].strip():
            raise ValueError(f"Stale page registration at {file}:{line}")
        registrations[name].append(f"[{file[:-3]} L{line}](../{VIEWS}/{file}#L{line})")
    if set(registrations) != set(pages) or not set(by_type) <= set(pages):
        raise ValueError("Page inventory differs from matrix or menu")
    matched = [pages[k] for k in by_type]
    modes = [r for key, r in matrix.items() if key.startswith("ap-mode:ArduCopter/")]
    mode_files = {p.stem for p in (ROOT / "ardupilot-source/ardupilot-master/ArduCopter").glob("mode_*.cpp")}
    if mode_files != {r["source_ref"].split("/")[-1][:-4] for r in modes}:
        raise ValueError("Copter mode source inventory and matrix differ")
    lines = [
        "# Copter scope and remaining evidence", "",
        f"Saved screenshots and control trees identify the intended page after all {len(menu)} named menu selections in a modified Mission Planner 1.3.83 window on Windows. "
        f"The current matrix marks {sum(target(r) == 'met' and '+gui' in r['target'] for r in matched)} of those {len(menu)} page types at an original-GUI target. "
        f"The pinned ArduCopter directory contributes {len(modes)} mode source files. "
        f"{sum(target(r) == 'met' for r in modes)} meet the matrix’s execution target. A mode request refused by the simulator can qualify as execution evidence. Successful entry and behavior require separate observations. "
        "[Coverage definitions](README.md) · [Matrix](matrix.csv)", "",
        "## Display and workflow evidence", "",
        "1. Capture the original release on native Windows when an isolated Windows guest is available. The [host inspection](../native-windows-gui-feasibility/README.md) records the current account's visibility and the disabled Windows Sandbox feature. The Linux/Mono captures document connected Copter DATA, SETUP and CONFIG, including the [parameter list and its tree selection](../Copter-Original-Parameter-Views-Trace.md).",
        "2. The [first-paint comparison](../copter-adsb-first-paint/README.md) identifies the selected navigation button paint and sampled pane contents. In the earlier timed run, the [stock ADS-B page](../gui-original-copter-adsb-thread-samples/long-window/screen-adsb-90.png) rendered by the 90-second capture after selection. Both the 15- and 45-second captures were blank. [Timed observation](../gui-original-copter-adsb-thread-samples/long-window/README.md). Earlier [short captures](../gui-original-copter-adsb-display/README.md) and the [pop-out test](../gui-original-copter-adsb-drawables/README.md) explain why a window tree alone was insufficient. The [component comparison](../copter-adsb-mono-page-paint/README.md) records the distinct standalone behavior. The [heading pixel comparison](../copter-adsb-rendered-headings/README.md) found that both parameter headings remained blank after the descriptions appeared on Linux/Mono. The exact delay on native Windows, live traffic and control writes have separate evidence requirements.",
        "3. Use the workflow table to distinguish page display from completed operations. The [Flight Modes save and restore](../gui-original-mono-flight-modes-save-restore-20261122/README.md) and the [raw-grid LED edit](../gui-original-copter-led-readback/README.md) both include independent simulator readback and a reopened page. The disconnected PLAN import/export establishes local file handling. A [connected PLAN download](../gui-original-copter-plan-download/README.md) matched two records returned to an independent client. The [ordinary PLAN Write](../gui-original-copter-plan-upload-readback/README.md) received an accepted acknowledgement. A separate client read back home and the waypoint with every returned field unchanged.",
        "4. The [page-applicability audit](../copter-page-applicability-audit/README.md) traces 13 release registrations for the 12 stock page targets that were open at commit `67aebd36`. It identifies which pages depend on the connected profile, operating system, firmware, airframe or parameter schema. Stock [Script REPL](../gui-original-copter-script-repl-display/README.md) and [both friendly parameter pages](../gui-original-copter-custom-friendly-pages/README.md) have since rendered on a disarmed Copter. The [two friendly parameter pages](../gui-original-copter-friendly-params/README.md) were absent from the default Copter profile. The [Onboard OSD editor](../gui-original-copter-osd/README.md) has a compiled Mono gate separate from the SETUP hardware OSD page. The [Loading page](../gui-original-copter-param-loading/README.md) appeared while Mission Planner had received 12 of 1,431 parameters. In a [separate Retry Now run](../gui-original-copter-param-retry/README.md), a foreground request followed the click and SETUP reopened automatically at 1,431 of 1,431. Both [disconnected firmware pages](../gui-original-firmware-page-faces/README.md) displayed without a device. In the [disconnected Advanced menu](../copter-advanced-menu-registration/README.md), the [initial Terminal page](../gui-original-offline-terminal-page/README.md) rendered before a port was opened. Script REPL required an open stream. Prioritize quadcopter pages before helicopter-only pages.", "",
        *remaining_scope(matrix),
        "## Setup and configuration pages", "",
        "Each source link identifies an explicit registration. Each menu link opens its saved screenshot. The review checked visible controls inside the page pane, excluding the navigation bar. All but HW ID had identifying control text. Its screenshot shows a device table with BARO1_DEVID 65540 and BARO2_DEVID 65796. CAN GPS Order showed a title and hint. FailSafe showed its controls after a warning dialog was dismissed. The two battery pages showed different controls. This establishes the page face in each capture; loading data and changing settings require their own evidence. [Per-page review and capture hashes](copter-menu-capture-review.csv) The component column records a separate harness run on Copter SITL. The harness can construct a type which the menu gates out. An enabled root control can still contain disabled children. The final column gives the current matrix level and original-GUI target status for the page across all research.",
        f"[Window capture](../{MENU}) · [Component activation](../{HARNESS}) · [Harness exception follow-up](../sitl-evidence/page-state-exceptions/page-state.csv)", "",
        "| Page | Source registration | Quad scope or modified Windows capture | SITL component harness | Matrix GUI evidence | Level / matrix target |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for name, row in sorted(pages.items()):
        capture = by_type.get(name)
        scope = SPECIAL.get(name)
        if capture:
            scope = f"[{capture['page']}](../sitl-evidence/live-gui-pages/{capture['capture']}.jpg)"
        if scope is None:
            scope = "Other firmware gate" if name in OTHER_FIRMWARE else "Conditional or shared registration"
        state = states.get(name)
        observed = "No run in this capture" if state is None else state["status"]
        if state and observed == "ok":
            observed = "Enabled" if state["enabled"] == "True" else "Disabled"
        lines.append(f"| {name} | {', '.join(registrations[name])} | {scope} | {observed} | {gui_evidence(row)} | L{row['level']} / {row['target']} {target(row)} |")
    lines += ["", "The two compass registrations depend on the presence of `COMPASS_PRIO1_ID`. The saved Copter parameter list contains it. Frame Type showed a frame-class selector. Antenna Tracker in this menu is the optional tracker UI; the firmware-gated tracker configuration page is a different type. The menu run covered the Mandatory and Optional groups. Advanced, disconnected and software-configuration pages require separate observations. Plugin-added pages are outside the explicit registration inventory. [Copter parameters](../sitl-evidence/setup-page-disabled-reasons/copter-all-parameters.csv)", "",
              "## Modules and workflows", "",
              "These modules own the principal Copter operator tasks. The remaining modules in the repository inventory span shared services, optional features and other workflows. This selection does not establish their vehicle applicability.", "",
              "| Operator task | Owning module | Matrix level | GUI evidence | Target |", "| --- | --- | --- | --- | --- |"]
    for name, purpose in CORE_MODULES.items():
        row = matrix[f"mp-module:{name}"]
        lines.append(f"| {purpose} | [{name}](../{row['source_ref']}) | L{row['level']} | {gui_evidence(row)} | {row['target']} {target(row)} |")
    lines += ["", "The workflow rows below use the ledger’s own targets, typically executed behavior with a fault case. A met workflow target can coexist with an open original-GUI target for the owning module.", "",
              "| Operator workflow | Ledger row | Fault case recorded | GUI evidence | Ledger target |", "| --- | --- | --- | --- | --- |"]
    for key, title in WORKFLOWS.items():
        row = matrix[f"ledger:{key}"]
        evidence = row["evidence"].split(";")[0]
        lines.append(f"| {title} | [{key}](../{evidence}) | {row['fault_injected'] or 'unclaimed'} | {gui_evidence(row)} | {row['target']} {target(row)} |")
    lines += ["", "The [eleven-workflow audit](../copter-operator-workflow-audit/README.md) links each operator action to its comparison and remaining work. The [mode evidence table](../copter-mode-evidence-audit/mode-audit.csv) distinguishes scenario outcomes, short measured windows and entry or execution. The [frame audit](../copter-frame-evidence-audit/README.md) identifies the 38 simulator frame names with matched flights and the six without one. Frame-specific and firmware evidence also lives in the [Copter frame trace](../Copter-Frame-Types-Trace.md) and [aerial execution trace](../ArduPilot-Aerial-Library-Execution-Trace.md). The mode-file count includes helicopter implementations and custom-mode support. It counts source files once and does not measure branch coverage, flight quality or aircraft behavior.", "",
              "Regenerate from the repository root with `python research-tools/build-copter-scope.py` after rebuilding the coverage matrix. Use `--check` to compare the checked-in report with current inputs.", ""]
    insertion = lines.index("## Modules and workflows")
    lines[insertion:insertion] = mode_observations()
    insertion = lines.index("## Display and workflow evidence")
    lines[insertion:insertion] = platform_summary(matrix)
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = generate()
    if args.check:
        if not OUT.is_file() or OUT.read_text(encoding="utf-8") != result:
            raise SystemExit("Copter scope report is stale")
        print("Copter scope report matches current evidence")
    else:
        OUT.write_text(result, encoding="utf-8", newline="\n")
        print(OUT)
