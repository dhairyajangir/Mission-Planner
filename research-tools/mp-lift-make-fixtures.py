"""Write the local fixtures used by mp-lift-probe.cs into mission-planner-binary-evidence/lift-l3/fixtures/.

Everything is synthetic except: the KML extracted from the shipped NoFly/SouthAfricaNoRPASOutlined.kmz and the SITL
vehicle info / default parameter files copied from the pinned ArduPilot snapshot. No network access.
"""
import json
import shutil
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PROJECT = REPO.parent
OUT = REPO / "mission-planner-binary-evidence" / "lift-l3" / "fixtures"
AP = PROJECT / "ardupilot-source" / "ardupilot-master" / "Tools" / "autotest"
KMZ = PROJECT / "mission-planner-isolated" / "NoFly" / "SouthAfricaNoRPASOutlined.kmz"


def w(rel, text):
    p = OUT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="")


def fw(mav, ver, typ, platform, board, fmt="apj", usb=None, bl=None):
    return {"board_id": board, "mav-type": mav, "mav-firmware-version-type": typ, "mav-autopilot": "ARDUPILOTMEGA",
            "vehicletype": mav, "platform": platform, "format": fmt, "mav-firmware-version": ver,
            "mav-firmware-version-str": ver, "url": f"http://127.0.0.1/fixture/{mav}/{platform}/{ver}.{fmt}",
            "USBID": usb or [], "bootloader_str": bl or [], "git-sha": "0" * 40, "latest": 1}


def manifest():
    firmware = [
        fw("Copter", "4.5.7", "OFFICIAL", "CubeOrange", 140, usb=["0x2DAE/0x1016"], bl=["CubeOrange-BL"]),
        fw("Copter", "4.5.6", "OFFICIAL", "CubeOrange", 140, usb=["0x2DAE/0x1016"]),
        fw("Copter", "4.5.7", "OFFICIAL", "CubeOrange", 140, fmt="hex"),
        fw("Copter", "4.6.0", "BETA", "CubeOrange", 140),
        fw("Copter", "4.7.0", "DEV", "CubeOrange", 140),
        fw("FIXED_WING", "4.5.7", "OFFICIAL", "CubeOrange", 140),
        fw("GROUND_ROVER", "4.5.7", "OFFICIAL", "CubeOrange", 140),
        fw("SUBMARINE", "4.5.3", "OFFICIAL", "CubeOrange", 140),
        fw("HELICOPTER", "4.5.7", "OFFICIAL", "CubeOrange", 140),
        fw("ANTENNA_TRACKER", "4.5.7", "OFFICIAL", "CubeOrange", 140),
        fw("Copter", "4.5.7", "OFFICIAL", "SITL_x86_64_linux_gnu", 0, fmt="ELF"),
    ]
    w("manifest/manifest-good.json", json.dumps({"format-version": "1.0.0", "firmware": firmware}, indent=1))
    # one entry with a non-numeric version string in mav-firmware-version (System.Version field)
    bad = json.loads(json.dumps(firmware))
    bad[3]["mav-firmware-version"] = "4.6.0-beta2"
    w("manifest/manifest-bad-version.json", json.dumps({"format-version": "1.0.0", "firmware": bad}, indent=1))
    # truncated mid-object: invalid JSON
    w("manifest/manifest-malformed.json", '{"format-version": "1.0.0", "firmware": [{"board_id": 140, "mav-type": "Copter", ')


def firmware_xml():
    w("fwlist/firmware2-good.xml", """<?xml version="1.0"?>
<options>
  <Firmware>
    <name>ArduCopter Quad (fixture)</name>
    <desc>fixture copter</desc>
    <urlfmuv3>{BASE}/fw/copter/fmuv3/arducopter.apj</urlfmuv3>
    <k_format_version>1</k_format_version>
  </Firmware>
  <Firmware>
    <name>ArduPlane (fixture, no APMVERSION line)</name>
    <desc>fixture plane</desc>
    <urlfmuv3>{BASE}/fw/plane/fmuv3/missing.apj</urlfmuv3>
    <urlpx4v2>{BASE}/fw/plane/px4v2/arduplane.px4</urlpx4v2>
    <k_format_version>1</k_format_version>
  </Firmware>
  <Firmware>
    <name>Rover (fixture, no urls)</name>
    <desc>fixture rover</desc>
    <k_format_version>1</k_format_version>
  </Firmware>
</options>
""")
    w("fwlist/firmware2-malformed.xml", "<?xml version=\"1.0\"?>\n<options><Firmware><name>broken</name><urlfmuv3>x</Firmware>\n")


