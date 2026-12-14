"""Find other copies of a function inside the loaded module.

Usage: python findcopy.py <pid> <module base> <offset> [length]

It reads the bytes at base+offset (putting back the byte a breakpoint
replaced), then walks the module's memory and prints every other place that
holds the same bytes.
"""
import ctypes
import sys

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
    pid = int(sys.argv[1])
    base = int(sys.argv[2], 0)
    off = int(sys.argv[3], 0)
    length = int(sys.argv[4]) if len(sys.argv) > 4 else 48
    h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not h:
        raise SystemExit("OpenProcess failed")

    pat = bytearray(read(h, base + off, length))
    if pat[0] == 0xCC:
        pat[0] = 0x48
    pat = bytes(pat)
    print("pattern at %#x: %s" % (base + off, pat.hex()))

    addr, info = base, MEMINFO()
    hits = []
    while addr < base + 0x4000000:
        if not k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(info), ctypes.sizeof(info)):
            break
        start, size = info.BaseAddress or 0, info.RegionSize
        if info.State == 0x1000 and size >= 0x1000:
            pos = 0
            while pos < size:
                chunk = min(size - pos, 1 << 22)
                data = read(h, start + pos, chunk)
                if data:
                    i = data.find(pat)
                    while i >= 0:
                        hits.append(start + pos + i)
                        i = data.find(pat, i + 1)
                pos += chunk
        addr = start + size
    print("%d hits" % len(hits))
    for a in hits:
        print("  %#x  (module+%#x)" % (a, a - base))
    k32.CloseHandle(h)


if __name__ == "__main__":
    main()
