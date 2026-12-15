/*
 * Watch Dogs (2014) - in-game DSX mod.
 *
 * Loaded as dinput8.dll: Disrupt_b64.dll imports DirectInput8Create from it, so
 * the game loads this file from its own folder.  The mod forwards that export to
 * the real system DLL and then runs from inside the game: it reads the
 * controller, decides the effects and sends them to DSX.
 *
 * Keys: F10 = car / on foot (the game state is not read yet),
 *       F5  = write one state line to the log.
 * The mod arms itself once the game window is up.
 */

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <dinput.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "config.h"
#include "dsx.h"
#include "effects.h"
#include "log.h"
#include "lua.h"
#include "pad.h"

/* Posted to the game window so the Lua call runs on the game's own thread. */
#define WM_RUN_LUA (WM_APP + 1)
#define WM_RUN_STATE (WM_APP + 2)

/* The state script asks the game what it is doing and writes the answer to
 * %LOCALAPPDATA%\watchdogs-state.txt.  GetCurrentVehicleEntityId returns the
 * invalid id (2^64-1) when the player is on foot. */
static char g_state_script[2048];
static volatile LONG g_state_busy;
static int g_state_ok;

/* 1 when the named file exists in %LOCALAPPDATA%: used as a test switch. */
static int flag_file(const char *name)
{
    char path[MAX_PATH];
    const char *base = getenv("LOCALAPPDATA");
    snprintf(path, sizeof(path), "%s\\%s", base ? base : ".", name);
    FILE *f = fopen(path, "rb");
    if (!f)
        return 0;
    fclose(f);
    return 1;
}

/* --- DirectInput forwarding -------------------------------------------- */

typedef HRESULT(WINAPI *DirectInput8Create_t)(HINSTANCE, DWORD, REFIID, LPVOID *, LPUNKNOWN);
static DirectInput8Create_t g_real_dinput8create = NULL;

__declspec(dllexport) HRESULT WINAPI DirectInput8Create(HINSTANCE instance, DWORD version,
                                                        REFIID riid, LPVOID *out,
                                                        LPUNKNOWN outer)
{
    if (!g_real_dinput8create) {
        HMODULE mod = LoadLibraryA("C:\\Windows\\System32\\dinput8.dll");
        if (mod)
            g_real_dinput8create = (DirectInput8Create_t)GetProcAddress(mod, "DirectInput8Create");
    }
    if (!g_real_dinput8create)
        return E_FAIL;
    return g_real_dinput8create(instance, version, riid, out, outer);
}

/* --- main loop ---------------------------------------------------------- */

static volatile LONG g_running = 1;
static int g_dsx_ok = 0;

/* When the pad last gave a new order.  A phone call and a cinematic can look
 * the same from outside; the pad is the way to tell them apart later, when the
 * game state is read. */
static volatile LONG g_input_at = 0;
#define INPUT_QUIET_MS 2500

static int pad_changed(const PadState *a, const PadState *b)
{
    if (a->buttons != b->buttons)
        return 1;
    if (abs(a->l2 - b->l2) > 2 || abs(a->r2 - b->r2) > 2)
        return 1;
    if (abs(a->lx - b->lx) > 3 || abs(a->ly - b->ly) > 3)
        return 1;
    if (abs(a->rx - b->rx) > 3 || abs(a->ry - b->ry) > 3)
        return 1;
    return 0;
}

/* The game has its own window; the mod borrows its message thread only to see
 * whether the window is active.  Nothing of the game is called from here. */
static HWND g_wnd = NULL;
static WNDPROC g_old_proc = NULL;
static volatile LONG g_focused = 1;

static BOOL CALLBACK find_window_cb(HWND hwnd, LPARAM param)
{
    DWORD pid = 0;
    GetWindowThreadProcessId(hwnd, &pid);
    if (pid != GetCurrentProcessId() || !IsWindowVisible(hwnd))
        return TRUE;
    *(HWND *)param = hwnd;
    return FALSE;
}

static HWND find_game_window(void)
{
    HWND found = NULL;
    EnumWindows(find_window_cb, (LPARAM)&found);
    return found;
}

