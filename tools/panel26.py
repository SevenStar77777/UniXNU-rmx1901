#!/usr/bin/env python3
"""chain26: volatile ++ is deprecated in C++20 and this tree builds -Werror.

chain25 failed with three errors:
  Rmx1901WindowPublisher.cpp:223/227/299: increment of object of
  volatile-qualified type 'volatile uint32_t' is deprecated [-Wdeprecated-volatile]

Replace only those three counters with __atomic_fetch_add, the form the rest of
this kernel already uses (native_ufs_block_reads does exactly this).
"""
import os
import sys

root = os.environ.get("DEVICE_DIR") or (sys.argv[1] if len(sys.argv) > 1 else ".")
path = os.path.join(root, "package", "Rmx1901WindowPublisher.cpp")

names = [
    "rmx1901_window_probe_entered",
    "rmx1901_window_probe_gated",
    "rmx1901_window_start_calls",
]

s = open(path).read()
changed = 0
for n in names:
    old = "  %s++;" % n
    new = "  __atomic_fetch_add(&%s, 1, __ATOMIC_RELAXED);" % n
    if old in s:
        s = s.replace(old, new)
        changed += 1
    elif "__atomic_fetch_add(&%s, 1" % n in s:
        pass
    else:
        print("chain26: anchor missing for " + n)
        sys.exit(1)

for n in names:
    old4 = "    %s++;" % n
    if old4 in s:
        s = s.replace(old4, "    __atomic_fetch_add(&%s, 1, __ATOMIC_RELAXED);" % n)
        changed += 1

open(path, "w").write(s)
if ("rmx1901_window_probe_entered++" in s or "rmx1901_window_probe_gated++" in s
        or "rmx1901_window_start_calls++" in s):
    print("chain26: increments still present")
    sys.exit(1)
print("chain26 patched: replacements=%d bytes=%d" % (changed, len(s)))
