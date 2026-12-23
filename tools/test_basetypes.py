#!/usr/bin/env python3
"""Test _basetypes patch: MSVC must use is_trivially, non-MSVC has_trivial."""
import os, sys, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(ROOT, "tools", "merge_and_patch.py"), encoding="utf-8").read()
m = re.search(r"    def _basetypes\(s\):\n(.*?)(?=\n    patch\(os\.path\.join\(HY, \"public\", \"tier0\", \"basetypes\.h\")", src, re.S)
assert m, "could not find _basetypes"
ns = {}
exec("def _basetypes(s):\n" + m.group(1), ns)
fn = ns["_basetypes"]

HAS_OLD = "\ttemplate<typename T> struct is_copy_cheap : std::integral_constant<bool, ( std::has_trivial_copy_constructor<T>::value && sizeof(T) <= 8 ) > {};"
HAS_NEW = "\ttemplate<typename T> struct is_copy_cheap : std::integral_constant<bool, ( std::is_trivially_copy_constructible<T>::value && sizeof(T) <= 8 ) > {};"
OLD_GUARD = "#if defined( __GNUC__ ) && ( __GNUC__ < 5 ) && !defined( __clang__ )"

def branches(out):
    """Return (true_branch_line, else_branch_line) for the is_copy_cheap guard."""
    lines = out.split("\n")
    guard = next((i for i,l in enumerate(lines) if l.strip().startswith("#if !defined( _MSC_VER )")), None)
    if guard is None: return (None, None)
    else_i = next((i for i in range(guard+1, len(lines)) if lines[i].strip()=="#else"), None)
    endif_i = next((i for i in range(guard+1, len(lines)) if lines[i].strip()=="#endif"), None)
    true_line = next((lines[i] for i in range(guard+1, else_i) if "is_copy_cheap" in lines[i]), None)
    else_line = next((lines[i] for i in range(else_i+1, endif_i) if "is_copy_cheap" in lines[i]), None)
    return (true_line, else_line)

cases = {
    "shape A: guard TRUE has_trivial, ELSE has_trivial (cloud bug)": OLD_GUARD+"\n"+HAS_OLD+"\n#else\n"+HAS_OLD+"\n#endif",
    "shape B: pristine guard TRUE has_trivial, ELSE is_trivially": OLD_GUARD+"\n"+HAS_OLD+"\n#else\n"+HAS_NEW+"\n#endif",
}
ok = True
for name, inp in cases.items():
    out = fn(inp)
    t, e = branches(out)
    good = (t is not None and "has_trivial_copy_constructor" in t and
            e is not None and "is_trivially_copy_constructible" in e and
            "#if !defined( _MSC_VER )" in out)
    print(("  OK  " if good else " FAIL ") + name)
    if not good:
        print("   TRUE:", t); print("   ELSE:", e)
    ok = ok and good
print("BASETYPES PATCH PASS" if ok else "BASETYPES PATCH FAIL")
sys.exit(0 if ok else 1)
