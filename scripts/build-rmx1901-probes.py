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

# chain28 added these because the ShengUfs link could not leave weak imports undefined.
# chain31 hands storage back to the board's own publisher, which defines the four window
# counters itself, so the stubs are now *weak* fallbacks: a linked publisher's strong
# definitions win and the archive still links in either configuration. Without this the
# kernel dies with "duplicate symbol _rmx1901_window_start_calls" (run 46894602544).
#
# chain34 adds the three ShengUfs symbols the owner chain references while the UFS driver
# is off: RamBlock's persist overlay writes through the UFS store window, and bsd_init
# calls the UFS root verifier probe. They stay weak, so enabling NATIVE_UFS later replaces
# them with the real driver, and they report kIOReturnUnsupported instead of claiming a
# verified root or a completed store write.
STUBS = (
    '/* rmx1901: weak fallbacks for the window counters and the optional ShengUfs hooks. */\n'
    '#include <stdint.h>\n'
    '#include <stddef.h>\n'
    '\n'
    '__attribute__((weak)) volatile unsigned int rmx1901_window_start_calls = 0;\n'
    '__attribute__((weak)) volatile unsigned int rmx1901_window_start_bail = 0;\n'
    '__attribute__((weak)) volatile unsigned int rmx1901_window_probe_entered = 0;\n'
    '__attribute__((weak)) volatile unsigned int rmx1901_window_probe_gated = 0;\n'
    '\n'
    '/* kIOReturnUnsupported: ShengUfs falls back to polling. */\n'
    '__attribute__((weak)) int armcpu_spi_mask(unsigned int irq, _Bool mask) { (void)irq; (void)mask; return 0xe00002c7; }\n'
    '\n'
    '/* false: keep the loader memory wired. */\n'
    '__attribute__((weak)) _Bool ml_static_mfree_prepare(uintptr_t address, size_t size) { (void)address; (void)size; return 0; }\n'
    '\n'
    '/* kIOReturnUnsupported: no UFS store exists while NATIVE_UFS is off, so the RAM\n'
    '   overlay can read its seed but cannot persist a write. */\n'
    '__attribute__((weak)) int native_ufs_store_write(unsigned long long lba, unsigned long long length, const void *data)\n'
    '{ (void)lba; (void)length; (void)data; return 0xe00002c7; }\n'
    '__attribute__((weak)) int native_ufs_store_write_cached(unsigned long long lba, unsigned long long length, const void *data)\n'
    '{ (void)lba; (void)length; (void)data; return 0xe00002c7; }\n'
    '\n'
    '/* The root verifier needs the UFS root device to read; report unsupported rather\n'
    '   than claim that a root was verified. */\n'
    '__attribute__((weak)) int native_verified_root_probe(void) { return 0xe00002c7; }\n'
)
stubs = OUT / 'Rmx1901LinkStubs.c'
stubs.write_text(STUBS)
stubs_obj = OUT / 'Rmx1901LinkStubs.o'
subprocess.run(['xcrun', 'clang', '-target', 'arm64-apple-ios17.0', '-Werror',
                '-Wno-incompatible-sysroot', '-ffreestanding', '-c', str(stubs),
                '-o', str(stubs_obj)], check=True)

archive = OUT / 'libRmx1901Probes.a'
archive.unlink(missing_ok=True)
subprocess.run(['xcrun', 'ar', 'rcs', archive, obj, stubs_obj], check=True)
print('rmx1901 probes: -Werror build and actual ARM64/iOS 17 object audit passed')
