"""Offline review of selected vehicle-reported measurements from commit d1a7cd7f."""
import csv
import hashlib
import json
from pathlib import Path
import statistics
import struct

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BATCH = ROOT / "sitl-evidence/surface-fault-batch-d"
# MAVLink common message CRC extras, restricted to the records used below.
EXTRA = {0:50, 22:220, 36:222, 74:20, 77:143, 253:83}


def crc(data):
    accumulator = 65535
    for b in data:
        low = (accumulator & 255) ^ b
        low ^= (low << 4) & 255
        accumulator = (accumulator >> 8) ^ (low << 8) ^ (low << 3) ^ (low >> 4)
    return accumulator


def wire(raw):
    packets = []
    pos = 0
    while pos < len(raw):
        timestamp = int.from_bytes(raw[pos:pos+8], "big") / 1e6
        pos += 8
        assert raw[pos] == 253
        body = pos+10
        end = body+raw[pos+1]
        kind = int.from_bytes(raw[pos+7:body], "little")
        if raw[pos+5:pos+7] == b"\x01\x01" and kind in EXTRA:
            assert crc(raw[pos+1:end]+bytes([EXTRA[kind]])) == int.from_bytes(raw[end:end+2],"little")
            packets.append((timestamp, kind, raw[body:end].ljust(51, b"\x00")))
        pos = end + 2 + (13 if raw[pos+2] & 1 else 0)
    assert pos == len(raw)
    return packets


class Session:
    def __init__(self, name, model):
        folder = BATCH / name
        record = json.loads((folder/"events.json").read_text())
        self.events = record["events"]
        assert record["cmd"][record["cmd"].index("--model")+1] == model
        assert self.events[-1]["event"] == "stopped" and self.events[-1]["code"] == 0
        with (folder/"samples.csv").open(newline="") as stream:
            self.rows = list(csv.DictReader(stream))
        self.frames = wire((folder/"mavlink.tlog").read_bytes())
        first = next(t for t,k,_ in self.frames if k==0)
        connect = next(e["t"] for e in self.events if e["event"]=="connected")
        self.origin = first-connect

    def align_text(self, text):
        received = next(t for t,k,p in self.frames if k==253 and p[1:51].split(b"\x00")[0].decode()==text)
        observer = next(e["t"] for e in self.events if e.get("text")==text)
        origin = received-observer
        assert abs(origin-self.origin)<.15
        self.origin = origin

    def select(self, kind, lo, hi):
        return [p for t,k,p in self.frames if k==kind and lo<=t-self.origin<=hi]

    def outputs(self, lo, hi):
        return [struct.unpack_from("<8H",p,4) for p in self.select(36,lo,hi) if p[20]==0]

    def acks(self, lo, hi):
        return [p[2] for p in self.select(77,lo,hi) if int.from_bytes(p[:2],"little")==209]


def motor(name):
    rover = name=="rv-mt"
    session = Session(name, "rover" if rover else "vectored")
    rows = json.loads((BATCH/name/"cases.json").read_text())
    control = next(x for x in rows if x["case"].startswith("baseline"))
    challenge = next(x for x in rows if ("main sail" in x["case"] if rover else x["case"].startswith("disarmed")))
    refusal = challenge["texts"][0]
    session.align_text(refusal)
    start = next(e["t"] for e in session.events if e["phase"].endswith(control["case"]) and e["event"]=="phase")
    end = next(e["t"] for e in session.events if e.get("case")==control["case"] and e["event"]=="case_result")
    # Use the interior of the baseline measurement for the Sub and the whole output pulse for Rover.
    control_acks = session.acks(start-.05,end)
    assert control_acks and set(control_acks)=={0}
    output_index = 2 if rover else 0
    measured = [p[output_index] for p in session.outputs(start+.1,end-.1)]
    assert measured and max(measured)==control["max_pwm"][f"s{output_index+1}"]
    obs = next(e for e in session.events if e.get("text")==refusal)
    t=obs["t"]
    declined = session.acks(t-.30,t+.30)
    assert 4 in declined and challenge["ack"]==4
    if not rover:
        recent = session.select(0,t-1.5,t)
        assert recent and not recent[-1][6] & 128
        known = session.select(0,start-1.5,end)
        assert any(p[6] & 128 for p in known)
    switched = session.outputs(t-.05,t+.5)
    assert len(switched)>=3 and all(p==tuple(challenge["last_pwm"][f"s{i}"] for i in range(1,9)) for p in switched)
    assert max(measured) > switched[0][output_index]
    return {"case":name,"normal_peak_us":max(measured),"refused_output_us":switched[0][output_index],
            "refusal_text":refusal,"raw_refusal_output_frames":len(switched)}


