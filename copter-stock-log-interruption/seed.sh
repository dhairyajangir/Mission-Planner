    mkdir -p /sim/logs
    cp /tmp/copied-log.bin /sim/logs/00000001.BIN
    printf '1\r\n' > /sim/logs/LASTLOG.TXT
    sha256sum /sim/logs/00000001.BIN
