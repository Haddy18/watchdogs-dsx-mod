# Game state: what the game offers

The Legion mod asks the game's own Lua what is happening: in a car or on foot,
loading, menu, paused, in a cinematic. That is what keeps the triggers off in
the right moments. This page records what Watch Dogs (2014) offers for the same
job, what was found on the current build (v1.06.329), and what is still
missing.

## The files

| File | What it is |
|---|---|
| `bin\Watch_Dogs.exe` | 139 KB launcher; imports only `Disrupt_b64.dll` |
| `bin\Disrupt_b64.dll` | the game engine, 31 MB |
| `bin\winmm.dll` | Ultimate ASI Loader, put there for `WatchDogsFix.asi` |
| `data_win64\*.fat/.dat` | the game data |

`Disrupt_b64.dll` imports `DirectInput8Create` from `DINPUT8.dll`, so a
`dinput8.dll` next to the game is loaded at start, exactly as in Legion. The
mod forwards that one export and the rest is its own code.

## The engine is packed, and it mutates itself

On disk, `Disrupt_b64.dll` has empty `.text`/`.rdata` sections and one big
`.vmp1` section: VMProtect. The code only exists once the game has started, so
every search must run on the loaded module (`tools/dump_module.py` writes a
copy to a file; `tools/analyze_dump.py`, `disasm.py`, `riprefs.py` and
`callers.py` read it).

**VMProtect re-encodes the instructions on every start.** The same function
had `mov edi, r8d` as `41 89 C7` in one launch and `41 8B F8` in the next, and
`mov r11, rsp` as `49 89 E3` and as `4C 8B DC`. A byte pattern for a whole
function does not survive a restart. One byte does, which is why the probe in
`dll/lua.c` uses `0xCC` plus a vectored exception handler instead of a jump
patch.

The module also keeps more than one copy of some functions: the prologue of
`luaV_execute` appears twice, at `+0x1C1ED0` and at `+0xC90B10`.

## The Lua 5.1 core, found on this build

Addresses are relative to the module base. Each one was read from the game's
own code: `luaB_pcall` and `luaB_loadstring` call the first two, `luaD_call`
calls `luaD_precall`, and `luaD_precall` calls `luaV_execute`.

| Function | Offset | Signature |
|---|---|---|
| `lua_pcall` | `+0x1BC480` | `(L, nargs, nresults, errfunc)` |
| `luaL_loadbuffer` | `+0x1BE4B0` | `(L, buff, size, name)` |
| `luaV_execute` | `+0x1C1ED0` | `(L, nexeccalls)` |
| `luaD_precall` | `+0x1C2870` | `(L, func, nresults)` |
| `luaD_call` | `+0x1C2AC0` | `(L, func, nresults)` |
| `luaH_get` | `+0x1C7C80` | `(table, key)` |
| `index2adr` | `+0x1BB100` | `(L, idx)` |
| `lua_gettop` | `+0x1BB3A0` | `(L)` |

The base library table sits in `.rdata` at `+0x2E61180`; the first entries are
`assert`, `collectgarbage`, `dofile`, `error`, `gcinfo`, ... The debug library
still loads `=(debug command)` at `+0x2E5FEB0`, and that site calls
`lua_pcall` right after `luaL_loadbuffer`, which is what confirmed both.

## The structures, read from that code

`lua_State` (`L`):

| Offset | Field |
|---|---|
| `+0x08` | tag, 8 for a thread |
| `+0x0A` | status |
| `+0x10` | top |
| `+0x18` | base |
| `+0x20` | `l_G`, the global state |
| `+0x28` | `ci`, current CallInfo |
| `+0x30` | savedpc |
| `+0x38` | stack_last |
| `+0x58` | stacksize |
| `+0x60` | nCcalls (word) |
| `+0x64` / `+0x65` | hookmask / allowhook |
| `+0x78` | registry, inline |
| `+0x88` | env |

`global_State` (`G = L->l_G`): the globals table is at `G+0xA0`; that is what
`index2adr` returns for `LUA_GLOBALSINDEX`.

`Table` (`T`): `lsizenode` at `+0x0B`, array at `+0x18`, node at `+0x20`,
sizearray at `+0x38`. A `Node` is 40 bytes: value at `+0x00`, key at `+0x10`,
and the chain pointer at `+0x20`; `luaH_get` walks `node + 40 * (hash & mask)`.

