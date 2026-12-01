import json

pb = ('cd "${DEVICE_DIR:-$PWD}"\n'
      'base64 -d tools/chain19_panel.b64 > tools/chain19_panel.py\n'
      'python3 tools/chain19_panel.py\n')
print(json.dumps({"ref": "main", "inputs": {
    "device_repository": "SevenStar77777/UniXNU-rmx1901",
    "device_ref": "main",
    "unixnu_ref": "main",
    "defconfig": "rmx1901_defconfig",
    "steps": "kernel payload",
    "xcode": "26.6",
    "pre_build": pb,
}}))
