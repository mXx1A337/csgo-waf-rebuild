"""一次性从 CS:GO .vpc 提取 client/server 源码列表与 defines/includes。
生成后 client/server wscript 不再依赖 vpc_parser。"""
import os, sys, re, json
sys.stdout.reconfigure(encoding="utf-8")

HY = r"D:\Documents\deepseek-harness\default-workspace\csno\work\hybrid2"
sys.path.insert(0, os.path.join(HY, "scripts", "waifulib"))
import vpc_parser

class FakeEnv(object):
    def __init__(self, path):
        self.SUBPROJECT_PATH = [path]
        self.DEFINES = []
        self.INCLUDES = []

SRC_EXT = ('.cpp', '.c', '.cc', '.s', '.asm')

def write_list(path, sources):
    seen, out = set(), []
    for s in sources:
        s = s.replace('\\', '/').strip()
        if not s.lower().endswith(SRC_EXT):
            continue
        if s in seen:
            continue
        seen.add(s)
        out.append(s)
    with open(path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(out) + '\n')
    return out

result = {}
for name, vpc, extra in [
    ('client', 'client_cstrike15_panorama.vpc', ['../../public/tier0/memoverride.cpp', 'in_touch.cpp']),
    ('server', 'server_cstrike15.vpc', ['../../public/tier0/memoverride.cpp']),
]:
    d = os.path.join(HY, 'game', name)
    os.chdir(d)
    r = vpc_parser.parse_vpcs(FakeEnv(os.getcwd()), [vpc], '../..')
    srcs = write_list(os.path.join(d, 'cstrike15_sources.txt'), r['sources'])
    result[name] = {
        'sources': srcs,
        'defines': r['defines'],
        'includes': r['includes'],
    }
    print(f"[{name}] sources={len(srcs)} defines={len(r['defines'])} includes={len(r['includes'])}")

with open(os.path.join(HY, 'game', 'cstrike15_meta.json'), 'w', encoding='utf-8') as f:
    json.dump(result, f, indent=2, ensure_ascii=False)

print("\n=== client defines ===")
for x in result['client']['defines']: print("  ", x)
print("=== client includes ===")
for x in result['client']['includes']: print("  ", x)
print("=== server defines ===")
for x in result['server']['defines']: print("  ", x)
print("=== server includes ===")
for x in result['server']['includes']: print("  ", x)
