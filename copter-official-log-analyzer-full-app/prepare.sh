#!/usr/bin/env bash
# Private Ubuntu package indexes and extraction. No package is installed on the host.
set -euo pipefail
umask 077
scratch=$(mktemp -d /tmp/mp-log-analyzer-wine-XXXXXXXX)
printf 'Scratch: %s\n' "$scratch"
mkdir -p "$scratch"/{lists/partial,archives/partial,guest,obs}
touch "$scratch/status"
cat >"$scratch/sources.list" <<'EOF'
deb [arch=amd64,i386 signed-by=/usr/share/keyrings/ubuntu-archive-keyring.gpg] https://archive.ubuntu.com/ubuntu noble main universe
deb [arch=amd64,i386 signed-by=/usr/share/keyrings/ubuntu-archive-keyring.gpg] https://archive.ubuntu.com/ubuntu noble-updates main universe
deb [arch=amd64,i386 signed-by=/usr/share/keyrings/ubuntu-archive-keyring.gpg] https://security.ubuntu.com/ubuntu noble-security main universe
EOF
cat >"$scratch/apt.conf" <<EOF
APT::Architecture "amd64";
APT::Architectures { "amd64"; "i386"; };
Dir::Etc::parts "-"; Dir::Etc::sourceparts "-"; Dir::Etc::sourcelist "$scratch/sources.list";
Dir::State::lists "$scratch/lists"; Dir::State::status "$scratch/status";
Dir::Cache::archives "$scratch/archives"; Dir::Cache::pkgcache "$scratch/pkgcache.bin";
Dir::Cache::srcpkgcache "$scratch/srcpkgcache.bin"; Dir::State::extended_states "$scratch/extended_states";
Debug::NoLocking "1"; Acquire::Languages "none"; Acquire::Retries "1"; Acquire::https::Timeout "20";
EOF
export APT_CONFIG="$scratch/apt.conf"
apt-get -o APT::Update::Error-Mode=any update >"$scratch/index.log" 2>&1
pkg=(wine64 wine32:i386 libwine:amd64 libwine:i386 fonts-wine)
apt-get --assume-no --no-install-recommends install "${pkg[@]}" >"$scratch/estimate.log" 2>&1 || :
grep -E 'Need to get|disk space|unable|unmet|held' "$scratch/estimate.log" || :
apt-get --download-only -y --no-install-recommends install "${pkg[@]}" >"$scratch/download.log" 2>&1
base=/tmp/mission-planner-original-gui-nov21/root
cp -a "$base/." "$scratch/guest/"
for item in "$scratch"/archives/*.deb; do dpkg-deb -x "$item" "$scratch/guest"; done
printf 'Guest extracted to %s/guest\n' "$scratch"
