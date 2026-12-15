/*
 * Bridge into the game's Lua.
 *
 * Disrupt_b64.dll is packed with VMProtect, which re-encodes instructions on
 * every start, so no byte pattern for a whole function survives a restart.  A
 * single byte does.  The probe writes 0xCC over the first byte of every Lua
 * entry point it knows and catches the breakpoint with a vectored handler: the
 * first argument (rcx) is the lua_State.
 *
 * The script must run on the game's own Lua thread.  Calling Lua from another
 * thread (the window thread) works for a while and then closes the game inside
 * Disrupt_b64.dll, so the handler runs it here instead: at luaD_call the stack
 * is ready and we are inside the interpreter.  The breakpoint is armed again
 * from the probe thread, about twice a second, so the state stays fresh.
 *
 * Offsets (module base + value), read from the game's own code:
 *   lua_pcall        +0x1BC480   (L, nargs, nresults, errfunc)
 *   luaL_loadbuffer  +0x1BE4B0   (L, buff, size, name)
 *   luaV_execute     +0x1C1ED0   (L, nexeccalls)   second copy at +0xC90B10
 *   luaD_precall     +0x1C2870   (L, func, nresults)
 *   luaD_call        +0x1C2AC0   (L, func, nresults)
 *   lua_gettop       +0x1BB3A0   (L)
 *   lua_settop       +0x1BB470   (L, idx)
 */

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "log.h"
#include "lua.h"

#define LUA_PCALL_OFF       0x1BC480
#define LUA_LOADBUFFER_OFF  0x1BE4B0
#define LUA_GETTOP_OFF      0x1BB3A0
#define LUA_SETTOP_OFF      0x1BB470

#define T_VEXEC     0
#define T_VEXEC2    1
#define T_PRECALL   2
#define T_CALL      3
#define T_PCALL     4

static const unsigned long k_targets[] = {
    0x1C1ED0, /* luaV_execute */
    0xC90B10, /* luaV_execute, second copy */
    0x1C2870, /* luaD_precall */
    0x1C2AC0, /* luaD_call */
    0x1BC480, /* lua_pcall */
};
#define TARGET_COUNT (int)(sizeof(k_targets) / sizeof(k_targets[0]))

#define RUN_EVERY_MS 500
#define ARM_EVERY_MS 400

typedef int (*luaL_loadbuffer_t)(void *L, const char *buff, size_t sz, const char *name);
typedef int (*lua_pcall_t)(void *L, int nargs, int nresults, int errfunc);
typedef int (*lua_gettop_t)(void *L);
typedef void (*lua_settop_t)(void *L, int idx);

static unsigned char *g_base;
static void *volatile g_state;
static volatile LONG g_calls;
static volatile LONG g_hits[TARGET_COUNT];
static unsigned char *g_addr[TARGET_COUNT];
static unsigned char g_orig[TARGET_COUNT];
static PVOID g_veh;

static volatile LONG g_inside;
static volatile LONG g_armed[TARGET_COUNT];
static volatile LONG g_runs;
static volatile DWORD g_last_run;
static volatile DWORD g_last_arm;
static volatile DWORD g_last_hit;

