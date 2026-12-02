#!/usr/bin/env python3
"""Build the VerifiedRoot XNU archive this board can honestly carry today.

ShengUfs (NativeUfs.cpp) always calls vr_open / vr_open_header / vr_verify_block and
reads vr_xnu_crypto, verified_root_key, verified_root_policies and
verified_root_policy_count. None of those exist in a tree that has never shipped a
signed root policy, and the kernel link cannot leave them undefined.

The verifier itself is the real code, not a stub:
  kits/VerifiedRoot/src/verified_root.c     - format/key/signature/hash-table checks
  kits/VerifiedRoot/adapters/xnu_crypto.c   - SHA-256 and RSA-3072 over corecrypto

Only the anchor is hand written: a zero trusted key and an empty policy record set
(count 0). That is a truthful declaration - "this image ships no signed root policy" -
so a root mount fails closed at VR_KEY instead of being waved through. A register probe
(native-ufs-probe=1) never reaches that path.

The compile line comes from bsd_init.o.json, which is the ABI these files need. That
record also carries build-time-only include paths (EXPORT_HDRS/libsa) that do not exist
until the bootstrap pass exports headers, so missing -I directories are dropped and the
matching warning is downgraded rather than failing -Werror.
"""
import json
import struct
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'build/verified-root-xnu'
OUT.mkdir(parents=True, exist_ok=True)
SOURCES = [ROOT / 'kits/VerifiedRoot/src/verified_root.c',
           ROOT / 'kits/VerifiedRoot/adapters/xnu_crypto.c']
for source in SOURCES:
    if not source.is_file():
        raise SystemExit(f'{source} is missing; the VerifiedRoot component was not fetched')
record_path = ROOT / 'build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837/bsd/DEVELOPMENT/bsd_init.o.json'
record = json.loads(record_path.read_text().strip().rstrip(','))

ANCHOR = (
    '// The honest empty anchor: no trusted key, no signed policy records.\n'
    '.section __DATA_CONST,__const\n'
    '.balign 8\n'
    '.globl _verified_root_key\n'
    '_verified_root_key:\n'
    '.space 395\n'
    '.balign 8\n'
    '.globl _verified_root_policies\n'
    '_verified_root_policies:\n'
    '.quad 0\n'
    '.quad 0\n'
    '.balign 8\n'
    '.globl _verified_root_policy_count\n'
    '_verified_root_policy_count:\n'
    '.quad 0\n'
)

objects = []
for source in SOURCES:
    destination = OUT / (source.stem + '.o')
    command, index = [], 0
    arguments = record['arguments']
    while index < len(arguments):
        value = arguments[index]
        if value == record['file']:
            command.append(str(source))
        elif value == '-o':
            command.extend(['-o', str(destination)])
            index += 1
        elif value in ('-MF', '-MJ'):
            index += 1
        elif value not in ('-MD', '-MP'):
            if value == '-I':
                following = arguments[index + 1] if index + 1 < len(arguments) else ''
                if Path(following).is_dir():
                    command.extend(['-I', following])
                index += 1
            elif value.startswith('-I') and len(value) > 2:
                if Path(value[2:]).is_dir():
                    command.append(value)
            else:
                command.append(value)
        index += 1
    command.extend(['-I' + str(ROOT / 'kits/VerifiedRoot/include'), '-Werror',
                    '-Wno-missing-include-dirs'])
    result = subprocess.run(command, cwd=record['directory'], capture_output=True, text=True)
    (OUT / (source.stem + '.log')).write_text(result.stdout + result.stderr)
    (OUT / (source.stem + '.command.json')).write_text(json.dumps(command, indent=2) + '\n')
    if result.returncode:
        raise SystemExit((result.stdout + result.stderr)[-3500:])
    data = destination.read_bytes()
    magic, cpu, subtype, kind, count, size = struct.unpack_from('<6I', data)
    if (magic, cpu, subtype, kind) != (0xfeedfacf, 0x100000c, 0, 1):
        raise SystemExit(f'{destination.name} is not an ARM64/iOS platform object')
    objects.append(destination)

anchor = OUT / 'verified-root-anchor.S'
anchor.write_text(ANCHOR)
anchor_obj = OUT / 'verified-root-anchor.o'
subprocess.run(['xcrun', 'clang', '-target', 'arm64-apple-ios17.0', '-Werror',
                '-Wno-incompatible-sysroot', '-c', str(anchor), '-o', str(anchor_obj)], check=True)
objects.append(anchor_obj)

archive = OUT / 'libVerifiedRootProbe.a'
archive.unlink(missing_ok=True)
subprocess.run(['xcrun', 'ar', 'rcs', str(archive), *map(str, objects)], check=True)
nm = subprocess.run(['xcrun', 'llvm-nm', '-g', str(archive)], capture_output=True, text=True, check=True)
required = ['_vr_open', '_vr_open_header', '_vr_verify_block', '_vr_xnu_crypto',
            '_verified_root_key', '_verified_root_policies', '_verified_root_policy_count']
missing = [name for name in required if name not in nm.stdout]
if missing:
    raise SystemExit('missing from the archive: ' + ', '.join(missing))
print('verified root: real verifier + empty policy anchor archived at ' + archive.name)
