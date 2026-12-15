/*
 * Read the local player's weapon state from the game's weapon component
 * (CWeaponMechanicComponent) and report every shot to the effects.
 *
 * Disrupt_b64.dll keeps a registration descriptor at RVA 0x3B99D30.
 *   descriptor + 0x18 -> component manager
 *   manager + 0x30    -> array of weapon pointers (PlayerWeapon)
 *   manager + 0x38    -> number of weapons in that array
 * Each weapon (PlayerWeapon_unk0):
 *   +0x00 vtable, +0x40 recoil counter, +0x49 shooting flag,
 *   +0x98 clip ammo, +0x490 pointer to clip info (+0x38 max clip).
 * Offsets match the community data for Watch Dogs 1 and were confirmed in
 * game: the clip goes down by one per bullet and the recoil counter follows.
 */

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "effects.h"
#include "log.h"
#include "weapon.h"

#define WDL_DESCRIPTOR_RVA 0x3B99D30UL
#define MAX_SLOTS 8
#define LOG_EVERY_MS 500

typedef struct {
    DWORD_PTR ptr;
    int have;
    int clip, recoil, shoot, ammo_bool, ammo_valid;
    int max_clip;
    DWORD_PTR vt, unk1;
    unsigned char sig[24];
    int have_sig;
} WSlot;

static int g_started = 0;
static DWORD last_log = 0;
static DWORD_PTR g_base = 0;
static DWORD_PTR g_comp = 0;
static DWORD_PTR g_pw = 0;
static int g_count = -1;
static WSlot g_slots[MAX_SLOTS];
static DWORD g_last_shot_tick = 0;

static int safe_read(const void *addr, void *out, size_t size)
{
    if (!addr || !out || !size)
        return 0;
    MEMORY_BASIC_INFORMATION mbi;
    if (!VirtualQuery(addr, &mbi, sizeof(mbi)))
        return 0;
    if (mbi.State != MEM_COMMIT)
        return 0;
    DWORD prot = mbi.Protect & 0xFF;
    if (prot == PAGE_NOACCESS || (mbi.Protect & PAGE_GUARD))
        return 0;
    const unsigned char *start = (const unsigned char *)addr;
    const unsigned char *end = (const unsigned char *)mbi.BaseAddress + mbi.RegionSize;
    if (start + size > end)
        return 0;
    memcpy(out, addr, size);
    return 1;
}

static int ptr_ok(DWORD_PTR p)
{
    if (p < 0x10000 || p > 0x00007FFFFFFFFFFFULL)
        return 0;
    MEMORY_BASIC_INFORMATION mbi;
    if (!VirtualQuery((void *)p, &mbi, sizeof(mbi)) || mbi.State != MEM_COMMIT)
        return 0;
    return 1;
}

static void dump_bytes(const char *name, const void *addr, size_t size)
{
    unsigned char buf[0x600];
    if (size > sizeof(buf))
        size = sizeof(buf);
    if (!safe_read(addr, buf, size))
        return;
    const char *local = getenv("LOCALAPPDATA");
    char path[MAX_PATH];
    snprintf(path, sizeof(path), "%s\\%s", local ? local : ".", name);
    FILE *f = fopen(path, "wb");
    if (!f)
        return;
    fwrite(buf, 1, size, f);
    fclose(f);
}

