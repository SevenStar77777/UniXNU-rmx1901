#!/usr/bin/env python3
"""Read the APFS identities out of a packed Data seed.

The kernel binds the scratch Data lookup at compile time (build-xnu-4k-baseline.sh
writes the seed's APFS volume UUID into owner-data-volume.h), so the identity has to be
observed, not guessed. hdiutil and diskutil are the only implementation that agrees
with what the kernel will see, so this runs on macOS and speaks plist.

The seed is a sparse raw image: it carries no partition map, so hdiutil has to be told
that it is one (diskimage-class=CRawDiskImage), otherwise it answers 'image not recognized'.

usage: seed-uuid.py --seed data.dbr --raw data.raw --darwinboot drivers/DarwinBoot/Test
"""
import argparse
import plistlib
import re
import subprocess
import sys
from pathlib import Path


def expand(seed, test_dir, raw):
    sys.path.insert(0, str(test_dir))
    import packed_ramdisk

    blob = Path(seed).read_bytes()
    logical, extents = packed_ramdisk.regions(blob)
    print('packed seed: logical %d bytes, %d extents, %d nonzero bytes'
          % (logical, len(extents), sum(len(d) for _, d in extents)))
    with Path(raw).open('wb') as stream:
        stream.truncate(logical)
        for offset, data in extents:
            stream.seek(offset)
            stream.write(data)
    print('expanded to %s (%d bytes)' % (raw, Path(raw).stat().st_size))


def attach(raw):
    base = ['hdiutil', 'attach', '-readonly', '-nobrowse']
    attempts = [base + ['-imagekey', 'diskimage-class=CRawDiskImage', raw], base + [raw]]
    for command in attempts:
        done = subprocess.run(command, capture_output=True, text=True)
        print(' '.join(command))
        print(done.stdout)
        if done.returncode == 0:
            return done.stdout
        print(done.stderr)
    return ''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--raw', required=True)
    parser.add_argument('--darwinboot', required=True, help='drivers/DarwinBoot/Test')
    args = parser.parse_args()
    expand(args.seed, args.darwinboot, args.raw)

    stdout = attach(args.raw)
    device = None
    for line in stdout.splitlines():
        match = re.match(r'^(/dev/disk\d+)\s', line)
        if match and 'Apple_APFS' in line:
            device = match.group(1)
            break
    if not device:
        match = re.search(r'/dev/disk\d+', stdout)
        device = match.group(0) if match else None
    print('attached as', device)

    print(subprocess.run(['diskutil', 'apfs', 'list'], capture_output=True, text=True).stdout)
    plist = subprocess.run(['diskutil', 'apfs', 'list', '-plist'], capture_output=True, text=True)
    print('---- volumes ----')
    document = None
    try:
        document = plistlib.loads(plist.stdout.encode())
    except Exception as error:
        print('cannot parse the plist:', error)
        print(plist.stdout[:400], plist.stderr[:400])
    if document:
        for container in document.get('Containers') or []:
            print('container %s uuid %s'
                  % (container.get('ContainerReference'), container.get('APFSContainerUUID')))
            for volume in container.get('Volumes') or []:
                print('  volume %s name %r roles %r uuid %s'
                      % (volume.get('DeviceIdentifier'), volume.get('Name'),
                         volume.get('Roles'), volume.get('APFSVolumeUUID')))
    if device:
        subprocess.run(['hdiutil', 'detach', device], capture_output=True, text=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
