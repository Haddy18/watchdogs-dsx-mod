"""Find the lua_State from the globals table, with two targeted scans.

Usage: python find_l2.py <pid> <globals table address> [module base]

  1. every qword equal to the table is a candidate l_gt field, so G = at - 0xa0
  2. every qword equal to G is a candidate l_G field, so L = at - 0x20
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


def find(h, target):
    out = []
    for base, size in regions(h):
        pos = 0
        while pos < size:
            chunk = min(size - pos, 1 << 22)
            data = read(h, base + pos, chunk)
            if data:
                n = len(data) // 8
                arr = np.frombuffer(data[:n * 8], dtype=np.uint64)
                for f in np.nonzero(arr == np.uint64(target))[0]:
                    out.append(base + pos + int(f) * 8)
            pos += chunk
    return out


def main():
    pid, table = int(sys.argv[1]), int(sys.argv[2], 0)
    mod = int(sys.argv[3], 0) if len(sys.argv) > 3 else 0
    h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not h:
        raise SystemExit("OpenProcess failed")

    print("step 1: l_gt fields")
    gs = []
    for at in find(h, table):
        g = at - 0xa0
        if g <= 0:
            continue
        blob = read(h, g, 0x200)
        if not blob:
            continue
        gs.append(g)
    print("  %d global_State candidates" % len(gs))

    for g in gs:
        for at in find(h, g):
            p = at - 0x20
            if p <= 0:
                continue
            head = read(h, p, 0x60)
            if not head or len(head) < 0x60:
                continue
            if head[8] != 8 or head[0x0a] > 8:
                continue
            top, bas, l_g, ci = struct.unpack_from("<QQQQ", head, 0x10)
            if l_g != g or not bas or not top or bas > top:
                continue
            stacksize = struct.unpack_from("<i", head, 0x58)[0]
            print("L=%#x G=%#x top=%#x base=%#x ci=%#x stacksize=%d"
                  % (p, g, top, bas, ci, stacksize))
            if mod:
                for s in find(h, p):
                    if mod <= s < mod + 0x6595000:
                        print("   static at %#x module+%#x" % (s, s - mod))
    k32.CloseHandle(h)


if __name__ == "__main__":
    main()