/* A probe script, left here for the window thread to run. */
static char g_script[8192];
static volatile LONG g_script_ready;

static LRESULT CALLBACK game_wndproc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp)
{
    if (msg == WM_ACTIVATEAPP) {
        g_focused = wp ? 1 : 0;
        log_line("game focus: %s", wp ? "on" : "off");
    }
    if (msg == WM_RUN_STATE) {
        int err = -2;
        lua_run(g_state_script, &err);
        InterlockedExchange(&g_state_busy, 0);
        if (err)
            log_line("lua: state script err=%d", err);
    }
    if (msg == WM_RUN_LUA) {
        int err = -2;
        int ok = lua_run(g_script, &err);
        InterlockedExchange(&g_script_ready, 0);
        log_line("lua: run %s (err=%d) state=%p calls=%d which=%d", ok ? "ok" : "failed", err,
                 lua_state(), lua_calls(), lua_which());
    }
    if (g_old_proc)
        return CallWindowProcA(g_old_proc, hwnd, msg, wp, lp);
    return DefWindowProcA(hwnd, msg, wp, lp);
}

static int hook_window(void)
{
    for (int i = 0; i < 50; i++) {
        HWND w = find_game_window();
        if (w) {
            char cls[128] = "";
            char title[128] = "";
            GetClassNameA(w, cls, sizeof(cls));
            GetWindowTextA(w, title, sizeof(title));
            WNDPROC old = (WNDPROC)SetWindowLongPtrA(w, GWLP_WNDPROC, (LONG_PTR)game_wndproc);
            g_wnd = w;
            g_old_proc = old;
            log_line("window hooked: class=%s title=\"%s\" old=%p", cls, title, (void *)old);
            return old ? 1 : 0;
        }
        Sleep(200);
    }
    log_line("game window not found");
    return 0;
}

static int key_down(int vk)
{
    return (GetAsyncKeyState(vk) & 0x8000) != 0;
}

static void probe_lua(void);

static DWORD WINAPI lua_thread_main(LPVOID unused)
{
    (void)unused;
    lua_probe_init();
    for (;;) {
        Sleep(200);
        lua_probe_tick();
    }
    return 0;
}

/* What the probe asks the game, written to %LOCALAPPDATA%\watchdogs-lua.txt.
 * It only looks at the environment: nothing of the game is called yet. */
static const char *k_probe_script =
    "local path = '%s'\n"
    "local out = {}\n"
    "local function add(s) out[#out + 1] = s end\n"
    "add('_VERSION= ' .. tostring(_VERSION))\n"
    "local names = {'GetLocalPlayerEntityId', 'IsEntityInVehicle',"
    " 'GetCurrentVehicleEntityId', 'GetVehicleSpeed', 'IsMoveableEntityMoving',"
    " 'IsLoadingScreenDisplayed', 'GetCurrentGameModeName', 'GetGameTime',"
    " 'IsPlayerInCombat', 'IsPlayerAiming'}\n"
    "for _, n in ipairs(names) do\n"
    "  local v = rawget(_G, n)\n"
    "  add(n .. ' = ' .. type(v))\n"
    "end\n"
    "local n = 0\n"
    "for k, v in pairs(_G) do\n"
    "  if type(v) == 'function' then n = n + 1 end\n"
    "end\n"
    "add('global functions = ' .. n)\n"
    "local f = io.open(path, 'w')\n"
    "if f then f:write(table.concat(out, '\\n')) f:close() end\n";

/* Called from the mod loop: hand the script to the window thread. */
static void probe_lua(void)
{
    const char *local = getenv("LOCALAPPDATA");
    char path[MAX_PATH];
    snprintf(path, sizeof(path), "%s/watchdogs-lua.txt", local ? local : ".");
    for (char *p = path; *p; p++)
        if (*p == '\\')
            *p = '/';
    /* A file in %LOCALAPPDATA% replaces the built-in script, so it can be
     * changed without a rebuild. */
    char file[MAX_PATH];
    snprintf(file, sizeof(file), "%s/watchdogs-lua-probe.lua", local ? local : ".");
    FILE *in = fopen(file, "rb");
    if (in) {
        size_t got = fread(g_script, 1, sizeof(g_script) - 1, in);
        fclose(in);
        g_script[got] = 0;
        log_line("lua: script from %s (%d bytes)", file, (int)got);
    } else {
        snprintf(g_script, sizeof(g_script), k_probe_script, path);
    }
    InterlockedExchange(&g_script_ready, 1);
    if (g_wnd)
        PostMessageA(g_wnd, WM_RUN_LUA, 0, 0);
    else
        log_line("lua: no window for the probe");
}

