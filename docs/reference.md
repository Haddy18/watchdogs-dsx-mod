# Watch Dogs DSX mod — reference

Settings, log lines, build and contributing. For install and troubleshooting
see the [README](../README.md).

## Settings

`watchdogs.ini`, next to `watchdogs_dsx.asi`, holds every number. The mod reads
it when the game starts, so close the game, edit the file, and start again.
Delete the file, or a line, to use the built-in defaults. `0` is off, `1` is on.

| Key | Default | Meaning |
|---|---|---|
| `[general] log` | `0` | write the log file |
| `[general] lightbar` | `1` | set the lightbar colour |
| `[haptics] enabled` | `1` | rumble on shots, aim, weapon switch and the car |
| `[aim] enabled` | `1` | L2 effect while you aim |
| `[aim] mode` | `21` | `21` feedback, `22` weapon, `23` vibration |
| `[aim] start` | `0` | where the wall starts, `0`-`9` |
| `[aim] end` | `6` | where the wall ends, only for mode `22` |
| `[aim] strength` | `2` | how hard the wall is, `0`-`8` |
| `[idle] enabled` | `1` | light wall on L2 when you do not aim |
| `[idle] start` / `strength` | `0` / `2` | same meaning as above |
| `[fire] enabled` | `1` | R2 effect while you aim |
| `[fire] mode` / `start` / `end` / `strength` | `22` / `3` / `6` / `7` | the clack on R2 |
| `[fire] auto` | `1` | `0` = one clack per shot; `1` = an automatic weapon buzzes per bullet |
| `[vehicle] enabled` | `1` | brake on L2 and throttle on R2 |
| `[vehicle] brake_start` / `brake_strength` | `3` / `5` | brake wall |
| `[vehicle] throttle_start` / `throttle_strength` | `5` / `2` | throttle wall |

A value outside its range is pulled back into the range, and an unknown mode
falls back to the default, so a half-edited file cannot break the mod.

## Log

The log is **off by default**: set `log = 1` in `[general]` to write
`%LOCALAPPDATA%\watchdogs-hook.log` (mod) and
`%LOCALAPPDATA%\watchdogs-helper.log` (packets and DSX replies). At each start
the old log is kept as `watchdogs-hook.log.prev`.

| Line | Meaning |
|---|---|
| `mod loaded, process ...` | the game loaded the mod |
| `window hooked: class=...` | the game window was found |
| `lua: state file found` | the NexusTools probe is writing the state |
| `gate: live=...` | triggers on/off and why |
| `car: standing/moving/unknown` | brake wall follows the real speed |
| `game focus: on/off` | the game window came to the front or lost it |
| `manual toggle: car` | F10 |
| `sent {...}` | a packet went to DSX |
| `DSX replied: ...` | DSX answered a ping |

## Notes

- The effects only work while the game uses the DSX pad. In this game the pad
  comes from DSX as a PS4 or Xbox pad.
- A test switch: create `%LOCALAPPDATA%\watchdogs-nodsx` to turn off DSX, the
  pad and the rumble, leaving only the window part. Delete it to turn them on.
- The Lua calls match Watch Dogs build v1.06.329 and NexusTools 1.1.14. A game
  or NexusTools update can change them.
- Online play is at your own risk: the mod runs inside the game and reads
  game memory.
- The game must not run with BattlEye, as with any mod for this game.
- Game state notes are in [docs/nexustools.md](nexustools.md) and
  [docs/game-state.md](game-state.md).

## Build

```bash
cd dll
./build.sh     # MinGW-w64 gcc; install it with: winget install BrechtSanders.WinLibs.POSIX.UCRT
./install.sh   # copies the ASI, helper, ini and Lua probe into the game folder
./package.sh   # makes the release zip in dist/
```

There is no automated test suite: the only end-to-end check is a game session
with DSX and the logs. `tools/` holds read-only research scripts used to find
the offsets and the Lua calls.

## Contributing

Bug reports, fixes and new effects are welcome. Open an issue before a larger
change, so the approach stays in one line.

### Report a bug or a mod that does not work

Open an issue with the **Bug report** template. Send logs as text or files, not
screenshots, and send both from the **same game session**:

- `%LOCALAPPDATA%\watchdogs-hook.log` (the mod)
- `%LOCALAPPDATA%\watchdogs-helper.log` (packets and DSX replies)

The log is **off by default**. Before you start:

1. In `watchdogs.ini` set `log = 1` in `[general]`.
2. Close the game and delete both log files. At each start the old log is kept
   as `watchdogs-hook.log.prev`, so a crash does not lose it.
3. Start DSX (**Settings → Networking → Mod system** on, **PS4** or **Xbox**
   profile, not PS5), then the game.
4. Play 2-3 minutes: aim and fire on foot, then drive a car.
5. Close the game and send both logs with the issue. Say the game version,
   NexusTools version, mod version, DSX version, controller model and what you
   already tried.

### Pull requests

- One change per pull request. Say what it changes and why.
- The game state comes from the Lua probe in `lua/nexustools/watchdogs_dsx`
  (NexusTools) and the shot reader in `dll/weapon.c`. What the probe calls is in
  [docs/nexustools.md](nexustools.md) and [docs/game-state.md](game-state.md).
  The Lua calls match Watch Dogs build v1.06.329 and NexusTools 1.1.14.
- Play the change in game with DSX and send the logs from that session.
- New tunables go in `watchdogs.ini`, the built-in defaults in `dll/` and the
  Settings table above.
- Keep the code, comments and docs in English.
- Contributions are MIT-licensed, like this project.