def nofly():
    w("nofly/01-polygon-line-multigeometry.kml", """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>lift fixture</name><Snippet/>
<Placemark><name>zone A</name><Polygon id="zoneA"><outerBoundaryIs><LinearRing><coordinates>
149.160,-35.360,0 149.170,-35.360,0 149.170,-35.370,0 149.160,-35.370,0 149.160,-35.360,0
</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>
<Placemark><name>route</name><LineString><coordinates>149.10,-35.30,0 149.11,-35.31,0 149.12,-35.32,0</coordinates></LineString></Placemark>
<Placemark><name>multi</name><MultiGeometry>
<Polygon id="multi1"><outerBoundaryIs><LinearRing><coordinates>1,1,0 1,2,0 2,2,0 1,1,0</coordinates></LinearRing></outerBoundaryIs></Polygon>
<Polygon id="multi2"><outerBoundaryIs><LinearRing><coordinates>3,3,0 3,4,0 4,4,0 3,3,0</coordinates></LinearRing></outerBoundaryIs></Polygon>
</MultiGeometry></Placemark>
</Document></kml>
""")
    with zipfile.ZipFile(KMZ) as z:
        name = next(n for n in z.namelist() if n.lower().endswith(".kml"))
        (OUT / "nofly").mkdir(parents=True, exist_ok=True)
        (OUT / "nofly" / "02-shipped-SouthAfricaNoRPASOutlined.kml").write_bytes(z.read(name))
    w("nofly/03-truncated.kml", '<?xml version="1.0"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document><Placemark><Polygon><outerBoundaryIs><LinearRing><coordinates>1,1,0 1,2')
    w("nofly/04-not-xml.kml", "this is not KML at all \x01\x02")
    w("nofly/05-polygon-without-outer-boundary.kml", '<?xml version="1.0"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document><Placemark><Polygon id="empty"></Polygon></Placemark></Document></kml>')
    w("nofly/06-bad-coordinates.kml", '<?xml version="1.0"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document><Placemark><Polygon id="badcoords"><outerBoundaryIs><LinearRing><coordinates>abc,def,0 999,999,0 1,1</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark></Document></kml>')


def scripts():
    w("script/01-hello.py", "print('lift hello %d' % (6*7))\n")
    w("script/02-reads-state.py", "print('roll=%s mode=%s' % (cs.roll, cs.mode))\nScript.Sleep(10)\nprint('slept')\n")
    w("script/03-syntax-error.py", "print('unterminated\nif True\n")
    w("script/04-runtime-error.py", "print('before')\nx = 1/0\nprint('never')\n")


def utilities():
    w("utilities/poi-good.txt", "-35.3632\t149.1652\thome pad\r\n-35.3700\t149.1700\tfield edge\r\n")
    w("utilities/poi-short-lines.txt", "only\ttwo\r\n\r\n-35.1\t149.1\tkept\r\n")
    w("utilities/poi-bad-number.txt", "-35.2\t149.2\tfirst ok\r\nNaNx\t149.3\tbad latitude\r\n-35.4\t149.4\tafter bad\r\n")


def plugins():
    w("plugins/zz-broken-plugin.cs", "using System;\nnamespace Broken { public class P : MissionPlanner.Plugin.Plugin { public override string Name { get { return 1; } } missing_token } }\n")


def sitl():
    (OUT / "sitl" / "default_params").mkdir(parents=True, exist_ok=True)
    # Mission Planner downloads a JSON-shaped vehicleinfo.py; the snapshot keeps the same data in vehicleinfo.json.
    shutil.copy(AP / "pysim" / "vehicleinfo.json", OUT / "sitl" / "vehicleinfo.py")
    shutil.copy(AP / "pysim" / "vehicleinfo.py", OUT / "sitl" / "snapshot-vehicleinfo-python-module.py")
    for f in ["copter.parm", "copter-heli.parm", "rover.parm"]:
        shutil.copy(AP / "default_params" / f, OUT / "sitl" / "default_params" / f)
    (OUT / "sitl" / "models").mkdir(parents=True, exist_ok=True)
    shutil.copy(AP / "models" / "plane.parm", OUT / "sitl" / "models" / "plane.parm")


if __name__ == "__main__":
    if OUT.exists():
        shutil.rmtree(OUT)
    for f in (manifest, firmware_xml, nofly, scripts, utilities, plugins, sitl):
        f()
    for p in sorted(OUT.rglob("*")):
        if p.is_file():
            print(p.relative_to(OUT), p.stat().st_size)