static void build_state_script(void)
{
    const char *local = getenv("LOCALAPPDATA");
    char path[MAX_PATH];
    snprintf(path, sizeof(path), "%s\\watchdogs-state.txt", local ? local : ".");
    for (char *p = path; *p; p++)
        if (*p == '\\')
            *p = '/';
    snprintf(g_state_script, sizeof(g_state_script),
        "local out = {}\n"
        "local function add(k, v) out[#out+1] = k .. '=' .. tostring(v) end\n"
        "local id = nil\n"
        "pcall(function() id = GetLocalPlayerEntityId() end)\n"
        "local car, speed = 0, 0\n"
        "if id then\n"
        "  local veh = nil\n"
        "  pcall(function() veh = GetCurrentVehicleEntityId(id) end)\n"
        "  if veh and veh < 1e18 then car = 1 end\n"
        "  pcall(function() speed = GetVehicleSpeed(id) or 0 end)\n"
        "end\n"
        "local loading = 0\n"
        "pcall(function() local l = IsLoadingScreenDisplayed() if l and l ~= 0 then loading = 1 end end)\n"
        "local clock = 0\n"
        "pcall(function() clock = GetGameTime() or 0 end)\n"
        "local mode = ''\n"
        "pcall(function() mode = tostring(GetCurrentGameModeName()) end)\n"
        "local cine = '?'\n"
        "pcall(function() cine = tostring(IsNarrativePlayingInTheQueue()) end)\n"
        "local paused = 0\n"
        "if id then pcall(function() paused = IsMoveableEntityPaused(id) or 0 end) end\n"
        "add('car', car) add('loading', loading) add('speed', speed) add('clock', clock)\n"
        "add('mode', mode) add('cine', cine) add('paused', paused)\n"
        "local iolib = rawget(_G, 'io')\n"
        "if iolib then\n"
        "  local f = iolib.open('%s', 'w')\n"
        "  if f then f:write(table.concat(out, ' ')) f:close() end\n"
        "end\n",
        path);
}

/* Age of a file in milliseconds, 0xFFFFFFFF when it is missing. */
static DWORD file_age_ms(const char *path)
{
    WIN32_FILE_ATTRIBUTE_DATA d;
    if (!GetFileAttributesExA(path, GetFileExInfoStandard, &d))
        return 0xFFFFFFFF;
    ULARGE_INTEGER t, n;
    t.LowPart = d.ftLastWriteTime.dwLowDateTime;
    t.HighPart = d.ftLastWriteTime.dwHighDateTime;
    FILETIME nowft;
    GetSystemTimeAsFileTime(&nowft);
    n.LowPart = nowft.dwLowDateTime;
    n.HighPart = nowft.dwHighDateTime;
    if (n.QuadPart <= t.QuadPart)
        return 0;
    return (DWORD)((n.QuadPart - t.QuadPart) / 10000);
}

/* What the state script wrote.  car and loading are always there; the rest
 * came later and may be missing in an old file. */
typedef struct {
    int car, loading, paused, cine;   /* cine: -1 unknown, 0 no, 1 yes */
    double speed, clock;
    char mode[64];
} GameState;

/* Reads the answer of the state script.  Returns 0 when the file is missing.
 * The age tells whether the engine is still running Lua: in a menu or a pause
 * the engine stops calling it, so the file stops changing. */
