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

# Source zip for Nexus Mods: it quarantines archives with Windows executables.
SRC_STAGE="$DIST/$NAME-source"
SRC_OUT="$DIST/$NAME-source.zip"
rm -rf "$SRC_STAGE"
mkdir -p "$SRC_STAGE/dll"
cp README.md LICENSE "$SRC_STAGE/"
cp dll/*.c dll/*.h dll/build.sh dll/install.sh dll/package.sh dll/watchdogs.ini "$SRC_STAGE/dll/"
cp -r lua "$SRC_STAGE/"

python - "$STAGE" "$OUT" "$SRC_STAGE" "$SRC_OUT" <<'PY'
import os, sys, zipfile
for stage, out in zip(sys.argv[1::2], sys.argv[2::2]):
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for root, _, files in os.walk(stage):
            for f in sorted(files):
                full = os.path.join(root, f)
                z.write(full, os.path.relpath(full, stage))
    print("built", out)
PY