`TString`: tag at `+0x08`, hash at `+0x10`, data at `+0x18`.
`CClosure`: `isC` at `+0x0A`, `f` at `+0x20`.

## What still blocks the last step

The Lua state exists: the string `assert` and the `_G` table with
`assert -> luaB_assert` are in memory, and `tools/chain2.py` walks from the
string to that table. What is missing is the address of the `lua_State`
itself, and that is what `lua_run()` needs.

The probe in `dll/lua.c` writes a breakpoint on every entry point above and
takes the state from `rcx`. It is off by default: create
`%LOCALAPPDATA%\watchdogs-lua-probe` to turn it on. In the test runs so far the
breakpoints never fired, even with the game in the street and the HUD visible,
so the live copy of the interpreter is still somewhere else, or the engine
runs its scripts through another path.

Next steps, in order:

1. Put the breakpoint on the second copy of `luaV_execute` (+0xC90B10) and on
   the Lua C-function dispatcher, and see which one fires.
2. If none fires, find the engine's script tick on the call stack of a frame
   and work down from there.
3. Once `L` is known, check it against `tools/find_l.py`, which already
   validates a candidate against the globals table.
4. Then wire the answers to the effects: `live` becomes
   `loading == 0 && menu == 0 && !paused && (cinematic != 1 || pad in use)`,
   and `vehicle` becomes `IsEntityInVehicle(GetLocalPlayerEntityId())`.

## A note on testing

The game runs elevated (its token is `TokenElevationTypeFull`). Windows blocks
`SendInput` and `mouse_event` from a process at a lower level, so the test
tools (`tools/key.ps1`, `click.ps1`, `press.ps1`) cannot drive the game from a
normal shell. Three test switches exist for this:

| File in `%LOCALAPPDATA%` | Effect |
|---|---|
| `watchdogs-autostart` | the mod presses Return and takes the focus itself |
| `watchdogs-lua-probe` | the mod installs the Lua breakpoints |
| `watchdogs-nodsx` | the mod skips DSX and the pad |

## Until then

The mod gates only on the game window being active, and it takes `F10` as the
car switch. Nothing else of the game is read, so nothing can go wrong inside
it.

## Sources

- https://blog.lms-dev.com/watch-dogs/watch-dogs-lua-engine-hook
- https://blog.lms-dev.com/reverse-engineering/watch-dogs-first-re-impressions
- https://github.com/LMSDev/W_D-Hook
- https://gist.github.com/JayMontana36/e24105dbc23b28b61df316631d600619

## What works now

The probe fires: the breakpoint on `lua_pcall` (`+0x1BC480`) gives the
`lua_State` (`L`), and the one on `luaD_call` (`+0x1C2AC0`) is armed again
about twice a second.  Inside the handler, on the game's own Lua thread, the
mod loads and runs `%LOCALAPPDATA%\watchdogs-state.lua` (or a built-in script)
with `luaL_loadbuffer` and `lua_pcall`.  The script writes a small file that the
mod reads every 250 ms.

The API answers:

| Call | On foot | In a car |
|---|---|---|
| `GetLocalPlayerEntityId()` | id | id |
| `GetCurrentVehicleEntityId(id)` | `18446744073709551615` | vehicle id |
| `GetVehicleSpeed(id)` | 0 | speed |
| `IsLoadingScreenDisplayed()` | 0/1 | 0/1 |
| `GetCurrentGameModeName()` | string | string |

So the state comes from `GetCurrentVehicleEntityId(id) < 1e18`.

Calling Lua from the window thread (`WM_RUN_LUA`) works for a while and then
closes the game inside `Disrupt_b64.dll`.  The engine's `CDominoTimerManager`
and `CScriptCallbackSystem` exist, but `CreateTimer` called from another thread
also closes the game.  The script must stay on the Lua thread.

## The DSX crash

`ShellExecuteA` inside `start_helper()` raised `0xc000041d` and closed the
game.  The helper is now started with `CreateProcess` (`CREATE_NO_WINDOW |
CREATE_BREAKAWAY_FROM_JOB`).
