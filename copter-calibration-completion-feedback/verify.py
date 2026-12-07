"""Read the three archived vehicle-to-client streams and their client transcripts."""
from collections import Counter
from hashlib import sha256
from itertools import groupby
from pathlib import Path
import sys

ARCHIVES = Path(__file__).resolve().parents[1] / "sitl-evidence"
sys.path.insert(0, str(ARCHIVES / "python"))
from pymavlink.dialects.v20 import ardupilotmega as mav

CAPTURES = {
    "full": "a5fea0976271fc2bdb2125b2b8d999169e6844f421628620fed2298614e09760",
    "step": "34899558c56e51b46f31da9da99bbd5c81ca72ce7693dfa995e69e2e891f5779",
    "armed_observed": "f53c48f07fd0f22aefe3770d4d0a6a2b51f501e3029b86ca2015e6544c7e3f76",
}


def inspect(case):
    folder = ARCHIVES / ("command-ack-calibration_" + case)
    data = (folder / "to_client_output.bin").read_bytes()
    assert sha256(data).hexdigest() == CAPTURES[case]
    decoder = mav.MAVLink(None)
    decoder.robust_parsing = True
    frames = decoder.parse_buffer(data)
    vehicle = [(i, m) for i, m in enumerate(frames) if (m.get_srcSystem(), m.get_srcComponent()) == (1, 1)]
    start, = [(i, m) for i, m in vehicle if m.get_type() == "COMMAND_ACK"
              and m.command == mav.MAV_CMD_PREFLIGHT_CALIBRATION]
    text = [(i, m) for i, m in vehicle if m.get_type() == "STATUSTEXT"]
    barometers = [m.text for i, m in text if i < start[0] and m.text.startswith("Barometer ")]
    assert barometers == ["Barometer 1 calibration complete", "Barometer 2 calibration complete"]
    positions = [(i, m) for i, m in vehicle if getattr(m, "command", None) == mav.MAV_CMD_ACCELCAL_VEHICLE_POS]
    prompts = [m.param1 for i, m in positions if m.get_type() == "COMMAND_LONG"]
    prompt_groups = [(pose, len(list(group))) for pose, group in groupby(prompts)]
    acknowledgments = [(i, m.result) for i, m in positions if m.get_type() == "COMMAND_ACK"]
    successful = [(i, m) for i, m in text if m.text == "Calibration successful"]
    transcript = (folder / "probe.log").read_text(encoding="utf-8", errors="replace")

    if case == "armed_observed":
        assert start[1].result == mav.MAV_RESULT_FAILED and not positions and not successful
        refusal, = [(i, m) for i, m in text if m.text == "Disarm to allow calibration"]
        assert refusal[0] == start[0] + 1 and refusal[1].severity == mav.MAV_SEVERITY_NOTICE
        assert "PREFLIGHT_CALIBRATION_RETURN=True" in transcript and "PREFLIGHT_ACK_RESULT=4" in transcript
        assert refusal[1].text in transcript
        return

    assert start[1].result == mav.MAV_RESULT_ACCEPTED
    if case == "step":
        assert prompt_groups == [(1, 4), (2, 1)] and not successful
        assert [result for _, result in acknowledgments] == [mav.MAV_RESULT_FAILED, mav.MAV_RESULT_ACCEPTED]
        assert frames[-1].get_type() == "COMMAND_LONG" and frames[-1].param1 == 2
        assert "POSITION_REQUEST=2 PHASE=2" in transcript
        return

    assert prompt_groups == [(pose, 5) for pose in range(1, 7)] and len(acknowledgments) == 6
    assert all(result == mav.MAV_RESULT_ACCEPTED for _, result in acknowledgments)
    terminal, = successful
    assert terminal[0] == len(frames) - 1 and terminal[1].severity == mav.MAV_SEVERITY_CRITICAL
    between = frames[acknowledgments[-1][0] + 1:terminal[0]]
    assert Counter(m.get_type() for m in between) == {"PARAM_VALUE": 26, "HEARTBEAT": 1, "TIMESYNC": 1, "STATUSTEXT": 1}
    assert between[-1].text.startswith("Trim OK:")
    assert "STATUS=Calibration successful\nRESULT=SUCCESS_TEXT" in transcript


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    for name in CAPTURES:
        inspect(name)
    print("Full: 30 prompts, 6 accepted position replies, 29 intervening frames, then success text.")
    print("Partial: failed then accepted position acknowledgement, next prompt, no success text. "
          "Rejected start: failed ACK, refusal text, no position prompt.")
