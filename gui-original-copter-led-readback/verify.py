"""Validate the preserved raw-grid edit against both independent links; never connects to a vehicle."""
import gzip
import hashlib
import json
from pathlib import Path
import runpy
import struct

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
records = runpy.run_path(str(REPO / "gui-original-copter-adsb-display/verify.py"))["records"]
frames = runpy.run_path(str(REPO / "gui-original-mono-flight-modes-save-restore-20261122/verify.py"))["frames"]
NAME = b"NTF_LED_BRIGHT"


def check(ok, description):
    if not ok:
        raise ValueError(description)


def readback(label):
    data = (HERE / f"led-{label}.bin").read_bytes()
    return [struct.unpack_from("<f", body)[0] for kind, src, seq, body in frames(data)
            if kind == 22 and src == (1, 1) and body[8:24].rstrip(b"\0") == NAME]


def verify():
    archive = json.loads((HERE / "archive-comparison.json").read_text())
    check(archive["release_files"] == 1317 and not archive["changed"] and not archive["missing"], "release integrity")
    check(archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9", "release ZIP")
    request = (HERE / "read-request.bin").read_bytes()
    dialect = runpy.run_path(str(REPO / "gui-original-copter-adsb-display/verify.py"))["mavlink"]
    query = dialect.MAVLink(None).decode(bytearray(request))
    check((query.get_type(), query.target_system, query.target_component, query.param_index, query.param_id) ==
          ("PARAM_REQUEST_READ", 1, 1, -1, NAME.decode()), "secondary request identity")

    writes, echoes, beats, armed = [], [], 0, 0
    for _, sid, cid, kind, body in records(gzip.decompress((HERE / "vehicle.tlog.gz").read_bytes())):
        if kind == 0 and (sid, cid) == (1, 1):
            beats += 1
            armed += bool(body[6] & 128)
        elif kind == 23 and sid == 255:
            check(body[4:6] == b"\1\1" and body[6:22].rstrip(b"\0") == NAME, "unexpected parameter write")
            writes.append(struct.unpack_from("<f", body)[0])
            check(len(writes) == len(echoes)+1, "previous write without echo")
        elif kind == 22 and (sid, cid) == (1, 1) and body[8:24].rstrip(b"\0") == NAME and len(writes) > len(echoes):
            val = struct.unpack_from("<f", body)[0]
            check(val == writes[-1], "write echo value")
            echoes.append(val)
    check(beats and not armed and writes == echoes == [2.0, 3.0], "session and ordered writes")
    observations = {key: readback(key) for key in ("filter-initial", "draft-two", "saved-two", "filter-reopened",
                                                   "draft-three", "saved-three", "filter-restored")}
    for key, expected in (("filter-initial", 3), ("draft-two", 3), ("saved-two", 3), ("filter-reopened", 2),
                          ("draft-three", 2), ("filter-restored", 3)):
        check(observations[key] == [expected, expected], f"two independent reads for {key}")
    log = (HERE / "release.log").read_text(errors="replace")
    raw_page = "Open MissionPlanner.GCSViews.ConfigurationView.ConfigRawParams Full Parameter List"
    basic = "Open MissionPlanner.GCSViews.ConfigurationView.ConfigSimplePids Basic Tuning"
    offset = 0
    for line in [raw_page, "Queue change NTF_LED_BRIGHT = 2", "setParam gotback NTF_LED_BRIGHT : 2", basic,
                 raw_page, "Queue change NTF_LED_BRIGHT = 3", "setParam gotback NTF_LED_BRIGHT : 3"]:
        offset = log.index(line, offset) + len(line)
    for name, content in (("windows-review-two.txt","NTF_LED_BRIGHT: 3 -> 2"),
                          ("windows-restore-review.txt","NTF_LED_BRIGHT: 2 -> 3")):
        check(content in (HERE/name).read_text(), name)
    hashes = json.loads((HERE / "reviewed-images.json").read_text())
    for name, value in hashes.items():
        check(hashlib.sha256((HERE / name).read_bytes()).hexdigest() == value, name)
    return dict(param_set_values=writes, echo_values=echoes, initial_reads=observations["filter-initial"],
                reopened_reads=observations["filter-reopened"], restored_reads=observations["filter-restored"],
                secondary_reads=observations, heartbeats=beats, armed_heartbeats=armed, release_files=archive["release_files"])


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
