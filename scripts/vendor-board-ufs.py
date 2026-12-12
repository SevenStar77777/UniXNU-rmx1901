#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-2-Clause-Patent
"""Materialize package/ufs from the pinned ShengUfs revision plus this board's overlay.

package/ufs is not a hand-maintained fork: it is upstream UniXNU/ShengUfs at the
revision named in package/ufs-overlay/upstream-revision.txt, with exactly two files
changed, and this script rebuilds it from those inputs:

  board.patch   unified diff against the upstream tree: GccUfs.h (SDM670/SDM845 UFS
                clock table) and NativeUfs::inspect (no memory-PHY GDSCR here)
  BOARD.md      provenance note, copied into the tree
  SHA256SUMS    digest of every file in the result, so drift in either the tarball or
                the patch is caught instead of silently vendored

Usage:
  python3 scripts/vendor-board-ufs.py                 # download the tarball and write package/ufs
  python3 scripts/vendor-board-ufs.py --check         # verify the tree on disk matches SHA256SUMS
  python3 scripts/vendor-board-ufs.py --tarball FILE  # extract a local tarball instead of downloading
"""
import argparse
import hashlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / 'package/ufs-overlay'
TARGET = ROOT / 'package/ufs'
SOURCE = 'UniXNU/ShengUfs'


def pinned_revision():
    """The revision package/ufs is generated from, and the lock must agree if it mentions it."""
    pin = OVERLAY / 'upstream-revision.txt'
    revision = pin.read_text().splitlines()[0].strip()
    if len(revision) != 40:
        raise SystemExit(f'{pin}: first line must be a full commit id')
    locked = None
    name = None
    for line in (ROOT / 'unixnu.lock').read_text().splitlines():
        stripped = line.strip()
        if stripped.startswith('[source.'):
            name = stripped[len('[source."'):-2]
        elif stripped.startswith('commit = ') and name == 'ShengUfs':
            locked = stripped.split('"')[1]
    if locked and locked != revision:
        raise SystemExit(f'{pin} says {revision} but unixnu.lock says {locked}')
    return revision


def download(revision):
    url = f'https://codeload.github.com/{SOURCE}/tar.gz/{revision}'
    print(f'vendor: fetch {url}')
    temporary = tempfile.NamedTemporaryFile(suffix='.tar.gz', delete=False)
    with urllib.request.urlopen(url) as response, temporary:
        shutil.copyfileobj(response, temporary)
    return Path(temporary.name)


def extract(tarball, destination):
    with tarfile.open(tarball) as archive:
        root = archive.getmembers()[0].name.split('/')[0]
        try:
            archive.extractall(destination, filter='data')
        except TypeError:
            archive.extractall(destination)
        return destination / root


def apply_patch(tree):
    patch = OVERLAY / 'board.patch'
    subprocess.run(['git', 'apply', '-p1', str(patch)], cwd=tree, check=True)
    shutil.copyfile(OVERLAY / 'BOARD.md', tree / 'BOARD.md')


def verify(tree):
    expected = {}
    for line in (OVERLAY / 'SHA256SUMS').read_text().splitlines():
        if line.strip():
            digest, path = line.split('  ', 1)
            expected[path] = digest
    actual = {}
    for path in sorted(p for p in tree.rglob('*') if p.is_file()):
        relative = path.relative_to(tree).as_posix()
        actual[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    missing = sorted(set(expected) - set(actual))
    extra = sorted(set(actual) - set(expected))
    differing = sorted(p for p in set(expected) & set(actual) if expected[p] != actual[p])
    if missing or extra or differing:
        for group, names in (('missing', missing), ('unexpected', extra), ('digest mismatch', differing)):
            for name in names:
                print(f'vendor: {group}: {name}', file=sys.stderr)
        raise SystemExit(1)
    print(f'vendor: {len(expected)} files match SHA256SUMS')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true', help='verify package/ufs against SHA256SUMS')
    parser.add_argument('--tarball', type=Path, help='use a local tarball instead of downloading')
    arguments = parser.parse_args()

    if arguments.check:
        verify(TARGET)
        return

    revision = pinned_revision()
    tarball = arguments.tarball or download(revision)
    staging = Path(tempfile.mkdtemp(prefix='shengufs-'))
    try:
        tree = extract(tarball, staging)
        apply_patch(tree)
        verify(tree)
        if TARGET.exists():
            shutil.rmtree(TARGET)
        shutil.copytree(tree, TARGET)
        print(f'vendor: wrote {TARGET.relative_to(ROOT)} from {SOURCE}@{revision[:12]}')
    finally:
        shutil.rmtree(staging, ignore_errors=True)
        if not arguments.tarball:
            tarball.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
