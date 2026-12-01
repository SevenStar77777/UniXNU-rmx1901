import json

pb = 'cd "${DEVICE_DIR:-$PWD}"\npython3 tools/chain18_msgbuf.py\n'
print(json.dumps({"ref": "main", "inputs": {
    "device_repository": "SevenStar77777/UniXNU-rmx1901",
    "device_ref": "main",
    "unixnu_ref": "main",
    "defconfig": "rmx1901_defconfig",
    "steps": "kernel payload",
    "xcode": "26.6",
    "pre_build": pb,
}}))
