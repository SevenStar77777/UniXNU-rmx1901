#!/bin/sh
# Host side type check for bsd/kern/rmx1901_decmpfs_zlib.c.
#
# That file cannot be built outside a full xnu tree, but every mistake that has
# actually cost a build round -- a variable an earlier round deleted, a typo, a
# wrong type -- is a plain C error that a normal compiler catches in a second.
# This stubs the ten xnu headers the file includes and runs `gcc -fsyntax-only`.
#
# The 12ai round died on `t0_off` (deleted back in 12af) after passing
# `git apply --check` and a sha compare, because neither of those parses C.
# Running this before pushing would have caught it.
#
# usage: tools/xnucheck/check.sh <path to rmx1901_decmpfs_zlib.c>

set -e

here=$(cd "$(dirname "$0")" && pwd)
src=${1:?usage: check.sh <file.c>}

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

for h in sys/kernel.h sys/vnode_internal.h sys/decmpfs.h sys/uio_internal.h \
         sys/xattr.h libkern/libkern.h libkern/zlib.h kern/kalloc.h \
         mach/vm_statistics.h vm/vm_kern.h; do
	mkdir -p "$tmp/$(dirname "$h")"
	: > "$tmp/$h"
done

cp "$src" "$tmp/probe.c"
gcc -fsyntax-only -std=gnu11 -I "$tmp" -include "$here/shim.h" "$tmp/probe.c"
echo "xnucheck: clean ($src)"
