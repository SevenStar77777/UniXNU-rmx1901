#!/bin/bash
# chain21 pre-build: chain19 msgbuf panel + fail-soft decmpfs flood fix.
# cwd is the UniXNU checkout, DEVICE_DIR points at the device repo.
# Never aborts: a missed anchor keeps the old behaviour instead of failing the build.
set -uo pipefail

echo "== pre21 start =="
echo "cwd=$PWD"
echo "DEVICE_DIR=${DEVICE_DIR:-unset}"

bash "${DEVICE_DIR:-.}/tools/pre19.sh"
echo "panel_rc=$?"

python3 - <<'PY'
import re

p = "bsd/kern/decmpfs.c"
try:
    s = open(p, encoding="utf-8").read()
except OSError as e:
    print("OPEN_FAIL", e)
    raise SystemExit(0)

orig = s
flags = []

# A) an already-installed decompressor type is success, not EEXIST
m = re.search(r"(if \(decompressors\[compression_type\] != NULL\) \{\s*\n\s*ret = )EEXIST(;)", s)
if m:
    s = s[:m.start()] + m.group(1) + "0" + m.group(2) + s[m.end():]
    flags.append("A=1")
else:
    flags.append("A=0")
    i = s.find("decompressors[compression_type] != NULL")
    print("A context:", repr(s[max(0, i - 120):i + 160]) if i >= 0 else "anchor gone")

# B) stop publishing the type-4 resource, which is what pulls the kext back in
pat_b = re.compile(r'[ \t]*IOServicePublishResource\("com\.apple\.AppleFSCompression\.Type4", TRUE\);\n')
s, nb = pat_b.subn("", s)
flags.append("B=%d" % nb)

# C) tag the image so a photo names itself
s, nc = re.subn(r"\(rmxZ1\)", "(rmxZ1q21)", s)
flags.append("C=%d" % nc)

if s != orig:
    open(p, "w", encoding="utf-8").write(s)

print("pre21 " + " ".join(flags))
i = s.find("rmx1901: the prelinked")
if i < 0:
    j = s.find("rmxZ1q21")
    if j >= 0:
        print("marker:", s[max(0, j - 200):j + 40].replace("\n", " | "))
PY

echo "grep_publish_left=$(grep -c 'AppleFSCompression.Type4", TRUE' bsd/kern/decmpfs.c || true)"
echo "grep_tag=$(grep -c 'rmxZ1q21' bsd/kern/decmpfs.c || true)"
echo "== pre21 done =="
exit 0
