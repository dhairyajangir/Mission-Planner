"""Print the mission-protocol messages and STATUSTEXT of a pymavlink tlog written by custom-gcs-fault-injection.py, with seconds from the first message.

    python3 custom-gcs-fault-tlog-dump.py <file.tlog> > <file>-mission.txt

The tlog holds every message the ground side received, including ones the prototype's recv_match type filters discarded (for example a MISSION_ACK
arriving while download() waits only for MISSION_COUNT). Telemetry types are left out.
"""
import sys

from pymavlink import mavutil

conn = mavutil.mavlink_connection(sys.argv[1])
t0 = None
while True:
    msg = conn.recv_match(blocking=False)
    if msg is None:
        break
    t0 = t0 or msg._timestamp
    kind = msg.get_type()
    if (kind.startswith('MISSION') and kind != 'MISSION_CURRENT') or kind in ('STATUSTEXT', 'COMMAND_ACK'):
        print('%9.3f %s' % (msg._timestamp - t0, msg))
