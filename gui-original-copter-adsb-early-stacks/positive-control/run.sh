#!/bin/bash
set -euo pipefail
base=/tmp/mission-planner-original-gui-nov21/root
evidence=$(cd "$(dirname "$0")" && pwd)
if [[ ${1:-} != --inside ]]; then
    exec "$base/usr/bin/bwrap" --die-with-parent --new-session --unshare-all --cap-drop ALL --clearenv \
      --ro-bind "$base" / --proc /proc --dev /dev --tmpfs /tmp --tmpfs /home/test \
      --tmpfs /var/lib/xkb --bind "$evidence" /evidence --chdir /tmp \
      --setenv HOME /home/test --setenv USER test --setenv LANG C.UTF-8 --setenv PATH /usr/bin:/bin \
      --setenv DISPLAY :29 /bin/bash /evidence/run.sh --inside
fi
mono --version > /evidence/runtime.txt
cat /proc/net/dev > /evidence/interfaces.txt
sha256sum /usr/bin/mono-sgen /usr/lib/mono/4.5/Mono.Debugger.Soft.dll > /evidence/member-hashes.txt
Xvfb :29 -screen 0 640x480x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
for i in {1..30}; do xdpyinfo >/dev/null 2>&1 && break; sleep .1; done
mcs -debug -r:System.Windows.Forms -out:/tmp/KnownUI.exe /evidence/KnownUI.cs
mcs -r:Mono.Debugger.Soft -out:/tmp/KnownReader.exe /evidence/KnownReader.cs
timeout -k 2s 57s mono --interp --debug --debugger-agent=transport=dt_socket,address=127.0.0.1:55873,server=y,suspend=y /tmp/KnownUI.exe >/evidence/target.log 2>&1 &
child=$!
set +e
timeout -k 2s 46s mono /tmp/KnownReader.exe >/evidence/client.tsv 2>&1
reader_status=$?
wait "$child"
target_status=$?
set -e
printf 'reader=%d\ntarget=%d\n' "$reader_status" "$target_status" >/evidence/status.txt
cat /evidence/status.txt
exit "$reader_status"
