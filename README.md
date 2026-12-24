# Watch Dogs DSX mod

![Watch Dogs](docs/cover.jpg)

Adaptive triggers, haptics and the lightbar for **Watch Dogs (2014)** on a
DualSense or DualShock 4, through [DSX](https://store.steampowered.com/app/1812620/DSX/).

This is a separate project from the Watch Dogs: Legion mod. The two games need
different code inside the game, but the DSX, pad and effect parts are the same.

## What it does

| Input | Effect |
|---|---|
| L2 on foot, aiming | a hard wall over the whole pull (mode 21) |
| L2 on foot, not aiming | a light wall, so the trigger never jumps back to the DSX profile |
| R2 while aiming, pistol | one click at 30-60% (mode 22) per shot |
| R2 while aiming, automatic weapon | a buzz (mode 23) on every bullet at the shot rate, only with `auto = 1` |
| R2 while aiming with L2 | a shorter, firmer click |
| L2 in a car | brake: a firm wall from 30%, only while the car moves |
| R2 in a car | throttle: a soft wall in the first moment of the press |
| Lightbar | blue idle, white aiming, red firing, orange in a car |
| Haptics | shots, aim in/out, weapon switch, car on/off |

The effects pause when the game window is not the active window, in a menu,
on a loading screen, in a pause or in a cinematic. DSX then gets a reset, so
the triggers go back to your own profile.

The mod knows the real game state (on foot / in a car, speed, pause, menu,
loading, cinematic) from a small Lua probe that runs inside the game through
**NexusTools**. It detects each shot by reading the clip ammo of the current
weapon in game memory: a drop of one means a bullet left the gun. A slow gap
between shots (a pistol) gives one click per shot; a short gap (a rifle or SMG)
gives a buzz per bullet.

The helper talks to DSX through the mod pipe (`\.\pipe\DSX.Mod.v1`) and
falls back to UDP with the port from `DSX_UDP_PortNumber.txt`.

> **Store support:** this mod is only implemented for the **Ubisoft Connect**
> version of the game (v1.06.329). The **Steam** version is not supported yet;
> see [#1](https://github.com/Haddy18/watchdogs-dsx-mod/issues/1).

## Requirements

- Windows, Watch Dogs (2014) on **Ubisoft Connect** (v1.06.329)
- DSX 3.2 or newer (tested on `3.2.0.13`)
- A DualSense for haptics. A DualShock 4 has none, so the mod sends rumble
  instead.
- In DSX: the **PS4** or **Xbox** profile for this game. The PS5 profiles do
  not work: the game does not see that virtual controller.
- In DSX: **Settings → Networking → Mod system**, with the switches on for
  adaptive triggers, lights, and haptics and rumble.
- **NexusTools 1.1.14** installed in the game folder (needed for the Lua state
  probe). Download it from
  [NexusMods](https://www.nexusmods.com/watchdogs/mods/491?tab=files) or
  [kaverti.com](https://www.kaverti.com/TroploNexusTools/Home).
- An **ASI loader** named `winmm.dll` in `Watch_Dogs\bin`. The game's
  `WatchDogsFix.asi` install already puts it there; keep it.

## Install

1. Download `watchdogs-dsx-1.1.1.zip` from the
   [releases page](https://github.com/Haddy18/watchdogs-dsx-mod/releases).
2. Install NexusTools in the game folder if you do not have it yet (see the
   NexusTools page). The mod is loaded next to it, not instead of it.
3. Copy `watchdogs_dsx.asi`, `dsxhelper.exe` and `watchdogs.ini` into
   `Watch_Dogs\bin`, next to `Watch_Dogs.exe`.
4. Copy the `watchdogs_dsx` folder into `Watch_Dogs\data_win64\mods\` (the
   result is `data_win64\mods\watchdogs_dsx\modconfig.json`).
5. Start the game. There is no key to press and no menu to open.

The NexusTools interface stays **hidden by default**: the Lua probe starts by
itself (`luaAutoStart` in `modconfig.json`), the in-game Nexus menu only opens
if you press `Insert`, `Pause` or `Ctrl+\`, and the prelaunch window can be
turned off with `"ModLoader_DisablePrelaunchWindow": true` in
`%APPDATA%\Troplo\Nexus\settings.json`.

Do **not** add `tnt_headless` to `cmdline.ini`: in NexusTools 1.1.14 it
crashes NexusTools and the game. See [docs/nexustools.md](docs/nexustools.md).

To remove the mod, delete `watchdogs_dsx.asi` and `dsxhelper.exe` from `bin`,
and `data_win64\mods\watchdogs_dsx`.

## MSI Afterburner / RivaTuner (RTSS)

If the game crashes a few seconds after the splash screen (0xc000041d, fault
in `RTSSHooks64.dll`), RivaTuner Statistics Server is hooking the game and
conflicts with NexusTools. Open the `Watch_Dogs.exe` profile in RTSS and set
`EnableHooking=0` and `EnableOSD=0` in
`RivaTuner Statistics Server\Profiles\Watch_Dogs.exe.cfg`, then restart RTSS
and `RTSSHooksLoader64`. RTSS and Afterburner can stay open. Full steps are in
[docs/nexustools.md](docs/nexustools.md).

## Keys

| Key | Action |
|---|---|
| `F10` | tell the mod you got in or out of a car (only used without NexusTools) |
| `F5` | write the state (`vehicle`, `focused`, `have_state`) to the log |

With NexusTools running, the mod reads the car state, the speed and the
pauses by itself. Without NexusTools, `F10` switches car/foot and the window
focus turns the triggers on and off.

## Settings

`watchdogs.ini`, next to `watchdogs_dsx.asi`, holds every number. The mod reads it
when the game starts, so close the game, edit the file, and start again. Delete
the file, or a line, to use the built-in defaults. `0` is off, `1` is on.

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

## Build

```bash
cd dll
./build.sh     # MinGW-w64 gcc; install it with: winget install BrechtSanders.WinLibs.POSIX.UCRT
./install.sh   # copies the ASI, helper, ini and Lua probe into the game folder
./package.sh   # makes the release zip in dist/
```

Game state notes are in [docs/nexustools.md](docs/nexustools.md) and
[docs/game-state.md](docs/game-state.md).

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

The [Log](#log) section lists the lines a healthy session shows.

### Build

```bash
cd dll
./build.sh     # MinGW-w64 gcc; install it with: winget install BrechtSanders.WinLibs.POSIX.UCRT
./install.sh   # copies the files into the game folder
./package.sh   # makes the release and source zip in dist/
```

There is no automated test suite: the only end-to-end check is a game session
with DSX and the logs. `tools/` holds read-only research scripts used to find
the offsets and the Lua calls.

### Pull requests

- One change per pull request. Say what it changes and why.
- The game state comes from the Lua probe in `lua/nexustools/watchdogs_dsx`
  (NexusTools) and the shot reader in `dll/weapon.c`. What the probe calls is in
  [docs/nexustools.md](docs/nexustools.md) and [docs/game-state.md](docs/game-state.md).
  The Lua calls match Watch Dogs build v1.06.329 and NexusTools 1.1.14.
- Play the change in game with DSX and send the logs from that session.
- New tunables go in `watchdogs.ini`, the built-in defaults in `dll/` and the Settings
  table of this README.
- Keep the code, comments and docs in English.
- Contributions are MIT-licensed, like this project.

## License

MIT. See `LICENSE`.
