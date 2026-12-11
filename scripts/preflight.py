#!/usr/bin/env python3
"""Board preflight for rmx1901: refuse the combinations that compile and then die on the device.

This is the board-specific half of what /zh/porting/platform calls ShengPreflight ("read its
board checks, then write checks for the target's firmware and memory layout"). The official
component validates a UEFI firmware volume; this board boots U-Boot, so the checks that matter
here are the ones the device tree, board.toml and the patch series have to satisfy together.

Each rule below exists because the combination already cost a build on this port:

  A  unixnu,cluster-type without a cluster patch.  The ADT carries the property unchanged, and the
     topology parser turns it into phys_cluster_id = (cluster_type == P). With MAX_CPU_CLUSTERS
     still 1 that writes cluster_phys_to_logical[1] past a one-element array; release builds do
     not assert, so the kernel dies before the console comes up. UniXNU's own device records say
     the property "must never ship without native-smp-type-clusters.patch". Hit on 2026-12-12.

  B  A handed-over window above 1 GiB.  DarwinBoot allocates owned_memory_size out of the EFI
     memory map. 0x7e000000 (1.97 GiB) returns EFI_OUT_OF_RESOURCES and the kernel is never
     reached; 0x20000000 (512 MiB) boots with MEM totalMiB=512.

  C  An exported (unixnu,adt-name) node below 16 MiB.  The arm-io window base is the lowest
     exported address aligned down to 16 MiB. A node at 0x100000 would move the base from
     0x17000000 to 0x100000 and shift every register offset the kernel reads.

Usage: python3 scripts/preflight.py [repo_root]
Exit status is 1 when any rule fails, with the reason and the source of the rule.
"""

import pathlib
import re
import sys

ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
failures = []
passes = []


def fail(rule, message):
    failures.append((rule, message))


def ok(rule, message):
    passes.append((rule, message))


def read(path):
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def number(token):
    token = token.strip()
    try:
        return int(token, 0)
    except ValueError:
        return None


BOARD_DTS = sorted((ROOT / "dts").glob("*.dts"))
BOARD_TOML = ROOT / "board.toml"

# ---------------------------------------------------------------- rule A
# Every cpu node carrying unixnu,cluster-type needs a patch that grows the topology to two
# clusters. The patch is looked for by content, not by name, because the port may carry its own.
def cluster_tagged_cpus():
    tagged = []
    for path in BOARD_DTS:
        text = read(path)
        if text is None:
            continue
        for node in re.finditer(r"(cpu@[0-9a-fA-F]+)\s*\{([^{}]*)\}", text):
            if "unixnu,cluster-type" in node.group(2):
                tagged.append((path.name, node.group(1), node.group(2)))
    return tagged


def series_patch_texts():
    texts = []
    for name in ("patches/xnu/series", "patches/xnu/series.appended"):
        listing = read(ROOT / name)
        if listing is None:
            continue
        for line in listing.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            body = read(ROOT / "patches" / "xnu" / line)
            if body is not None:
                texts.append((line, body))
    return texts


tagged = cluster_tagged_cpus()
if tagged:
    grows = [name for name, body in series_patch_texts()
             if re.search(r"MAX_CPU_CLUSTERS\s+2\b", body)]
    if grows:
        ok("A", "cluster-type present and %s grows MAX_CPU_CLUSTERS to 2" % ", ".join(grows))
    else:
        for file, node, body in tagged:
            kinds = sorted(set(re.findall(r'unixnu,cluster-type\s*=\s*"([EP])"', body)))
            fail("A", "dts/%s:%s carries unixnu,cluster-type (%s) but no patch in "
                      "patches/xnu/series sets MAX_CPU_CLUSTERS to 2; with it still 1 the "
                      "topology parser writes cluster_phys_to_logical[1] past a one-element "
                      "array and the kernel dies before the console" %
                      (file, node, "/".join(kinds) or "?"))
else:
    ok("A", "no cpu node carries unixnu,cluster-type, so no cluster patch is required")

# ---------------------------------------------------------------- rule B
if BOARD_TOML.exists():
    text = read(BOARD_TOML) or ""
    match = re.search(r"owned_memory_size\s*=\s*\"?(0x[0-9a-fA-F]+|\d+)\"?", text)
    if match is None:
        ok("B", "board.toml declares no owned_memory_size")
    else:
        size = number(match.group(1))
        if size is None:
            fail("B", "board.toml owned_memory_size is not a number: %s" % match.group(1))
        elif size > 0x40000000:
            fail("B", "board.toml hands over 0x%x bytes (> 1 GiB); 1.97 GiB returned "
                      "EFI_OUT_OF_RESOURCES on this board, 512 MiB boots" % size)
        else:
            ok("B", "owned_memory_size 0x%x is inside the range this board boots" % size)
else:
    fail("B", "board.toml is missing, so the handed-over window cannot be checked")

# ---------------------------------------------------------------- rule C
for path in BOARD_DTS:
    text = read(path)
    if text is None:
        continue
    cells = re.search(r"#address-cells\s*=\s*<\s*(\d+)\s*>\s*;", text)
    wide = int(cells.group(1)) if cells else 2
    for node in re.finditer(r"\{([^{}]*unixnu,adt-name\s*=[^{}]*)\}", text):
        body = node.group(1)
        name = re.search(r'unixnu,adt-name\s*=\s*"([^"]+)"', body)
        reg = re.search(r"reg\s*=\s*<([^>]*)>", body)
        if name is None or reg is None:
            continue
        words = [number(word) for word in reg.group(1).split()]
        if not words or None in words or len(words) < wide:
            continue
        address = 0
        for word in words[:wide]:
            address = (address << 32) | word
        if address < 0x01000000:
            fail("C", "dts/%s exports %s at 0x%x (< 16 MiB); the arm-io base aligns down to "
                      "16 MiB and this node would move it and shift every register offset" %
                 (path.name, name.group(1), address))
        else:
            ok("C", "dts/%s exports %s at 0x%x" % (path.name, name.group(1), address))

# ---------------------------------------------------------------- report
for rule, message in passes:
    print("ok   %s  %s" % (rule, message))
for rule, message in failures:
    print("FAIL %s  %s" % (rule, message), file=sys.stderr)

if failures:
    print("\npreflight: %d rule(s) failed" % len(failures), file=sys.stderr)
    sys.exit(1)

print("\npreflight: all rules pass")
