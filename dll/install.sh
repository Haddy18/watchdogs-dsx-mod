#!/usr/bin/env bash
# Copy the mod into the game folder.  Pass the bin folder if it is not the
# default one.
#
# NexusTools (installed in the game folder) uses dinput8.dll for itself, so the
# mod is installed as watchdogs_dsx.asi and loaded by the game's winmm.dll
# (Ultimate ASI Loader, already there for WatchDogsFix.asi).
set -e
cd "$(dirname "$0")"

GAME_BIN="${1:-/d/Juegos/Watch_Dogs/bin}"
GAME_ROOT="$(dirname "$GAME_BIN")"

if [ ! -f dinput8.dll ]; then
  echo "dinput8.dll not built; run ./build.sh first" >&2
  exit 1
fi
if [ ! -f "$GAME_BIN/Watch_Dogs.exe" ]; then
  echo "Watch_Dogs.exe not found in $GAME_BIN" >&2
  exit 1
fi
if [ ! -f "$GAME_BIN/winmm.dll" ]; then
  echo "winmm.dll (Ultimate ASI Loader) not found in $GAME_BIN" >&2
  exit 1
fi

cp -f dinput8.dll "$GAME_BIN/watchdogs_dsx.asi"
cp -f dsxhelper.exe "$GAME_BIN/dsxhelper.exe"
# Keep the user's settings: only write the ini when it is not there yet.
if [ -f "$GAME_BIN/watchdogs.ini" ]; then
  echo "kept $GAME_BIN/watchdogs.ini"
else
  cp -f watchdogs.ini "$GAME_BIN/watchdogs.ini"
fi

# State probe for NexusTools: the game state in gameplay.
if [ -d "$GAME_ROOT/data_win64" ]; then
  MODS="$GAME_ROOT/data_win64/mods"
  mkdir -p "$MODS"
  rm -rf "$MODS/watchdogs_dsx"
  cp -rf ../lua/nexustools/watchdogs_dsx "$MODS/watchdogs_dsx"
  echo "installed state probe into $MODS/watchdogs_dsx"
fi

echo "installed into $GAME_BIN"
echo "to remove it: rm \"$GAME_BIN/watchdogs_dsx.asi\" \"$GAME_BIN/dsxhelper.exe\""
