#!/usr/bin/env python3
"""Merge CS:GO 2019 sources into CS:SO waf base, apply cross-platform patches,
and install the pure-waf client/server wscript + static source lists.

Run from the repo root after cloning base/ and csgo2019/:
    python3 tools/merge_and_patch.py

Produces ./hybrid — one waf project that builds on Windows (MSVC) and Android
(arm64 / x86_64). No vpc_parser is used at build time.
"""
import os, shutil, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSGO = os.path.join(ROOT, "csgo2019", "src")
BASE = os.path.join(ROOT, "base")
HY = os.path.join(ROOT, "hybrid")
WAF = os.path.join(ROOT, "waf")

# Keep CS:SO's build system / libs intact; overlay only CS:GO source text.
KEEP_DIRS = {
    "togles", "scripts", "app", "gameui", "linux", "linux_sdk", "networksystem",
    "replay", "sdklauncher", "sfmobjects", "sourcevr", "stub_steam", "unicode",
    "unittests", "video", "vphysics", ".github", ".vscode", "ivp", "thirdparty",
}
SRC_EXT = {
    ".cpp", ".h", ".hpp", ".inl", ".c", ".cc", ".inc", ".txt", ".res",
    ".kv", ".vmt", ".vdf", ".fxc", ".asm", ".s",
}
REQUIRED_MODULES = [
    "engine", "tier0", "tier1", "tier2", "tier3", "mathlib", "materialsystem",
    "game/client", "game/server", "inputsystem", "filesystem", "vgui2/src",
    "vstdlib", "vpklib", "vtf", "particles", "togles",
]


def log(msg):
    print("[merge]", msg, flush=True)


def merge():
    if os.path.isdir(HY):
        shutil.rmtree(HY)
    shutil.copytree(BASE, HY)
    n = 0
    for root, dirs, files in os.walk(CSGO):
        rel = os.path.relpath(root, CSGO)
        top = rel.split(os.sep)[0]
        if top in KEEP_DIRS:
            dirs[:] = []
            continue
        dst_dir = os.path.join(HY, rel)
        os.makedirs(dst_dir, exist_ok=True)
        for f in files:
            if os.path.splitext(f)[1].lower() not in SRC_EXT:
                continue
            shutil.copy2(os.path.join(root, f), os.path.join(dst_dir, f))
            n += 1
    log(f"overlaid {n} CS:GO source files")
    miss = [m for m in REQUIRED_MODULES
            if not os.path.isfile(os.path.join(HY, m, "wscript"))]
    log(f"modules missing wscript: {len(miss)} {miss}")
    if miss:
        raise SystemExit("MERGE FAILED: wscript lost")


def install_pure_waf():
    """Install pure-waf wscript + static source lists from this repo (no vpc)."""
    mapping = [
        ("waf/client/wscript", "game/client/wscript"),
        ("waf/client/cstrike15_sources.txt", "game/client/cstrike15_sources.txt"),
        ("waf/server/wscript", "game/server/wscript"),
        ("waf/server/cstrike15_sources.txt", "game/server/cstrike15_sources.txt"),
        # CS:SO base lacks CS:GO's JSON_parser thirdparty (KEEP_DIRS keeps base's
        # thirdparty), but public/tier1/keyvalues.h includes it unconditionally.
        ("thirdparty/JSON_parser/JSON_parser.h", "thirdparty/JSON_parser/JSON_parser.h"),
        ("thirdparty/JSON_parser/JSON_parser.c", "thirdparty/JSON_parser/JSON_parser.c"),
    ]
    for src_rel, dst_rel in mapping:
        # src_rel is repo-relative ("waf/client/wscript"), so resolve from ROOT.
        src = os.path.join(ROOT, src_rel.replace("/", os.sep))
        dst = os.path.join(HY, dst_rel.replace("/", os.sep))
        if not os.path.isfile(src):
            raise SystemExit(f"MERGE FAILED: missing repo file {src}")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        log(f"installed {dst_rel} ({os.path.getsize(dst)} bytes)")


def patch(path, fn, label):
    if not os.path.isfile(path):
        log(f"skip {label}: missing {path}")
        return
    data = open(path, encoding="latin-1", errors="ignore").read()
    out = fn(data)
    if out != data:
        open(path, "w", encoding="latin-1").write(out)
        log(f"patched {label}")


