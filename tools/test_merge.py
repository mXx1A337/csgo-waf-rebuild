#!/usr/bin/env python3
"""Regression test for the Windows FileNotFound bug in install_pure_waf.

The bug: src was resolved as os.path.join(WAF, "waf/client/wscript") -> waf/waf/...
Fix: resolve src from ROOT. This test asserts the fixed pattern and that all
repo-relative payload files exist, without needing to create dirs (sandbox-safe).
"""
import os, sys, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
mp = open(os.path.join(ROOT, "tools", "merge_and_patch.py"), encoding="utf-8").read()

# src must be resolved from ROOT with the repo-relative "waf/..." path
ok = True
def check(cond, msg):
    global ok
    print(("  OK  " if cond else " FAIL ") + msg)
    ok = ok and cond

check("src = os.path.join(ROOT, src_rel" in mp,
      "src resolved from ROOT (not WAF)")
check("os.path.join(WAF, src_rel" not in mp,
      "old buggy WAF+src_rel pattern is gone")
check("if not os.path.isfile(src):" in mp,
      "missing repo file fails fast with clear message")

# all payload files referenced in mapping exist at repo-relative paths
mapping = re.findall(r'\("((?:waf|thirdparty)/[^"]+)",\s*"([^"]+)"\)', mp)
check(len(mapping) == 6, f"mapping has 6 entries (got {len(mapping)})")
for src_rel, dst_rel in mapping:
    p = os.path.join(ROOT, src_rel.replace("/", os.sep))
    check(os.path.isfile(p), f"payload exists: {src_rel}")

print("MERGE REGRESSION PASS" if ok else "MERGE REGRESSION FAIL")
sys.exit(0 if ok else 1)
