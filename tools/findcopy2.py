"""Search every executable region of a process for a byte pattern.

Usage: python findcopy2.py <pid> <address> [length]

The bytes are read from <address>; if the first byte is 0xCC (a breakpoint)
it is put back to 0x48 before the search.
"""
import ctypes
import sys

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
EXEC = 0x10 | 0x20 | 0x40 | 0x80   # EXECUTE, EXECUTE_READ, EXECUTE_READWRITE, WRITECOPY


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
    addr0 = int(sys.argv[2], 0)
    length = int(sys.argv[3]) if len(sys.argv) > 3 else 48
    h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not h:
        raise SystemExit("OpenProcess failed")

    pat = bytearray(read(h, addr0, length))
    if pat[0] == 0xCC:
        pat[0] = 0x48
    pat = bytes(pat)
    print("pattern: %s" % pat.hex())

    addr, info = 0, MEMINFO()
    hits = []
    scanned = 0
    while k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(info), ctypes.sizeof(info)):
        start, size = info.BaseAddress or 0, info.RegionSize
        if info.State == 0x1000 and (info.Protect & EXEC) and size >= 0x1000:
            pos = 0
            while pos < size:
                chunk = min(size - pos, 1 << 22)
                data = read(h, start + pos, chunk)
                if data:
                    scanned += len(data)
                    i = data.find(pat)
                    while i >= 0:
                        hits.append(start + pos + i)
                        i = data.find(pat, i + 1)
                pos += chunk
        addr = start + size
        if addr > 0x7fffffffffff:
            break
    print("scanned %d MB, %d hits" % (scanned >> 20, len(hits)))
    for a in hits:
        print("  %#x" % a)
    k32.CloseHandle(h)


if __name__ == "__main__":
    main()
