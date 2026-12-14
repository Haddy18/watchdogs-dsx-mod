"""Print bytes and qwords from a running process.

Usage: python peek.py <pid> <address> [size]
"""
import ctypes
import struct
import sys

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010


def main():
    pid, addr = int(sys.argv[1]), int(sys.argv[2], 0)
    size = int(sys.argv[3], 0) if len(sys.argv) > 3 else 0x80
    h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not h:
        raise SystemExit("OpenProcess failed")
    buf = ctypes.create_string_buffer(size)
    got = ctypes.c_size_t(0)
    if not k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, size, ctypes.byref(got)):
        raise SystemExit("read failed at %#x" % addr)
    data = buf.raw[:got.value]
    for i in range(0, len(data), 16):
        chunk = data[i:i + 16]
        q = " ".join("%016x" % v for v in struct.unpack_from("<QQ", chunk, 0)) if len(chunk) == 16 else ""
        txt = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        print("%#x  %-47s  %s  %s" % (addr + i,
                                      " ".join("%02x" % b for b in chunk), txt, q))
    k32.CloseHandle(h)


if __name__ == "__main__":
    main()
