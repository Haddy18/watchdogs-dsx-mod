"""Find a 64-bit value in the memory of a process.

Usage: python scanid.py <pid> <value> [module base]

It prints every address that holds the value, the region it belongs to and,
when the address is inside the module, the module offset.  That offset is what
a pointer chain needs.
"""
import ctypes
import struct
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
    value = int(sys.argv[2], 0)
    base = int(sys.argv[3], 0) if len(sys.argv) > 3 else 0
    pat = struct.pack("<Q", value & 0xFFFFFFFFFFFFFFFF)
    h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not h:
        raise SystemExit("OpenProcess failed")

    addr, info = 0, MEMINFO()
    hits = []
    while k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(info), ctypes.sizeof(info)):
        start, size = info.BaseAddress or 0, info.RegionSize
        readable = info.State == 0x1000 and not (info.Protect & 0x100) and not (info.Protect & 0x01)
        if readable and size >= 8:
            pos = 0
            while pos < size:
                chunk = min(size - pos, 1 << 22)
                data = read(h, start + pos, chunk)
                if data:
                    i = data.find(pat)
                    while i >= 0:
                        hits.append((start + pos + i, info.Protect, info.Type))
                        i = data.find(pat, i + 1)
                pos += chunk
        addr = start + size
        if addr > 0x7fffffffffff:
            break
    print("%d hits" % len(hits))
    for a, prot, typ in hits[:60]:
        where = ""
        if base and base <= a < base + 0x4000000:
            where = "  module+%#x" % (a - base)
        print("  %#x  prot=%#x type=%d%s" % (a, prot, typ, where))
    k32.CloseHandle(h)


if __name__ == "__main__":
    main()
