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
# chain34 opens the official owner chain with NATIVE_UFS off. NativeRamBlock.cpp declares
# the whole store interface `weak_import` and guards every call with `&symbol`, so a
# kernel without ShengUfs is meant to run with *no* persistent store: mode 0 skips
# attachStore's open entirely and the Data volume then lives only in the RAM seed.
# ld still refuses to leave those weak imports unresolved in this kernel link, so they
# are defined here as weak fallbacks -- strong ShengUfs definitions would replace them.
#
# rmx1901-m9 (run 48513626048 boot, "LIVE" for 196 s, DM stayed 0/0) showed that the
# address-only `&symbol` guard is what matters, not the mode value: defined fallbacks give
# the guard non-null addresses, so the window opened over a store that does not exist and
# the Data mount never ran. The fallbacks therefore fail *closed* now: `open` and
# `gpt_check` report kIOReturnUnsupported instead of pretending to succeed, which keeps
# attachStore's window shut and leaves the Data volume on the RAM seed path alone.
# bsd_init's root probe is the same situation: without the UFS root device it verifies
# nothing and says so, it never claims that a root was verified.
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
    '/* No store mode: NativeRamBlock then skips the persistent window and the Data\n'
    '   volume comes from the RAM seed alone. */\n'
    '__attribute__((weak)) unsigned native_ufs_store_mode(void) { return 0; }\n'
    '__attribute__((weak)) int native_ufs_store_open(uint64_t blocks, uint64_t *first, const char **why)\n'
    '{ (void)blocks; (void)first; if (why) *why = "rmx1901: no UFS store without ShengUfs"; return 0xe00002c7; }\n'
    '__attribute__((weak)) int native_ufs_store_read(uint64_t lba, uint32_t count, void *data)\n'
    '{ (void)lba; (void)count; (void)data; return 0xe00002c7; }\n'
    '__attribute__((weak)) int native_ufs_store_write(uint64_t lba, uint32_t count, const void *data)\n'
    '{ (void)lba; (void)count; (void)data; return 0xe00002c7; }\n'
    '__attribute__((weak)) int native_ufs_store_write_cached(uint64_t lba, uint32_t count, const void *data)\n'
    '{ (void)lba; (void)count; (void)data; return 0xe00002c7; }\n'
    '__attribute__((weak)) int native_ufs_store_sync(void) { return 0xe00002c7; }\n'
    '__attribute__((weak)) int native_ufs_store_gpt_check(void) { return 0xe00002c7; }\n'
    '\n'
    '/* The root verifier needs the UFS root device to read; report unsupported rather\n'
    '   than claim that a root was verified. */\n'
    '__attribute__((weak)) int native_verified_root_probe(void) { return 0xe00002c7; }\n'
    '\n'
    '/* chain37b: the device-local read driver is out of the series, but the panel and the\n'
    '   SHNGROOT publisher still call into it. These fail closed: geometry reports no blocks\n'
    '   with a sane sector size so no loop divides by zero, reads report unsupported, and the\n'
    '   counters read 0 rather than pretending a UFS read happened. */\n'
    '__attribute__((weak)) int rmx1901_ufs_data_ready = 0;\n'
    '__attribute__((weak)) unsigned long long rmx_ufs_calls = 0;\n'
    '__attribute__((weak)) unsigned long long rmx_ufs_zero = 0;\n'
    '__attribute__((weak)) unsigned long long rmx_zero_lba_first = ~0ull;\n'
    '__attribute__((weak)) unsigned long long rmx_zero_lba_last = 0;\n'
    '__attribute__((weak)) unsigned long long rmx_last_lba = 0;\n'
    '__attribute__((weak)) unsigned int rmx_last_count = 0;\n'
    '__attribute__((weak)) int rmx1901_ufs_read(uint64_t lba, uint32_t count, void *out)\n'
    '{ (void)lba; (void)count; if (out) *(volatile unsigned char *)out = 0; return 0xe00002c7; }\n'
    '__attribute__((weak)) void rmx1901_ufs_geometry(uint64_t *first, uint64_t *nblocks,\n'
    '    uint32_t *block_bytes)\n'
    '{ if (first) *first = 0; if (nblocks) *nblocks = 0; if (block_bytes) *block_bytes = 4096u; }\n'
    '__attribute__((weak)) int sweet_ufs_rootdev(int *dev) { if (dev) *dev = -1; return 0xe00002c7; }\n'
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
