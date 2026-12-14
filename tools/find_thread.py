"""Scan the heap for lua_State objects (tt = LUA_TTHREAD = 8).

Usage: python find_thread.py <pid> <module base>

Checks, all read from the game's own code:
  byte[L+0x08] = 8            GCObject tag for a thread
  byte[L+0x0a] <= 8           status
  L+0x10 top, L+0x18 base     base <= top, both in the same block
  L+0x20 l_G                  points to a global_State that names L as its thread
  L+0x28 ci                   a CallInfo inside the same block as top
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


def main():
    pid, mod = int(sys.argv[1]), int(sys.argv[2], 0)
    h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not h:
        raise SystemExit("OpenProcess failed")

    addr, info = 0, MEMINFO()
    cands = []
    while k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(info), ctypes.sizeof(info)):
        base, size = info.BaseAddress or 0, info.RegionSize
        if info.State == 0x1000 and size >= 0x1000:
            pos = 0
            while pos < size:
                chunk = min(size - pos, 1 << 22)
                data = read(h, base + pos, chunk)
                if data and len(data) > 16:
                    arr = np.frombuffer(data, dtype=np.uint8)
                    # tag byte at +8, status at +10
                    idx = np.nonzero((arr[8:-2] == 8) & (arr[10:] <= 8))[0]
                    for i in idx:
                        cands.append(base + pos + int(i))
                pos += chunk
        addr = base + size
        if addr > 0x7fffffffffff:
            break
    print("%d candidates" % len(cands))

    good = 0
    for p in cands:
        head = read(h, p, 0x98)
        if not head or len(head) < 0x98:
            continue
        top, bs, l_g, ci = struct.unpack_from("<QQQQ", head, 0x10)
        if not top or not bs or not l_g or not ci or bs > top:
            continue
        if (top - bs) % 16 or top - bs > 0x20000:
            continue
        # top and ci must be in the same block as each other
        if abs(top - ci) > 0x10000:
            continue
        g = read(h, l_g, 0x200)
        if not g:
            continue
        back = None
        for j in range(0, len(g) - 8, 8):
            if struct.unpack_from("<Q", g, j)[0] == p:
                back = j
                break
        if back is None:
            continue
        print("L=%#x status=%d slots=%d l_G=%#x mainthread at G+%#x"
              % (p, head[0x0a], (top - bs) // 16, l_g, back))
        good += 1
    print("%d good" % good)
    k32.CloseHandle(h)


if __name__ == "__main__":
    main()
