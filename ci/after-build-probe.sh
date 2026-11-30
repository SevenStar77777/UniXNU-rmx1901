#!/bin/bash
# 2026-12-01 02:40 CST
#
# Run as the kernel workflow's pre_build input.  Installs a wrapper in front of
# ./unixnu so the diagnostics run in the same job, right after the build.
#
# What the last round proved: at build time the patched source at
# .cache/xnu-work/bsd/kern/rmx1901_decmpfs_zlib.c (21823 B) *does* contain rmxV,
# rmx5 and rmx7, and bsd/conf/files lists it, yet the compiled
# rmx1901_decmpfs_zlib.o contains rmx9 and rmxA and none of the three.  So the
# object does not match the source: either it was not rebuilt, or it came from a
# cache.  This round prints source and object timestamps, the source md5, and
# every rmx string the object carries; and if the object still lacks rmxV it
# deletes that object and builds again, which tells the two cases apart.
set -euo pipefail

cd "$(dirname "$0")/../.."
[ -x ./unixnu ] || { echo 'no ./unixnu to wrap' >&2; exit 1; }
cp ./unixnu ./unixnu.real && chmod +x ./unixnu.real

cat > ./unixnu <<'WRAP'
#!/bin/bash
set -uo pipefail
cd "$(dirname "$0")"

probe() {
  echo "== rmx1901 probe: $1 =="
  python3 - <<'PY'
import glob, hashlib, os, subprocess, time
srcs = glob.glob('out/*/*/*/tree/.cache/xnu-work/bsd/kern/rmx1901_decmpfs_zlib.c')
objs = glob.glob('out/*/*/*/tree/build/xnu/ios-obj/**/rmx1901_decmpfs_zlib.o', recursive=True)
for p in srcs:
    d = open(p, 'rb').read()
    print('SRC', os.path.getsize(p), time.strftime('%H:%M:%S', time.localtime(os.path.getmtime(p))), 'md5', hashlib.md5(d).hexdigest())
    print('   src counts', {m.decode(): d.count(m) for m in [b'rmxV ty', b'rmx5 xattr', b'rmx7 stream', b'rmx9 tag', b'rmxA decmpfs']})
for p in objs:
    print('OBJ', os.path.getsize(p), time.strftime('%H:%M:%S', time.localtime(os.path.getmtime(p))), p)
    out = subprocess.run(['strings', '-a', p], capture_output=True, text=True).stdout
    got = sorted({line for line in out.splitlines() if line.startswith('rmx')})
    print('   obj rmx strings', got[:40])
    print('   obj has rmxV', b'rmxV ty' in open(p, 'rb').read())
PY
}

./unixnu.real "$@"
rc=$?
probe first

if ! python3 - <<'PY'
import glob
for p in glob.glob('out/*/*/*/tree/build/xnu/ios-obj/**/rmx1901_decmpfs_zlib.o', recursive=True):
    if b'rmxV ty' in open(p, 'rb').read():
        raise SystemExit(0)
raise SystemExit(1)
PY
then
  echo '== object lacks rmxV, deleting it and rebuilding =='
  find out -name 'rmx1901_decmpfs_zlib.o' -delete
  ./unixnu.real "$@"
  rc=$?
  probe second
fi
exit $rc
WRAP
chmod +x ./unixnu
echo 'post-build probe wrapper installed'
