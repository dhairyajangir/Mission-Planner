"""Read historical action timestamps, independent output samples and original sweep records."""
import csv
from datetime import datetime
from pathlib import Path
import re
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "ardupilot-source/ardupilot-master/libraries/AP_Motors"
DATA = ROOT / "sitl-evidence/motor-buttons"
SWEEP = ROOT / "sitl-evidence/frame-motor-sweep"


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def time_utc(value):
    # Page logger writes seven fractional digits. Observer timestamps resolve to a millisecond.
    return datetime.fromisoformat(value[:26] + "+00:00").timestamp()


def verify_frame(frame, cls, expected):
    sweep = [r for r in rows(SWEEP/"frame-sweep-sequences.csv") if r["frame"] == frame]
    assert len(sweep) == 6
    for n,r in enumerate(sweep,1):
        assert (r["frame_class"],r["frame_type"]) == (str(cls),"1")
        assert [r[key] for key in ("sequence","expected_servo_from_source","observed_servos_moved_20us_or_more")] == [str(n)]*3
    boot = (DATA/(f"sitl-{frame}.log")).read_text()
    defaults = [line for line in boot.splitlines() if "Loaded defaults" in line]
    assert defaults and "copter-single.parm" in defaults[0] and ("copter-coax.parm" in defaults[0]) == (cls == 9)
    assert "Starting sketch 'ArduCopter'" in boot
    log = (DATA/(frame+"-log.txt")).read_text(encoding="utf-8-sig")
    assert "PAGE motormax=8" in log
    assert not any(word in log for word in ("NO-BUTTON","ACTION-EXCEPTION","MESSAGEBOX"))
    entries = [(float(r["utc_epoch"]), tuple(int(r[f"servo{i}"]) for i in range(1,9)))
               for r in rows(DATA/(frame+"-servo-observer.csv"))]
    assert all(b[0]>a[0] for a,b in zip(entries,entries[1:]))
    groups = {}
    for stamp,event,tag in re.findall(r"^(\S+) ACTION-(START|RETURNED|END) motor:([5-8])$",log,re.M):
        key = int(tag),event
        assert key not in groups
        groups[key] = time_utc(stamp)
    assert len(groups) == 12
    baseline = [values for stamp,values in entries if stamp < groups[(5,"START")]-.5]
    assert len(baseline) >= 20
    idle = tuple(median(channel) for channel in zip(*baseline))
    result = []
    for tag,expected_count in zip(range(5,9),expected):
        start,end = groups[(tag,"START")],groups[(tag,"END")]
        assert start <= groups[(tag,"RETURNED")] < end
        assert "BUTTON text=Test motor "+chr(64+tag) in log
        sample = [(t,values) for t,values in entries if start <= t <= end]
        assert len(sample) == expected_count
        times = [start] + [t for t,values in sample] + [end]
        assert max(b-a for a,b in zip(times,times[1:])) < .12
        delta = tuple(max(abs(values[i]-idle[i]) for t,values in sample) for i in range(8))
        assert delta == tuple(100 if tag in (5,6) and i==tag else 0 for i in range(1,9))
        result.append((tag,len(sample),max(delta)))
    print(frame,result)


def verify():
    if not __debug__:
        raise RuntimeError("Use Python with assertions enabled")
    setup = (ROOT/"research-tools/run-motor-buttons-probe.ps1").read_text()
    assert "to see what the extra buttons 7 and 8" in setup and "vehicle has six test sequences" in setup
    assert "sitl-servo-observer.py" in setup
    page = (ROOT/"mission-planner-1.3.83-source/GCSViews/ConfigurationView/ConfigMotorTest.cs").read_text(encoding="utf-8-sig")
    sweep = (ROOT/"research-tools/sitl-frame-motor-sweep.py").read_text()
    assert "this.testMotor(motor, speed, time)" in page and "MAVLink.MAV_CMD.DO_MOTOR_TEST" in page
    assert "mavutil.mavlink.MAV_CMD_DO_MOTOR_TEST" in sweep
    for name in ("Single","Coax"):
        source = (SOURCE/f"AP_Motors{name}.cpp").read_text().split("::_output_test_seq(",1)[1].split("\n}",1)[0]
        assert re.findall(r"case (\d+):",source) == list("123456")
        assert re.search(r"default:\s*// do nothing\s*break;",source)
    verify_frame("singlecopter",8,[46,45,46,45])
    verify_frame("coaxcopter",9,[46,45,45,46])


if __name__ == "__main__":
    verify()
