"""Find the lua_State whose globals table is the one we know.

Usage: python find_l.py <pid> <globals table address> [module base]

A candidate is an 8-byte aligned object that looks like a lua_State, using the
offsets read from the game's own code.  It is kept only if its global_State
names the known table at +0xa0, where index2adr reads LUA_GLOBALSINDEX.
"""
import ctypes
import struct
import sys

import numpy as np

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010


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
    while k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(info), ctypes.sizeof(info)):
        base, size = info.BaseAddress or 0, info.RegionSize
        if info.State == 0x1000 and size >= 0x1000:
            yield base, size
        addr = base + size
        if addr > 0x7fffffffffff:
            break


def main():
    pid, table = int(sys.argv[1]), int(sys.argv[2], 0)
    mod = int(sys.argv[3], 0) if len(sys.argv) > 3 else 0
    h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not h:
        raise SystemExit("OpenProcess failed")

    cands = []
    for base, size in regions(h):
        pos = 0
        while pos < size:
            chunk = min(size - pos, 1 << 22)
            data = read(h, base + pos, chunk)
            if data and len(data) >= 0x100:
                n = len(data) // 8
                u = np.frombuffer(data[:n * 8], dtype=np.uint64)
                q = np.frombuffer(data[:n * 8], dtype=np.uint8).reshape(n, 8)
                m = n - 12
                tag = q[1:n - 11, 0]
                status = q[1:n - 11, 2]
                top = u[2:n - 10]
                bas = u[3:n - 9]
                lg = u[4:n - 8]
                ci = u[5:n - 7]
                pc = u[6:n - 6]
                ss = u[11:n - 1] & np.uint64(0xFFFFFFFF)
                ok = (tag == 8) & (status <= 8)
                ok &= (top != 0) & (bas != 0) & (lg != 0) & (ci != 0) & (pc != 0)
                ok &= (bas <= top) & ((top - bas) <= np.uint64(0x20000))
                ok &= ((top - bas) % np.uint64(16) == 0)
                ok &= (ss >= 1) & (ss <= np.uint64(0x100000))
                for i in np.nonzero(ok)[0]:
                    cands.append(base + pos + int(i) * 8)
            pos += chunk
    print("%d candidates" % len(cands))

    seen = {}
    for p in cands:
        head = read(h, p, 0x60)
        if not head or len(head) < 0x60:
            continue
        top, bas, l_g, ci = struct.unpack_from("<QQQQ", head, 0x10)
        g = read(h, l_g, 0x200)
        if not g:
            continue
        lgt = struct.unpack_from("<Q", g, 0xa0)[0]
        seen[lgt] = seen.get(lgt, 0) + 1
        if lgt != table:
            continue
        stacksize = struct.unpack_from("<i", head, 0x58)[0]
        print("L=%#x l_G=%#x top=%#x base=%#x ci=%#x stacksize=%d"
              % (p, l_g, top, bas, ci, stacksize))
        if mod:
            for base2, size2 in regions(h):
                pass
            for at in []:
                pass
    print("distinct l_gt values:")
    for k, v in sorted(seen.items(), key=lambda kv: -kv[1])[:12]:
        print("  %#x  x%d" % (k, v))
    k32.CloseHandle(h)


if __name__ == "__main__":
    main()
