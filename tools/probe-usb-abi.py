#!/usr/bin/env python3
"""Dump the USB controller vtable family out of a release kernelcache, on the machine that has the IPSW.

Why this exists: `.github/workflows/probe-abi.yml` scanned for `LC_DYLD_CHAINED_FIXUPS` and `LC_SYMTAB`.
A 17.7.11 (21H461) release kernelcache has neither -- it is a classic prelinked image with
`__PRELINK_TEXT` / `__PLK_TEXT_EXEC` / `__PLK_DATA_CONST` and its pointers are stored with the two
32-bit halves swapped -- so that probe could only ever go green while finding nothing. This script
reads the same structure the loader does and prints the vtable tables instead.

Usage:
    python tools/probe-usb-abi.py --ipsw /path/to/iPad_Pro_17.7.11_21H461_Restore.ipsw
    python tools/probe-usb-abi.py --cache /path/to/kernelcache.decompressed --json out.json

Needs the `lzfse` wheel (`pip install lzfse`) for the first form; the second form needs nothing.
"""
import argparse
import json
import struct
import sys
import zipfile

LC_SEGMENT_64 = 0x19
LC_SYMTAB = 0x2
LC_DYLD_CHAINED_FIXUPS = 0x80000034


def decompress_kernelcache(ipsw):
    """kernelcache.release.* out of the IPSW, lzfse-decoded."""
    import lzfse
    with zipfile.ZipFile(ipsw) as archive:
        names = [n for n in archive.namelist() if 'kernelcache' in n.lower()]
        if not names:
            raise SystemExit('no kernelcache inside the IPSW')
        name = next((n for n in names if 'release' in n.lower()), names[0])
        raw = archive.read(name)
    start = raw.find(b'bvx2')
    if start < 0:
        return raw
    return lzfse.decompress(raw[start:])


class MachO:
    """The segment table of one arm64e image. Enough to map a vm address to a file offset."""

    def __init__(self, data, at=0):
        self.data = data
        magic, cpu, _, self.kind, count, _ = struct.unpack_from('<6I', data, at)
        if (magic, cpu) != (0xfeedfacf, 0x100000c):
            raise SystemExit(f'not an arm64e Mach-O at {at:#x}')
        self.segments, self.commands = [], []
        offset = at + 32
        for _ in range(count):
            command, length = struct.unpack_from('<II', data, offset)
            self.commands.append(command)
            if command == LC_SEGMENT_64:
                name, va, size, fileoff, filesize = struct.unpack_from('<16s4Q', data, offset + 8)
                self.segments.append({'name': name.rstrip(b'\0').decode(), 'va': va, 'size': size,
                                      'fileoff': fileoff, 'filesize': filesize})
            offset += length
        self.base = next(s['va'] for s in self.segments if s['fileoff'] == 0 and s['filesize'])

    def segment(self, name):
        return next((s for s in self.segments if s['name'] == name), None)

    def offset(self, va, length=1):
        for s in self.segments:
            if s['va'] <= va and va + length <= s['va'] + s['filesize']:
                return s['fileoff'] + va - s['va']
        raise ValueError(f'unbacked address {va:#x}')

    def code_ranges(self):
        names = ('__TEXT', '__TEXT_EXEC', '__PRELINK_TEXT', '__PLK_TEXT_EXEC')
        return [(s['va'], s['va'] + s['size']) for s in self.segments if s['name'] in names]

    def is_code(self, va):
        return any(low <= va < high for low, high in self.code_ranges())

    def has(self, command):
        return command in self.commands


def split_pointer(word):
    """Release prelinked caches store a 64-bit pointer with the two 32-bit halves swapped."""
    return ((word & 0xffffffff) << 32) | (word >> 32)


def tables(image, segment_name='__PLK_DATA_CONST', minimum=256):
    segment = image.segment(segment_name)
    if segment is None:
        raise SystemExit(f'{segment_name} missing')
    count = segment['filesize'] // 8
    words = struct.unpack_from(f'<{count}Q', image.data, segment['fileoff'])
    runs, index = [], 0
    while index < count:
        if image.is_code(split_pointer(words[index])):
            end = index
            while end + 1 < count and image.is_code(split_pointer(words[end + 1])):
                end += 1
            if end - index + 1 >= minimum:
                runs.append((segment['va'] + 8 * index, words[index:end + 1]))
            index = end + 1
        else:
            index += 1
    return runs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--ipsw', help='restore IPSW that contains the kernelcache')
    parser.add_argument('--cache', help='already decompressed kernelcache')
    parser.add_argument('--json', help='write the tables here')
    parser.add_argument('--minimum', type=int, default=256)
    options = parser.parse_args()
    if not options.ipsw and not options.cache:
        parser.error('give --ipsw or --cache')

    raw = open(options.cache, 'rb').read() if options.cache else decompress_kernelcache(options.ipsw)
    print(f'image {len(raw)} bytes')

    at = 0
    if raw[:4] == b'\xca\xfe\xba\xbe':
        count, = struct.unpack_from('>I', raw, 4)
        for index in range(count):
            cpu, _, offset, _, _ = struct.unpack_from('>iIIII', raw, 8 + 20 * index)
            if cpu == 0x0100000c:
                at = offset
                break
    image = MachO(raw, at)
    print(f'base {image.base:#x}')
    print('chained fixups:', image.has(LC_DYLD_CHAINED_FIXUPS), ' symtab:', image.has(LC_SYMTAB))

    found = tables(image, minimum=options.minimum)
    print(f'tables >= {options.minimum} slots: {len(found)}')
    dump = []
    for va, words in found:
        targets = [split_pointer(w) for w in words]
        dump.append({'vtable': hex(va), 'slots': len(words), 'targets': [hex(t) for t in targets]})
        print(f'  {va:#x} slots={len(words)} first={targets[0]:#x} last={targets[-1]:#x}')

    if options.json:
        with open(options.json, 'w') as handle:
            json.dump(dump, handle, indent=1)
        print('wrote', options.json)


if __name__ == '__main__':
    sys.exit(main())