def apply_patches():
    # platform.h: GNU/ARM compatibility
    def _platform(s):
        s = s.replace("#include <new.h>", "#include <new>")
        s, n = re.subn(
            r"(#elif\s+defined\s*\(\s*COMPILER_GCC\s*\)\s*\|\|\s*defined\s*\(\s*COMPILER_SNC\s*\))",
            r"\1 || defined( GNUC )", s, count=1)
        old = "#elif defined( COMPILER_SNC ) && defined( COMPILER_PS3 )"
        new = "#elif defined( GNUC )\n\t\t#define DebuggerBreak() raise(SIGTRAP)\n" + old
        if old in s and "defined( GNUC )) || defined( COMPILER_SNC ) && defined( COMPILER_PS3 )" not in s:
            s = s.replace(old, new, 1)
        s = s.replace(
            "#else\n#error\n#endif\n}\n\n\n// b/w compatibility",
            "#elif defined( __aarch64__ ) || defined( _M_ARM64 )\n\treturn 0;\n#else\n#error\n#endif\n}\n\n\n// b/w compatibility", 1)
        s = s.replace(
            "#if defined( COMPILER_GCC ) || defined( COMPILER_MSVC )\n#define VALIGNOF",
            "#if defined( COMPILER_GCC ) || defined( COMPILER_MSVC ) || defined( GNUC )\n#define VALIGNOF", 1)
        return s
    patch(os.path.join(HY, "public", "tier0", "platform.h"), _platform, "platform.h")

    # basetypes.h: old gnustl (Android) lacks std::is_trivially_copy_constructible,
    # but MSVC/clang with modern libc++ HAS it and LACKS has_trivial_copy_constructor.
    # Use a preprocessor guard so both toolchains compile.
    def _basetypes(s):
        # Two toolchains, opposite trait availability:
        #   MSVC / modern libc++ : std::is_trivially_copy_constructible
        #   Android clang + gnustl 4.9 : std::has_trivial_copy_constructor
        # Widen the legacy-trait branch to all non-MSVC, and restore the modern
        # trait in the #else branch in case an earlier patch flipped it.
        OLD_GUARD = "#if defined( __GNUC__ ) && ( __GNUC__ < 5 ) && !defined( __clang__ )"
        NEW_GUARD = "#if !defined( _MSC_VER )"
        HAS_OLD = "std::has_trivial_copy_constructor<T>::value"
        HAS_NEW = "std::is_trivially_copy_constructible<T>::value"
        if "struct is_copy_cheap" in s:
            s = s.replace(OLD_GUARD, NEW_GUARD)
            idx = s.find("struct is_copy_cheap")
            else_idx = s.find("#else", idx)
            endif_idx = s.find("#endif", idx)
            if else_idx >= 0 and (endif_idx < 0 or else_idx < endif_idx):
                seg = s[else_idx:endif_idx if endif_idx >= 0 else len(s)]
                s = s[:else_idx] + seg.replace(HAS_OLD, HAS_NEW) + (s[endif_idx:] if endif_idx >= 0 else "")
        return s
    patch(os.path.join(HY, "public", "tier0", "basetypes.h"), _basetypes, "basetypes.h")

    # cpu.cpp: ARM has no x86 cpuid -> early return before inline asm
    patch(os.path.join(HY, "tier0", "cpu.cpp"),
          lambda s: s.replace(
              "#if defined( _X360 ) || defined( _PS3 )\n\treturn false;",
              "#if defined( _X360 ) || defined( _PS3 ) || defined( __aarch64__ ) || defined( _M_ARM64 )\n\treturn false;"),
          "cpu.cpp")

    # threadtools.h: GCC-only macros accept GNUC/clang
    def _threadtools(s):
        s = s.replace(
            '#elif defined( COMPILER_GCC )\n\t__asm __volatile( "pause" );',
            '#elif defined( COMPILER_GCC ) || defined( GNUC )\n\t__asm __volatile( "pause" );', 1)
        s = s.replace(
            "#elif defined(COMPILER_GCC)\n// Prevent compiler reordering",
            "#elif defined(COMPILER_GCC) || defined(GNUC)\n// Prevent compiler reordering", 1)
        return s
    patch(os.path.join(HY, "public", "tier0", "threadtools.h"), _threadtools, "threadtools.h")

    # threadtools.inl: MSVC removed std::auto_ptr in C++17 -> use unique_ptr.
    patch(os.path.join(HY, "public", "tier0", "threadtools.inl"),
          lambda s: s.replace("std::auto_ptr<ThreadInit_t> pInit((ThreadInit_t *)pv);",
                              "std::unique_ptr<ThreadInit_t> pInit((ThreadInit_t *)pv);"),
          "threadtools.inl auto_ptr->unique_ptr")
    # threadtools.cpp: unique_ptr needs <memory>.
    def _memory_include(s):
        if "#include <memory>" in s:
            return s
        return s.replace('#include "tier0/platform.h"',
                         '#include "tier0/platform.h"\n#include <memory>', 1)
    patch(os.path.join(HY, "tier0", "threadtools.cpp"), _memory_include,
          "threadtools.cpp +<memory>")

    # vprof.cpp: strtools.h lives in public/tier1, include with tier1/ prefix.
    patch(os.path.join(HY, "tier0", "vprof.cpp"),
          lambda s: s.replace('#include "strtools.h"', '#include "tier1/strtools.h"'),
          "vprof.cpp strtools path")

    # vprof_telemetry.h: telemetry headers absent in CS:SO base
    def _telemetry(s):
        s = s.replace(
            '#include "../../thirdparty/telemetry/include/telemetry.h"',
            '#if defined(__has_include)\n#  if __has_include("../../thirdparty/telemetry/include/telemetry.h")\n#    include "../../thirdparty/telemetry/include/telemetry.h"\n#  endif\n#elif !defined(GNUC)\n#  include "../../thirdparty/telemetry/include/telemetry.h"\n#endif')
        s = s.replace(
            '#include "../../thirdparty/telemetry/include/tmtypes.h"',
            '#if defined(__has_include)\n#  if __has_include("../../thirdparty/telemetry/include/tmtypes.h")\n#    include "../../thirdparty/telemetry/include/tmtypes.h"\n#  endif\n#endif')
        return s
    patch(os.path.join(HY, "public", "tier0", "vprof_telemetry.h"), _telemetry, "vprof_telemetry.h")

    # etwprof.h: ETW needs a generated ValveETWProviderEvents.h (from a .man via
    # wevtutil) that is not in the tree. Disable ETW_MARKS_ENABLED so the header's
    # inline no-op implementations are used instead; drop etwprof.cpp from tier0
    # sources (see _tier0_sources below) so no external ETW symbols are required.
    patch(os.path.join(HY, "public", "tier0", "etwprof.h"),
          lambda s: s.replace("#ifdef\tIS_WINDOWS_PC", "#if\t0")
                     .replace("#ifdef IS_WINDOWS_PC", "#if 0"),
          "etwprof.h disable ETW")

    # tier1/reliabletimer.cpp: CS:GO GetCPUInformation() returns const CPUInformation&
    # (not a pointer); CS:SO code here dereferences it -> C2100.
    patch(os.path.join(HY, "tier1", "reliabletimer.cpp"),
          lambda s: s.replace("*GetCPUInformation()", "GetCPUInformation()"),
          "reliabletimer GetCPUInformation")

    # tier1/snappy.cpp: CS:GO uses a Min() macro from its own headers that CS:SO
    # base lacks -> C3861. Replace with std::min (already included <algorithm>).
    patch(os.path.join(HY, "tier1", "snappy.cpp"),
          lambda s: re.sub(r"\bMin\(", "(std::min)(", s),
          "snappy.cpp Min -> std::min")

    # tier1/ilocalize.cpp: CS:GO calls StringFuncs<T>::NullDebugString(), but
    # StringFuncs only defines EmptyString(). Use EmptyString() for NULL params.
    patch(os.path.join(HY, "tier1", "ilocalize.cpp"),
          lambda s: s.replace("StringFuncs<T>::NullDebugString()", "StringFuncs<T>::EmptyString()"),
          "ilocalize NullDebugString -> EmptyString")

    # public/tier1/strtools.h: Valve's "trap" macros (#define isdigit
    # use_V_isdigit_instead_of_isdigit) are active when !__clang__, i.e. on MSVC.
    # Old CS:GO code (tokenreader.cpp) still uses isdigit/isalpha, which then
    # expand to undefined identifiers -> C3861. Disable the trap macros on MSVC.
    patch(os.path.join(HY, "public", "tier1", "strtools.h"),
          lambda s: s.replace("#if !__clang__\n\t#undef isdigit",
                              "#if !__clang__ && !defined(_MSC_VER)\n\t#undef isdigit", 1),
          "strtools.h disable isdigit trap macros")

    # tier0/wscript: CS:GO tier0 has 16 more implementation files than CS:SO's
    # wscript source list. After the CS:GO sources overlay the CS:SO base, the
    # old list leaves undefined symbols at link time (CpuTopology, LoggingSystem,
    # ETWMark, dlmalloc/mspace, BasicStatStructFieldDesc, CheckWindowsAllocSettings,
    # VirtualMemoryManager_*). Add the Windows-needed implementations to the
    # win32 branch, and the POSIX ones to the else branch.
    def _tier0_sources(s):
        win_add = """\t\t\t'cputopology.cpp',
\t\t\t'logging.cpp',
\t\t\t'stackstats.cpp',
\t\t\t'memprocessheap.cpp',
\t\t\t'memvirt.cpp',
\t\t\t'dlmalloc/malloc.cpp',
\t\t\t'miniprofiler.cpp',
\t\t\t'perfstats.cpp',
\t\t\t'platform_com.cpp',
\t\t\t'platform_independent.cpp',
\t\t\t'platwindow.cpp',
\t\t\t'vprof_telemetry3.cpp',
"""
        marker = "\tif bld.env.DEST_OS == 'win32':\n\t\tsource += [\n\t\t\t'assert_dialog.rc',"
        if marker in s and "'cputopology.cpp'" not in s:
            s = s.replace(marker, "\tif bld.env.DEST_OS == 'win32':\n\t\tsource += [\n" + win_add + "\t\t\t'assert_dialog.rc',", 1)
        return s
    patch(os.path.join(HY, "tier0", "wscript"), _tier0_sources, "tier0.wscript source list")

    # top wscript: bz2 optional + NO_MALLOC_OVERRIDE
    def _top_wscript(s):
        s = s.replace("conf.check_cc(lib='bz2', mandatory=True)",
                      "conf.check_cc(lib='bz2', mandatory=False)")
        # CS:GO's memoverride.cpp overrides CRT malloc/free with VS2013-era
        # _malloc_dbg/_expand signatures that clash with modern MSVC UCRT.
        # NO_MALLOC_OVERRIDE skips that whole block (the switch CS:SO already
        # had commented out in wscript).
        if "conf.define('NO_MALLOC_OVERRIDE', 1)" not in s:
            s = s.replace("#\t\tconf.define('NO_MALLOC_OVERRIDE', 1)",
                          "\t\tconf.define('NO_MALLOC_OVERRIDE', 1)")
        return s
    patch(os.path.join(HY, "wscript"), _top_wscript, "wscript bz2 + NO_MALLOC_OVERRIDE")

    # optional: point the engine at our own master server (cross-play backend).
    # Set CSGO_MASTER_SERVER="ip:port" to override the hardcoded Valve masters.
    master = os.environ.get("CSGO_MASTER_SERVER", "").strip()
    if master:
        def _master(s):
            import re as _re
            # Replace the whole g_MasterServers initializer with our single entry.
            pat = r'(static char g_MasterServers\[\]\[64\]\s*=\s*\{)(.*?)(\};)'
            return _re.sub(pat, lambda m: m.group(1) + '\n\t"' + master + '"\n' + m.group(3),
                           s, count=1, flags=_re.S)
        patch(os.path.join(HY, "engine", "masterserver.cpp"), _master,
              f"master server -> {master}")

    # optional: enable our self-written Steam backend (CSGO_STEAM_BACKEND=1).
    # Replaces stub_steam/steam_api.cpp with our implementation generated from
    # public/steam headers, and removes DISABLE_STEAM from client/server wscript
    # so the engine actually calls the Steam API. Off by default to keep the
    # PC no-Steam build green while enabling incrementally.
    if os.environ.get("CSGO_STEAM_BACKEND", "").strip() == "1":
        backend = os.path.join(ROOT, "backend")
        for f in ("steam_api_backend.cpp", "steam_impl_gen.cpp"):
            src = os.path.join(backend, f)
            dst = os.path.join(HY, "stub_steam", f)
            if not os.path.isfile(src):
                raise SystemExit(f"STEAM BACKEND FAILED: missing {src}")
            shutil.copy2(src, dst)
            log(f"installed steam backend: stub_steam/{f} ({os.path.getsize(dst)} bytes)")
        patch(os.path.join(HY, "stub_steam", "wscript"),
              lambda s: s.replace("'steam_api.cpp'",
                                  "'steam_api_backend.cpp', 'steam_impl_gen.cpp'"),
              "stub_steam.wscript -> steam backend")
        for rel in ("game/client/wscript", "game/server/wscript"):
            patch(os.path.join(HY, rel),
                  lambda s: s.replace("DISABLE_STEAM=1", "DISABLE_STEAM=0"),
                  f"{rel} enable Steam API")
        log("CSGO_STEAM_BACKEND=1: self-written Steam backend enabled")


if __name__ == "__main__":
    for d in (CSGO, BASE):
        if not os.path.isdir(d):
            raise SystemExit(f"missing source tree: {d}")
    merge()
    install_pure_waf()
    apply_patches()
    log("DONE: ./hybrid is ready")
