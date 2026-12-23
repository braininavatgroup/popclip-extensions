#!/usr/bin/env bash
# The one check: the fast check, then every script run the way PopClip runs it.
set -euo pipefail
cd "$(dirname "$0")/.."
tools/pre-push
python3 tools/test_extensions.py
echo "popclip-extensions: ok"
