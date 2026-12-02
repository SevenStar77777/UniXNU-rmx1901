#!/usr/bin/env python3
"""chain25: find out whether Rmx1901WindowPublisher is probed at all.

Facts from the flashed kernel (IMG_5528..5531): UFS block reads = 576 and
read time = 0 ms, so the transport works; native_ufs_root_step stays 0, so
sweet_ufs_root() never ran, so the publisher never got as far as calling
sweet_ufs_rootdev(). Either probe() is never entered (personality/resource gate)
or start() bails early.

So count all three: probe entered, probe gated on the boot arg, start entered,
and which start() early-return fired (1..5). Shown on the UFS row as
win=probe/gated/start/bail.
"""
import os
import sys

root = os.environ.get("DEVICE_DIR") or (sys.argv[1] if len(sys.argv) > 1 else ".")
publisher = os.path.join(root, "package", "Rmx1901WindowPublisher.cpp")
prog = os.path.join(root, "package", "BootProgress.c")


def die(msg):
    print("chain25: " + msg)
    sys.exit(1)


def sub(text, old, new, what):
    if old not in text:
        die("anchor missing: " + what)
    return text.replace(old, new, 1)


# ---------------- publisher counters ----------------
p = open(publisher).read()
if "rmx1901_window_probe_entered" in p:
    pass
else:
    p = sub(p,
            'extern "C" volatile uint32_t native_ufs_blocks_published;',
            'extern "C" volatile uint32_t native_ufs_blocks_published;\n'
            'extern "C" {\n'
            'volatile uint32_t rmx1901_window_probe_entered;\n'
            'volatile uint32_t rmx1901_window_probe_gated;\n'
            'volatile uint32_t rmx1901_window_start_calls;\n'
            'volatile uint32_t rmx1901_window_start_bail;\n'
            '}',
            "counter definitions")

    p = sub(p,
            'IOService *Rmx1901WindowPublisher::probe(IOService *provider, SInt32 *score) {\n'
            '  unsigned enable = 0;\n',
            'IOService *Rmx1901WindowPublisher::probe(IOService *provider, SInt32 *score) {\n'
            '  rmx1901_window_probe_entered++;\n'
            '  unsigned enable = 0;\n',
            "probe entry")

    p = sub(p,
            '      enable != 1) {\n    return nullptr;\n  }',
            '      enable != 1) {\n    rmx1901_window_probe_gated++;\n    return nullptr;\n  }',
            "probe boot-arg gate")

    p = sub(p,
            'bool Rmx1901WindowPublisher::start(IOService *provider) {\n'
            '  if (!IOService::start(provider)) return false;\n',
            'bool Rmx1901WindowPublisher::start(IOService *provider) {\n'
            '  rmx1901_window_start_calls++;\n'
            '  if (!IOService::start(provider)) { rmx1901_window_start_bail = 1; return false; }\n',
            "start entry")

    p = sub(p,
            '  if (sweet_ufs_rootdev(&ignored)) return false;',
            '  if (sweet_ufs_rootdev(&ignored)) { rmx1901_window_start_bail = 2; return false; }',
            "rootdev bail")

    p = sub(p,
            '  if (!first || !nblocks || blockBytes != kBlockBytes) return false;',
            '  if (!first || !nblocks || blockBytes != kBlockBytes) { rmx1901_window_start_bail = 3; return false; }',
            "geometry bail")

    p = sub(p,
            '  if (!transfer || !gate) return false;',
            '  if (!transfer || !gate) { rmx1901_window_start_bail = 4; return false; }',
            "buffer bail")

    p = sub(p,
            '  if (!bytes || !readManifest()) return false;',
            '  if (!bytes || !readManifest()) { rmx1901_window_start_bail = 5; return false; }',
            "manifest bail")

    open(publisher, "w").write(p)

# ---------------- show them on the UFS row ----------------
c = open(prog).read()
if "rmx1901_window_probe_entered" in c:
    pass
else:
    c = sub(c,
            'extern volatile uint32_t native_ufs_root_step __attribute__((weak_import));',
            'extern volatile uint32_t native_ufs_root_step __attribute__((weak_import));\n'
            'extern volatile uint32_t rmx1901_window_probe_entered __attribute__((weak_import));\n'
            'extern volatile uint32_t rmx1901_window_probe_gated __attribute__((weak_import));\n'
            'extern volatile uint32_t rmx1901_window_start_calls __attribute__((weak_import));\n'
            'extern volatile uint32_t rmx1901_window_start_bail __attribute__((weak_import));\n'
            '#define BP_WIN(sym) (&sym ? (unsigned)sym : 0u)',
            "panel externs")

    c = sub(c,
            '    snprintf(b,sizeof(b),"UFS step=%u apfs=%d/%u vfs=%.44s",\n'
            '      native_ufs_root_step,native_apfs_load_status,native_apfs_registered,\n'
            '      (&native_vfs_names[0] && native_vfs_names[0]) ? native_vfs_names : "(unset)");',
            '    snprintf(b,sizeof(b),"UFS step=%u apfs=%d/%u win=%u/%u/%u/%u vfs=%.20s",\n'
            '      native_ufs_root_step,native_apfs_load_status,native_apfs_registered,\n'
            '      BP_WIN(rmx1901_window_probe_entered),BP_WIN(rmx1901_window_probe_gated),\n'
            '      BP_WIN(rmx1901_window_start_calls),BP_WIN(rmx1901_window_start_bail),\n'
            '      (&native_vfs_names[0] && native_vfs_names[0]) ? native_vfs_names : "(unset)");',
            "UFS row text")

    open(prog, "w").write(c)

print("chain25 patched: publisher=%d bytes prog=%d bytes" % (len(p), len(c)))
