#!/usr/bin/env python3
"""Test tier0 wscript source-list patch inserts the missing impl files."""
import os, sys, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(ROOT, "tools", "merge_and_patch.py"), encoding="utf-8").read()
m = re.search(r"    def _tier0_sources\(s\):\n(.*?)(?=\n    patch\(os\.path\.join\(HY, \"tier0\", \"wscript\")", src, re.S)
assert m, "no _tier0_sources"
ns = {}
exec("def _tier0_sources(s):\n" + m.group(1), ns)
fn = ns["_tier0_sources"]

# representative CS:SO tier0 wscript win32 branch (tab indentation, as in real file)
sample = ("\tif bld.env.DEST_OS == 'win32':\n"
          "\t\tsource += [\n"
          "\t\t\t'assert_dialog.rc',\n"
          "\t\t\t'platform.cpp',\n"
          "\t\t\t'pme.cpp',\n"
          "\t\t]\n")
out = fn(sample)
needed = ['cputopology.cpp', 'logging.cpp', 'stackstats.cpp',
          'memprocessheap.cpp', 'memvirt.cpp', 'dlmalloc/malloc.cpp']
ok = True
for f in needed:
    hit = f"'{f}'" in out
    print(("  OK  " if hit else " FAIL ") + f)
    ok = ok and hit
# etwprof.cpp must NOT be added (needs generated header; ETW disabled instead)
no_etw = "'etwprof.cpp'" not in out
print(("  OK  " if no_etw else " FAIL ") + "etwprof.cpp excluded")
ok = ok and no_etw
out2 = fn(out)
idem = out2 == out
print(("  OK  " if idem else " FAIL ") + "idempotent")
ok = ok and idem
print(("  OK  " if "'assert_dialog.rc'" in out else " FAIL ") + "original rc kept")
ok = ok and "'assert_dialog.rc'" in out
sys.exit(0 if ok else 1)
