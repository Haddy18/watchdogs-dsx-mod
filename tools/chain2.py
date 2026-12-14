"""Walk from the "assert" string to the lua_State, in one process.

Usage: python chain2.py <pid> <module base>

Steps:
  1. find the TString "assert" (data at +0x18, tag 4 at +0x08)
  2. find its references; one is a Node key in the _G table
  3. find the Table whose node array holds that node
  4. find the global_State that points at the Table (l_gt at G+0xa0)
  5. find the lua_State whose l_G is that global_State (L+0x20)
  6. look for a pointer to L in the module
"""
import ctypes
import struct
import sys

import numpy as np

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
NODE = 40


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


def find(h, mask):
    out = []
    for base, size in regions(h):
        pos = 0
        while pos < size:
            chunk = min(size - pos, 1 << 22)
            data = read(h, base + pos, chunk)
            if data:
                n = len(data) // 8
                arr = np.frombuffer(data[:n * 8], dtype=np.uint64)
                for f in np.nonzero(mask(arr))[0]:
                    out.append((base + pos + int(f) * 8, int(arr[f])))
            pos += chunk
    return out


def main():
    pid, mod = int(sys.argv[1]), int(sys.argv[2], 0)
    h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not h:
        raise SystemExit("OpenProcess failed")

    # 1. the TString "assert"
    ts = None
    for base, size in regions(h):
        pos = 0
        while pos < size and ts is None:
            chunk = min(size - pos, 1 << 22)
            data = read(h, base + pos, chunk)
            if data:
                i = data.find(b"assert\x00")
                while i >= 0:
                    a = base + pos + i
                    hd = read(h, a - 0x18, 0x18)
                    if hd and hd[8] == 4:
                        ts = a - 0x18
                        break
                    i = data.find(b"assert\x00", i + 1)
            pos += chunk
    if not ts:
        raise SystemExit("no TString for assert")
    print("TString assert = %#x" % ts)

    # 2. references: the node key is at node+0x10 with tag 4
    nodes = []
    for at, v in find(h, lambda a: a == np.uint64(ts)):
        head = read(h, at - 0x10, 0x30)
        if not head:
            continue
        val, vtt = struct.unpack_from("<QQ", head, 0)
        ktt = struct.unpack_from("<Q", head, 0x18)[0]
        if vtt & 0xFFFFFFFF == 6 and ktt & 0xFFFFFFFF == 4:
            nodes.append(at - 0x10)
            print("node %#x  value=%#x" % (at - 0x10, val))
    if not nodes:
        raise SystemExit("no node")

    # 3. the Table whose node array holds one of these nodes
    for node in nodes:
        lo = np.uint64(node - NODE * 4096)
        hi = np.uint64(node)

        def mask(a, node=node, lo=lo, hi=hi):
            return (a >= lo) & (a <= hi) & ((np.uint64(node) - a) % np.uint64(NODE) == 0)

        for at, v in find(h, mask):
            t = at - 0x20
            th = read(h, t, 0x40)
            if not th:
                continue
            lsize = th[0x0b]
            arr, nodep = struct.unpack_from("<QQ", th, 0x18)
            if nodep != v or not (1 <= lsize <= 20):
                continue
            slot = (node - v) // NODE
            if slot >= (1 << lsize):
                continue
            print("Table %#x  node=%#x slot=%d lsize=%d array=%#x" % (t, v, slot, lsize, arr))

            # 4. global_State
            for at2, _ in find(h, lambda a, t=t: a == np.uint64(t)):
                g = at2 - 0xa0
                if g <= 0:
                    continue
                print("  global_State %#x" % g)
                blob = read(h, g, 0x400)
                if not blob:
                    continue
                for off in range(0, len(blob) - 8, 8):
                    p = struct.unpack_from("<Q", blob, off)[0]
                    if p < 0x10000:
                        continue
                    lh = read(h, p, 0x60)
                    if not lh or lh[8] != 8 or lh[10] > 8:
                        continue
                    top, base, l_g = struct.unpack_from("<QQQ", lh, 0x10)
                    if l_g != g or not base or base > top:
                        continue
                    print("    lua_State L=%#x (G+%#x) top=%#x base=%#x"
                          % (p, off, top, base))
                    for s, _ in find(h, lambda a, p=p: a == np.uint64(p)):
                        if mod <= s < mod + 0x6595000:
                            print("      static at %#x module+%#x" % (s, s - mod))
    k32.CloseHandle(h)


if __name__ == "__main__":
    main()