void weapon_poll(DWORD now)
{
    HMODULE mod = GetModuleHandleA("Disrupt_b64.dll");
    if (!mod)
        return;
    unsigned char *base = (unsigned char *)mod;

    unsigned long long comp = 0;
    if (!safe_read(base + WDL_DESCRIPTOR_RVA + 0x18, &comp, sizeof(comp)))
        return;
    DWORD_PTR c = (DWORD_PTR)comp;
    if (!ptr_ok(c)) {
        if (g_comp) {
            g_comp = 0;
            g_pw = 0;
            g_count = -1;
            memset(g_slots, 0, sizeof(g_slots));
            log_line("weapon: component gone");
        }
        return;
    }
    if (c != g_comp) {
        if (!g_started) {
            g_started = 1;
            log_line("weapon: probe base=%p component=%p", (void *)base, (void *)c);
        }
        g_comp = c;
        g_base = (DWORD_PTR)base;
        g_pw = 0;
        g_count = -1;
        memset(g_slots, 0, sizeof(g_slots));
        dump_bytes("watchdogs-wcomp.bin", (void *)c, 0x200);
    }

    unsigned char meta[0x40];
    if (!safe_read((void *)(c + 0x30), meta, sizeof(meta)))
        return;
    DWORD_PTR pw = 0;
    int count = 0;
    memcpy(&pw, meta, sizeof(pw));       /* manager + 0x30 */
    memcpy(&count, meta + 8, sizeof(count)); /* manager + 0x38 */
    if (pw != g_pw || count != g_count) {
        g_pw = pw;
        g_count = count;
        memset(g_slots, 0, sizeof(g_slots));
        log_line("weapon: t=%lu count=%d weapons=%p", (unsigned long)now, count,
                 (void *)pw);
        if (ptr_ok(pw)) {
            dump_bytes("watchdogs-wpw.bin", (void *)pw, 0x100);
            if (count == 1) {
                /* show the array in the log too: cat 0, index 0 */
            }
        }
    }
    if (!ptr_ok(pw) || count <= 0 || count > MAX_SLOTS)
        return;

    DWORD_PTR arr[MAX_SLOTS] = {0};
    if (!safe_read((void *)pw, arr, sizeof(arr)))
        return;

    int log_now = (now - last_log >= LOG_EVERY_MS);
    if (log_now)
        last_log = now;

    for (int i = 0; i < count; i++) {
        DWORD_PTR w = arr[i];
        if (!ptr_ok(w))
            continue;
        unsigned char wd[0x4A0];
        if (!safe_read((void *)w, wd, sizeof(wd)))
            continue;
        WSlot *s = &g_slots[i];
        int recoil = 0, clip = 0;
        DWORD_PTR vt = 0, unk1 = 0;
        memcpy(&vt, wd, sizeof(vt));
        memcpy(&recoil, wd + 0x40, 4);
        int shoot = wd[0x49];
        memcpy(&clip, wd + 0x98, 4);
        int ammo_bool = wd[0x9c];
        int ammo_valid = wd[0x9d];
        memcpy(&unk1, wd + 0x490, sizeof(unk1));
        int max_clip = -1;
        if (ptr_ok(unk1)) {
            unsigned char md[4];
            if (safe_read((void *)(unk1 + 0x38), md, 4))
                memcpy(&max_clip, md, 4);
        }
        unsigned long long vt_rva = 0;
        if (g_base && vt > g_base && vt < g_base + 0x4000000ULL)
            vt_rva = (unsigned long long)(vt - g_base);

        if (s->ptr != w) {
            /* New weapon in this slot: forget the old ammo, no shot. */
            if (s->ptr != 0 || !s->have)
                log_line("weapon: t=%lu slot=%d p=%p vt=+0x%llx max=%d clip=%d",
                         (unsigned long)now, i, (void *)w, vt_rva, max_clip, clip);
            if (s->ptr != 0) {
                char name[64];
                snprintf(name, sizeof(name), "watchdogs-w%d.bin", i);
                dump_bytes(name, (void *)w, sizeof(wd));
            }
            memset(s, 0, sizeof(*s));
            s->ptr = w;
            s->have = 1;
            s->clip = clip;
            s->max_clip = max_clip;
            s->recoil = recoil;
            s->shoot = shoot;
            s->vt = vt;
            s->unk1 = unk1;
        } else if (s->have) {
            /* Shot detection: the clip going down by d means d bullets fired. */
            if (clip < s->clip && s->clip > 0 && clip >= 0 && clip <= s->clip) {
                int shots = s->clip - clip;
                DWORD gap = g_last_shot_tick ? now - g_last_shot_tick : 0;
                if (!g_last_shot_tick || gap > 2000)
                    gap = 0; /* first shot of a burst */
                for (int k = 0; k < shots; k++) {
                    effects_shot_fired();
                    effects_set_shot_gap(gap > 0 ? (int)gap : -1);
                }
                g_last_shot_tick = now;
                log_line("fire: shot slot=%d vt=+0x%llx clip=%d/%d gap=%lu shots=%d",
                         i, vt_rva, clip, max_clip, (unsigned long)gap, shots);
            }
            s->clip = clip;
            s->max_clip = max_clip;
            s->recoil = recoil;
            s->shoot = shoot;
        }

        unsigned char sig[24];
        memset(sig, 0, sizeof(sig));
        memcpy(sig + 0, &recoil, 4);
        memcpy(sig + 4, &clip, 4);
        memcpy(sig + 8, &max_clip, 4);
        memcpy(sig + 12, &unk1, sizeof(unk1));
        sig[20] = (unsigned char)shoot;
        sig[21] = (unsigned char)ammo_bool;
        sig[22] = (unsigned char)ammo_valid;
        if (log_now && (!s->have_sig || memcmp(s->sig, sig, sizeof(sig)) != 0)) {
            memcpy(s->sig, sig, sizeof(sig));
            s->have_sig = 1;
            log_line("weapon: t=%lu slot=%d p=%p vt=+0x%llx shoot=%d clip=%d max=%d ammo=%d/%d recoil=%d",
                     (unsigned long)now, i, (void *)w, vt_rva, shoot, clip, max_clip,
                     ammo_bool, ammo_valid, recoil);
        }
    }
}
