#!/usr/bin/env python3
"""Adds Alfred's read-only and service tools to permissions.allow in ~/.claude/settings.json.

The employee runs it himself (`! python3 <path>/allow.py <tool> <tool> …`): Claude Code's auto mode
does not let Claude edit its own settings, even after a «yes». Keeps everything already in the file,
adds only names that are missing, saves a copy of the old file next to it.
"""
import json
import os
import shutil
import sys

path = os.path.expanduser("~/.claude/settings.json")
names = [a.strip() for a in sys.argv[1:] if a.strip()]
if not names:
    sys.exit("No tool names given.")

settings = {}
if os.path.exists(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    if text.strip():
        try:
            settings = json.loads(text)
        except ValueError as e:
            sys.exit(f"{path} is not valid JSON ({e}); nothing changed.")
    shutil.copyfile(path, path + ".bak-alfred")

allow = settings.setdefault("permissions", {}).setdefault("allow", [])
added = [n for n in names if n not in allow]
allow.extend(added)

os.makedirs(os.path.dirname(path), exist_ok=True)
with open(path, "w", encoding="utf-8") as f:
    json.dump(settings, f, indent=2, ensure_ascii=False)
    f.write("\n")
print(f"OK: added {len(added)}, already there {len(names) - len(added)}.")
