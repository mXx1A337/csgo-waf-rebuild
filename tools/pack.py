#!/usr/bin/env python3
"""Package the whole repo (including hidden .github) into a zip for upload."""
import os, sys, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(os.path.dirname(ROOT), "csgo-waf-rebuild.zip")

skip_dirs = {".git", "__pycache__", "hybrid", "base", "csgo2019"}
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for root, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in skip_dirs]
        for f in files:
            p = os.path.join(root, f)
            rel = os.path.relpath(p, ROOT)
            z.write(p, rel)
            print(" +", rel)
print("\nwritten:", OUT, os.path.getsize(OUT), "bytes")
