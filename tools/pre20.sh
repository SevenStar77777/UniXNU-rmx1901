#!/bin/bash
# chain20 pre-build: keep the chain19 msgbuf panel, then silence the type-4
# decompressor re-registration flood inside the kernel checkout.
#
# cwd of the kernel workflow's pre_build step is the UniXNU source checkout,
# so the kernel edits below hit bsd/kern/decmpfs.c in that tree.
set -euo pipefail

# 1) device-side panel patch (same as chain19)
bash "$DEVICE_DIR/tools/pre19.sh"

# 2) kernel-side flood fix
python3 - <<'PY'
import sys

p = "bsd/kern/decmpfs.c"
s = open(p, encoding="utf-8").read()
orig = s

old_reg = (
    "\t/* make sure the registration for this type is zero */\n"
    "\tif (decompressors[compression_type] != NULL) {\n"
    "\t\tret = EEXIST;\n"
)
new_reg = (
    "\t/* rmx1901: the prelinked AppleFSCompression kext re-registers for this\n"
    "\t * type on every resource match. EEXIST made its caller print about two\n"
    "\t * thousand lines per second and flushed the kernel log ring. Treating an\n"
    "\t * already-installed type as success keeps our decompressor and the log. */\n"
    "\tif (decompressors[compression_type] != NULL) {\n"
    "\t\tret = 0;\n"
)
assert s.count(old_reg) == 1, "register hunk anchor count=%d" % s.count(old_reg)
s = s.replace(old_reg, new_reg)

old_pub = '\tIOServicePublishResource("com.apple.AppleFSCompression.Type4", TRUE);\n'
assert s.count(old_pub) == 1, "publish anchor count=%d" % s.count(old_pub)
s = s.replace(old_pub, "")

old_tag = 'printf("[rmx1901-zlib] type4 decompressor installed (rmxZ1)\\n");'
new_tag = 'printf("[rmx1901-zlib] type4 installed, no publish (rmxZ1q20)\\n");'
assert s.count(old_tag) == 1, "tag anchor count=%d" % s.count(old_tag)
s = s.replace(old_tag, new_tag)

assert s != orig
open(p, "w", encoding="utf-8").write(s)
print("pre20: decmpfs.c patched")
PY

# 3) show the result so the build log records it
grep -n "rmx1901: the prelinked" bsd/kern/decmpfs.c
grep -n "rmxZ1q20" bsd/kern/decmpfs.c
grep -c 'IOServicePublishResource("com.apple.AppleFSCompression.Type4"' bsd/kern/decmpfs.c || true
echo "pre20 done"
