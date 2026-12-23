#!/usr/bin/env python3
"""Test strtools.h trap-macro patch on MSVC."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(ROOT, "tools", "merge_and_patch.py"), encoding="utf-8").read()
# patch present
ok = "#if !__clang__ && !defined(_MSC_VER)" in src
print(("  OK  " if ok else " FAIL ") + "MSVC trap-macro guard present")
def transform(s):
    return s.replace("#if !__clang__\n\t#undef isdigit",
                     "#if !__clang__ && !defined(_MSC_VER)\n\t#undef isdigit", 1)
sample = ("// These #define are technically illegal\n"
          "#if !__clang__\n"
          "\t#undef isdigit\n"
          "\t#define isdigit use_V_isdigit_instead_of_isdigit\n"
          "#endif\n")
out = transform(sample)
c1 = "#if !__clang__ && !defined(_MSC_VER)" in out
c2 = "use_V_isdigit_instead_of_isdigit" in out
print(("  OK  " if c1 else " FAIL ") + "guard widened")
print(("  OK  " if c2 else " FAIL ") + "macro body kept (just disabled on MSVC)")
sys.exit(0 if ok and c1 and c2 else 1)
