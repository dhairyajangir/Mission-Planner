"""Replay the stock HUD frame, release and wire evidence offline."""
import hashlib
import json
from pathlib import Path
import runpy
import xml.etree.ElementTree as ET

from PIL import Image

HERE = Path(__file__).resolve().parent
SIM = "24afb2e186bcdf66c66d7cb5b88fb7afeaa2a0b89bf63c9d58e4fb2029ac2b54"


def verify_preconnection():
    for name in ("observed", "poststartup", "dialog-verified", "retained"):
        folder = HERE / name
        archive = json.loads((folder / "archive-comparison.json").read_text())
        assert archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
        assert archive["matching"] == archive["release_files"] == 1317
        assert archive["changed"] == archive["missing"] == []
        assert SIM + "  /sim/arducopter" in (folder / "observation.log").read_text()
        events = (folder / "link.log").read_text().splitlines()
        assert len(events) == 1 and events[0].endswith(" LISTEN 0")
        assert not list(folder.glob("*.bin.gz"))
    first = HERE / "observed"
    assert (first / "startup.png").read_bytes() == (first / "blocked.png").read_bytes()
    assert (first / "actions.log").read_text().strip().endswith("capture blocked")
    second = HERE / "poststartup"
    assert (second / "actions.log").read_text().strip().endswith("click connection toolbar")
    titles = (second / "blocked-window-titles.txt").read_text()
    assert '"remote host"' in titles and '"remote Port"' not in titles
    assert "awk: command not found" in (HERE / "dialog-verified/observation.log").read_text()
    fourth = HERE / "retained"
    assert "capture missing-host-1" in (fourth / "actions.log").read_text()
    assert '"remote host"' not in (fourth / "missing-host-1-titles.txt").read_text()
    log = (second / "release-excerpt.log").read_text()
    assert "appload time" in log and "We are connecting to TCP 115200" in log
    for image, digest in [(first / "blocked.png", "1eed0a8331def6d84079b4f7647a267bf94f2c2a06d20a7ab1f381f42cc10528"),
                          (second / "blocked-window.png", "ba412ff0fdd77f03d2d31495d910aa8d69ca8c521675467fcb10e58c9dca6fe2")]:
        assert hashlib.sha256(image.read_bytes()).hexdigest() == digest
        with Image.open(image) as frame:
            assert frame.size == (1280,800)
    return {"preconnection_attempts": 4, "release_files_each": 1317, "remote_host_dialogs": 1,
            "accepted_sessions": 0, "performed_interruptions": 0, "observed_reconnections": 0}


