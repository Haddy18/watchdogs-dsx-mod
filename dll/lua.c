/*
 * The old bridge into the game's Lua is disabled.
 *
 * Watch Dogs 1 only runs Lua on load and in the menus, so this file used to
 * patch five Lua entry points in Disrupt_b64.dll with breakpoints (0xCC) and
 * a vectored exception handler, then call luaL_loadbuffer/lua_pcall from
 * there.  The state comes from NexusTools now: its ScriptHook runs the state
 * script every tick in gameplay and writes %LOCALAPPDATA%\watchdogs-state.txt.
 *
 * Keeping the breakpoints while NexusTools uses the same Lua engine crashed
 * Disrupt_b64.dll, so the bridge is a stub: it never touches the game.
 */

#include <stddef.h>

#include "lua.h"

void lua_probe_init(void)
{
}

void lua_probe_tick(void)
{
}

void *lua_state(void)
{
    return NULL;
}

int lua_calls(void)
{
    return 0;
}

int lua_which(void)
{
    return -1;
}

int lua_run(const char *script, int *err)
{
    (void)script;
    if (err)
        *err = -1;
    return 0;
}
