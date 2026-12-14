#!/usr/bin/env bash
# Copy the mod DLL into the game folder.  Pass the bin folder if it is not the
# default one.
set -e
cd "$(dirname "$0")"

GAME_BIN="${1:-/d/Juegos/Watch_Dogs/bin}"

if [ ! -f dinput8.dll ]; then
  echo "dinput8.dll not built; run ./build.sh first" >&2
  exit 1
fi
if [ ! -f "$GAME_BIN/Watch_Dogs.exe" ]; then
  echo "Watch_Dogs.exe not found in $GAME_BIN" >&2
  exit 1
fi

cp -f dinput8.dll "$GAME_BIN/dinput8.dll"
cp -f dsxhelper.exe "$GAME_BIN/dsxhelper.exe"
# Keep the user's settings: only write the ini when it is not there yet.
if [ -f "$GAME_BIN/watchdogs.ini" ]; then
  echo "kept $GAME_BIN/watchdogs.ini"
else
  cp -f watchdogs.ini "$GAME_BIN/watchdogs.ini"
fi
echo "installed into $GAME_BIN"
echo "to remove it: rm \"$GAME_BIN/dinput8.dll\" \"$GAME_BIN/dsxhelper.exe\""
