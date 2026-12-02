    sha256sum /sim/peer.py /sim/vehicle.py /sim/params.json /sim/reports.json
    (cd /sim && exec /tmp/pyhost/bin/python3.12 -B peer.py) > /evidence/vehicle.log 2>&1 &
