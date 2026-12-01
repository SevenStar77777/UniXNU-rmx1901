#!/usr/bin/env bash
set -e
cd "${DEVICE_DIR:-$PWD}"
base64 -d tools/chain19_panel.b64 > tools/chain19_panel.py
python3 tools/chain19_panel.py
