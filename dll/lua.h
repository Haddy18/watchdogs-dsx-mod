#ifndef WDL_LUA_H
#define WDL_LUA_H

/* Small bridge to the game's own Lua.
 *
 * lua_probe_init() waits for Disrupt_b64.dll to settle, then hooks lua_pcall
 * to learn the lua_State the game uses.  lua_run() must be called on the game
 * thread (the window message does that); it compiles and runs one script in
 * that state.
 */

void lua_probe_init(void);
void lua_probe_tick(void);
void *lua_state(void);
int lua_calls(void);
int lua_which(void);
int lua_run(const char *script, int *err);


#endif
