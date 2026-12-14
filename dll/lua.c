/*
 * Bridge into the game's Lua.
 *
 * Disrupt_b64.dll is packed with VMProtect, which re-encodes instructions on
 * every start, so no byte pattern for a whole function survives a restart.  A
 * single byte does.  The probe writes 0xCC over the first byte of every Lua
 * entry point it knows and catches the breakpoint with a vectored handler: the
 * first argument (rcx) is the lua_State.  The handler puts the byte back, so
 * the game runs untouched after the first hit.
 *
 * VMProtect also keeps more than one copy of some functions, so the probe
 * watches every entry it has found and stops at the first one that fires.
 *
 * Offsets (module base + value), read from the game's own code:
 *   lua_pcall        +0x1BC480   (L, nargs, nresults, errfunc)
 *   luaL_loadbuffer  +0x1BE4B0   (L, buff, size, name)
 *   luaV_execute     +0x1C1ED0   (L, nexeccalls)   second copy at +0xC90B10
 *   luaD_precall     +0x1C2870   (L, func, nresults)
 *   luaD_call        +0x1C2AC0   (L, func, nresults)
 */

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdio.h>
#include <string.h>

#include "log.h"
#include "lua.h"

#define LUA_PCALL_OFF       0x1BC480
#define LUA_LOADBUFFER_OFF  0x1BE4B0

static const unsigned long k_targets[] = {
    0x1C1ED0, /* luaV_execute */
    0xC90B10, /* luaV_execute, second copy */
    0x1C2870, /* luaD_precall */
    0x1C2AC0, /* luaD_call */
    0x1BC480, /* lua_pcall */
};
#define TARGET_COUNT (int)(sizeof(k_targets) / sizeof(k_targets[0]))

typedef int (*luaL_loadbuffer_t)(void *L, const char *buff, size_t sz, const char *name);
typedef int (*lua_pcall_t)(void *L, int nargs, int nresults, int errfunc);

static unsigned char *g_base;
static void *volatile g_state;
static volatile LONG g_calls;
static volatile LONG g_hits[TARGET_COUNT];
static unsigned char *g_addr[TARGET_COUNT];
static unsigned char g_orig[TARGET_COUNT];
static PVOID g_veh;

static void *g_pcall_fn;
static void *g_loadbuffer_fn;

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

    g_state = (void *)ep->ContextRecord->Rcx;
    InterlockedIncrement(&g_calls);
    InterlockedIncrement(&g_hits[i]);

    DWORD old = 0;
    if (VirtualProtect(at, 1, PAGE_EXECUTE_READWRITE, &old)) {
        *at = g_orig[i];
        VirtualProtect(at, 1, old, &old);
        FlushInstructionCache(GetCurrentProcess(), at, 1);
    }
    ep->ContextRecord->Rip = (DWORD64)at;
    return EXCEPTION_CONTINUE_EXECUTION;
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
    g_pcall_fn = g_base + LUA_PCALL_OFF;
    g_loadbuffer_fn = g_base + LUA_LOADBUFFER_OFF;

    g_veh = AddVectoredExceptionHandler(1, breakpoint_handler);
    if (!g_veh) {
        log_line("lua: no exception handler");
        return;
    }

    int placed = 0;
    for (int k = 0; k < TARGET_COUNT; k++) {
        unsigned char *at = g_base + k_targets[k];
        g_addr[k] = at;
        g_orig[k] = *at;
        if (g_orig[k] == 0xCC)
            continue;
        DWORD old = 0;
        if (!VirtualProtect(at, 1, PAGE_EXECUTE_READWRITE, &old)) {
            log_line("lua: VirtualProtect failed at %p (%lu)", (void *)at, GetLastError());
            continue;
        }
        *at = 0xCC;
        VirtualProtect(at, 1, old, &old);
        FlushInstructionCache(GetCurrentProcess(), at, 1);
        placed++;
        log_line("lua: breakpoint at %p (module+%#lx, was %02x)", (void *)at, k_targets[k],
                 g_orig[k]);
    }
    log_line("lua: %d breakpoints placed", placed);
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
    luaL_loadbuffer_t loadbuffer = (luaL_loadbuffer_t)g_loadbuffer_fn;
    lua_pcall_t pcall = (lua_pcall_t)g_pcall_fn;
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
