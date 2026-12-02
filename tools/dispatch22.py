import json

pb = 'bash "$DEVICE_DIR/tools/pre19.sh"\n'
print(json.dumps({"ref": "main", "inputs": {
    "device_repository": "SevenStar77777/UniXNU-rmx1901",
    "device_ref": "main",
    "unixnu_ref": "main",
    "defconfig": "rmx1901_defconfig",
    "steps": "kernel payload",
    "xcode": "26.6",
    "pre_build": pb,
}}))
