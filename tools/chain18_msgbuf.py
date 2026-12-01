#!/usr/bin/env python3
"""chain18: read the kernel message buffer instead of the console hook.

chain17 proved the pager draws, and proved why it looked empty after startup:
boot_progress_putc() only receives characters while the early console owns the
output path. Once the real console takes over, printf text goes to msgbuf and
the hook goes quiet, so storage/APFS/launchd never reached the panel.

This patch leaves the console ring alone and adds a reader for the kernel
message buffer (struct msgbuf: msg_size, msg_bufx, msg_bufc), rendered as the
same alternating full-screen page. The page header says whether msgbufp was
reachable, so a blank page is self-explaining.
"""
import os
import sys

root = os.environ.get("DEVICE_DIR") or (sys.argv[1] if len(sys.argv) > 1 else ".")
prog = os.path.join(root, "package", "BootProgress.c")
s = open(prog).read()

helpers = "\n".join([
    "/* chain18: the panel reads the kernel message buffer directly, because the",
    "   console hook stops receiving characters once the real console takes over. */",
    "#include <sys/msgbuf.h>",
    "extern struct msgbuf *msgbufp;",
    "",
    "#define BP_MB_LINES 240",
    "static char bp_mb_lines[BP_MB_LINES][BP_COLS];",
    "static char bp_mb_tmp[BP_MB_LINES * (BP_COLS - 1) + 1];",
    "static unsigned bp_mb_count;",
    "static unsigned bp_mb_stamp = ~0U;",
    "",
    "static void bp_mb_refresh(unsigned now) {",
    "  unsigned size, x, i, n, cap, start, total;",
    "  char *buf;",
    "  if (bp_mb_stamp == now / 3) return;",
    "  bp_mb_stamp = now / 3;",
    "  if (!msgbufp || !msgbufp->msg_bufc) { bp_mb_count = 0; return; }",
    "  size = (unsigned)msgbufp->msg_size;",
    "  if (size < 2) { bp_mb_count = 0; return; }",
    "  buf = msgbufp->msg_bufc;",
    "  x = (unsigned)msgbufp->msg_bufx;",
    "  if (x >= size) x %= size;",
    "  cap = sizeof(bp_mb_tmp) - 1;",
    "  n = size < cap ? size : cap;",
    "  for (i = 0; i < n; ++i) { unsigned idx = (x + size - 1 - i) % size; bp_mb_tmp[i] = buf[idx]; }",
    "  for (i = 0; i < n / 2; ++i) { char t = bp_mb_tmp[i]; bp_mb_tmp[i] = bp_mb_tmp[n - 1 - i]; bp_mb_tmp[n - 1 - i] = t; }",
    "  bp_mb_tmp[n] = 0;",
    "  total = 0; start = 0;",
    "  for (i = 0; i <= n; ++i) {",
    "    if (i == n || bp_mb_tmp[i] == '\\n') {",
    "      unsigned len = i - start;",
    "      if (len > 0 || i < n) {",
    "        if (total == BP_MB_LINES) {",
    "          __builtin_memmove(bp_mb_lines[0], bp_mb_lines[1], (BP_MB_LINES - 1) * BP_COLS);",
    "          total = BP_MB_LINES - 1;",
    "        }",
    "        if (len > BP_COLS - 1) { start = i - (BP_COLS - 1); len = BP_COLS - 1; }",
    "        __builtin_memcpy(bp_mb_lines[total], bp_mb_tmp + start, len);",
    "        bp_mb_lines[total][len] = 0;",
    "        ++total;",
    "      }",
    "      start = i + 1;",
    "    }",
    "  }",
    "  bp_mb_count = total;",
    "}",
    "",
])

anchor_fn = "static void draw(unsigned now) {"
if s.count(anchor_fn) != 1:
    raise SystemExit("draw anchor count %d" % s.count(anchor_fn))
s = s.replace(anchor_fn, helpers + anchor_fn)

anchor = "  const struct bp_core *visible=started ? &render_snapshot : &state;"
if s.count(anchor) != 1:
    raise SystemExit("visible anchor count %d" % s.count(anchor))

block = anchor + "\n" + "\n".join([
    "",
    "  /* chain18: alternate the panel with a full-screen page read from msgbuf. */",
    "  {",
    "    unsigned slot = now / 6;",
    "    if (slot & 1u) {",
    "      unsigned pg, r, k;",
    "      char hb[BP_COLS];",
    "      bp_mb_refresh(now);",
    "      if (!bp_mb_count) {",
    "        unsigned last = visible->logs[visible->log_row][0] ? visible->log_row",
    "                      : (visible->log_row + BP_LOGS - 1) % BP_LOGS;",
    "        snprintf(hb, sizeof(hb), \"MSGBUF unreachable - console ring only (%u lines)\", BP_LOGS);",
    "        bar(0, hb, 0xffffffff, BP_BAR_STOP);",
    "        for (r = 0; r < 14; ++r)",
    "          line(1 + r, visible->logs[(last + BP_LOGS - r) % BP_LOGS], 0xffffffff);",
    "        return;",
    "      }",
    "      pg = (slot / 2) % 4;",
    "      snprintf(hb, sizeof(hb), \"KERNEL MSGBUF page %u/4  lines %u..%u of %u\",",
    "               pg + 1, pg * 46, pg * 46 + 45, bp_mb_count);",
    "      bar(0, hb, 0xffffffff, BP_BAR_LIVE);",
    "      for (r = 0; r < 46; ++r) {",
    "        k = pg * 46 + r;",
    "        line(1 + r, (k < bp_mb_count) ? bp_mb_lines[bp_mb_count - 1 - k] : \"\", 0xffffffff);",
    "      }",
    "      return;",
    "    }",
    "  }",
])

s = s.replace(anchor, block)
open(prog, "w").write(s)
print("chain18 patched:", len(s))
