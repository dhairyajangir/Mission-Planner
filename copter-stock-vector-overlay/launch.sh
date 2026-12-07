#!/usr/bin/env bash
set -eu
umask 077
pkg=$(cd "$(dirname "$0")" && pwd)
output=$(realpath "$1")
[[ -d "$output" && -z "$(ls -A "$output")" ]]
root=/tmp/mp-log-analyzer-wine-egGHrKX9/guest
test -x "$root/usr/lib/wine/wine64"
work=$(mktemp -d /tmp/mp-stock-vector-XXXXXXXX)
mkdir -p "$work"/{prefix,app,profile,obs,control}
if [[ -n "${2:-}" ]]; then
    seed=$(realpath "$2")
    [[ "$seed" == /tmp/mp-stock-vector-*/prefix && -d "$seed/drive_c" ]]
    cp -a "$seed/." "$work/prefix/"
fi
cp "$pkg/control/"{profile.xml,empty.gpkg,point.gpkg} "$work/control/"
number=0
while IFS= read -r instruction; do
    number=$((number+1))
    printf '%s\n' "$instruction" > "$work/control/step-$number"
done < "$pkg/control/actions.txt"
unzip -q "$pkg/../mission-planner-portable.zip" -d "$work/app"
cp "$pkg/guest.sh" "$work/obs/"
printf '%s\n' "$work" > "$output/work.txt"
python3 "$pkg/collect.py" "$work" "$pkg" "$output" &
collector=$!
trap 'kill "$collector" 2>/dev/null || true' EXIT
"$root/usr/bin/bwrap" --die-with-parent --new-session --unshare-all --cap-drop ALL --clearenv \
  --ro-bind "$root" / --proc /proc --dev /dev --tmpfs /tmp --tmpfs /var/lib/xkb \
  --bind "$work/prefix" /prefix --bind "$work/profile" /profile --bind "$work/app" /opt/mp \
  --ro-bind "$work/control" /cache --bind "$work/obs" /evidence \
  --chdir /opt/mp --setenv HOME /profile --setenv USER test --setenv LOGNAME test \
  --setenv WINEPREFIX /prefix --setenv WINEARCH win64 --setenv WINELOADER /usr/lib/wine/wine64 \
  --setenv WINESERVER /usr/lib/wine/wineserver64 --setenv WINEDLLOVERRIDES 'mscoree=b;mshtml=' \
  --setenv WINEDEBUG 'warn+mscoree,err+all' --setenv LANG C.UTF-8 --setenv LIBGL_ALWAYS_SOFTWARE 1 \
  --setenv DISPLAY :53 --setenv PATH /usr/bin:/bin:/usr/lib/wine /bin/bash /evidence/guest.sh
touch "$work/finished"
wait "$collector"
