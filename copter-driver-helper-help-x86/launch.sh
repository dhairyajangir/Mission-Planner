#!/usr/bin/env bash
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
root=/tmp/mp-log-analyzer-wine-egGHrKX9/guest
seed=/tmp/mp-driver-help-X3vRYpQb/prefix
test -x "$root/usr/lib/wine/wine"
test -f "$seed/drive_c/windows/syswow64/ntdll.dll"
work=$(mktemp -d /tmp/mp-driver-x86-help-XXXXXXXX)
echo "$work"
mkdir -p "$work"/{only,profile,obs}
cp -a --reflink=auto "$seed" "$work/prefix"
unzip -p "$here/../mission-planner-portable.zip" Drivers/DPInstx86.exe > "$work/only/DPInstx86.exe"
echo "4478f6fcfd2fc9be012668592bfbf6838a115d983f9d30171669b20cafe529b9  $work/only/DPInstx86.exe" | sha256sum -c -
file "$root/usr/lib/wine/wine" "$seed/drive_c/windows/syswow64/ntdll.dll" "$work/only/DPInstx86.exe" > "$work/obs/architecture.txt"
sha256sum "$root/usr/lib/wine/wine" "$seed/drive_c/windows/syswow64/ntdll.dll" "$work/only/DPInstx86.exe" > "$work/obs/inputs.sha256"
sed -e 's|/usr/lib/wine/wine64|/usr/lib/wine/wine|g' -e 's|DPInstx64.exe|DPInstx86.exe|g' \
    -e 's|seq 1 55|seq 1 90|g' \
    "$here/../copter-driver-helper-help/observe.sh" > "$work/obs/observe.sh"
"$root/usr/bin/bwrap" --die-with-parent --new-session --unshare-all --cap-drop ALL --clearenv \
    --ro-bind "$root" / --proc /proc --dev /dev --tmpfs /tmp --tmpfs /var/lib/xkb \
    --ro-bind "$work/only" /opt/mp --bind "$work/prefix" /prefix --bind "$work/profile" /profile \
    --bind "$work/obs" /evidence --chdir /opt/mp --setenv HOME /profile --setenv USER test \
    --setenv LOGNAME test --setenv WINEPREFIX /prefix --setenv WINEARCH win64 \
    --setenv WINELOADER /usr/lib/wine/wine --setenv WINESERVER /usr/lib/wine/wineserver64 \
    --setenv WINEDLLOVERRIDES 'mscoree=;mshtml=' --setenv LANG C.UTF-8 --setenv DISPLAY :79 \
    --setenv PATH /usr/bin:/bin:/usr/lib/wine /bin/bash /evidence/observe.sh
