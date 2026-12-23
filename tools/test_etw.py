#!/usr/bin/env python3
"""Test etwprof.h patch disables ETW_MARKS_ENABLED (inline no-ops used)."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(ROOT, "tools", "merge_and_patch.py"), encoding="utf-8").read()
# Verify the source contains the two replacements that disable ETW.
ok = True
def check(c, msg):
    global ok
    print(("  OK  " if c else " FAIL ") + msg); ok = ok and c
check('s.replace("#ifdef\\tIS_WINDOWS_PC", "#if\\t0")' in src,
      'tab-form IS_WINDOWS_PC -> #if 0 present')
check('.replace("#ifdef IS_WINDOWS_PC", "#if 0")' in src,
      'space-form IS_WINDOWS_PC -> #if 0 present')
# Simulate the transformation directly (mirrors the lambda).
def transform(s):
    return s.replace("#ifdef\tIS_WINDOWS_PC", "#if\t0").replace("#ifdef IS_WINDOWS_PC", "#if 0")
sample = ('#ifdef\tIS_WINDOWS_PC\n#define\tETW_MARKS_ENABLED\n#endif\n'
          '#ifdef ETW_MARKS_ENABLED\nA\n#else\ninline ETWMark(){}\n#endif\n')
out = transform(sample)
check("IS_WINDOWS_PC" not in out, "IS_WINDOWS_PC removed")
check("#if\t0" in out, "guard is #if 0")
check("inline ETWMark(){}" in out, "inline no-op branch kept")
sys.exit(0 if ok else 1)
