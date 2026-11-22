"""Extract the legacy APM:Copter V3.4-dev parameter cache from the archived Swift fixture tlog."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "sitl-evidence/python"))
from pymavlink import mavutil  # noqa: E402

TLOG = REPO / "ardupilot-source/ardupilot-master/modules/mavlink/pymavlink/generator/swift/Tests/MAVLinkTests/Testdata/flight.tlog"


def extract():
    log = mavutil.mavlink_connection(str(TLOG), robust_parsing=True)
    params, count, version = {}, None, None
    while True:
        msg = log.recv_match(type=["PARAM_VALUE", "STATUSTEXT"])
        if msg is None:
            break
        if msg.get_srcSystem() != 1 or msg.get_srcComponent() != 1:
            continue
        if msg.get_type() == "STATUSTEXT":
            if "Copter" in msg.text and version is None:
                version = msg.text
            continue
        params.setdefault(msg.param_index, [msg.param_id, msg.param_value, msg.param_type])
        count = msg.param_count
    rows = [params[i] for i in sorted(params)]
    assert count == len(rows) == 491 and sorted(params) == list(range(491)), (count, len(rows))
    names = {r[0] for r in rows}
    assert "FRAME" in names and "FRAME_CLASS" not in names and "COMPASS_PRIO1_ID" not in names
    return {"source": str(TLOG.relative_to(REPO)).replace("\\", "/"), "version_text": version,
            "params": [{"name": n, "value": v, "type": t} for n, v, t in rows]}


if __name__ == "__main__":
    out = HERE / "copter-3.4-params.json"
    out.write_text(json.dumps(extract(), indent=1) + "\n", encoding="utf-8", newline="\n")
    print(out)
