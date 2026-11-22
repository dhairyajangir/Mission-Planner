#!/usr/bin/env bash
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
root=/tmp/mp-log-analyzer-wine-egGHrKX9/guest
work=$(mktemp -d /tmp/mp-driver-help-XXXXXXXX)
echo "$work"
mkdir -p "$work"/{only,prefix,profile,obs}
prefix="$work/prefix"
if [[ -n "${1:-}" ]]; then
    [[ "$1" =~ ^/tmp/mp-driver-help-[A-Za-z0-9]{8}/prefix$ && -f "$1/system.reg" ]]
    prefix=$(realpath "$1")
    [[ "$prefix" == "$1" ]]
fi
unzip -p "$here/../mission-planner-portable.zip" Drivers/DPInstx64.exe > "$work/only/DPInstx64.exe"
echo "c20a5d3f5be543a8e73cd25f9dbf14aa0fc4ba1fdc249ee4ff91d159d174d0ea  $work/only/DPInstx64.exe" | sha256sum -c -
cp "$here/observe.sh" "$work/obs/observe.sh"
"$root/usr/bin/bwrap" --die-with-parent --new-session --unshare-all --cap-drop ALL --clearenv \
    --ro-bind "$root" / --proc /proc --dev /dev --tmpfs /tmp --tmpfs /var/lib/xkb \
    --ro-bind "$work/only" /opt/mp --bind "$prefix" /prefix --bind "$work/profile" /profile \
    --bind "$work/obs" /evidence --chdir /opt/mp --setenv HOME /profile --setenv USER test \
    --setenv LOGNAME test --setenv WINEPREFIX /prefix --setenv WINEARCH win64 \
    --setenv WINELOADER /usr/lib/wine/wine64 --setenv WINESERVER /usr/lib/wine/wineserver64 \
    --setenv WINEDLLOVERRIDES 'mscoree=;mshtml=' --setenv LANG C.UTF-8 --setenv DISPLAY :78 \
    --setenv PATH /usr/bin:/bin:/usr/lib/wine /bin/bash /evidence/observe.sh
