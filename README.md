# Watch Dogs DSX mod

![Watch Dogs](docs/cover.jpg)

Adaptive triggers, haptics and lightbar for **Watch Dogs (2014)** on a
DualSense or DualShock 4, through
[DSX](https://store.steampowered.com/app/1812620/DSX/).

A separate project from the Watch Dogs: Legion mod: the two games need
different code inside the game, but the DSX, pad and effect parts are the same.

> **Store support:** only the **Ubisoft Connect** version (v1.06.329) is
> implemented. The **Steam** version is not supported yet; see
> [#1](https://github.com/Haddy18/watchdogs-dsx-mod/issues/1).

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
weapon: a drop of one means a bullet left the gun.

## Requirements

- Windows, Watch Dogs (2014) on **Ubisoft Connect** (v1.06.329).
- DSX 3.2 or newer (tested on `3.2.0.13`).
- A DualSense for haptics. A DualShock 4 gets rumble instead.
- In DSX: the **PS4** or **Xbox** profile for this game. PS5 profiles do not
  work: the game does not see that virtual controller.
- In DSX: **Settings → Networking → Mod system**, with adaptive triggers,
  lights, and haptics and rumble switches on.
- **NexusTools 1.1.14** installed in the game folder (needed for the Lua state
  probe). Download it from
  [NexusMods](https://www.nexusmods.com/watchdogs/mods/491?tab=files) or
  [kaverti.com](https://www.kaverti.com/TroploNexusTools/Home).
- An **ASI loader** named `winmm.dll` in `Watch_Dogs\bin`. The game's
  `WatchDogsFix.asi` install already puts it there; keep it.

## Install

1. Download `watchdogs-dsx-1.1.2.zip` from the
   [releases page](https://github.com/Haddy18/watchdogs-dsx-mod/releases).
2. Install NexusTools in the game folder if you do not have it yet. The mod is
   loaded next to it, not instead of it.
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

## Verify

- `%LOCALAPPDATA%\watchdogs-hook.log` and
  `%LOCALAPPDATA%\watchdogs-helper.log` (logging is off by default: set
  `log = 1` in `[general]`).
- DSX Settings → Networking live feed shows packets from the mod.

Keys: `F5` writes the state to the log. `F10` tells the mod you got in or out
of a car when NexusTools is not running.

## If it does not work

Check these in order. After each change, restart DSX and the game.

1. **DSX Mod system.** In DSX open **Settings → Networking** and turn on **Mod
   system** (and **Incoming UDP** as fallback). Turn on adaptive triggers,
   lights and haptics/rumble. DSX must run before the game.
2. **Right controller profile.** In DSX set the profile for this game to
   **PS4** or **Xbox**. Do not use a **PS5** profile: the game does not see
   that virtual controller.
3. **Disable Steam Input.** On Steam, right-click the game → **Properties →
   Controller → Disable Steam Input**. If the game runs outside Steam, turn off
   Steam controller support in **Steam → Settings → Controller** while testing,
   and any controller option inside the game.
4. **Hide the real controller with HidHide.** Without it the game may see both
   the real DualSense and the DSX virtual pad (double input, spinning camera,
   or no effect). Install HidHide, open its Configuration Client, enable
   **Device Hiding**, select the physical controller, and add DSX and
   `Watch_Dogs.exe` to the Applications tab. Reconnect the pad. Do this once
   for USB and once for Bluetooth.
5. **NexusTools.** The Lua state probe needs NexusTools 1.1.14 in the game
   folder and the `watchdogs_dsx` folder in `data_win64\mods\`. Do not add
   `tnt_headless` to `cmdline.ini`. Without NexusTools only the window focus
   works and you must press `F10` when getting in or out of a car.
6. **MSI Afterburner / RTSS.** A crash a few seconds after the splash screen
   (`0xc000041d`, fault in `RTSSHooks64.dll`) is a conflict between RTSS and
   NexusTools: set `EnableHooking=0` and `EnableOSD=0` in
   `RivaTuner Statistics Server\Profiles\Watch_Dogs.exe.cfg`, restart RTSS and
   `RTSSHooksLoader64`. See [docs/nexustools.md](docs/nexustools.md).
7. **Antivirus.** A generic heuristic can block the helper. Allow
   `dsxhelper.exe` or exclude the game folder.
8. **Close other controller tools.** DS4Windows, reWASD, JoyShockMapper and
   x360ce must not run together with DSX.
9. **Test with a USB cable.** Use a data cable and check Windows sees the pad
   in `joy.cpl`. Haptics need USB; some effects are limited over Bluetooth.
10. **One controller.** Disconnect extra pads, wheels or joysticks, or select
    your DualSense in DSX. The mod sends to controller index `0`.
11. **Same elevation.** If the game runs as administrator, run DSX as
    administrator too.
12. **Check the logs.** Set `log = 1` in `watchdogs.ini`, play once, and check
    the lines listed in [docs/reference.md](docs/reference.md#log).
13. **A DualShock 4** has no haptics; the mod sends rumble instead.
14. **No BattlEye.** The game must not run with BattlEye, as with any mod for
    this game. Online play is at your own risk.

To report a bug, open an issue with the **Bug report** template and send both
logs from the same session as text files. Steps and full details are in
[docs/reference.md](docs/reference.md).

## Settings

`watchdogs.ini` next to `watchdogs_dsx.asi` holds every number: aim, idle,
fire, vehicle, haptics, lightbar and log. Close the game, edit, start again.
See [docs/reference.md](docs/reference.md#settings).

## Build and contributing

Build and pull request rules are in
[docs/reference.md](docs/reference.md#build). Bug reports and pull requests
are welcome; keep the code, comments and docs in English.

## Credits

- DSX Mod System protocol: [Paliverse/DSX](https://github.com/Paliverse/DSX).
- NexusTools by Troplo.

## License

MIT, see [LICENSE](LICENSE).
