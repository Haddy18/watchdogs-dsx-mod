#!/usr/bin/env bash
# Build the release zip in dist/ with the mod and the NexusTools Lua probe.
set -e
cd "$(dirname "$0")/.."

VERSION="${1:-1.0.0}"
DIST="dist"
NAME="watchdogs-dsx-$VERSION"
OUT="$DIST/$NAME.zip"
STAGE="$DIST/$NAME"

if [ ! -f dll/dinput8.dll ] || [ ! -f dll/dsxhelper.exe ]; then
  echo "run dll/build.sh first" >&2
  exit 1
fi

rm -rf "$STAGE" "$OUT"
mkdir -p "$STAGE/mods"
cp dll/dinput8.dll "$STAGE/watchdogs_dsx.asi"
cp dll/dsxhelper.exe "$STAGE/dsxhelper.exe"
cp dll/watchdogs.ini "$STAGE/watchdogs.ini"
cp README.md LICENSE "$STAGE/"
cp -r lua/nexustools/watchdogs_dsx "$STAGE/mods/watchdogs_dsx"

python - "$STAGE" "$OUT" <<'PY'
import os, sys, zipfile
stage, out = sys.argv[1], sys.argv[2]
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for root, _, files in os.walk(stage):
        for f in sorted(files):
            full = os.path.join(root, f)
            z.write(full, os.path.relpath(full, stage))
print("built", out)
PY
