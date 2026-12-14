"""Dump a loaded module from a running process to a file.

Usage: python dump_module.py <process name> <module name> <out file>

The module is written at its load base, so an address in the dump is
address - base.  Pages that cannot be read are left as zeros.
"""
import ctypes
import ctypes.wintypes as wt
import sys

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
TH32CS_SNAPPROCESS = 0x2
TH32CS_SNAPMODULE = 0x8
TH32CS_SNAPMODULE32 = 0x10
LIST_MODULES_ALL = 0x03


class PROCESSENTRY32(ctypes.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD),
        ("cntUsage", wt.DWORD),
        ("th32ProcessID", wt.DWORD),
        ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
        ("th32ModuleID", wt.DWORD),
        ("cntThreads", wt.DWORD),
        ("th32ParentProcessID", wt.DWORD),
        ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", wt.DWORD),
        ("szExeFile", ctypes.c_char * 260),
    ]


class MODULEENTRY32(ctypes.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD),
        ("th32ModuleID", wt.DWORD),
        ("th32ProcessID", wt.DWORD),
        ("GlblcntUsage", wt.DWORD),
        ("ProccntUsage", wt.DWORD),
        ("modBaseAddr", ctypes.POINTER(ctypes.c_byte)),
        ("modBaseSize", wt.DWORD),
        ("hModule", wt.HMODULE),
        ("szModule", ctypes.c_char * 256),
        ("szExePath", ctypes.c_char * 260),
    ]


def find_pid(name):
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    e = PROCESSENTRY32()
    e.dwSize = ctypes.sizeof(e)
    ok = k32.Process32First(snap, ctypes.byref(e))
    while ok:
        if e.szExeFile.decode("latin1").lower() == name.lower():
            k32.CloseHandle(snap)
            return e.th32ProcessID
        ok = k32.Process32Next(snap, ctypes.byref(e))
    k32.CloseHandle(snap)
    return None


def find_module(pid, name):
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, pid)
    e = MODULEENTRY32()
    e.dwSize = ctypes.sizeof(e)
    ok = k32.Module32First(snap, ctypes.byref(e))
    while ok:
        if e.szModule.decode("latin1").lower() == name.lower():
            base = ctypes.cast(e.modBaseAddr, ctypes.c_void_p).value
            size = e.modBaseSize
            k32.CloseHandle(snap)
            return base, size
        ok = k32.Module32Next(snap, ctypes.byref(e))
    k32.CloseHandle(snap)
    return None, None


def main():
    if len(sys.argv) != 4:
        print(__doc__)
        return 1
    pid = find_pid(sys.argv[1])
    if not pid:
        print("process not found:", sys.argv[1])
        return 1
    base, size = find_module(pid, sys.argv[2])
    if not base:
        print("module not found:", sys.argv[2])
        return 1
    print("pid %d base %#x size %#x" % (pid, base, size))

    h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not h:
        print("OpenProcess failed:", ctypes.get_last_error())
        return 1

    buf = ctypes.create_string_buffer(size)
    got = ctypes.c_size_t(0)
    ok = k32.ReadProcessMemory(h, ctypes.c_void_p(base), buf, size,
                               ctypes.byref(got))
    if not ok:
        print("ReadProcessMemory failed:", ctypes.get_last_error())
        return 1
    print("read %d of %d bytes" % (got.value, size))
    with open(sys.argv[3], "wb") as f:
        f.write(buf.raw[:got.value])
    k32.CloseHandle(h)
    return 0


if __name__ == "__main__":
    sys.exit(main())