/* Used when %LOCALAPPDATA%\watchdogs-state.lua is missing. */
static const char k_default_script[] =
    "local out = {}\n"
    "local function add(k, v) out[#out+1] = k .. '=' .. tostring(v) end\n"
    "local loading = 0\n"
    "local ok, l = pcall(IsLoadingScreenDisplayed)\n"
    "if ok and l and l ~= 0 then loading = 1 end\n"
    "add('loading', loading)\n"
    "local car, speed, clock, paused = 0, 0, 0, 0\n"
    "local mode, cine = '', '?'\n"
    "local id = nil\n"
    "pcall(function() id = GetLocalPlayerEntityId() end)\n"
    "add('id', id)\n"
    "if loading == 0 then\n"
    "  if id then\n"
    "    local veh = nil\n"
    "    pcall(function() veh = GetCurrentVehicleEntityId(id) end)\n"
    "    if veh and veh < 1e18 then car = 1 end\n"
    "    pcall(function() speed = GetVehicleSpeed(id) or 0 end)\n"
    "    pcall(function() paused = IsMoveableEntityPaused(id) or 0 end)\n"
    "  end\n"
    "  pcall(function() clock = GetGameTime() or 0 end)\n"
    "  pcall(function() mode = tostring(GetCurrentGameModeName()) end)\n"
    "  pcall(function() cine = tostring(IsNarrativePlayingInTheQueue()) end)\n"
    "end\n"
    "add('car', car) add('speed', speed) add('clock', clock)\n"
    "add('mode', mode) add('cine', cine) add('paused', paused)\n"
    "local iolib = rawget(_G, 'io')\n"
    "if iolib then\n"
    "  local f = iolib.open(os.getenv('LOCALAPPDATA') .. '/watchdogs-state.txt', 'w')\n"
    "  if f then f:write(table.concat(out, ' ')) f:close() end\n"
    "end\n";

static char *read_script(size_t *len)
{
    char path[MAX_PATH];
    const char *local = getenv("LOCALAPPDATA");
    if (!local)
        local = ".";
    snprintf(path, sizeof(path), "%s\\watchdogs-state.lua", local);
    FILE *f = fopen(path, "rb");
    if (!f) {
        *len = sizeof(k_default_script) - 1;
        char *copy = (char *)malloc(*len);
        if (copy)
            memcpy(copy, k_default_script, *len);
        return copy;
    }
    fseek(f, 0, SEEK_END);
    long size = ftell(f);
    fseek(f, 0, SEEK_SET);
    if (size <= 0 || size > 1 << 20) {
        fclose(f);
        *len = 0;
        return NULL;
    }
    char *buf = (char *)malloc((size_t)size);
    if (!buf) {
        fclose(f);
        return NULL;
    }
    *len = fread(buf, 1, (size_t)size, f);
    fclose(f);
    return buf;
}

static void run_state_script(void)
{
    if (InterlockedExchange(&g_inside, 1))
        return;
    void *L = g_state;
    if (!L)
        goto out;

    size_t len = 0;
    char *script = read_script(&len);
    if (!script || !len) {
        free(script);
        goto out;
    }

    lua_gettop_t gettop = (lua_gettop_t)(g_base + LUA_GETTOP_OFF);
    lua_settop_t settop = (lua_settop_t)(g_base + LUA_SETTOP_OFF);
    luaL_loadbuffer_t loadbuffer = (luaL_loadbuffer_t)(g_base + LUA_LOADBUFFER_OFF);
    lua_pcall_t pcall = (lua_pcall_t)(g_base + LUA_PCALL_OFF);

    int base_top = gettop(L);
    int rc = loadbuffer(L, script, len, "=wdstate");
    free(script);
    if (rc) {
        settop(L, base_top);
        if (InterlockedIncrement(&g_runs) <= 3)
            log_line("lua: state load rc=%d", rc);
        goto out;
    }
    rc = pcall(L, 0, 0, 0);
    if (rc) {
        settop(L, base_top);
        if (InterlockedIncrement(&g_runs) <= 3)
            log_line("lua: state run rc=%d", rc);
        goto out;
    }
    InterlockedIncrement(&g_runs);

out:
    g_inside = 0;
}

