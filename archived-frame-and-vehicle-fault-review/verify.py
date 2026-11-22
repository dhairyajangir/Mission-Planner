"""Read completed case records, their recorded telemetry and the input hash manifest."""
from collections import Counter
import csv
import gzip
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
EVIDENCE = ROOT / "sitl-evidence"
inputs = {}


def member(path):
    raw = path.read_bytes()
    inputs[path.relative_to(ROOT).as_posix()] = hashlib.sha256(raw).hexdigest()
    return raw


def unpack(path):
    return json.loads(member(path))


def table(path):
    return list(csv.DictReader(member(path).decode("utf-8-sig").splitlines()))


def record(batch, name):
    folder = EVIDENCE / batch / name
    meta = unpack(folder / "events.json")
    events = meta["events"]
    plane = batch.startswith("plane")
    if plane:
        assert meta["exit_code"] == 0
    else:
        assert events[-1]["event"] == "stopped" and events[-1]["code"] == 0
    samples = table(folder / ("timeseries.csv" if plane else "samples.csv"))
    assert all(float(x["t"]) <= float(y["t"]) for x,y in zip(samples,samples[1:]))
    model = meta["cmd"][meta["cmd"].index("--model")+1]
    return folder, meta, events, samples, model


def flight(name):
    folder, meta, events, samples, model = record("copter-fault-batch-b", name)
    assert model == ("heli" if name == "hl-rotor" else name[3:])
    assert any(e["event"] == "takeoff" for e in events)
    edits = [e for e in events if e["event"]=="param_set" and e["name"]=="SIM_ENGINE_FAIL"]
    assert all(e["sent"] == e["readback"] for e in edits)
    fault = next(e for e in edits if e["readback"]>0)
    recovered = next(e for e in edits if e["t"]>fault["t"] and e["readback"]==0)
    normal = [r for r in samples if float(r["t"])<fault["t"] and r["armed"]=="True"]
    perturbed = [r for r in samples if fault["t"]<float(r["t"])<recovered["t"] and r["phase"]==fault["phase"]]
    assert float(normal[-1]["alt"])>5 and len(perturbed)>10
    info, = meta["dataflash"]
    raw = gzip.decompress(member(folder / info["file"]))
    assert raw.startswith(b"\xa3\x95\x80") and len(raw)==info["raw_bytes"]
    assert hashlib.sha256(raw).hexdigest()==info["raw_sha256"]
    outcome = next(e["result"] for e in events if e["event"]=="end")
    return {"model":model, "samples":len(samples), "samples_during_first_fault":len(perturbed),
            "reported_end":outcome, "raw_onboard_bytes":len(raw)}


def reboot():
    _, _, events, samples, model = record("copter-fault-batch-b", "ts-tailsitter")
    assert model=="quadplane-copter_tailsitter"
    def find(kind, phase, **properties):
        return next(e["t"] for e in events if e["phase"]==phase and e["event"]==kind
                    and all(e.get(k)==v for k,v in properties.items()))
    phases = [e["phase"] for e in events if e["event"]=="reboot_sent"]
    baseline = phases[0]
    assert find("reboot_sent",baseline)<find("connected",baseline)<find("attitude_after_boot",baseline)
    denied = next(e for e in events if e["event"]=="arm" and e["ok"] is False)
    phase = denied["phase"]
    assert find("param_set",phase)<=find("reboot_sent",phase)<find("connected",phase)
    assert find("connected",phase)<find("text",phase,text="Config Error: fix problem then reboot")<denied["t"]
    good = next(e for e in events if e["event"]=="arm" and e["ok"] is True and "restored" in e["phase"])
    assert denied["t"]<find("reboot_sent",good["phase"])<find("connected",good["phase"])<good["t"]
    assert any(r["phase"]==good["phase"] and r["armed"]=="True" for r in samples)
    reported = [r["armed"] for r in samples if r["phase"]==phase and r["armed"]]
    assert reported and set(reported)=={"False"}
    return {"model":model,"ordinary_postboot_attitude_s":find("attitude_after_boot",baseline),
            "fault_refused_s":denied["t"],"restored_accepted_s":good["t"],"samples":len(samples)}


def ground(name):
    _, _, events, samples, model = record("copter-fault-batch-b",name)
    assert any(e["event"]=="arm" and e["ok"] is False for e in events)
    assert any(e["event"]=="collective_sweep" for e in events)
    assert not any(e["event"]=="takeoff" for e in events)
    maximum=max(float(r["alt"]) for r in samples if r["alt"])
    assert maximum<1
    return {"model":model,"maximum_reported_altitude_m":maximum,"samples":len(samples)}


