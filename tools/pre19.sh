#!/usr/bin/env bash
set -e
cd "${DEVICE_DIR:-$PWD}"
# macOS base64 rejects -d (usage, exit 64); openssl works on both Linux and macOS.
openssl base64 -d -in tools/chain19_panel.b64 -out tools/chain19_panel.py
python3 tools/chain19_panel.py
