#ifndef WDL_LUA_H
#define WDL_LUA_H

/* Old bridge into the game's Lua, now disabled (stub): NexusTools' ScriptHook
 * runs the state script in gameplay and writes %LOCALAPPDATA%\watchdogs-state.txt.
 * The mod must not patch the game's Lua with breakpoints again: it crashes
 * Disrupt_b64.dll while NexusTools is using the same engine. */


void lua_probe_init(void);
void lua_probe_tick(void);
void *lua_state(void);
int lua_calls(void);
int lua_which(void);
int lua_run(const char *script, int *err);


#endif
