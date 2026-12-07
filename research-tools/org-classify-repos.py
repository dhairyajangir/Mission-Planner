#!/usr/bin/env python3
"""Classify every repository in the 5 Nov 2026 ArduPilot org capture.

    python research-tools/org-classify-repos.py [--check]

Writes org-repos-evidence/classification.csv. Fails if the classification
misses or invents a repository relative to the capture. Classes:
  executed            run in this archive (own tests and/or a bounded harness)
  reviewed-elsewhere  covered by another trace in this archive
  relevant-not-reviewed  plausibly matters to a GCS/flight stack; not examined
  irrelevant          docs/website/infra/generic fork/unrelated; reason given
The judgement is mine (inferred from name, description and local presence),
not from reading each repository.
"""
import csv
import io
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAPTURE = os.path.join(ROOT, "mission-planner-binary-evidence", "ardupilot-org-repos-2026-11-05.json")
OUT = os.path.join(ROOT, "org-repos-evidence", "classification.csv")
SUB = "ardupilot-source/ardupilot-master/modules/"

E, R, N, I = "executed", "reviewed-elsewhere", "relevant-not-reviewed", "irrelevant"
C = {
    "pymavlink": (E, "own pytest suite + org-pymavlink-harness.py faults", SUB + "mavlink/pymavlink"),
    "mavlink": (E, "mavgen on ardupilotmega.xml + malformed XML; generated C round-trip/faults", SUB + "mavlink"),
    "MAVProxy": (E, "own pytest suite (headless subset); SITL runs in MAVProxy-Architecture-Trace.md", "ardupilot-mavproxy-source"),
    "ardupilot": (R, "firmware snapshot; many traces and SITL runs", "ardupilot-source/ardupilot-master"),
    "MissionPlanner": (R, "Mission Planner 1.3.83 is the archive's main subject", "mission-planner-1.3.83-source"),
    "SupportProxy": (R, "SupportProxy-Architecture-Trace.md", "supportproxy-source"),
    "archived-libcanard": (N, "older fork; the snapshot pins DroneCAN/libcanard instead, which was executed (see trace)", ""),
    "archived-pyuavcan": (N, "older fork; the snapshot pins DroneCAN/pydronecan instead, which was executed (see trace)", ""),
    "archived-uavcan": (N, "older UAVCAN C++ stack fork; not used by the snapshot's DroneCAN path", ""),
    "dronecan-webtools": (N, "browser DroneCAN tools; GCS-side CAN configuration", ""),
    "waf": (N, "build system; only exercised as the build tool of the SITL builds in other traces", SUB + "waf"),
    "ChibiOS": (N, "RTOS for flight hardware; not built for SITL", SUB + "ChibiOS"),
    "apm_planner": (N, "alternative Qt ground station", ""),
    "node-mavlink": (N, "TypeScript MAVLink bindings", ""),
    "node-mavlink-mappings": (N, "generated mappings for node-mavlink", ""),
    "MAVCesium": (N, "MAVProxy 3D map module (also a gitlink not populated in the MAVProxy copy)", ""),
    "mavesp8266": (N, "WiFi MAVLink bridge firmware", ""),
    "SiK": (N, "telemetry radio firmware; real radio link layer", ""),
    "ArduRemoteID": (N, "RemoteID transmitter firmware", ""),
    "AP_CameraGimbal": (N, "camera/gimbal device firmware", ""),
    "MethodicConfigurator": (N, "parameter configuration GCS tool", ""),
    "WebTools": (N, "web log/parameter tools", ""),
    "UAVLogViewer": (N, "web log viewer (dataflash/tlog)", ""),
    "ParameterRepository": (N, "generated parameter metadata used by GCSs", ""),
    "ardupilot_gazebo": (N, "Gazebo SITL plugins", ""),
    "ardupilot_gz": (N, "ROS 2 / Gazebo integration", ""),
    "ardupilot_ros": (N, "ROS integration", ""),
    "SITL_Models": (N, "SITL aircraft models", ""),
    "plotjuggler-apbin-plugins": (N, "dataflash plugin for PlotJuggler", ""),
    "APWeb": (N, "on-board web server", ""),
    "AP_Cloud": (N, "fleet management (README points to WebTools)", ""),
    "OMC": (N, "OpenMissionControl ground station", ""),
    "CustomBuild": (N, "firmware custom build server", ""),
    "companion": (N, "companion computer scripts", ""),
    "FWLoad": (N, "factory firmware loader (Pixhawk2)", ""),
    "alceosd": (N, "OSD firmware/config", ""),
    "terraingen": (N, "terrain data generator (terrain tiles used by AP_Terrain)", ""),
    "ArduConfigurator": (N, "configurator GUI", ""),
    "ardupilot-mavsdk": (N, "MAVSDK test harness scripts", ""),
    "jsbsim": (N, "flight dynamics fork used by Plane SITL option", ""),
    "AirSim": (N, "simulator fork", ""),
    "renode": (N, "embedded simulation fork", ""),
    "dema-rc": (N, "Linux remote controller", ""),
    "useralerts": (N, "published safety alerts; relevant to firmware selection", ""),
    "binary": (N, "binary artifacts", ""),
    "mri": (N, "Cortex-M debug monitor fork (hardware debugging)", ""),
    "CrashCatcher": (N, "Cortex-M crash dump fork (hardware)", ""),
    "CrashDebug": (N, "post-mortem Cortex-M debugging fork (hardware)", ""),
    "littlefs": (N, "flash filesystem fork; ChibiOS boards only", SUB + "littlefs"),
    "lwip": (N, "TCP/IP stack fork; networking boards", SUB + "lwip"),
    "Micro-CDR": (N, "AP_DDS dependency; AP_DDS not built here", SUB + "Micro-CDR"),
    "Micro-XRCE-DDS-Client": (N, "AP_DDS dependency; AP_DDS not built here", SUB + "Micro-XRCE-DDS-Client"),
    "Micro-XRCE-DDS-Gen": (N, "AP_DDS code generator (microxrceddsgen), failed to configure earlier", ""),
    "gSOAP": (N, "AP_ONVIF dependency; opt-in, not built", SUB + "gsoap"),
    "Schematics": (I, "hardware schematics, no software"),
    "Datasheets": (I, "datasheets, no software"),
    "fcpicker": (I, "flight-controller selector website"),
    "AP_Conf_Wiki": (I, "conference attendee website"),
    "APReview": (I, "AI review system for the project's PRs"),
    "archived-Bootloader": (I, "archived PX4 bootloader fork"),
    "archived-homebrew-px4": (I, "archived Homebrew formula"),
    "archived-PX4Firmware": (I, "archived PX4 firmware fork"),
    "archived-PX4NuttX": (I, "archived NuttX fork"),
    "ardupilot_dev_docker": (I, "developer container images"),
    "ardupilot_vscode_devenv": (I, "VS Code extension"),
    "ardupilot_wiki": (I, "wiki issues/website"),
    "ardupilot_wiki_copy": (I, "archived website source"),
    "clj-ardupilot-utils": (I, "Clojure utilities, no description"),
    "CppUTest": (I, "unit test framework fork"),
    "googletest": (I, "unit test framework fork"),
    "esp-idf": (I, "ESP32 SDK fork (ESP32 HAL not built here)"),
    "homebrew-ardupilot": (I, "macOS Homebrew recipes"),
    "picolibc": (I, "embedded C library fork"),
    "pidcodes.github.com": (I, "USB PID website fork"),
    "sphinx_rtd_theme": (I, "documentation theme fork"),
    "sphinxcontrib-youtube": (I, "documentation extension fork"),
    "sphinxcontrib.vimeo": (I, "documentation extension"),
    "sphinxcontrib.vimeo-defunct": (I, "documentation extension fork"),
    "wolfssl": (I, "TLS library fork"),
    "ChibiOS.svn": (I, "SVN mirror of ChibiOS"),
    "OMC-docs": (I, "documentation"),
    "OMG-IDL-Parser": (I, "IDL parser fork (DDS tooling)"),
    "redtail": (I, "NVIDIA research fork"),
    "OctomapPlanner": (I, "3D mapping research demo"),
    "plot3d": (I, "aerobatics path plotter"),
    "SoloScripts": (I, "3DR Solo scripts, no description"),
}


