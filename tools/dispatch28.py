#!/usr/bin/env python3
"""chain33 kernel build: apply the board patches and kick the kernel build.

chain33-gate already decided this push is relevant; this step only has to apply the
series and fail loudly if a patch does not fit.
"""
import os
import subprocess
import sys


def run(cmd):
    print("+ " + cmd, flush=True)
    rc = subprocess.call(cmd, shell=True)
    if rc != 0:
        sys.exit(rc)


PRE = (
    "cd patches/xnu && git apply -v series 2>&1 | tail -5 && cd ../.. && "
    "cd package && "
    "git apply -v patches/package/rmx1901-p1-kernel-backtrace.patch && "
    "git apply -v patches/package/rmx1901-p1-kernel-backtrace-m22.patch && "
    "git apply -v patches/package/rmx1901-p1-kernel-backtrace-m23.patch && "
    "git apply -v patches/package/rmx1901-p1-kernel-backtrace-m24.patch && "
    "git apply -v patches/package/rmx1901-p1-kernel-backtrace-m25.patch && "
    "git apply -v patches/package/rmx1901-p1-kernel-backtrace-m26.patch && "
    "git apply -v patches/package/rmx1901-p1-sysctl-mib-m31.patch && "
    "git apply -v patches/package/rmx1901-p1-sysctl-mib-m32.patch && "
    "git apply -v patches/package/rmx1901-p1-sysctl-mib-m33.patch && "
    "git apply -v patches/package/rmx1901-windowkick-m22.patch && "
    "git apply -v patches/package/rmx1901-windowkick-m26.patch && "
    "grep -c 'm22: the kick now also calls' package/BootProgress.c && "
    "grep -c 'st=%u/%u w=%u/%u/%u' package/BootProgress.c && "
    "grep -c 'f=%llx b=%llx' package/BootProgress.c && "
    "grep -c 'pub=%u' package/BootProgress.c && "
    "grep -c 'mr=%u/%u' package/BootProgress.c && "
    "grep -c 'm26: these two counters live here' package/BootProgress.c && "
    "grep -c 'm=%u.%u.%u' package/BootProgress.c && "
    "grep -c 's=%u p=%x' package/BootProgress.c && "
    "grep -c 'nothing left to set up here' package/Rmx1901WindowKick.cpp && "
    "grep -c 'rmx1901_window_kick_ufs_ret' package/Rmx1901WindowKick.cpp && "
    "python3 tools/lint-rmx1901-kits.py"
)


def main():
    run(PRE)
    tag = os.environ.get("BUILD_TAG", "local")
    run("bash scripts/build-xnu.sh %s" % tag)


if __name__ == "__main__":
    main()
