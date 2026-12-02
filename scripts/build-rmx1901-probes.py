#!/usr/bin/env python3
# Compile the rmx1901 kit against the recorded XNU ABI: the dormant probe hooks the
# DEVELOPMENT kernel references stay linkable without the full legacy-display instrument.
"""Compile the rmx1901 kit sources with the actual source-kernel ABI and archive them."""
import json
from pathlib import Path
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'build/rmx1901-probes'
OUT.mkdir(parents=True, exist_ok=True)
source = ROOT / 'kits/rmx1901/LegacyDisplayProbe.cpp'
obj = OUT / 'LegacyDisplayProbe.o'
record = json.loads((ROOT / 'build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837/iokit/DEVELOPMENT/IOPlatformExpert.cpo.json').read_text().strip().rstrip(','))
command, index = [], 0
arguments = record['arguments']
while index < len(arguments):
    value = arguments[index]
    if value == record['file']:
        command.append(str(source))
    elif value == '-o':
        command.extend(['-o', str(obj)])
        index += 1
    elif value == '-Xclang' and arguments[index + 1].startswith('-W'):
        index += 1
    elif not value.startswith('-W'):
        command.append(value)
    index += 1
command.extend(['-Wall', '-Wextra', '-Werror', '-Wno-unused-parameter',
                '-Wno-c99-designator', '-Wno-reorder-init-list', '-Wno-deprecated-enum-enum-conversion',
                '-Wno-unnecessary-virtual-specifier', '-Wno-unknown-warning-option',
                '-Wno-missing-designated-field-initializers', '-I', str(ROOT / '.cache/xnu-work/osfmk')])
result = subprocess.run(command, cwd=record['directory'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
(OUT / 'compile-command.json').write_text(json.dumps(command, indent=2) + '\n')
(OUT / 'compile.log').write_text(result.stdout)
if result.returncode:
    raise SystemExit(result.stdout[-3500:])
data = obj.read_bytes()
magic, cpu, subtype, kind, count, size = struct.unpack_from('<6I', data)
if (magic, cpu, subtype, kind) != (0xfeedfacf, 0x100000c, 0, 1):
    raise SystemExit('Unexpected platform object architecture')
offset = 32
deployment = None
for _ in range(count):
    cmd, length = struct.unpack_from('<II', data, offset)
    if cmd == 0x32:
        deployment = struct.unpack_from('<II', data, offset + 8)
    offset += length
if deployment != (2, 0x110000):
    raise SystemExit(f'Unexpected platform deployment {deployment}')

# chain28 v5: package/BootProgress.c reads the two window-publisher counters through
# __attribute__((weak_import)). A static kernel link cannot leave even a weak import
# undefined, so the publisher's own counters come from here now (zero until a window
# publisher is linked again).
counters = OUT / 'WindowCounters.c'
counters.write_text('''/* Zero until a window publisher is linked back in. */\n'
                    'volatile unsigned int rmx1901_window_start_calls = 0;\n'
                    'volatile unsigned int rmx1901_window_start_bail = 0;\n')
counters_obj = OUT / 'WindowCounters.o'
subprocess.run(['xcrun', 'clang', '-target', 'arm64-apple-ios17.0', '-Werror',
                '-Wno-incompatible-sysroot', '-ffreestanding', '-c', str(counters),
                '-o', str(counters_obj)], check=True)

archive = OUT / 'libRmx1901Probes.a'
archive.unlink(missing_ok=True)
subprocess.run(['xcrun', 'ar', 'rcs', archive, obj, counters_obj], check=True)
print('rmx1901 probes: -Werror build and actual ARM64/iOS 17 object audit passed')
