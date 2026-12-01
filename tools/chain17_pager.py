#!/usr/bin/env python3
"""chain17: give the panel a full-screen kernel console page.

Two edits in the device repository, both device-owned files:

1. package/BootProgressCore.h: BP_LOGS 14 -> 184, so the ring keeps four full
   screens of kernel console text instead of two rows more than one screen.
2. package/BootProgress.c: after the render snapshot is chosen, alternate the
   whole panel with a 46-line log page that walks backwards through the ring.

Why: the console section is drawn at rows 16..23 and the process-exit block
repaints exactly those rows, so a pid-1 exit (our case) hides the kernel text
that is already being captured. Rows 1..46 are only used by the counter page,
so an alternating full-screen page cannot collide with anything.
"""
import os
import re
import sys

root = os.environ.get("DEVICE_DIR") or (sys.argv[1] if len(sys.argv) > 1 else ".")

core = os.path.join(root, "package", "BootProgressCore.h")
prog = os.path.join(root, "package", "BootProgress.c")

s = open(core).read()
s2, n = re.subn(r"#define BP_LOGS\s+14\b", "#define BP_LOGS 184", s)
if n != 1:
    raise SystemExit("BP_LOGS 14 not found exactly once in %s (%d)" % (core, n))
open(core, "w").write(s2)
print("BP_LOGS 184:", core)

s = open(prog).read()
anchor = "  const struct bp_core *visible=started ? &render_snapshot : &state;"
if s.count(anchor) != 1:
    raise SystemExit("anchor count %d in %s" % (s.count(anchor), prog))

block = anchor + "\n" + "\n".join([
    "",
    "  /* chain17: alternate the panel with a full-screen kernel console page.",
    "     The console section at rows 16..23 is repainted by the process-exit",
    "     block, so a pid-1 exit hides text that was already captured. This page",
    "     owns rows 1..46 exclusively and steps one screen back every 12 s, so a",
    "     few photographs cover the whole ring. */",
    "  {",
    "    unsigned lpages = (BP_LOGS > 46) ? (BP_LOGS / 46) : 1;",
    "    unsigned slot = now / 6;",
    "    if (slot & 1u) {",
    "      unsigned pg = (slot / 2) % lpages;",
    "      unsigned last = visible->logs[visible->log_row][0] ? visible->log_row",
    "                    : (visible->log_row + BP_LOGS - 1) % BP_LOGS;",
    "      char hb[BP_COLS];",
    "      snprintf(hb, sizeof(hb), \"KERNEL CONSOLE page %u/%u  lines %u..%u back from newest\",",
    "               pg + 1, lpages, pg * 46, pg * 46 + 45);",
    "      bar(0, hb, 0xffffffff, BP_BAR_LIVE);",
    "      for (unsigned r = 0; r < 46; ++r) {",
    "        unsigned k = pg * 46 + r;",
    "        line(1 + r, (k < BP_LOGS) ? visible->logs[(last + BP_LOGS - k) % BP_LOGS] : \"\", 0xffffffff);",
    "      }",
    "      return;",
    "    }",
    "  }",
])

s = s.replace(anchor, block)
open(prog, "w").write(s)
print("pager inserted:", prog, len(s))
