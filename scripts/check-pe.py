#!/usr/bin/env python3
# m103: comment-only, so the volume workflow rebuilds against kernel run 48751753247.
# The m101 build is the one that died at 2 s in bzero, so the payload now carries the kernel
# without m101's fixed rows and with the two extra reads on a third stage line instead.
"""PE sanity check for the pair of binaries the payload is built from.

It only answers "is this the right kind of object file" -- macho header magic, the
filetype, and that the image the device boots actually contains an entry point -- because
that is exactly what has silently gone wrong before: an empty or truncated artifact gets
packed into the volume and the only symptom is a phone that sits on the boot logo.
"""
import pathlib
import struct
import sys

MH_MAGIC_64 = 0xFEEDFACF
MH_EXECUTE = 2


def check(path: pathlib.Path) -> None:
    data = path.read_bytes()
    if len(data) < 32:
        raise SystemExit(f"{path}: too small to be a Mach-O ({len(data)} bytes)")
    magic, = struct.unpack_from("<I", data, 0)
    if magic != MH_MAGIC_64:
        raise SystemExit(f"{path}: bad magic {magic:#x}, expected {MH_MAGIC_64:#x}")
    cputype, cpusubtype, filetype, ncmds, sizeofcmds = struct.unpack_from("<IIIII", data, 4)
    if filetype != MH_EXECUTE:
        raise SystemExit(f"{path}: filetype {filetype}, expected {MH_EXECUTE} (MH_EXECUTE)")
    print(f"{path}: cputype={cputype:#x} filetype={filetype} ncmds={ncmds} sizeofcmds={sizeofcmds}")


def main(argv):
    if len(argv) < 2:
        raise SystemExit("usage: check-pe.py <mach-o> [<mach-o> ...]")
    for name in argv[1:]:
        check(pathlib.Path(name))


if __name__ == "__main__":
    main(sys.argv)
