#!/usr/bin/env python3
"""What the defconfig becomes for scripts/build-xnu-4k-baseline.sh, and whether its gates accept it.

Every owner-chain refusal in the kernel script is a pure function of the XNU_* environment
that unixnu.kernel.xnu_env derives from CONFIG_XNU_*. Printing both answers on a Linux runner
costs seconds; finding out by starting a macOS kernel build costs thirteen minutes of runner
and one queued slot.

usage: UNIXNU_CORE=../core UNIXNU_DEVICE=../device DEFCONFIG=rmx1901_defconfig python3 tools/gate-probe.py
"""
import os
import sys
from pathlib import Path


def flag(env, name):
    return env.get(name, '0') == '1'


def main():
    core = Path(os.environ.get('UNIXNU_CORE') or Path(__file__).resolve().parents[1]).resolve()
    sys.path.insert(0, str(core / 'scripts'))
    os.chdir(core)

    from unixnu.cli import parser, cmd_defconfig
    from unixnu.config import Context
    from unixnu.kernel import xnu_env, archive_plan

    ctx = Context(parser().parse_args(['defconfig', os.environ['DEFCONFIG']]))
    cmd_defconfig(ctx)
    print('---- effective .config (%s) ----' % ctx.config_path)
    print(ctx.config_path.read_text())

    env = xnu_env(ctx)
    print('---- XNU_* the kernel script sees ----')
    for key in sorted(env):
        if any(word in key for word in ('OWNER', 'NATIVE', 'BOOT', 'SOURCE', 'RAM', 'STORAGE')):
            print('%s=%s' % (key, env[key]))

    print('---- archives in build order ----')
    try:
        for kind, entry in archive_plan(ctx):
            print(kind, entry if isinstance(entry, str) else entry['id'])
    except Exception as error:
        print('archive plan refused:', error)
    print('selected components:', ', '.join(spec.get('id', '?') for spec in ctx.component_specs) or 'none')

    boot_progress = flag(env, 'XNU_BOOT_PROGRESS')
    ufs = flag(env, 'XNU_NATIVE_UFS')
    audit = flag(env, 'XNU_OWNER_ROOT_AUDIT')
    probe = flag(env, 'XNU_VERIFIED_ROOT_PROBE')
    storage = flag(env, 'XNU_SOURCE_STORAGE')
    trust = flag(env, 'XNU_OWNER_ROOT_TRUST')
    virtio = flag(env, 'XNU_NATIVE_VIRTIO_BLOCK')
    cache = flag(env, 'XNU_OWNER_CACHE_MOUNT')
    startup = flag(env, 'XNU_OWNER_CACHE_STARTUP')
    manifest = flag(env, 'XNU_OWNER_BOOT_MANIFEST')
    data = flag(env, 'XNU_OWNER_DATA_MOUNT')
    aes = flag(env, 'XNU_NATIVE_AES')
    ram = flag(env, 'XNU_NATIVE_RAM_BLOCK')

    gates = []
    if boot_progress and not (ufs and audit):
        gates.append('boot progress: XNU_BOOT_PROGRESS=1 needs NATIVE_UFS=1 and OWNER_ROOT_AUDIT=1 (got ufs=%s audit=%s)' % (ufs, audit))
    if audit and not probe and not storage:
        gates.append('root audit: OWNER_ROOT_AUDIT=1 needs OWNER_ROOT_PROBE=1 or SOURCE_STORAGE=1')
    if trust and (not audit or not (virtio or storage)):
        gates.append('root trust: OWNER_ROOT_TRUST=1 needs the audit and a real block transport (virtio or source storage)')
    if cache and not trust:
        gates.append('cache mount: OWNER_CACHE_MOUNT=1 needs OWNER_ROOT_TRUST=1')
    if startup and not cache:
        gates.append('cache startup: OWNER_CACHE_STARTUP=1 needs OWNER_CACHE_MOUNT=1')
    if manifest and not startup:
        gates.append('boot manifest: OWNER_BOOT_MANIFEST=1 needs OWNER_CACHE_STARTUP=1')
    if data and not manifest:
        gates.append('data mount: OWNER_DATA_MOUNT=1 needs OWNER_BOOT_MANIFEST=1')
    if ram and not storage and not aes:
        gates.append('ram block: NATIVE_RAM_BLOCK=1 needs NATIVE_AES=1 (or source storage)')

    print('---- gates ----')
    print('\n'.join(gates) or 'all selected gates pass')
    print('---- verdict ----')
    print('BUILD TODAY:', 'WOULD FAIL' if gates else 'WOULD RUN')
    summary = os.environ.get('GITHUB_STEP_SUMMARY')
    if summary:
        with open(summary, 'a') as stream:
            stream.write('```\n' + '\n'.join(gates or ['all selected gates pass']) + '\n```\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