static int read_state_file(GameState *st, DWORD *age)
{
    const char *local = getenv("LOCALAPPDATA");
    char path[MAX_PATH];
    snprintf(path, sizeof(path), "%s\\watchdogs-state.txt", local ? local : ".");
    FILE *f = fopen(path, "rb");
    if (!f)
        return 0;
    char buf[512] = {0};
    size_t got = fread(buf, 1, sizeof(buf) - 1, f);
    fclose(f);
    if (!got)
        return 0;
    memset(st, 0, sizeof(*st));
    st->car = -1;
    st->cine = -1;
    char *tok = strtok(buf, " \r\n");
    while (tok) {
        char *eq = strchr(tok, '=');
        if (eq) {
            *eq = 0;
            const char *v = eq + 1;
            if (strcmp(tok, "car") == 0)
                st->car = atoi(v);
            else if (strcmp(tok, "loading") == 0)
                st->loading = atoi(v);
            else if (strcmp(tok, "paused") == 0)
                st->paused = atoi(v);
            else if (strcmp(tok, "speed") == 0)
                st->speed = atof(v);
            else if (strcmp(tok, "clock") == 0)
                st->clock = atof(v);
            else if (strcmp(tok, "cine") == 0)
                st->cine = (v[0] == '?') ? -1 : atoi(v);
            else if (strcmp(tok, "mode") == 0) {
                strncpy(st->mode, v, sizeof(st->mode) - 1);
                st->mode[sizeof(st->mode) - 1] = 0;
            }
        }
        tok = strtok(NULL, " \r\n");
    }
    if (st->car < 0)
        return 0;
    if (age)
        *age = file_age_ms(path);
    return 1;
}

