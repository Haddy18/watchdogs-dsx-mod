# Game state: what the game offers

The Legion mod asks the game's own Lua what is happening: in a car or on foot,
loading, menu, paused, in a cinematic. That is what keeps the triggers off in
the right moments. This page records what Watch Dogs (2014) offers for the same
job, and what is still missing.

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

The engine also imports one `XINPUT1_3.dll` entry, ordinal 4, which is
`XInputGetCapabilities`. It does not import `XInputSetState`, so the game's
rumble does not pass through XInput. The pad is read through DirectInput.

## The engine is packed

On disk, `Disrupt_b64.dll` has empty `.text`/`.rdata` sections and one big
`.vmp1` section: VMProtect. The strings of the engine (including the Lua ones)
are not readable in the file. They are in memory once the game has started, so
any search for a function must run inside the game, on the loaded module, not
on the file.

## The engine has Lua 5.1

Public work from 2014 found Lua inside the engine and ran scripts in it:

- LMS, "Watch Dogs Lua Engine Hook": a `dinput8.dll` proxy calls
  `luaL_loadbuffer` and `lua_pcall` from `Disrupt_b64.dll` with the game's own
  `lua_State`. Prototypes:
  `int luaL_loadbuffer(lua_State *L, const char *buff, size_t sz, const char *name);`
  `int lua_pcall(lua_State *L, int nargs, int nresults, int errfunc);`
- LMSDev/W_D-Hook (source, 2014) hardcodes offsets into `Disrupt_b64.dll`:
  `luaL_loadbuffer` at `+0x17FBD70`, `lua_pcall` at `+0x17C7270`. The author says
  it does not work on the current build: the offsets moved with the patches.
- A dump of the environment the game exposes to a script lists the functions
  (JayMontana36, "Watch Dogs 1 ScriptHook Lua Environment Dump"). The useful
  ones for this mod:

| Function | Use |
|---|---|
| `_VERSION` | `Lua 5.1` |
| `GetLocalPlayerEntityId()` | the player entity |
| `IsEntityInVehicle(entityId)` | in a car or on foot |
| `GetCurrentVehicleEntityId()` | the car the player is in |
| `GetVehicleSpeed(entityId)` | the car moves or stands |
| `IsMoveableEntityMoving(entityId)` | same for any entity |
| `IsLoadingScreenDisplayed()` | loading screen |
| `GetCurrentGameModeName()` | main menu and game modes |
| `GetGameTime()` | a stopped clock means the game is paused |
| `Utils.GetEntityVelocity(entityId)` | speed, as a vector |
| `Utils.GetTickCount()` | in-game time |

That is the same set of answers the Legion mod gets, so the effects can gate
themselves the same way. What is missing is the address of the Lua state and of
the two functions on **this** build.

## How to find Lua on the current build

The plan, in order:

1. **Find the Lua base library.** In memory, the base library is a table of
   name/pointer pairs: `"assert"`, `"collectgarbage"`, `"dofile"`, `"error"`,
   `"gcinfo"`, `"getfenv"`, `"getmetatable"`, `"ipairs"`, ... Search the loaded
   module for the text `assert` and check that the next pointer points to the
   text `collectgarbage`. That table gives the base functions, including
   `pcall` and `loadstring`, and proves where the Lua code is.
2. **Find `lua_pcall` and `luaL_loadbuffer`.** The Lua debug library runs its
   input with `luaL_loadbuffer(L, buffer, len, "=(debug command)")` and then
   `lua_pcall(L, 0, 0, 0)`. The text `=(debug command)` sits in the data, one
   `lea` points at it, and the two calls follow. Follow the two `E8` calls to
   get both addresses. If that text is gone from this build, the fallback is a
   byte pattern for each function.
3. **Get the `lua_State`.** Inline-hook `lua_pcall` for one call: the first
   argument is the state. The game calls it all the time, so one game frame is
   enough. Then remove the hook, or keep it to know when Lua runs.
4. **Run the probe on the game thread.** Calling Lua from the mod's own thread
   closes the game. Legion's mod posts a window message and runs the call from
   the game window's thread; the same works here.
5. **Wire the answers to the effects**: `live` becomes
   `loading == 0 && menu == 0 && !paused && (cinematic != 1 || pad in use)`,
   and `vehicle` becomes `IsEntityInVehicle(GetLocalPlayerEntityId())`.

Steps 1 to 3 need the game running and the log on; the result is a few
addresses, which then go into a table of known builds. Steps 4 and 5 are the
Legion code again.

## Until then

The mod gates only on the game window being active, and it takes `F10` as the
car switch. Nothing else of the game is read, so nothing can go wrong inside
it.

## Sources

- https://blog.lms-dev.com/watch-dogs/watch-dogs-lua-engine-hook
- https://blog.lms-dev.com/reverse-engineering/watch-dogs-first-re-impressions
- https://github.com/LMSDev/W_D-Hook
- https://gist.github.com/JayMontana36/e24105dbc23b28b61df316631d600619
