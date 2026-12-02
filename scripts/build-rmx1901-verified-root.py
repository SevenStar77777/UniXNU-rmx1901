#!/usr/bin/env python3
"""Build the VerifiedRoot XNU archive this board can honestly carry today.

ShengUfs (NativeUfs.cpp) always calls vr_open / vr_open_header / vr_verify_block
and reads vr_xnu_crypto, verified_root_key, verified_root_policies and
verified_root_policy_count. None of those exist in a tree that has never shipped
a signed root policy, and the kernel link cannot leave them undefined.

What is compiled here is the real code, not a stub of it:
  kits/VerifiedRoot/src/verified_root.c       - the format/key/signature/HMAC-table logic
  kits/VerifiedRoot/adapters/xnu_crypto.c     - SHA-256 and RSA-3072 over corecrypto

The only hand written part is the anchor: a zero trusted key and an empty policy
record set (count 0). That is a truthful declaration - "this image ships no signed
root policy" - so every root mount attempt fails closed at VR_KEY instead of being
waved through. Register probing (native-ufs-probe=1) never reaches that path.

The compile line is borrowed from bsd_init.o.json, which is exactly the ABI these
two files need. That record also carries build-time-only include paths such as
EXPORT_HDRS/libsa, which do not exist until the bootstrap pass has exported
headers, so missing -I directories are dropped and the matching warning is
downgraded instead of failing -Werror.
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
record = json.loads((ROOT / 'build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837/bsd/DEVELOPMENT/bsd_init.o.json')
                    .read_text().strip().rstrip(','))

def usable(argument, following):
    """Keep every flag, but drop -I directories that do not exist yet."""
    if argument == '-I':
        return Path(following).is_dir()
    if argument.startswith('-I') and len(argument) > 2:
        return Path(argument[2:]).is_dir()
    return True

objects = []
for source in SOURCES:
    destination = OUT / (source.stem + '.o')
    command, index = [], 0
    raw = []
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
            if value == '-I' and index + 1 < len(arguments):
                following = arguments[index + 1]
                if Path(following).is_dir():
                    command.extend(['-I', following])
                index += 1
                index += 1
                continue
            if usable(value, arguments[index + 1] if index + 1 < len(arguments) else ''):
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
anchor.write_text('''// The honest empty anchor: no trusted key, no signed policy records.\n'
                   '.section __DATA_CONST,__const
'
                   '.balign 8
'
                   '.globl _verified_root_key
'
                   '_verified_root_key:
'
                   '.space 395
'
                   '.balign 8
'
                   '.globl _verified_root_policies
'
                   '_verified_root_policies:
'
                   '.quad 0
'
                   '.quad 0
'
                   '.balign 8
'
                   '.globl _verified_root_policy_count
'
                   '_verified_root_policy_count:
'
                   '.quad 0
''')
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
