#!/usr/bin/env bash
# Extract official Festival packages into private storage. No package is installed.
set -euo pipefail
umask 077
work=$(mktemp -d /tmp/mp-festival-packages-XXXXXXXX)
mkdir -p "$work"/{extra,lists/partial,cache/partial}
touch "$work/status"
printf '%s\n' 'deb [signed-by=/usr/share/keyrings/ubuntu-archive-keyring.gpg] https://archive.ubuntu.com/ubuntu noble main universe' >"$work/sources.list"
opts=(-o Debug::NoLocking=1 -o Dir::Etc::parts=- -o Dir::Etc::sourceparts=-
      -o "Dir::Etc::sourcelist=$work/sources.list" -o "Dir::State::lists=$work/lists"
      -o "Dir::State::status=$work/status" -o "Dir::Cache::archives=$work/cache"
      -o "Dir::Cache::pkgcache=$work/pkgcache" -o "Dir::Cache::srcpkgcache=$work/srcpkgcache"
      -o APT::Update::Post-Invoke::= -o APT::Update::Post-Invoke-Success::= -o Acquire::Languages=none)
echo "$work"
apt-get "${opts[@]}" update >"$work/index.log" 2>&1
apt-get "${opts[@]}" --download-only -y --no-install-recommends install festival festvox-kallpc16k >"$work/download.log" 2>&1
cd "$work/cache"
for deb in *.deb; do dpkg-deb -x "$deb" "$work/extra"; done
sha256sum *.deb >"$work/packages.sha256"
wc -l "$work/packages.sha256"
