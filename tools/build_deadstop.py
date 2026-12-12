#!/usr/bin/env python3
"""Inline DS_ASSETS + DS_AUDIO into dead-stop.template.html -> dead-stop.html (single file)."""
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tpl = open(os.path.join(ROOT, "dead-stop.template.html")).read()
assets = open(os.path.join(ROOT, "deadstop-assets.js")).read()
audio = open(os.path.join(ROOT, "deadstop-audio.js")).read()
patterns = open(os.path.join(ROOT, "patterns.json")).read()
out = (tpl.replace("/*__DS_ASSETS__*/", assets)
          .replace("/*__DS_AUDIO__*/", audio)
          .replace("/*__DS_PATTERNS__*/null", patterns))
open(os.path.join(ROOT, "dead-stop.html"), "w").write(out)
print(f"dead-stop.html written, {len(out)//1024} KB")
