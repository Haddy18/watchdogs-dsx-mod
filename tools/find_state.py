"""Look for the game's lua_State in a running Watch_Dogs.exe.

Usage: python find_state.py <dump> <module base> <pid> [full]

Offsets come from the code itself:
  index2adr  -> top = L+0x10, base = L+0x18, env = L+0x88
  globalsidx -> l_G = [L+0x20], l_gt = G+0xa0
  registryix -> registry = L+0x78, so the global_State sits right after L
  gettop     -> (top - base) / 16
"""
import ctypes
import struct
import sys

k32 = ctypes.WinDLL("kernel32", use_last_error=True)

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010

DATA_VA = 0x361c000
DATA_SIZE = 0x747558

MOD_LO = 0x7ff915ed0000
MOD_SIZE = 0x6595000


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


def looks_like_state(head, p):
    if len(head) < 0x30:
        return False
    status = head[0x0a]
    top, base, l_g, ci = struct.unpack_from("<QQQQ", head, 0x10)
    if status > 8 or not top or not base or not l_g or not ci:
        return False
    if base > top:
        return False
    if not (l_g - p > 0x70):
        return False
    return True


def main():
    dump, base, pid = sys.argv[1], int(sys.argv[2], 0), int(sys.argv[3], 0)
    full = len(sys.argv) > 4
    h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not h:
        raise SystemExit("OpenProcess failed: %d" % ctypes.get_last_error())

    with open(dump, "rb") as f:
        f.seek(DATA_VA)
        data = f.read(DATA_SIZE)

    hits = 0
    cands = []
    for i in range(0, len(data) - 8, 8):
        p = struct.unpack_from("<Q", data, i)[0]
        if p < 0x10000 or MOD_LO <= p < MOD_LO + MOD_SIZE:
            continue
        cands.append((i, p))
    print("%d pointers in .data" % len(cands))
    for i, p in cands:
        head = read(h, p, 0x30)
        if head and looks_like_state(head, p):
            status = head[0x0a]
            top, bs, l_g, ci = struct.unpack_from("<QQQQ", head, 0x10)
            g = read(h, l_g, 0x400)
            back = None
            if g:
                for j in range(0, len(g) - 8, 8):
                    if struct.unpack_from("<Q", g, j)[0] == p:
                        back = j
                        break
            print("HIT .data+%#x L=%#x status=%d top=%#x base=%#x l_G=L+%#x ci=%#x back=%s"
                  % (i, p, status, top, bs, l_g - p, ci, ("G+%#x" % back) if back is not None else "-"))
            hits += 1
    print("%d hits in .data" % hits)
    k32.CloseHandle(h)


if __name__ == "__main__":
    main()
