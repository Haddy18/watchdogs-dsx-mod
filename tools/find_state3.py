"""Find the lua_State by its fields, then prove it with the _G table.

Usage: python find_state3.py <pid> <module base>

Fields, all read from luaD_precall and index2adr in the game's own code:
  +0x08 tag 8 (thread), +0x0a status, +0x10 top, +0x18 base,
  +0x20 l_G, +0x28 ci, +0x30 savedpc, +0x38 stack_last, +0x58 stacksize.
Proof: G+0xa0 is the globals table, and one of its nodes holds a closure
whose C function is luaB_assert.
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

    # luaB_assert from the base library table in .rdata
    row = read(h, mod + 0x2E61180, 16)
    assert_fn = struct.unpack_from("<Q", row, 8)[0]
    print("luaB_assert = %#x" % assert_fn)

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
                    idx = np.nonzero((arr[8:-2] == 8) & (arr[10:] <= 8))[0]
                    for i in idx:
                        cands.append(base + pos + int(i))
                pos += chunk
        addr = base + size
        if addr > 0x7fffffffffff:
            break
    print("%d candidates" % len(cands))

    good = 0
    st = [0]*6
    for p in cands:
        head = read(h, p, 0x60)
        if not head or len(head) < 0x60:
            continue
        top, bs, l_g, ci, pc, slast = struct.unpack_from("<QQQQQQ", head, 0x10)
        stacksize = struct.unpack_from("<i", head, 0x58)[0]
        if not top or not bs or not l_g or not ci or bs > top:
            continue
        if (top - bs) % 16 or top - bs > 0x40000:
            continue
        if not (1 <= stacksize <= 0x100000):
            continue
        st[0] += 1
        if slast and slast < top:
            continue
        g = read(h, l_g, 0x200)
        if not g:
            continue
        st[1] += 1
        l_gt = struct.unpack_from("<Q", g, 0xa0)[0]
        if l_gt < 0x10000:
            continue
        st[2] += 1
        th = read(h, l_gt, 0x40)
        if not th:
            continue
        lsize = th[0x0b]
        node = struct.unpack_from("<Q", th, 0x20)[0]
        if not (1 <= lsize <= 20) or node < 0x10000:
            continue
        st[3] += 1
        print("  cand L=%#x G=%#x l_gt=%#x lsize=%d node=%#x" % (p, l_g, l_gt, lsize, node))
        nodes = read(h, node, 40 << lsize)
        if not nodes:
            continue
        hit = False
        for i in range(0, len(nodes) - 40, 40):
            val, tt = struct.unpack_from("<QQ", nodes, i)
            if tt & 0xFFFFFFFF != 6 or val < 0x10000:
                continue
            cl = read(h, val, 0x30)
            if not cl or cl[10] != 1:  # isC
                continue
            f = struct.unpack_from("<Q", cl, 0x20)[0]
            if f == assert_fn:
                hit = True
                break
        if not hit:
            continue
        print("L=%#x status=%d slots=%d ci=%#x l_G=%#x l_gt=%#x stacksize=%d"
              % (p, head[0x0a], (top - bs) // 16, ci, l_g, l_gt, stacksize))
        good += 1
    print("stages", st)
    print("%d good" % good)
    k32.CloseHandle(h)


if __name__ == "__main__":
    main()
