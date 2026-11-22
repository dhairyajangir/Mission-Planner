"""Verify the twelve November 22 page gaps against registration sites, the captured vehicle and original menu evidence."""
from collections import Counter
import csv
import json
from pathlib import Path
import re
import runpy
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
ARCHIVE=runpy.run_path(str(HERE/"inspect_release.py"))
PAGES=set(ARCHIVE["NAMES"])
INITIAL="mission-planner-1.3.83-source/GCSViews/InitialSetup.cs"
SOFTWARE="mission-planner-1.3.83-source/GCSViews/SoftwareConfig.cs"
CAPTURE="gui-original-copter-adsb-thread-samples/long-window"


def read(path):
    return (ROOT/path).read_text(encoding="utf-8-sig",errors="replace")


def csv_rows(path):
    with (ROOT/path).open(encoding="utf-8-sig",newline="") as csv_file:
        return list(csv.DictReader(csv_file))


def verify():
    rows=json.loads((HERE/"rows.json").read_text(encoding="utf-8"))
    ids={row["row_id"] for row in rows}
    assert len(rows)==12 and ids=={"mp-page:"+name for name in PAGES}
    current={r["row_id"]:r for r in csv_rows("coverage/matrix.csv") if r["row_id"].startswith("mp-page:")}
    assert len(current)==61 and ids<=current.keys()
    assert {r["row_id"] for r in current.values() if r["at_target"]!="yes"}<=ids
    named={r["page_type"] for r in csv_rows("coverage/copter-menu-capture-review.csv")}
    assert len(named)==33 and not named.intersection(PAGES) and all(current["mp-page:"+n]["at_target"]=="yes" for n in named)
    labels=Counter(r["classification"] for r in rows)
    assert labels=={"Other firmware family":5,"Custom display profile":2,"Platform restriction":1,
                    "Reachable on modern Copter":1,"Different parameter schema":1,"Earlier Copter firmware":1,"Different airframe":1}
    binary=(HERE/"release-il.txt").read_text()
    assert "b0e70e19-ad56-4dc7-bb0b-8e33a4ca21c0" in binary
    blocks={}
    for part in binary.split("PAGE ")[1:]:
        first=part.splitlines()[0]
        name=first.split()[0]
        view=first.split("MissionPlanner.GCSViews.")[1].split("::")[0]
        assert "ldtoken MissionPlanner.GCSViews.ConfigurationView."+name+"\n" in part
        assert "AddBackstageViewPage(" in part.splitlines()[-1]
        blocks[name,view]=part
    assert len(blocks)==13 and {name for name,view in blocks}==PAGES
    compiled_gates={("ConfigTradHeli4","InitialSetup"):"get_isHeli",("ConfigFrameType","InitialSetup"):"get_isCopter35plus",
        ("ConfigAntennaTracker","InitialSetup"):"get_isTracker",("ConfigREPL","InitialSetup"):"get_displayREPL",
        ("ConfigArduplane","SoftwareConfig"):"get_displayBasicTuning",("ConfigFriendlyParams","SoftwareConfig"):"get_displayStandardParams",
        ("ConfigFriendlyParamsAdv","SoftwareConfig"):"get_displayAdvancedParams",("ConfigOSD","SoftwareConfig"):"IsApplicable"}
    assert all(token in blocks[site] for site,token in compiled_gates.items())
    for row in rows:
        name=row["row_id"].split(":")[1]
        assert row["missing"].strip() and row["evidence"] and row["source"]
        anchors=[]
        for ref in row["source"]:
            path,number=ref.split("#L")
            anchors.append(read(path).splitlines()[int(number)-1])
        assert any("typeof("+name+")" in line for line in anchors)
        assert all((ROOT/path).is_file() for path in row["evidence"])

    setup=read(INITIAL).splitlines()
    config=read(SOFTWARE).splitlines()
    for source,conditions in ((setup,{76:"Firmwares.ArduTracker",81:"Firmwares.ArduCopter2",86:'Version.Parse("3.5")',
            91:"MAV_TYPE.HELICOPTER",187:"isHeli && gotAllParams",188:"!isCopter35plus",202:'ContainsKey("COMPASS_PRIO1_ID")',
            205:"else",207:"isConnected && gotAllParams",313:"isTracker",333:"Antenna.TrackerUI",340:"isAdvancedMode",
            349:"displayREPL",351:"isConnected"}),
        (config,{148:"gotAllParams",150:"BaseStream.IsOpen",173:"Firmwares.ArduPlane",175:"displayBasicTuning",186:"Firmwares.ArduRover",
            191:"Firmwares.ArduTracker",196:"displayStandardParams",201:"displayAdvancedParams",203:"null, true",
            206:"!Program.MONO && ConfigOSD.IsApplicable() && MainV2.DisplayConfiguration.displayOSD",223:"}",224:"}",
            231:"BaseStream.IsOpen",233:"Firmwares.Ateryx",236:"ConfigAteryxSensors",237:"ConfigAteryx)"})):
        assert all(token in source[number-1] for number,token in conditions.items())
    params=dict(csv.reader(read("sitl-evidence/setup-page-disabled-reasons/copter-all-parameters.csv").splitlines()))
    assert len(params)==1431 and float(params["COMPASS_PRIO1_ID"])==97539 and float(params["OSD_TYPE"])==0
    assert "ConfigFrameClassType Frame Type" in read("gui-original-copter-frame-calibration/release.log")
    assert "ConfigHWCompass2 Compass" in read("gui-original-copter-sensors/sensors-FjBlM50a/release.log")
    assert "ArduCopter V4.8.0-dev (15a10bb4)" in read(CAPTURE+"/release.log")
    assert "TotalReceived 1431 TotalReported 1431" in read(CAPTURE+"/release.log")
    tree=read(CAPTURE+"/windows-adsb-90.txt")
    assert "TCP5760-1-QUADROTOR" in tree and ">> Advanced" in tree
    assert "Antenna.TrackerUI" in named and "ConfigHWCompass2" in named and "ConfigFrameClassType" in named
    profile={r["fixture"]:r for r in csv_rows("copter-friendly-custom-profile/profiles.csv")}
    for preset in ("constructor","basic","advanced","custom-absent","custom-incomplete-xml"):
        assert profile[preset]["standard_params"]==profile[preset]["advanced_params"]=="False"
    assert all(profile["custom-xml"][k]=="True" for k in ("advanced","standard_params","advanced_params"))
    menu=read("gui-original-copter-friendly-params/sensors-5eLzDluK/windows-config.txt")
    assert "Basic Tuning" in menu and "Full Parameter List" in menu and "Standard Params" not in menu and "Advanced Params" not in menu
    disconnected=read("gui-original-advanced-warnings-route/recovered/windows-advanced.txt")
    assert "Terminal" in disconnected and "Script REPL" not in disconnected
    osd_source=read("mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigOSD.cs")
    assert 'StartsWith("OSD", StringComparison.OrdinalIgnoreCase)' in osd_source and "GetOSDSettings().Any()" in osd_source
    source_main=read("mission-planner-1.3.83-source/MainV2.cs")
    assert "BackstageView.Advanced = DisplayConfiguration.isAdvancedMode" in source_main and "DisplayConfiguration.displayAdvancedParams = false" in source_main
    assert "if (page.Advanced && !Advanced)" in read("mission-planner-1.3.83-source/ExtLibs/Controls/BackstageView/BackstageView.cs")
    assert "::MONO" in blocks["ConfigOSD","SoftwareConfig"]
    repl=read("mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigREPL.cs").splitlines()
    stop=read("mission-planner-1.3.83-source/ExtLibs/ArduPilot/AP_REPL.cs").splitlines()
    assert "new AP_REPL" in repl[29] and not any(".Start(" in line for line in repl[27:42])
    assert "AP_REPL.Stop();" in repl[47] and "MAV_CMD.SCRIPTING, 1" in stop[114] and "_cancellation.Cancel();" in stop[122]
    report=(HERE/"README.md").read_text(encoding="utf-8")
    assert set(re.findall(r"^## (mp-page:\w+)$",report,re.M))==ids
    for dest in re.findall(r"\]\(([^)]+)\)",report):
        assert (HERE/dest.split("#")[0]).is_file()
    components={}
    for label,path in [("offline","mission-planner-gui-faces/faces-index.csv"),("Copter","mission-planner-gui-faces/connected/faces-index.csv"),
                       ("Plane","mission-planner-gui-faces/connected-arduplane/faces-index.csv"),
                       ("Rover","mission-planner-gui-faces/connected-ardurover/faces-index.csv")]:
        data={r["page"]:r["status"] for r in csv_rows(path) if r["page"] in PAGES}
        assert set(data)==PAGES
        assert all(s=="ok" for n,s in data.items() if n not in {"ConfigFriendlyParams","ConfigFriendlyParamsAdv"})
        components[label]=data
    assert set(components["offline"].values())=={"ok"}
    assert components["Copter"]["ConfigFriendlyParams"]==components["Copter"]["ConfigFriendlyParamsAdv"]=="timeout"
    return {"page_rows":len(current),"named_roster":len(named),"audited_types":len(PAGES),"registration_sites":len(blocks),
            "currently_at_target":sum(r["at_target"]=="yes" for r in current.values()),
            "now_verified_since_audit":sorted(i for i in ids if current[i]["at_target"]=="yes"),"classifications":dict(labels)}


if __name__=="__main__":
    if sys.argv[1:]==["--replay-il"]:
        assert ARCHIVE["release_il"]()==(HERE/"release-il.txt").read_text()
    print(json.dumps(verify(),indent=2))
