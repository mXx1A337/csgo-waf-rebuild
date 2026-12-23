# CS:GO 2019 — Pure-waf, PC native + 双端联机

目标：**PC 原生版（waf MSVC）+ 手机 Vulkan 版（CSNO APK）双端联机**。
模拟器已放弃（有 PC 原生就不需要模拟器）。

## 端与构建方式

- **PC** — waf + MSVC 原生，本仓库唯一构建目标（`.github/workflows/build.yml`）。
- **手机** — CSNO patched APK（arm64，DXVK→Vulkan→高通驱动），现成产物，独立交付。
  **不走 waf**（waf 无 Vulkan 后端）。见 [PHONE_VULKAN.md](PHONE_VULKAN.md)。
- **联机** — CSNO 自己写了一套类 Steam 后端（账号/匹配/票据/反作弊）。
  两端同源、同协议；MVP 走直连，进阶是 PC 接入 CSNO 后端。
  现状与方案见 [CROSSPLAY.md](CROSSPLAY.md)。

## 核心原则（来自 CS:SO 启动器作者）

1. **不用 vpc**：`game/client`、`game/server` 的源码列表一次性从 CS:GO `.vpc`
   提取为静态文本（`waf/client/cstrike15_sources.txt`、`waf/server/...`），
   构建期完全不依赖 `vpc_parser`。其余 131 个模块本来就是纯 waf。
2. **一个项目跨平台**：CS:SO 顶层 `wscript` 原生支持 win32/android/linux/darwin；
   本仓库当前只启用 win32 job（PC 原生）。
3. **双端联机**：PC 与手机共用 CS:GO 2019 网络协议与资源，需对齐版本号 / Steam 模拟层 /
   服务器发现。详见 [CROSSPLAY.md](CROSSPLAY.md)。

## 目录结构

```
.github/workflows/build.yml   # PC 原生 workflow（windows job）
CROSSPLAY.md                  # 双端联机方案（自己写后端，核心）
BACKEND_DESIGN.md             # 后端能力演进：反作弊/对战平台/头像昵称tag
PHONE_VULKAN.md               # 手机 Vulkan 路线说明（不走 waf）
backend/master_server.py      # 自建 Source master server 骨架
tools/merge_and_patch.py      # 合并 CS:GO -> CS:SO base + 跨平台补丁 + 注入纯 waf 文件
tools/gen_source_lists.py     # （离线）从 .vpc 重新生成源码列表
tools/gen_workflow.py         # 生成 workflow
waf/client/wscript            # 纯 waf client（读静态源码列表）
waf/client/cstrike15_sources.txt
waf/server/wscript            # 纯 waf server
waf/server/cstrike15_sources.txt
```

## 工作原理

workflow（windows job）：

1. clone `PowerSiderS/csso-android`（base）和 `FJH03/cstrike19_src` (`csgo_legacy`)。
2. `python3 tools/merge_and_patch.py`：
   - 以 CS:SO 为基座，只覆盖 CS:GO 的源码文本（保留 wscript / thirdparty / togles）；
   - 注入纯 waf 的 client/server wscript + 静态源码列表；
   - 应用跨平台补丁（GNUC/ARM/MSVC 兼容）。
3. `waf configure` + `waf build --targets=tier0`（诊断阶段）。
4. tier0 通过后改为全量 `waf install`。

## 当前状态

- 构建入口已打通到真实 clang/MSVC C++ 编译（tier0）。
- 目前只 build tier0 做诊断；全量 client/server/engine 待 tier0 通过后放开。
- **重点转向：PC + 手机双端联机**（见 [CROSSPLAY.md](CROSSPLAY.md)）。

## 下一步

1. push 到 GitHub（main/master），Actions 触发 windows job。
2. 收集 build 日志，修 PC 编译错误直到 tier0 过、再放开全量。
3. 按 [CROSSPLAY.md](CROSSPLAY.md) 打通 PC ↔ 手机联机。
4. 手机侧直接用 [PHONE_VULKAN.md](PHONE_VULKAN.md) 的 CSNO Vulkan APK，无需编译。
