#!/usr/bin/env python3
"""chain24: page the console ring instead of only ever showing its newest 7 lines.

chain19's tool was written against a BootProgress.c that no longer exists: it did
`s.replace(anchor, block)` with an anchor that had vanished, printed the same
length, exited 0, and the build happily shipped a kernel with no pager. This tool
aborts on a missed anchor instead of pretending.

Two edits:
  * BootProgressCore.h: BP_LOGS 14 -> 184, so the ring actually keeps a screenful
    of history rather than 14 lines;
  * BootProgress.c: the console block draws pages of 7 rows cycling every 6 s,
    and the exit block yields every other 6 s phase, so exit records and old
    console text alternate on screen instead of one always hiding the other.
"""
import os
import sys

root = os.environ.get("DEVICE_DIR") or (sys.argv[1] if len(sys.argv) > 1 else ".")
core_h = os.path.join(root, "package", "BootProgressCore.h")
prog = os.path.join(root, "package", "BootProgress.c")


def die(msg):
    print("chain24: " + msg)
    sys.exit(1)


# ---- 1. ring size -----------------------------------------------------------
h = open(core_h).read()
if "#define BP_LOGS 14" in h:
    h = h.replace("#define BP_LOGS 14", "#define BP_LOGS 184", 1)
elif "#define BP_LOGS 184" in h:
    pass
else:
    die("BP_LOGS define not found in BootProgressCore.h")
open(core_h, "w").write(h)

# ---- 2. pager + exit interleave --------------------------------------------
src = open(prog).read()
lines = src.split("\n")

start = None
for i, ln in enumerate(lines):
    if 'bar(16," Kernel console' in ln:
        start = i
        break
if start is None:
    die("console bar anchor missing")
end = None
for j in range(start + 1, min(start + 20, len(lines))):
    if lines[j].strip() == "}":
        end = j
        break
if end is None:
    die("console block end not found")

block = [
    '  bar(16," KERNEL CONSOLE ring, paged - an IRQ-off hard lock freezes the page",0xffffff00,BP_BAR_SECTION);',
    '  {',
    '    /* chain24: absolute index of every ring line is its own number: line k lives',
    '       at logs[k % BP_LOGS] because log_row advances with log_lines. Page 0 is the',
    '       newest 7 lines, later pages walk back in time, and the page changes every',
    '       6 s so a photograph can reach text older than the newest screenful. */',
    '    const unsigned newest=visible->log_lines;',
    '    const unsigned have=newest+1<BP_LOGS?newest+1:(unsigned)BP_LOGS;',
    '    unsigned pages=(have+6)/7; if(!pages)pages=1;',
    '    const unsigned page=(now/6)%pages;',
    '    const unsigned off=page*7;',
    '    const unsigned span=have>off?(have-off<7?have-off:7):0;',
    '    const unsigned abs0=newest+1-have+(have-span-off);',
    '    snprintf(b,sizeof(b),"KERNEL CONSOLE page %u/%u rows %u..%u of %u (ring %u lines)",',
    '      page+1,pages,abs0,abs0+span,have,(unsigned)BP_LOGS);',
    '    bar(16,b,0xffffff00,BP_BAR_SECTION);',
    '    for(unsigned i=0;i<7;++i)',
    '      line(17+i,i<span?visible->logs[(abs0+i)%BP_LOGS]:"",0xffffffff);',
    '  }',
]
lines[start:end + 1] = block

src = "\n".join(lines)
if "if(exit_snapshot.total) {" in src:
    src = src.replace("if(exit_snapshot.total) {",
                      "if(exit_snapshot.total && (((now/6)&1)==0)) {", 1)
elif "if(exit_snapshot.total && (((now/6)&1)==0)) {" in src:
    pass
else:
    die("exit block anchor missing")
open(prog, "w").write(src)

print("chain24 patched: core_h=%d bytes prog=%d bytes" % (len(h), len(src)))