static LONG CALLBACK breakpoint_handler(EXCEPTION_POINTERS *ep)
{
    if (ep->ExceptionRecord->ExceptionCode != EXCEPTION_BREAKPOINT)
        return EXCEPTION_CONTINUE_SEARCH;

    unsigned char *at = (unsigned char *)ep->ExceptionRecord->ExceptionAddress;
    int i = -1;
    for (int k = 0; k < TARGET_COUNT; k++)
        if (g_addr[k] == at) {
            i = k;
            break;
        }
    if (i < 0)
        return EXCEPTION_CONTINUE_SEARCH;

    void *L = (void *)ep->ContextRecord->Rcx;
    if (!g_state) {
        g_state = L;
        log_line("lua: hit %d at module+%#lx, L=%p", i, k_targets[i], L);
    }
    InterlockedIncrement(&g_calls);
    InterlockedIncrement(&g_hits[i]);
    g_last_hit = GetTickCount();

    DWORD old = 0;
    if (VirtualProtect(at, 1, PAGE_EXECUTE_READWRITE, &old)) {
        *at = g_orig[i];
        VirtualProtect(at, 1, old, &old);
        FlushInstructionCache(GetCurrentProcess(), at, 1);
    }
    InterlockedExchange(&g_armed[i], 0);
    ep->ContextRecord->Rip = (DWORD64)at;

    if (k_targets[i] == 0x1C2AC0 || k_targets[i] == 0x1C2870 || k_targets[i] == 0x1BC480) {
        DWORD now = GetTickCount();
        if (now - g_last_run >= RUN_EVERY_MS) {
            g_last_run = now;
            run_state_script();
        }
    }
    return EXCEPTION_CONTINUE_EXECUTION;
}

static int arm(int i)
{
    unsigned char *at = g_addr[i];
    if (!at || *at == 0xCC)
        return 0;
    DWORD old = 0;
    if (!VirtualProtect(at, 1, PAGE_EXECUTE_READWRITE, &old))
        return 0;
    *at = 0xCC;
    VirtualProtect(at, 1, old, &old);
    FlushInstructionCache(GetCurrentProcess(), at, 1);
    InterlockedExchange(&g_armed[i], 1);
    return 1;
}

void lua_probe_init(void)
{
    HMODULE mod = NULL;
    for (int i = 0; i < 600; i++) {
        mod = GetModuleHandleA("Disrupt_b64.dll");
        if (mod)
            break;
        Sleep(100);
    }
    if (!mod) {
        log_line("lua: Disrupt_b64.dll not found");
        return;
    }
    g_base = (unsigned char *)mod;
    log_line("lua: Disrupt_b64.dll at %p", (void *)g_base);

    g_veh = AddVectoredExceptionHandler(1, breakpoint_handler);
    if (!g_veh) {
        log_line("lua: no exception handler");
        return;
    }

    int placed = 0;
    for (int k = 0; k < TARGET_COUNT; k++) {
        g_addr[k] = g_base + k_targets[k];
        g_orig[k] = *g_addr[k];
        if (arm(k))
            placed++;
        log_line("lua: breakpoint at %p (module+%#lx, was %02x)", (void *)g_addr[k],
                 k_targets[k], g_orig[k]);
    }
    log_line("lua: %d breakpoints placed", placed);
}

/* Called from the mod loop: arm luaD_call again so the state stays fresh. */
void lua_probe_tick(void)
{
    if (!g_state || g_inside)
        return;
    DWORD now = GetTickCount();
    if (now - g_last_arm < ARM_EVERY_MS)
        return;
    g_last_arm = now;
    if (!g_armed[T_CALL])
        arm(T_CALL);
    if (!g_armed[T_PRECALL])
        arm(T_PRECALL);
}

void *lua_state(void)
{
    return g_state;
}

int lua_calls(void)
{
    return (int)g_calls;
}

int lua_which(void)
{
    for (int k = 0; k < TARGET_COUNT; k++)
        if (g_hits[k])
            return k;
    return -1;
}

int lua_run(const char *script, int *err)
{
    void *L = g_state;
    if (err)
        *err = -1;
    if (!L)
        return 0;
    luaL_loadbuffer_t loadbuffer = (luaL_loadbuffer_t)(g_base + LUA_LOADBUFFER_OFF);
    lua_pcall_t pcall = (lua_pcall_t)(g_base + LUA_PCALL_OFF);
    int rc = loadbuffer(L, script, strlen(script), "=watchdogs-mod");
    if (rc) {
        if (err)
            *err = rc;
        return 0;
    }
    rc = pcall(L, 0, 0, 0);
    if (rc) {
        if (err)
            *err = rc;
        return 0;
    }
    if (err)
        *err = 0;
    return 1;
}
