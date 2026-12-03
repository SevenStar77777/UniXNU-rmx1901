import json

PRE = ("cd \"$DEVICE_DIR\" && "
       "git apply -v patches/package/rmx1901-p1-kernel-backtrace.patch && "
       "grep -c 'm15: pid1' package/BootProgress.c && "
       "grep -c 'P1B ' package/BootProgress.c")

print(json.dumps({"ref": "main", "inputs": {
    "device_repository": "SevenStar77777/UniXNU-rmx1901",
    "device_ref": "main",
    "unixnu_ref": "main",
    "defconfig": "rmx1901_defconfig",
    "steps": "kernel payload",
    "xcode": "26.6",
    "pre_build": PRE,
}}))