def crc(data):
    result=0xffff
    for value in data:
        low=value ^ (result & 255)
        low ^= (low << 4) & 255
        result=(result >> 8) ^ (low << 8) ^ (low << 3) ^ (low >> 4)
    return result


def wire(path):
    stream = gzip.decompress(member(path))
    pos=0
    fixes, statuses, modes = Counter(), [], Counter()
    extras={0:50,24:24,253:83}
    while pos<len(stream):
        pos+=8
        magic=stream[pos]
        assert magic in (253,254)
        size=stream[pos+1]
        if magic==253:
            start=pos+10
            source=stream[pos+5:pos+7]
            packet_type=int.from_bytes(stream[pos+7:start],"little")
            sig=13 if stream[pos+2]&1 else 0
        else:
            start=pos+6
            source=stream[pos+3:pos+5]
            packet_type=stream[pos+5]
            sig=0
        end=start+size
        if packet_type in extras and source==b"\x01\x01":
            assert crc(stream[pos+1:end]+bytes([extras[packet_type]]))==int.from_bytes(stream[end:end+2],"little")
            payload=stream[start:end].ljust(51,b"\x00")
            if packet_type==24: fixes[payload[28]]+=1
            if packet_type==0: modes[int.from_bytes(payload[:4],"little")]+=1
            if packet_type==253: statuses.append(payload[1:51].split(b"\x00")[0].decode("ascii","replace"))
        pos=end+2+sig
    assert pos==len(stream)
    return fixes,statuses,modes


def plane(name):
    folder, _, events, samples, model = record("plane-fault-batch-c",name)
    fixes, statuses, modes=wire(folder/"mavlink.tlog.gz")
    assert model==("plane-vtail" if name=="arspd-vtail" else "plane")
    param="SIM_GPS1_ENABLE" if name=="gps-modes" else "SIM_ARSPD_FAIL"
    edits=[e for e in events if e["event"]=="param" and e["name"]==param and e["sent"] is not None]
    assert all(float(e["sent"])==e["readback"] for e in edits)
    first, clear=edits[:2]
    between=[r for r in samples if first["t"]<float(r["t"])<clear["t"]]
    assert between and all(r["armed"]=="True" for r in between)
    if name=="gps-modes":
        assert [e["readback"] for e in edits]==[0,1]
        changes=[e for e in events if first["t"]<e["t"]<clear["t"] and e["event"]=="mode_request" and e["acks"]==[0]]
        assert {e["mode_after"] for e in changes}=={"LOITER","GUIDED","RTL","CRUISE","AUTO"}
        assert len({r["mode"] for r in between})>=5 and min(int(r["gps_fix"]) for r in between if r["gps_fix"])<=1
        assert 6 in fixes and (0 in fixes or 1 in fixes)
        assert {7,10,11,12,15}.issubset(modes)
        return {"model":model,"samples":len(samples),"accepted_modes_during_loss":len(changes),
                "wire_autopilot_heartbeats":sum(modes.values())}
    assert first["readback"]!=0 and clear["readback"]==0
    fail="Airspeed sensor 1 failure. Disabling"
    restore="Airspeed sensor 1 now OK. Re-enabled"
    assert fail in statuses and restore in statuses[statuses.index(fail)+1:]
    assert any(e.get("text")==fail and first["t"]<e["t"]<clear["t"] for e in events)
    assert any(e.get("text")==restore and clear["t"]<e["t"] for e in events)
    assert {r["arspd_healthy"] for r in between}=={"True"}
    assert any(r["arspd_healthy"]=="True" for r in samples if float(r["t"])>clear["t"])
    return {"model":model,"samples":len(samples),"wire_failure_reports":statuses.count(fail),
            "wire_reenabled_reports":statuses.count(restore),"wire_autopilot_heartbeats":sum(modes.values())}


def run():
    return {"multicopter":{n:flight(n) for n in ("mf-X","mf-hexa","mf-octa","mf-y6","mf-tri")},
            "helicopter_flight":flight("hl-rotor"),"tailsitter":reboot(),
            "ground_configuration":{n:ground(n) for n in ("hv-heli","hv-heli-dual","hv-heli-quad")},
            "plane":{n:plane(n) for n in ("gps-modes","arspd-plane","arspd-vtail")}}


if __name__=="__main__":
    result=run()
    reports={"observations.json":result,"inputs.json":dict(sorted(inputs.items()))}
    if sys.argv[1:]==["--record"]:
        for file, content in reports.items():
            (HERE/file).write_text(json.dumps(content,indent=2)+"\n",encoding="utf-8")
    else:
        assert len(sys.argv)==1
        for file, content in reports.items():
            assert json.loads((HERE/file).read_text(encoding="utf-8"))==content
    print(f"Verified {len(inputs)} archived inputs across 13 completed cases.")