def verify():
    precursor = verify_preconnection()
    decode = runpy.run_path(str(HERE / "wire.py"))["decode"]
    baseline = HERE / "autoconnect"
    folder = HERE / "visible-hud"
    for capture in (baseline, folder):
        archive = json.loads((capture / "archive-comparison.json").read_text())
        assert archive["archive_sha256"] == "ff3694f7a9038caf756545049dd7aef74e3d0d8fe3586e87aa881045704dd6f9"
        assert archive["matching"] == archive["release_files"] == 1317
        assert not archive["changed"] and not archive["missing"]
        assert SIM + "  /sim/arducopter" in (capture / "observation.log").read_text()
        endpoint, = json.loads(ET.parse(capture / "initial-user-config.xml").findtext("AutoConnect"))
        assert endpoint["Enabled"] and endpoint["Port"] == 5775
        assert (endpoint["ConfigString"], endpoint["Direction"], endpoint["Format"], endpoint["Protocol"]) == (
            "127.0.0.1", "Outbound", "MAVLink", "Tcp")
    prefix_events = [line.split(maxsplit=1)[1] for line in (baseline / "link.log").read_text().splitlines()]
    assert prefix_events == ["LISTEN 0", "GUI_SESSION 1"]
    baseline_wire = decode(baseline / "down-1.bin.gz")
    assert baseline_wire["vehicle_heartbeats"] == 405 and baseline_wire["armed_heartbeats"] == 0

    def events(name):
        return [(detail, float(stamp)) for stamp, detail in
                (line.split(maxsplit=1) for line in (folder / name).read_text().splitlines())]

    relay = events("link.log")
    assert [name for name, _ in relay] == [
        "LISTEN 0", "GUI_SESSION 1", "WITHHOLD 1", "CLOSE_GUI 1",
        "ENABLE_NEW_GUI 2", "GUI_SESSION 2", "OBSERVATION_END 2"]
    listen, first, hold, close, enable, second, end = [stamp for _, stamp in relay]
    actions = dict(events("actions.log"))
    timeline = [listen, first, actions["capture healthy"], hold, actions["capture stale"], close,
                actions["capture closed"], enable, actions["click connection toolbar"],
                actions["capture host-1-input"], actions["capture port-1-input"], second,
                actions["capture restored"], actions["capture confirmed"], end]
    assert all(a < b for a, b in zip(timeline, timeline[1:]))
    stock_log = (folder / "release-excerpt.log").read_text()
    assert stock_log.count("TCP Open 127.0.0.1 5775") == stock_log.count("HB Selection 1-1 seen 2") == 2
    assert stock_log.count("TCP Close 127.0.0.1 5775") == 1
    screenshots = {
        "healthy": "53c69319e0f37e7174980891ff471619ba35bdc794752dacfebc66961dbf4e35",
        "stale": "586b2562ebbaac2c9a06bf2fa1610090698229522f4af516ec9e6ae6b2499c77",
        "closed": "a0dc991385cf1e767768be82dc2f6352dcf52f1faff562d7f63e3b40f08841b1",
        "restored": "6e6b8f8dc5448888280134a7b6d7cbce37ab154d62488a4c7497947f048dac92",
        "confirmed": "9f757fc7118ef644e52f8e16a812d619734b26fb818d01e79cd8fcfd9a4243e8",
    }
    clocks = {}
    for stage, digest in screenshots.items():
        image = folder / (stage + ".png")
        assert hashlib.sha256(image.read_bytes()).hexdigest() == digest
        with Image.open(image) as frame:
            assert frame.size == (1280, 800)
            rgb = frame.convert("RGB")
            colors = {color: n for n, color in rgb.crop((337, 168, 385, 180)).getcolors(576)}
            hue_counts = colors.get((0, 128, 0), 0), colors.get((255, 0, 0), 0)
            assert hue_counts == ((0, 37) if stage in ("stale", "closed") else (52, 0))
            clocks[stage] = rgb.crop((322, 180, 385, 193)).tobytes()
    assert clocks["stale"] == clocks["closed"]
    assert len(set(clocks.values())) == 4
    down = [decode(folder / f"{name}.bin.gz") for name in ("down-1", "during-1", "down-2")]
    assert [d["vehicle_heartbeats"] for d in down] == [16, 38, 22]
    assert all(d["armed_heartbeats"] == 0 for d in down)
    assert [d["bad_data"] for d in down] == [5, 0, 0]
    assert [(d["attitude_first_ms"], d["attitude_last_ms"]) for d in down] == [
        (2622, 13372), (14884, 52884), (53134, 74134)]
    expected_uplink = {"REQUEST_DATA_STREAM", "COMMAND_LONG", "HEARTBEAT", "STATUSTEXT",
                       "AUTOPILOT_VERSION_REQUEST", "TIMESYNC", "FILE_TRANSFER_PROTOCOL"}
    for session in (1, 2):
        uplink = decode(folder / f"up-{session}.bin.gz")
        assert set(uplink["counts"]) == expected_uplink
        assert uplink["commands"] == {512: 5, 520: 1, 42428: 2}
        assert uplink["bad_data"] == 0
    return {"preconnection_attempts": precursor["preconnection_attempts"], "release_files_each": 1317,
            "baseline_disarmed_heartbeats": baseline_wire["vehicle_heartbeats"], "accepted_sessions": 2,
            "performed_interruptions": 1, "observed_reconnections": 1,
            "initial_disarmed_heartbeats": down[0]["vehicle_heartbeats"],
            "gap_disarmed_heartbeats": down[1]["vehicle_heartbeats"],
            "restored_disarmed_heartbeats": down[2]["vehicle_heartbeats"],
            "stale_observation_after_withhold_s": round(actions["capture stale"] - hold, 3),
            "second_session_after_withhold_s": round(second - hold, 3)}


if __name__ == "__main__":
    print(verify())
