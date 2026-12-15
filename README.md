# Watch Dogs DSX mod

Adaptive triggers, haptics and the lightbar for **Watch Dogs (2014)** on a
DualSense or DualShock 4, through [DSX](https://store.steampowered.com/app/1812620/DSX/).

This is a separate project from the Watch Dogs: Legion mod. The two games need
different code inside the game, but the DSX, pad and effect parts are the same.

## What it does

| Input | Effect |
|---|---|
| L2 on foot, aiming | a hard wall over the whole pull (mode 21) |
| L2 on foot, not aiming | a light wall, so the trigger never jumps back to the DSX profile |
| R2 while aiming | a click at 30-60% (mode 22), one hit per press |
| R2 on an automatic weapon | a buzz at a fixed rate (mode 23) |
| R2 while aiming with L2 | a shorter, firmer click |
| L2 in a car | brake: a firm wall from 30%, only while the car rolls |
| R2 in a car | throttle: a soft wall in the first moment of the press |
| Lightbar | blue idle, white aiming, red firing, orange in a car |
| Haptics | shots, aim in/out, weapon switch, car on/off |

The effects pause when the game window is not the active window. DSX then gets
a reset, so the triggers go back to your own profile.

## Install

1. Install DSX (Steam) and set **Settings → Networking → Mod system** on, with
   the switches on for adaptive triggers, lights, and haptics and rumble.
2. In DSX, give Watch Dogs a profile with the **PS4** or **Xbox** controller
   type. The PS5 profiles do not work: the game does not see that pad.
3. Copy `dinput8.dll` as `watchdogs_dsx.asi`, `dsxhelper.exe` and
   `watchdogs.ini` into `Watch Dogsin`, next to `Watch_Dogs.exe`. All three
   files are needed. The mod loads as an `.asi` through the game's `winmm.dll`
   (Ultimate ASI Loader, already there for `WatchDogsFix.asi`), because
   NexusTools uses the name `dinput8.dll` for itself.
4. Start the game. The trigger effects come on by themselves.

To remove the mod, delete `watchdogs_dsx.asi` and `dsxhelper.exe` from `bin`.


## Keys

| Key | Action |
|---|---|
| `F10` | tell the mod you got in or out of a car |
| `F5` | write the state (`vehicle`, `focused`) to the log |

The mod does not read the game's own state yet, so `F10` is the way to switch
between on foot and in a car. See [docs/game-state.md](docs/game-state.md) for
what the game offers and what is missing.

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
| `[fire] auto` | `1` | an automatic weapon buzzes while R2 is down |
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
| `game focus: on/off` | the game window came to the front or lost it |
| `manual toggle: car` | F10 |
| `sent {...}` | a packet went to DSX |
| `DSX replied: ...` | DSX answered a ping |

## Notes

- The effects only work while the game uses the DSX pad. In this game the pad
  comes from DSX as a PS4 or Xbox pad.
- A test switch: create `%LOCALAPPDATA%\watchdogs-nodsx` to turn off DSX, the
  pad and the rumble, leaving only the window part. Delete it to turn them on.
- Watch Dogs 1 does not run Lua in gameplay. To get the real game state
  (vehicle, menu, pause, cinematic), load the small probe with NexusTools:
  see [docs/nexustools.md](docs/nexustools.md). Without it, `F10` marks
  car/foot and the window focus turns the triggers on and off.
