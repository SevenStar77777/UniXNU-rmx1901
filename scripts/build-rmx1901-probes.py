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

# chain28: the static kernel link cannot leave weak imports undefined, and this board
# defers three things the SM7150 tree does not carry:
#   * the two window-publisher counters package/BootProgress.c still reads (and the two
#     probe counters added with them), zero until a publisher is linked back in;
#   * armcpu_spi_mask(uint32_t, bool): ShengUfs's completion-IRQ path probes for the
#     core SPI mask helper that only the SM8550 ArmCpu defines. Reporting unsupported
#     keeps the driver on its polling wait path, which is what a probe boot wants;
#   * ml_static_mfree_prepare(): NativeRamBlock's optional release of loader memory.
#     Refusing keeps that memory wired instead of handing it back to the allocator.
STUBS = (
    '/* rmx1901: deferred window publisher counters and two optional hooks. */\n'
    '#include <stdint.h>\n'
    '#include <stddef.h>\n'
    '\n'
    'volatile unsigned int rmx1901_window_start_calls = 0;\n'
    'volatile unsigned int rmx1901_window_start_bail = 0;\n'
    'volatile unsigned int rmx1901_window_probe_entered = 0;\n'
    'volatile unsigned int rmx1901_window_probe_gated = 0;\n'
    '\n'
    '/* kIOReturnUnsupported: ShengUfs falls back to polling. */\n'
    'int armcpu_spi_mask(unsigned int irq, _Bool mask) { (void)irq; (void)mask; return 0xe00002c7; }\n'
    '\n'
    '/* false: keep the loader memory wired. */\n'
    '_Bool ml_static_mfree_prepare(uintptr_t address, size_t size) { (void)address; (void)size; return 0; }\n'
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