static DWORD WINAPI mod_thread(LPVOID unused)
{
    (void)unused;
    config_load();
    log_open();
    log_line("mod loaded, process %lu", GetCurrentProcessId());
    build_state_script();

    /* Test switch: a file in %LOCALAPPDATA% turns off the DSX side, so the
     * game can be watched with only the pad loop running. */
    int no_dsx = flag_file("watchdogs-nodsx");
    if (no_dsx)
        log_line("test: DSX and pad are off");

    if (!no_dsx) {
        if (!dsx_init(0))
            log_line("DSX init failed");
        else {
            log_line("DSX socket ready");
            g_dsx_ok = dsx_ping();
            log_line("DSX ping: %d", g_dsx_ok);
        }
        pad_start();
    }
    effects_init();
    effects_set_vehicle(0);

    hook_window();

    /* The Lua bridge is the game state: it reads vehicle, loading and menu
     * from the engine once a second. */
    {
        HANDLE lua_thread = CreateThread(NULL, 0, lua_thread_main, NULL, 0, NULL);
        if (lua_thread)
            CloseHandle(lua_thread);
    }

    /* Test helper: %LOCALAPPDATA%\watchdogs-autostart makes the mod press
     * Return until Lua answers.  Windows blocks keys from a lower privilege
     * process, so this is the only way to leave the splash while testing. */
    int autostart = flag_file("watchdogs-autostart");
    DWORD started = GetTickCount();
    DWORD last_focus = 0;
    int auto_tries = 0;

    static int f5_held = 0, f10_held = 0, f6_held = 0;
    DWORD last_state_post = 0, last_state_read = 0;
    DWORD state_age = 0xFFFFFFFF;
    int state_loading = 0, state_menu = 0, state_paused = 0, state_cine = -1;
    double prev_clock = 0;
    static DWORD last_win_check = 0;
    while (g_running) {
        DWORD now = GetTickCount();
        if (!no_dsx)
            dsx_touch();

        if (now - last_state_read > 250) {
            last_state_read = now;
            GameState st;
            DWORD age = 0xFFFFFFFF;
            if (read_state_file(&st, &age)) {
                if (!g_state_ok) {
                    g_state_ok = 1;
                    log_line("lua: state file found");
                }
                state_age = age;
                state_loading = st.loading;
                state_menu = strstr(st.mode, "MainMenu") != NULL;
                state_cine = st.cine;
                if (st.clock > 0) {
                    state_paused = (prev_clock != 0 && st.clock == prev_clock);
                    prev_clock = st.clock;
                }
                effects_set_vehicle(st.car);
                effects_set_car_moving((st.speed > 0.5 || st.speed < -0.5) ? 1 : 0);
            }
        }

        int f5 = key_down(VK_F5);
        int f6 = key_down(VK_F6);
        int f10 = key_down(VK_F10);
        if (f5 && !f5_held)
            log_line("state: vehicle=%d focused=%d lua=%p calls=%d which=%d", effects_vehicle(),
                     g_focused ? 1 : 0, lua_state(), lua_calls(), lua_which());
        if (f10 && !f10_held) {
            effects_toggle_vehicle();
            log_line("manual toggle: %s", effects_vehicle() ? "car" : "on foot");
        }
        if (f6 && !f6_held && !g_script_ready)
            probe_lua();
        f5_held = f5;
        f10_held = f10;
        f6_held = f6;

        /* The game pauses when its window is not active, and a lower privilege
         * process cannot give it focus.  From inside the game it can. */
        if (autostart && g_wnd && GetForegroundWindow() != g_wnd && now - last_focus > 2000) {
            last_focus = now;
            SwitchToThisWindow(g_wnd, TRUE);
            SetForegroundWindow(g_wnd);
            /* A click from inside the game is allowed where one from a lower
             * privilege process is not, and it wakes the game up. */
            RECT r;
            if (GetWindowRect(g_wnd, &r)) {
                SetCursorPos((r.left + r.right) / 2, (r.top + r.bottom) / 2);
                mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0);
                Sleep(40);
                mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0);
            }
        }

        if (autostart && !lua_state() && now - started > 8000 && auto_tries < 20) {
            auto_tries++;
            keybd_event(VK_RETURN, 0x1C, 0, 0);
            Sleep(60);
            keybd_event(VK_RETURN, 0x1C, KEYEVENTF_KEYUP, 0);
            log_line("autostart: pressed Return (%d)", auto_tries);
            started = now;
        }

        /* The window can be recreated by a level load: look again now and then. */
        if (now - last_win_check > 1000) {
            last_win_check = now;
            if (!g_wnd || !IsWindow(g_wnd)) {
                g_wnd = NULL;
                g_old_proc = NULL;
                hook_window();
                g_focused = (g_wnd != NULL);
            }
        }

        /* The same gate as the Legion mod: playing only in the game world,
         * not in a menu, not loading, not paused (the world clock stops), not
         * in a cinematic unless the pad is in use (a phone call plays like a
         * cinematic but the player still drives). */
        DWORD quiet = g_input_at ? now - (DWORD)g_input_at : 0xFFFFFFFF;
        int have_state = state_age < 3000;
        int live = g_focused && g_wnd != NULL;
        if (have_state)
            live = live && !state_loading && !state_menu && !state_paused &&
                   (state_cine != 1 || quiet <= INPUT_QUIET_MS);
        static int last_live = -1;
        if (live != last_live) {
            last_live = live;
            log_line("gate: live=%d menu=%d loading=%d paused=%d cine=%d quiet=%lu",
                     live, state_menu, state_loading, state_paused, state_cine,
                     (unsigned long)quiet);
        }
        effects_set_live(live);

        if (!no_dsx) {
            PadState state;
            pad_snapshot(&state);
            static PadState prev_state;
            static int have_prev = 0;
            if (!have_prev || pad_changed(&state, &prev_state))
                g_input_at = (LONG)now;
            have_prev = 1;
            prev_state = state;
            effects_update(&state, now);
        }

        static DWORD last_scan = 0;
        if (!no_dsx && now - last_scan > 3000) {
            last_scan = now;
            pad_scan();
        }
        static DWORD last_ping = 0;
        if (!no_dsx && !g_dsx_ok && now - last_ping > 5000) {
            last_ping = now;
            g_dsx_ok = dsx_ping() > 0;
            log_line("DSX ping retry: %d", g_dsx_ok);
        }
        Sleep(20);
    }

    effects_clear();
    pad_stop();
    dsx_shutdown();
    return 0;
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved)
{
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(instance);
        HANDLE thread = CreateThread(NULL, 0, mod_thread, NULL, 0, NULL);
        if (thread)
            CloseHandle(thread);
    }
    return TRUE;
}
