#!/usr/bin/env python3
"""Test snappy.cpp Min -> std::min patch."""
import os, sys, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(ROOT, "tools", "merge_and_patch.py"), encoding="utf-8").read()
ok = 're.sub(r"\\bMin\\(", "(std::min)(", s)' in src
print(("  OK  " if ok else " FAIL ") + "Min -> std::min patch present")
sample = ("uint32 to_add = Min(needed - nbuf, (uint32)length);\n"
          "const size_t num_to_read = min(N, kBlockSize);\n"
          "void Minimal();\n")
out = re.sub(r"\bMin\(", "(std::min)(", sample)
c1 = out.count("(std::min)(") == 2
c2 = "void Minimal();" in out
print(("  OK  " if c1 else " FAIL ") + "both Min calls replaced")
print(("  OK  " if c2 else " FAIL ") + "Minimal() not touched")
sys.exit(0 if ok and c1 and c2 else 1)
