"""Read the archived streams, checking byte ownership and decoder chunking without transmission."""
import hashlib
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "sitl-evidence/missionplanner-nonfinite-capture"
LIBS = ROOT / "ardupilot-source/ardupilot-master/libraries"
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "sitl-evidence/python"))
from pymavlink.dialects.v20 import ardupilotmega as mav

TEXT = [(0, b"0 0 0 AP_Logger_File: buffer size=204800\n"), (694, b"Init Gyro"),
        (925, b"*"), (1101, b"*\n")]


def decode(data, chunk):
    parser = mav.MAVLink(None)
    parser.robust_parsing = True
    offset, frames, other = 0, [], []
    for start in range(0, len(data), chunk):
        for event in parser.parse_buffer(data[start:start+chunk]) or []:
            if event.get_type() == "BAD_DATA":
                assert event.reason == "Bad prefix"
                payload = bytes(event.data)
                other.append((offset, payload))
            else:
                payload = bytes(event.get_msgbuf())
                frames.append((offset, payload))
            assert payload and data[offset:offset+len(payload)] == payload
            offset += len(payload)
    assert offset == len(data)
    return frames, other


def check_binary(proxy):
    elf = (ROOT/"sitl-evidence/archive-built/arducopter").read_bytes()
    assert hashlib.sha256(elf).hexdigest() == proxy["binary_sha256"] == "646e5b5a2d294a200dfeee25558963ca50141b6dc5c08c1dd6880607e0c35a57"
    assert b"AP_Logger_File: buffer size=%u\n\0" in elf and b"Init Gyro\0" in elf
    assert b"_ZN11GCS_MAVLINK4initEh\0" in elf
    # Instructions identified in the named GCS_MAVLINK::init symbol with llvm-objdump.
    assert elf[:6] == b"\x7fELF\x02\x01"
    phoff = struct.unpack_from("<Q", elf, 32)[0]
    stride,count = struct.unpack_from("<HH", elf, 54)
    for i in range(count):
        kind,flags,offset,virt,_,size,_,_ = struct.unpack_from("<IIQQQQQQ", elf, phoff+i*stride)
        if kind == 1 and flags & 1 and virt <= 0x172de4 and 0x172e22 <= virt+size:
            for addr,op in [(0x172de4,"bd03000000"),(0x172dff,"be30000000"),(0x172e07,"ff5010"),
                            (0x172e11,"be20000000"),(0x172e19,"ff5010"),(0x172e1c,"4080ed01"),(0x172e20,"75c7")]:
                assert elf[offset+addr-virt:].startswith(bytes.fromhex(op))
            break
    else:
        raise AssertionError("Executable segment missing")


def verify():
    if not __debug__:
        raise RuntimeError("Use Python with assertions enabled")
    proxy = json.loads((DATA/"proxy-result.json").read_bytes())
    record = json.loads((DATA/"decoded.json").read_bytes())["directions"]
    assert proxy["errors"] == [] and proxy["ended_by"] == "client_eof"
    for name in ("downlink","uplink"):
        blob = (DATA/(name+".bin")).read_bytes()
        assert len(blob) == record[name]["size"] == proxy["bytes"][name]
        assert hashlib.sha256(blob).hexdigest() == record[name]["sha256"] == proxy[name+"_sha256"]
        if name == "uplink":
            assert decode(blob,1)[1] == [] and record[name]["bad_data_records"] == 0
            continue
        assert len(blob) == 3744 and proxy["downlink_sha256"] == "a94e78a03311a53e8487863f769519d6b84e5291835e6b12fa521c8967ec3c45"
        expected = [(start+i,byte) for start,data in TEXT for i,byte in enumerate(data)]
        frames, singles = decode(blob,1)
        assert [n for n,_ in singles] == record[name]["bad_data_feed_offsets"]
        assert len(singles) == record[name]["bad_data_records"] == len(expected) == 53
        assert len(frames) == 106 and sum(len(f) for n,f in frames) == 3691
        for chunk,count in [(1,53),(16,6),(256,4),(len(blob),4)]:
            others, residual = decode(blob,chunk)
            assert others == frames and len(residual) == count
            assert [(n+i,c) for n,data in residual for i,c in enumerate(data)] == expected
            if count == 4:
                assert residual == TEXT
        print("106 identical frames, 3691 framed bytes and 53 other bytes in four runs")
    client = (DATA/"probe.log").read_text(encoding="utf-16")
    assert "0 0 0 AP_Logger_File: buffer size=204800" in client and " - Init Gyro**" in client
    gcs = (LIBS/"GCS_MAVLink/GCS_Common.cpp").read_text(encoding="utf-8")
    begin = gcs.index("for (uint8_t i=0; i<3; i++)",gcs.index("SiK radios that may be stuck"))
    loop = gcs[begin:gcs.index("}",begin)]
    assert loop.index("_port->write(0x30)") < loop.index("_port->write(0x20)")
    assert 'DEV_PRINTF("AP_Logger_File: buffer size=%u\\n"' in (LIBS/"AP_Logger/AP_Logger_File.cpp").read_text()
    gyro = (LIBS/"AP_InertialSensor/AP_InertialSensor.cpp").read_text()
    a = gyro.index('DEV_PRINTF("Init Gyro")')
    assert gyro.index('DEV_PRINTF("*")',a) < gyro.index('DEV_PRINTF("\\n")',a)
    assert "hal.console->printf(fmt, ## args)" in (LIBS/"AP_HAL/HAL.h").read_text()
    assert "&sitlSerial0Driver, /* console */" in (LIBS/"AP_HAL_SITL/HAL_SITL_Class.cpp").read_text()
    check_binary(proxy)


if __name__ == "__main__":
    verify()
