#!/bin/bash
# 2026-12-01 02:25 CST
#
# Run as the kernel workflow's pre_build input: it installs a wrapper in front of
# ./unixnu so the diagnostics run in the same job, right after `unixnu build
# kernel` returns, against the tree the build actually used.  No workflow file is
# touched and no second build is needed.
#
# Why: the offline replay of the four patches that touch
# bsd/kern/rmx1901_decmpfs_zlib.c produces rmxV / rmx5 / rmx7 (round 12y and 12ac
# both landed), and yet the published kernel.macho from run 46476271884 has
# neither of them, while it still has rmx9 and rmxA, and has lost rmxB and rmx6
# (the two blocks 12y deletes).  Those four facts cannot all be true of one
# source file, so one of the intermediate steps - patch application, the conf
# entry, the object build, the link - is lying.  This prints the truth at every
# one of those steps.
set -euo pipefail

cd "$(dirname "$0")/../.."
[ -x ./unixnu ] || { echo 'no ./unixnu to wrap' >&2; exit 1; }
cp ./unixnu ./unixnu.real && chmod +x ./unixnu.real

cat > ./unixnu <<'WRAP'
#!/bin/bash
set -uo pipefail
cd "$(dirname "$0")"
./unixnu.real "$@"
rc=$?
echo "== rmx1901 post-build probe rc=$rc =="
python3 - <<'PY'
import glob, os
marks = [b'rmxV ty', b'rmx5 xattr', b'rmx7 stream', b'rmx9 tag',
         b'rmxA decmpfs', b'rmxB fork16', b'rmx6 headzero', b'rmx_cap_on']
srcs = glob.glob('out/*/*/*/tree/.cache/xnu-work/bsd/kern/rmx1901_decmpfs_zlib.c')
print('sources', srcs)
for p in srcs:
    t = open(p, 'rb').read()
    print('SOURCE', p, len(t))
    for m in marks:
        print('   src', m.decode(), t.count(m))
    conf = os.path.normpath(os.path.join(os.path.dirname(p), '..', 'conf', 'files'))
    print('   conf/files', conf, os.path.exists(conf))
    if os.path.exists(conf):
        for line in open(conf, errors='replace'):
            if 'rmx1901' in line:
                print('   conf:', line.strip())
objs = glob.glob('out/*/*/*/tree/build/xnu/ios-obj/**/rmx1901_decmpfs_zlib.o', recursive=True)
print('OBJECTS', objs)
for o in objs:
    d = open(o, 'rb').read()
    print('OBJ', o, len(d))
    for m in marks:
        print('   obj', m.decode(), d.find(m))
machos = glob.glob('out/*/*/*/tree/build/xnu/ios-obj/**/mach.development*', recursive=True)
machos += glob.glob('out/*/*/kernel/kernel.macho') + glob.glob('out/*/*/*/kernel/kernel.macho')
for m in machos:
    if not os.path.isfile(m):
        continue
    d = open(m, 'rb').read()
    print('MACHO', m, len(d))
    for k in marks:
        print('   macho', k.decode(), d.find(k))
PY
exit $rc
WRAP
chmod +x ./unixnu
echo 'post-build probe wrapper installed'
