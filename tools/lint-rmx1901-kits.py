#!/usr/bin/env python3
"""pre-build gate: the init() argument, which is the mistake that cost m21b.

IOService::init takes a property dictionary, so init(provider) fails to compile
with "no matching member function for call to 'init'" 12 minutes into a build.
This runs in pre_build and fails in a second instead.
"""

import sys
from pathlib import Path


bad = 0
for f in sorted(Path("package").glob("Rmx19*.cpp")):
    text = f.read_text()
    at = text.find("->init(")
    while at >= 0:
        close = text.find(")", at)
        arg = text[at + len("->init("):close].strip() if close > 0 else ""
        if arg and arg not in ("NULL", "nil", "nullptr"):
            line = text.count("\n", 0, at) + 1
            print("lint: %s:%d: init(%s) takes an OSDictionary; the provider goes to attach()" % (f, line, arg), file=sys.stderr)
            bad += 1
        at = text.find("->init(", at + 1)

if bad:
    sys.exit(1)
print("lint: clean")
