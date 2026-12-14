"""Find the game's lua_State by walking real Lua structures in memory.

Chain:
  luaB_assert address -> a Node value in the _G table
  node              -> Table (T->node at T+0x20)
  Table             -> global_State (l_gt at G+0xa0)
  global_State      -> lua_State (L->l_G at L+0x20)
  lua_State         -> a static pointer in the module

Usage: python find_chain.py <pid> <module base>
"""
import ctypes
import struct
import sys

import numpy as np

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
MEM_COMMIT = 0x1000

LUA_TFUNCTION = 6
LUA_TSTRING = 4


class MEMINFO(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_void_p), ("AllocationBase", ctypes.c_void_p),
                ("AllocationProtect", ctypes.c_ulong), ("RegionSize", ctypes.c_size_t),
                ("State", ctypes.c_ulong), ("Protect", ctypes.c_ulong),
                ("Type", ctypes.c_ulong)]


def read(h, addr, size):
    buf = ctypes.create_string_buffer(size)
    got = ctypes.c_size_t(0)
    if not k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, size, ctypes.byref(got)):
        return None
    return buf.raw[:got.value]


def regions(h):
    addr, info = 0, MEMINFO()
    out = []
    while k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(info), ctypes.sizeof(info)):
        base, size = info.BaseAddress or 0, info.RegionSize
        if info.State == MEM_COMMIT and size >= 0x1000:
            out.append((base, size))
        addr = base + size
        if addr > 0x7fffffffffff:
            break
    return out


def scan_value(h, target, limit=200000):
    """Return every address that holds the qword `target`."""
    hits = []
    for base, size in regions(h):
        pos = 0
        while pos < size:
            chunk = min(size - pos, 1 << 22)
            data = read(h, base + pos, chunk)
            if data:
                n = len(data) // 8
                arr = np.frombuffer(data[:n * 8], dtype=np.uint64)
                for f in np.nonzero(arr == np.uint64(target))[0]:
                    hits.append(base + pos + int(f) * 8)
                    if len(hits) > limit:
                        return hits
            pos += chunk
    return hits


def cstr(h, addr, n=32):
    b = read(h, addr, n)
    return b.split(b"\x00")[0] if b else None


def main():
    pid, mod = int(sys.argv[1]), int(sys.argv[2], 0)
    h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not h:
        raise SystemExit("OpenProcess failed")

    # Read the function address straight from the base library table.
    table = mod + 0x2E61180
    row = read(h, table, 16)
    fn = struct.unpack_from("<Q", row, 8)[0]
    print("luaB_assert = %#x (table at %#x)" % (fn, table))

    hits = scan_value(h, fn)
    print("%d pointers to luaB_assert" % len(hits))

    nodes = []
    for a in hits:
        key = read(h, a + 16, 16)
        if not key or len(key) < 16:
            continue
        tv, tt = struct.unpack_from("<QQ", key, 0)
        if tt != LUA_TSTRING:
            continue
        s = cstr(h, tv + 0x20, 16)
        if s == b"assert":
            nodes.append(a)
    print("%d nodes with the key \"assert\"" % len(nodes))

    for n in nodes:
        print("  node at %#x" % n)

    # A node address is Table->node + i*40.
    tables = []
    for n in nodes:
        cands = scan_value(h, n, 20000)
        for c in cands:
            addr = c - 0x20
            tail = read(h, addr + 0x20, 24)  # node, lastfree, gclist
            if not tail:
                continue
            node_p = struct.unpack_from("<Q", tail, 0)[0]
            if node_p != n:
                continue
            tables.append(addr)
            print("table %#x  (Table->node at %#x)" % (addr, c))

    for t in tables:
        gs = [c - 0xa0 for c in scan_value(h, t, 20000)]
        for g in gs:
            if g <= 0:
                continue
            print("global_State? %#x (l_gt=%#x)" % (g, t))
            # mainthread: some qword in G that points at a lua_State whose l_G is G
            blob = read(h, g, 0x300)
            if not blob:
                continue
            for off in range(0, len(blob) - 8, 8):
                p = struct.unpack_from("<Q", blob, off)[0]
                if p < 0x10000:
                    continue
                head = read(h, p, 0x30)
                if not head or len(head) < 0x30:
                    continue
                tt = head[8]
                status = head[10]
                top, base, l_g = struct.unpack_from("<QQQ", head, 0x10)
                if tt != 8 or status > 8 or l_g != g or not base or base > top:
                    continue
                print("  lua_State L=%#x at G+%#x  top=%#x base=%#x" % (p, off, top, base))
                statics = scan_value(h, p, 20000)
                for s in statics:
                    if mod <= s < mod + 0x6595000:
                        print("    static pointer at %#x (module+%#x)" % (s, s - mod))
    k32.CloseHandle(h)


if __name__ == "__main__":
    main()
