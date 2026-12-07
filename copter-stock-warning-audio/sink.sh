#!/usr/bin/env bash
# Festival supplies an already synthesized file to its Audio_Command.
set -euo pipefail
cp "$1" /evidence/tts.wav
sha256sum /evidence/tts.wav >>/evidence/sink.log
