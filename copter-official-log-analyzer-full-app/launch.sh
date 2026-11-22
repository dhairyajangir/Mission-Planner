#!/usr/bin/env bash
set -euo pipefail
umask 077
base=$(realpath "$1")
mono_archive=$(realpath "$2")
official=$(realpath "$3")
repo=$(cd "$(dirname "$0")/.." && pwd)
[[ "$base" == /tmp/mp-log-analyzer-wine-* && -d "$base/guest" ]]
work=$(mktemp -d "$base/attempt-XXXXXXXX")
echo "Capture directory: $work"
echo '90af7b084947ccc4d2d231f9abdeca83956a87434a887ef58f906b1bc32d5ca5  '"$official" | sha256sum -c -
echo '4e3e8a40729e4c9e3e9e651cebe4f1aed8f9a4d22e991e6cd24608687f0eedd4  '"$mono_archive" | sha256sum -c -
xz -t "$mono_archive"
root="$base/guest"
mkdir -p "$root"/{usr/share/wine/mono,cache,profile,prefix,evidence,etc/wine} "$work"/{cache,profile,prefix,app,obs}
if [[ ! -L "$root/lib/ld-linux.so.2" && ! -f "$root/lib/ld-linux.so.2" ]]; then
    ln -s ../usr/lib/i386-linux-gnu/ld-linux.so.2 "$root/lib/ld-linux.so.2"
fi
printf 'test:x:%d:%d:guest:/profile:/bin/bash\n' "$(id -u)" "$(id -g)" >"$root/etc/passwd"
printf 'test:x:%d:\n' "$(id -g)" >"$root/etc/group"
# Extraction alone omits the packages' normal zlib loader setup. Run the
# two signed configure scripts in a namespace with only the private root.
for arch in amd64 i386; do
    package=("$base"/archives/libwine_*_"$arch".deb)
    dpkg-deb -I "${package[0]}" postinst >"$work/libwine-$arch.postinst"
    "$root/usr/bin/bwrap" --unshare-all --die-with-parent --cap-drop ALL --clearenv \
        --bind "$root" / --proc /proc --dev /dev --tmpfs /tmp \
        --ro-bind "$work/libwine-$arch.postinst" /tmp/configure \
        --setenv PATH /usr/bin:/bin /bin/sh /tmp/configure configure
done
tar -xf "$mono_archive" -C "$root/usr/share/wine/mono"
unzip -q "$official" -d "$work/cache"
unzip -q "$repo/mission-planner-portable.zip" -d "$work/app"
sha256sum "$official" "$mono_archive" "$work/cache/runner.exe" "$work/app/MissionPlanner.exe" >"$work/obs/inputs.sha256"
cp "$repo/gui-original-log-analyzer/initial-user-config.xml" "$work/obs/initial-user-config.xml"
cp "$repo/copter-official-log-analyzer-full-app/guest.sh" "$work/obs/guest.sh"
touch "$work/obs/copter.log"
sample="$repo/sitl-evidence/nonempty-log-probe/converted.log"
"$root/usr/bin/bwrap" --die-with-parent --new-session --unshare-all --cap-drop ALL --clearenv \
    --ro-bind "$root" / --proc /proc --dev /dev --tmpfs /tmp --tmpfs /var/lib/xkb \
    --bind "$work/prefix" /prefix --bind "$work/profile" /profile --bind "$work/app" /opt/mp \
    --ro-bind "$work/cache" /cache --bind "$work/obs" /evidence --ro-bind "$sample" /evidence/copter.log \
    --chdir /opt/mp --setenv HOME /profile --setenv USER test --setenv LOGNAME test \
    --setenv WINEPREFIX /prefix --setenv WINEARCH win64 --setenv WINELOADER /usr/lib/wine/wine64 \
    --setenv WINESERVER /usr/lib/wine/wineserver64 --setenv WINEDLLOVERRIDES 'mscoree=b;mshtml=' \
    --setenv WINEDEBUG 'warn+mscoree,err+all' --setenv LANG C.UTF-8 --setenv LIBGL_ALWAYS_SOFTWARE 1 \
    --setenv DISPLAY :54 --setenv PATH /usr/bin:/bin:/usr/lib/wine /bin/bash /evidence/guest.sh
