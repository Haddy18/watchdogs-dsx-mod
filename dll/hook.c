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
#include "pad.h"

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

static LRESULT CALLBACK game_wndproc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp)
{
    if (msg == WM_ACTIVATEAPP) {
        g_focused = wp ? 1 : 0;
        log_line("game focus: %s", wp ? "on" : "off");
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

static DWORD WINAPI mod_thread(LPVOID unused)
{
    (void)unused;
    config_load();
    log_open();
    log_line("mod loaded, process %lu", GetCurrentProcessId());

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

    static int f5_held = 0, f10_held = 0;
    static DWORD last_win_check = 0;
    while (g_running) {
        DWORD now = GetTickCount();
        if (!no_dsx)
            dsx_touch();

        int f5 = key_down(VK_F5);
        int f10 = key_down(VK_F10);
        if (f5 && !f5_held)
            log_line("state: vehicle=%d focused=%d", effects_vehicle(), g_focused ? 1 : 0);
        if (f10 && !f10_held) {
            effects_toggle_vehicle();
            log_line("manual toggle: %s", effects_vehicle() ? "car" : "on foot");
        }
        f5_held = f5;
        f10_held = f10;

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

        /* Menu, loading, pause or a cinematic: the mod cannot see those yet, so
         * the only gate is the foreground window.  The effects then pause when
         * the game is not the active window. */
        effects_set_live(g_focused && g_wnd != NULL);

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
