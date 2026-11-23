"""Compare reported calibration fits with the Copter suite's parameter readbacks."""
import gzip
import re
from pathlib import Path

ARCHIVE = Path(__file__).resolve().parents[1] / "sitl-evidence" / "autotest"


def test_output(filename, test_name):
    with gzip.open(ARCHIVE / filename, "rt", encoding="utf-8", errors="replace") as stream:
        log = stream.read()
    start = log.index(f"########## {test_name} (")
    end = log.index(f'PASSED: "{test_name} (', start)
    return log[start:end]


def parameter_reads(text):
    pairs = re.findall(
        r"get_parameter\((COMPASS_\w+)\): PARAM_VALUE \{param_id : \1, param_value : ([\d.eE+-]+),", text
    )
    values = {}
    for key, value in pairs:
        number = float(value)
        assert key not in values or values[key] == number, key
        values[key] = number
    return values


def verify_reordering():
    log = test_output("Copter.log.gz", "SixCompassCalibrationAndReordering")
    stages = log.split("All 6 compass device IDs detected")
    assert len(stages) == 4
    expected_slots = [
        (97539, 131874, 263178, 97283, 97795, 98051),
        (97539, 131874, 97283, 263178, 97795, 98051),
        (97283, 97795, 98051, 97539, 263178, 131874),
    ]
    for stage, expected in zip(stages[:3], expected_slots):
        values = parameter_reads(stage)
        slots = tuple(values[f"COMPASS_DEV_ID{slot if slot > 1 else ''}"] for slot in range(1, 7))
        assert slots == expected
    for stage in stages[1:3]:
        reboot = stage.rindex("Reboot complete")
        warning = stage.index("AP: PreArm: Compass not calibrated", reboot)
        assert warning < stage.index("get_parameter(COMPASS_DEV_ID):")
    assert "SixCompassCalibrationAndReordering completed successfully" in stages[3]
    assert not re.search(r"get_parameter\(COMPASS_(?:OFS|DIA|ODI)", log)


def verify_copy_offsets():
    log = test_output("Copter-rerun1.log.gz", "CompassLearnCopyFromSIM")
    stages = log.split("Reboot complete")
    assert len(stages) == 4
    replies = re.compile(r"get_parameter\((COMPASS_OFS[23]?_[XYZ])\): PARAM_VALUE "
                         r"\{param_id : \1, param_value : ([\d.eE+-]+),")
    names = [f"COMPASS_OFS{slot}_{axis}" for slot in ("", "2", "3") for axis in "XYZ"]
    offsets = [120, -80, 60, -70, 110, -50, 90, 40, -100]
    copied = list(zip(names, offsets))
    earlier = [(name, value + 25) for name, value in copied]
    for stage, expected in zip(stages[1:3], [earlier + copied, copied]):
        assert [(name, float(value)) for name, value in replies.findall(stage)] == expected


def verify():
    log = test_output("Copter-rerun1.log.gz", "SITLCompassCalibration")
    cases = log.split("Preparing the vehicle for magcal")[1:]
    expected_ids = [{0, 1, 2}, {0}, {0, 1}, {0, 1, 2}]
    assert len(cases) == len(expected_ids)
    field_count = 0
    for case, active in zip(cases, expected_ids):
        before, after = case.split("Send acceptation and check value")
        reports, pending = before.split("Checking that value aren't changed without acceptation")
        saved = after.split("Received expected text: arm: compass calibrated requires reboot")[0]
        assert "COMMAND_ACK {command : 42425, result : 0," in saved
        failed = re.findall(r"Report: MAG_CAL_REPORT \{compass_id : (\d+), cal_mask : \d+, "
                            r"cal_status : 10, autosaved : 0, fitness : [^,]+, ofs_x : ([^,]+),", reports)
        assert len(failed) == len(active) and {int(sensor) for sensor, x in failed} == active
        assert all(float(x) != 0 for _, x in failed)
        pending_values, saved_values = parameter_reads(pending), parameter_reads(saved)
        seen = set()
        for report in re.findall(r"Report: [^\n]+MAG_CAL_REPORT \(id=192\)[^\n]*\(src=1/1\)[^\n]*\n((?:    [^\n]+\n)+)", reports):
            fields = dict(re.findall(r"^    (\w+): (\S+)", report, re.M))
            sensor = int(fields["compass_id"])
            assert sensor in active and sensor not in seen
            seen.add(sensor)
            assert int(fields["cal_mask"], 16) == sum(1 << n for n in active)
            assert fields["cal_status"] == "4" and fields["autosaved"] == "0"
            assert float(fields["ofs_x"]) != 0
            suffix = str(sensor + 1) if sensor else ""
            for label, param in [("ofs", "OFS"), ("diag", "DIA"), ("offdiag", "ODI")]:
                for axis in "xyz":
                    name = f"COMPASS_{param}{suffix}_{axis.upper()}"
                    assert pending_values[name] == (0 if label == "ofs" else 42), name
                    assert saved_values[name] == float(fields[f"{label}_{axis}"]), name
                    field_count += 1
        assert seen == active
    assert field_count == 81
    verify_reordering()
    verify_copy_offsets()
    return field_count


if __name__ == "__main__":
    print(f"{verify()} reported calibration components matched the suite client's reads after acceptance.")
    print("Verified six device-slot reads at each of three stages and both post-reorder warnings.")
