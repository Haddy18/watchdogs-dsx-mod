"""Find lua_State blocks in a running process by a self-referential field.

In this build the lua_State and its global_State sit in one block:
l_G (at L+0x20) holds L+0x78.  So a qword at address A with the value
A + 0x58 marks the l_G field, and L = A - 0x20.

Usage: python scan_lg.py <pid> [max]
"""
import ctypes
import ctypes.wintypes as wt
import struct
import sys

import numpy as np

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
MEM_COMMIT = 0x1000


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
    pid = int(sys.argv[1])
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 100
    h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not h:
        raise SystemExit("OpenProcess failed: %d" % ctypes.get_last_error())

    addr = 0
    info = MEMINFO()
    hits = []
    regions = 0
    while k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(info), ctypes.sizeof(info)):
        base, size = info.BaseAddress or 0, info.RegionSize
        if info.State == MEM_COMMIT and size >= 0x1000:
            regions += 1
            pos = 0
            while pos < size:
                chunk = min(size - pos, 1 << 22)
                data = read(h, base + pos, chunk)
                if data:
                    n = len(data) // 8
                    arr = np.frombuffer(data[:n * 8], dtype=np.uint64)
                    idx = np.arange(n, dtype=np.uint64)
                    target = np.uint64(base + pos) + idx * np.uint64(8) + np.uint64(0x58)
                    found = np.nonzero(arr == target)[0]
                    for f in found:
                        hits.append(base + pos + int(f) * 8 - 0x20)
                pos += chunk
        addr = base + size
        if addr > 0x7fffffffffff:
            break
    print("%d regions, %d hits" % (regions, len(hits)))

    ok = 0
    for p in hits:
        head = read(h, p, 0x98)
        if not head or len(head) < 0x98:
            continue
        status = head[0x0a]
        top, bs, l_g, ci = struct.unpack_from("<QQQQ", head, 0x10)
        if status > 8 or not bs or not top or top < bs or top - bs > 0x20000 or not ci:
            continue
        if l_g != p + 0x78:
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
        l_gt = struct.unpack_from("<Q", g, 0xa0)[0]
        print("L=%#x status=%d top=%#x base=%#x slots=%d ci=%#x l_gt=%#x mainthread=G+%#x"
              % (p, status, top, bs, (top - bs) // 16, ci, l_gt, back))
        ok += 1
        if ok >= limit:
            break
    print("%d valid" % ok)
    k32.CloseHandle(h)


if __name__ == "__main__":
    main()
