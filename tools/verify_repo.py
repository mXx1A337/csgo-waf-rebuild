#!/usr/bin/env python3
"""Validate the new repo is self-contained and consistent."""
import os, sys, re
sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def check(cond, msg):
    print(("  OK  " if cond else " FAIL ") + msg)
    return cond

ok = True
print("=== files ===")
for rel in [
    ".github/workflows/build.yml",
    "tools/merge_and_patch.py",
    "tools/gen_source_lists.py",
    "tools/gen_workflow.py",
    "tools/pack.py",
    "tools/test_merge.py",
    "tools/test_basetypes.py",
    "tools/test_tier0.py",
    "tools/test_etw.py",
    "tools/test_strtools.py",
    "tools/test_snappy.py",
    "waf/client/wscript",
    "waf/client/cstrike15_sources.txt",
    "waf/server/wscript",
    "waf/server/cstrike15_sources.txt",
    "thirdparty/JSON_parser/JSON_parser.h",
    "thirdparty/JSON_parser/JSON_parser.c",
    "README.md", "PHONE_VULKAN.md", "CROSSPLAY.md", "BACKEND_DESIGN.md",
    "backend/master_server.py", ".gitignore",
]:
    ok &= check(os.path.isfile(os.path.join(ROOT, rel.replace("/", os.sep))), rel)

print("=== python syntax ===")
for rel in ["tools/merge_and_patch.py", "tools/gen_source_lists.py",
            "tools/gen_workflow.py", "tools/pack.py", "tools/test_merge.py", "tools/test_basetypes.py", "tools/test_tier0.py", "tools/test_etw.py", "tools/test_strtools.py", "tools/test_snappy.py", "backend/master_server.py",
            "waf/client/wscript", "waf/server/wscript"]:
    p = os.path.join(ROOT, rel.replace("/", os.sep))
    try:
        compile(open(p, encoding="utf-8").read(), rel, "exec")
        ok &= check(True, rel + " syntax")
    except SyntaxError as e:
        ok &= check(False, f"{rel} syntax error {e.lineno}:{e.msg}")

print("=== pure waf: no vpc_parser in active code ===")
for name in ["client", "server"]:
    p = os.path.join(ROOT, "waf", name, "wscript")
    code = [l for l in open(p, encoding="utf-8") if not l.strip().startswith("#")]
    ok &= check(not any("vpc_parser" in l for l in code), f"{name} wscript has no vpc_parser")

print("=== source lists ===")
for name, exp in [("client", 808), ("server", 582)]:
    p = os.path.join(ROOT, "waf", name, "cstrike15_sources.txt")
    n = len([x for x in open(p, encoding="utf-8") if x.strip()])
    ok &= check(n == exp, f"{name} sources = {n} (expected {exp})")

print("=== workflow jobs (PC only) ===")
wf = open(os.path.join(ROOT, ".github", "workflows", "build.yml"), encoding="utf-8").read()
jobsec = wf.split("jobs:", 1)[1]
jobs = re.findall(r"^  ([a-z0-9-]+):$", jobsec, re.M)
ok &= check(jobs == ["windows"], f"only windows job (got {jobs})")
# 只看非注释行，避免注释里的 "emulator is dropped" 误伤
code_lines = [l for l in wf.splitlines() if not l.strip().startswith("#")]
ok &= check(not any("runs-on" in l for l in code_lines) or
            sum("runs-on:" in l for l in code_lines) == 1,
            "only one runs-on (single PC job)")

print("=== workflow references repo files (no base64) ===")
ok &= check("merge_and_patch.py" in wf, "workflow runs tools/merge_and_patch.py")
ok &= check("B64" not in wf and "base64" not in wf, "workflow has no base64 blobs")

print("=== self-written backend ===")
mp = open(os.path.join(ROOT, "tools", "merge_and_patch.py"), encoding="utf-8").read()
ok &= check("CSGO_MASTER_SERVER" in mp, "merge supports CSGO_MASTER_SERVER override")
ok &= check("g_MasterServers" in mp, "merge can rewrite masterserver.cpp master list")
cp = open(os.path.join(ROOT, "CROSSPLAY.md"), encoding="utf-8").read()
ok &= check("master server" in cp.lower() and "档位" in cp, "CROSSPLAY documents self-written backend tiers")

print("\nRESULT:", "ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
