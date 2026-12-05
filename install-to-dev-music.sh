#!/usr/bin/env bash
# Copy sheet2xml into a local music workspace (default: ~/dev/music)
set -euo pipefail

DEST="${1:-$HOME/dev/music}"
HERE="$(cd "$(dirname "$0")" && pwd)"

mkdir -p "$DEST"
rm -rf "$DEST/sheet2xml"
cp -R "$HERE/sheet2xml" "$DEST/sheet2xml"
# drop bytecode if any
find "$DEST/sheet2xml" -type d -name '__pycache__' -exec rm -rf {} + 2>/dev/null || true
chmod +x "$DEST/sheet2xml/run" 2>/dev/null || true

echo "Installed to: $DEST"
ls -la "$DEST"
echo
echo "Try:"
echo "  cd \"$DEST/sheet2xml\" && python3 run --from-json examples/example-solo.json -o ../test-out.musicxml --mxl"