def blimp_frame():
    session=Session("bl-frame","blimp")
    results=[e for e in session.events if e["event"]=="frame_result"]
    cases=json.loads((BATCH/"bl-frame"/"cases.json").read_text())
    assert len(results)==len(cases)==6
    findings=[]
    for i,(e,case) in enumerate(zip(results,cases)):
        t=e["t"]
        raw=session.outputs(t-2.5,t-.15)
        samples=[r for r in session.rows if t-2.5<float(r["t"])<t and r["s4"]]
        assert len(raw)>7 and samples
        comparison=next(v for k,v in case.items() if k.startswith("rc1_"))
        if i in (0,len(cases)-1):
            assert max(p[3] for p in raw)-min(p[3] for p in raw)>500
            assert len({r["s4"] for r in samples})>1
            assert comparison["max_pwm"]["s4"]>comparison["min_pwm"]["s4"]
            findings.append("fourth output varied")
        else:
            assert case["frame_class"]!=cases[0]["frame_class"] and all(not any(p) for p in raw)
            assert all(r[f"s{j}"]=="0" for r in samples for j in range(1,9))
            assert all(x==0 for x in comparison["max_pwm"].values())
            findings.append("eight outputs zero")
    assert cases[0]["readback"]==cases[-1]["readback"]
    return findings


def blimp_feedback():
    session=Session("bl-fail","blimp-motor")
    edits=[e for e in session.events if e["event"]=="param_set" and e["name"]=="SIM_ENGINE_FAIL"]
    assert len(edits)==2
    stamps=[]
    for e in edits:
        assert e["readback"]==e["sent"]
        ts=[t for t,k,p in session.frames if k==22 and p[8:24].split(b"\x00")[0]==e["name"].encode()
            and struct.unpack_from("<f",p)[0]==e["readback"]]
        assert len(ts)==1 and abs(ts[0]-session.origin-e["t"])<.15
        stamps.append(ts[0]-session.origin)
    stop=next(e["t"] for e in session.events if e["event"]=="phase" and e["phase"]=="stop")
    outputs=[]
    speeds=[]
    for t in [*stamps,stop]:
        outputs.append(set(session.outputs(t-1.25,t-.15)))
        values=[struct.unpack_from("<f",p,4)[0] for p in session.select(74,t-1.25,t-.15)]
        assert values
        speeds.append(round(statistics.median(values),2))
    assert len(outputs[0])==1 and outputs[0]==outputs[1]==outputs[2]
    assert speeds[1]<speeds[0] and speeds[1]<speeds[2]
    return {"stable_output_samples":True,"groundspeed_median_m_s":speeds}


def check():
    manifest=json.loads((HERE/"inputs.json").read_text())
    for name,expected in manifest.items():
        raw=(ROOT/name).read_bytes()
        if not name.endswith(".tlog"):
            raw=raw.replace(b"\r\n",b"\n")
        assert hashlib.sha256(raw).hexdigest()==expected,name
    return {"rover":motor("rv-mt"),"sub":motor("sb-mt"),"blimp_frame":blimp_frame(),"blimp_motor":blimp_feedback()}


if __name__=="__main__":
    print(json.dumps(check(),indent=2))
