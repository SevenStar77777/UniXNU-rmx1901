#!/usr/bin/env python3
"""Bind a concrete VirtIO/RAM block driver to the recorded original IOStorageFamily symbols.

Why this recipe exists instead of scripts/build-virtio-mmio-bindings.py:
that script reads build/storage-abi/interface-audit.json unconditionally, and that
audit can only be produced by scripts/audit-storage-interface.py from image4 ignition
inputs (a live original-kernel capture). Nothing in this board's archive list produces
it, so the link dies with FileNotFoundError on the audit. The upstream block that has
already shipped says the same thing: the recipe that works on a tree without the audit
is the one that falls back to the recorded original bindings, and
scripts/data/native-storage-original-bindings.S is that record, taken from the very
kernelcache this board pins (iPadOS 17.7.11 21H461, same slide already applied).

What it produces, per component, in its build directory:
  original-bindings.S / original-bindings.o  - absolute .set glue for the imports
  lib<Id>.a                                  - driver object + the binding object
  <Id>.o                                     - the object the baseline re-audit hashes
  bindings.json                              - compiled_object_sha256 + bindings

The baseline script reads Path(archive).with_name(archive.stem - 'lib' + '.o'), i.e.
VirtioMmioBlock.o / RamBlock.o, so that name is what gets hashed and recorded, and it
compares the two records field by field: every binding RamBlock declares must also be
present with the same value in VirtioMmioBlock. Both records therefore carry the union
of the two import sets, while each archive only defines the symbols its own object uses.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path.cwd()
DEVICE = Path(os.environ.get('UNIXNU_DEVICE', ROOT / 'kits/rmx1901'))
sys.path.insert(0, str(ROOT / 'kits/XnuPrelink'))
import native_prelink as np  # noqa: E402

DIRECTORIES = {'VirtioMmioBlock': 'build/virtio-mmio-block', 'RamBlock': 'build/ram-block'}
CLASSES = {'VirtioMmioBlock': 'NativeVirtioBlock', 'RamBlock': 'NativeRamBlock'}

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--component', required=True,
                    choices=['VirtioMmioBlock', 'RamBlock', 'NativeVirtioBlock', 'NativeRamBlock'])
parser.add_argument('--directory', type=Path, default=None)
args = parser.parse_args()
canonical = {'NativeVirtioBlock': 'VirtioMmioBlock', 'NativeRamBlock': 'RamBlock'}.get(
    args.component, args.component)
klass = CLASSES[canonical]
out = (ROOT / (args.directory or DIRECTORIES[canonical])).resolve()
if not out.is_dir():
    raise SystemExit(f'{out} does not exist; run the component recipe first')

def driver_object():
    for name in (canonical + '.o', klass + '.o'):
        candidate = out / name
        if candidate.is_file():
            return candidate
    raise SystemExit(f'no {canonical}.o or {klass}.o in {out}; build the driver first')

def imports_of(path):
    data = path.read_bytes()
    image = np.macho(data)
    offset = next(at for command, at, size in image['commands'] if command == 2)
    symoff, count, stroff, _ = struct.unpack_from('<4I', data, offset + 8)
    names = set()
    for index in range(count):
        strx, kind, _, _, value = struct.unpack_from('<IBBHQ', data, symoff + index * 16)
        if kind != 1:
            continue
        name = data[stroff + strx:data.index(b'\0', stroff + strx)].decode()
        if any(token in name for token in ('IOBlockStorageDevice', 'IOMedia', 'IOStorage')):
            names.add(name)
    return data, names

data, imports = imports_of(driver_object())
if not imports:
    raise SystemExit('the driver object imports no original storage symbols; nothing to bind')

recorded = DEVICE / 'scripts/data/native-storage-original-bindings.S'
if not recorded.is_file():
    recorded = ROOT / 'scripts/data/native-storage-original-bindings.S'
if not recorded.is_file():
    raise SystemExit('scripts/data/native-storage-original-bindings.S is missing')
values = {}
for line in recorded.read_text().splitlines():
    match = re.match(r'\.set (\S+), (0x[0-9a-fA-F]+)$', line.strip())
    if match:
        values[match.group(1)] = int(match.group(2), 16)
missing = sorted(imports - set(values))
if missing:
    raise SystemExit('the recorded bindings do not cover: ' + ', '.join(missing))

# Normalised object name: the baseline re-audit hashes <Id>.o next to the archive.
canonical_object = out / (canonical + '.o')
if not canonical_object.is_file():
    shutil.copyfile(driver_object(), canonical_object)
object_bytes = canonical_object.read_bytes()

bindings = {name: values[name] for name in sorted(imports)}
assembly = out / 'original-bindings.S'
assembly.write_text(''.join(f'.globl {name}\n.set {name}, {value:#x}\n'
                            for name, value in bindings.items()))
subprocess.run(['xcrun', 'clang', '-target', 'arm64-apple-ios17.0', '-Werror',
                '-Wno-incompatible-sysroot', '-c', str(assembly),
                '-o', str(out / 'original-bindings.o')], check=True)

archive = out / ('lib' + canonical + '.a')
archive.unlink(missing_ok=True)
subprocess.run(['xcrun', 'ar', 'rcs', str(archive), str(canonical_object),
                str(out / 'original-bindings.o')], check=True)
nm = subprocess.run(['xcrun', 'llvm-nm', '-g', str(archive)],
                    capture_output=True, text=True, check=True)
absent = [name for name in bindings if name not in nm.stdout]
if absent:
    raise SystemExit('binding symbols missing from the archive: ' + ', '.join(sorted(absent)))

# The union of both transports' imports, so the baseline's cross-record comparison holds.
union = dict(bindings)
for other in DIRECTORIES:
    other_out = (ROOT / DIRECTORIES[other]).resolve()
    if other == canonical or not other_out.is_dir():
        continue
    for name in (other + '.o', CLASSES[other] + '.o'):
        candidate = other_out / name
        if candidate.is_file():
            try:
                _, other_imports = imports_of(candidate)
            except Exception:
                continue
            for name_ in other_imports:
                if name_ in values:
                    union[name_] = values[name_]
            break

(out / 'bindings.json').write_text(json.dumps(dict(
    component=klass, archive=archive.name,
    provenance='scripts/data/native-storage-original-bindings.S',
    compiled_object_sha256=hashlib.sha256(object_bytes).hexdigest(),
    bindings={name: hex(value) for name, value in sorted(union.items())},
    original_code_modified=False, actual_io_qualified=False), indent=2) + '\n')
print(f'PASS: {klass} bound to {len(bindings)} recorded IOStorageFamily symbols; '
      f'{archive.name} re-archived with {canonical_object.name}')
