"""Find the lua_State from a _G node, then look for a static pointer.

Usage: python find_state2.py <pid> <module base> <node address> [max slot]

The node address is where the TValue of the assert closure sits, next to the
TString key (found with the TString of "assert").

Each step makes one pass over the memory of the process, not one per candidate.
"""
import ctypes
import struct
import sys

import numpy as np

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
NODE_SIZE = 40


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


def each_region(h):
    addr, info = 0, MEMINFO()
    while k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(info), ctypes.sizeof(info)):
        base, size = info.BaseAddress or 0, info.RegionSize
        if info.State == 0x1000 and size >= 0x1000:
            yield base, size
        addr = base + size
        if addr > 0x7fffffffffff:
            break


def find(h, mask_fn):
    """Return (address, value) for every qword that mask_fn accepts."""
    out = []
    for base, size in each_region(h):
        pos = 0
        while pos < size:
            chunk = min(size - pos, 1 << 22)
            data = read(h, base + pos, chunk)
            if data:
                n = len(data) // 8
                arr = np.frombuffer(data[:n * 8], dtype=np.uint64)
                sel = np.nonzero(mask_fn(arr))[0]
                for f in sel:
                    out.append((base + pos + int(f) * 8, int(arr[f])))
            pos += chunk
    return out


def main():
    pid, mod, node = int(sys.argv[1]), int(sys.argv[2], 0), int(sys.argv[3], 0)
    slots = int(sys.argv[4]) if len(sys.argv) > 4 else 512
    h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not h:
        raise SystemExit("OpenProcess failed")

    lo = np.uint64(node - slots * NODE_SIZE)
    hi = np.uint64(node)

    def node_ptr(a):
        return (a >= lo) & (a <= hi) & ((np.uint64(node) - a) % np.uint64(NODE_SIZE) == 0)

    print("step 1: pointers into the node array of _G")
    tables = []
    for at, v in find(h, node_ptr):
        t = at - 0x20
        head = read(h, t, 0x40)
        if not head:
            continue
        lsize = head[0x0b]
        if not 1 <= lsize <= 20:
            continue
        arr, nodep = struct.unpack_from("<QQ", head, 0x18)
        if nodep != v or lsize > 30:
            continue
        slot = (node - v) // NODE_SIZE
        if slot >= (1 << lsize):
            continue
        print("  Table %#x  array=%#x lsizenode=%d slot=%d" % (t, arr, lsize, slot))
        tables.append(t)

    for t in tables:
        print("step 2: who points at Table %#x" % t)
        ts = np.uint64(t)
        for at, v in find(h, lambda a: a == ts):
            g = at - 0xa0
            if g <= 0:
                continue
            print("  global_State %#x (l_gt at %#x)" % (g, at))
            blob = read(h, g, 0x400)
            if not blob:
                continue
            for off in range(0, len(blob) - 8, 8):
                p = struct.unpack_from("<Q", blob, off)[0]
                if p < 0x10000:
                    continue
                head = read(h, p, 0x30)
                if not head or len(head) < 0x30:
                    continue
                if head[8] != 8 or head[10] > 8:
                    continue
                top, base, l_g = struct.unpack_from("<QQQ", head, 0x10)
                if l_g != g or not base or base > top:
                    continue
                print("    lua_State L=%#x at G+%#x top=%#x base=%#x stack=%d"
                      % (p, off, top, base, (top - base) // 16))
                ps = np.uint64(p)
                for s, v in find(h, lambda a: a == ps):
                    if mod <= s < mod + 0x6595000:
                        print("      static at %#x  module+%#x" % (s, s - mod))
    k32.CloseHandle(h)


if __name__ == "__main__":
    main()
