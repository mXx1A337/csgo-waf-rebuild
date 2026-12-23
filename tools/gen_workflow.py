#!/usr/bin/env python3
"""Regenerate .github/workflows/build.yml — PC native only.

Project decision:
  - PC     : waf MSVC native build (this workflow).
  - phone  : CSNO patched APK (arm64, DXVK->Vulkan), shipped separately.
  - emulator: dropped — PC native replaces it.
  - goal   : PC + phone cross-play (multiplayer), investigated separately.
"""
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, ".github", "workflows", "build.yml")

HEADER = '''name: CS:GO 2019 Pure-waf (PC native)

# Build target:
#   - PC -> waf MSVC native (job: windows)
# Phone uses the CSNO Vulkan APK (arm64), shipped separately; see PHONE_VULKAN.md.
# Emulator is dropped (PC native replaces it).
# client/server use static source lists (no vpc_parser). Patches: tools/merge_and_patch.py.
#
# Goal: PC + phone cross-play. Networking/Steam-emulation work is tracked in
# docs; this workflow only builds the PC binaries.

on:
  workflow_dispatch:
  push:
    branches: [ main, master ]

jobs:
'''

CLONE = '''      - uses: actions/checkout@v4
      - name: Clone sources
        shell: bash
        run: |
          set -e
          git clone --recurse-submodules --depth 1 https://github.com/PowerSiderS/csso-android.git base
          git clone --depth 1 --branch csgo_legacy https://github.com/FJH03/cstrike19_src.git csgo2019
          echo "base=$(ls base | wc -l) modules, csgo=$(ls csgo2019/src | wc -l) modules"
      - name: Merge + patch (pure waf)
        shell: bash
        run: python3 tools/merge_and_patch.py
'''

WINDOWS = '''  windows:
    runs-on: windows-latest
    steps:
''' + CLONE + '''      - name: Configure (MSVC)
        working-directory: hybrid
        shell: bash
        run: |
          set -o pipefail
          python ./waf configure -T release --build-games=cstrike15 \\
            --prefix=../win-build --disable-warns 2>&1 | tee /tmp/configure-win.log || true
          tail -80 /tmp/configure-win.log
      - name: Build all (PC native)
        working-directory: hybrid
        shell: bash
        run: |
          set -o pipefail
          python ./waf build -j4 -v 2>&1 | tee /tmp/build-win.log
          echo "BUILD_EXIT=${PIPESTATUS[0]}"
          echo "=== built binaries ==="
          find . -name '*.dll' -o -name '*.exe' | head -80
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: csgo-windows
          path: |
            /tmp/configure-win.log
            /tmp/build-win.log
'''

open(OUT, "w", encoding="utf-8", newline="\n").write(HEADER + WINDOWS)
print("written:", OUT, len(HEADER + WINDOWS), "chars")
