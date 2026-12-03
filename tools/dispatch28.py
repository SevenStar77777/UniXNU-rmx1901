import json

# m21b: the patch was re-generated from the pristine BootProgress.c (blob 17c6d85f)
# with the kick state hoisted above row 26 and the kick entry fixed in
# package/Rmx1901WindowKick.cpp; both landed before this dispatch helper, and a
# push that only touches package/ never matched chain33's paths, so this comment
# is also the trigger that starts the m21b build.
#
# The guard used to look for the m15 frame-pointer block ('m15: pid1' / 'P1B ').
# m20 rewrote the panel patch from the pristine file, so those markers are gone and
# the guard turned a clean apply into a zero-match grep -- exit 1, build dead in
# two minutes (run 47109945655).  Guard on what the current patch actually writes.
PRE = ("cd \"$DEVICE_DIR\" && "
       "git apply -v patches/package/rmx1901-p1-kernel-backtrace.patch && "
       "grep -c 'm21: win=0/0/0/0' package/BootProgress.c && "
       "grep -c 'P1 c=%llu z=%llu k=%d' package/BootProgress.c")

print(json.dumps({"ref": "main", "inputs": {
    "device_repository": "SevenStar77777/UniXNU-rmx1901",
    "device_ref": "main",
    "unixnu_ref": "main",
    "defconfig": "rmx1901_defconfig",
    "steps": "kernel payload",
    "xcode": "26.6",
    "pre_build": PRE,
}}))