def main():
    with open(CAPTURE, encoding="utf-8-sig") as fh:
        repos = {r["name"]: r for r in json.load(fh)[0]}
    missing = sorted(set(repos) - set(C))
    extra = sorted(set(C) - set(repos))
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["repository", "class", "reason", "local_path", "fork", "archived"])
    for name in sorted(repos, key=str.lower):
        cls, why, *rest = C.get(name, ("UNCLASSIFIED", "", ""))
        local = rest[0] if rest else ""
        if local and not os.path.exists(os.path.join(ROOT, local)):
            local += " (MISSING)"
        w.writerow([name, cls, why, local, repos[name].get("fork"), repos[name].get("archived")])
    counts = {}
    for cls, *_ in C.values():
        counts[cls] = counts.get(cls, 0) + 1
    if "--check" in sys.argv:
        with open(OUT, encoding="utf-8") as fh:
            ok = fh.read() == buf.getvalue()
        print("classification.csv up to date" if ok else "classification.csv stale")
        if not ok:
            return 1
    else:
        with open(OUT, "w", encoding="utf-8", newline="") as fh:
            fh.write(buf.getvalue())
    print("repos=%d classified=%d missing=%s extra=%s counts=%s" % (len(repos), len(C), missing, extra, counts))
    return 1 if missing or extra or "(MISSING)" in buf.getvalue() else 0


if __name__ == "__main__":
    sys.exit(main())
