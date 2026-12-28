#!/bin/sh
# Formats the file Claude just wrote. Reads the hook's JSON on stdin.
file=$(python3 -c 'import json,sys; print(json.load(sys.stdin).get("tool_input",{}).get("file_path",""))')
[ -n "$file" ] && npx --no-install prettier --write "$file" >/dev/null 2>&1
exit 0
