"""Helpers to look inside a module dumped from memory.

Usage: python analyze_dump.py <dump file> <module base> <command> [args]

Commands:
  strings <text> [max]        find a text and print its offsets
  refs <offset> [max]         find qwords that point at base+offset
  table <offset>              read the name/pointer table around an offset
  hex <offset> [len]          print bytes
  dis <offset> [len]          print bytes as x86-64 (needs capstone)
"""
import struct
import sys

BASE = 0
DATA = b""


def load(path, base):
    global DATA, BASE
    BASE = base
    with open(path, "rb") as f:
        DATA = f.read()


def find(text, limit=20):
    out = []
    start = 0
    while len(out) < limit:
        i = DATA.find(text, start)
        if i < 0:
            break
        out.append(i)
        start = i + 1
    return out


def refs(off, limit=40):
    pat = struct.pack("<Q", BASE + off)
    out = []
    start = 0
    while len(out) < limit:
        i = DATA.find(pat, start)
        if i < 0:
            break
        out.append(i)
        start = i + 1
    return out


def cstr(off, maxlen=64):
    end = DATA.find(b"\x00", off, off + maxlen)
    if end < 0:
        end = off + maxlen
    return DATA[off:end]


def table(off, count=12):
    rows = []
    for i in range(count):
        p = off + i * 16
        if p + 16 > len(DATA):
            break
        name_p, func_p = struct.unpack_from("<QQ", DATA, p)
        name = cstr(name_p - BASE) if BASE <= name_p < BASE + len(DATA) else b"?"
        rows.append((p, name, func_p))
    return rows


def main():
    if len(sys.argv) < 4:
        print(__doc__)
        return 1
    load(sys.argv[1], int(sys.argv[2], 0))
    cmd = sys.argv[3]
    if cmd == "strings":
        text = sys.argv[4].encode()
        limit = int(sys.argv[5]) if len(sys.argv) > 5 else 20
        for off in find(text, limit):
            print("%#x  (va %#x)" % (off, BASE + off))
    elif cmd == "refs":
        off = int(sys.argv[4], 0)
        limit = int(sys.argv[5]) if len(sys.argv) > 5 else 40
        for r in refs(off, limit):
            print("%#x  (va %#x)" % (r, BASE + r))
    elif cmd == "table":
        off = int(sys.argv[4], 0)
        count = int(sys.argv[5]) if len(sys.argv) > 5 else 12
        for p, name, func in table(off, count):
            print("%#x  %-20s -> %#x" % (p, name.decode("latin1"), func))
    elif cmd == "hex":
        off = int(sys.argv[4], 0)
        n = int(sys.argv[5]) if len(sys.argv) > 5 else 64
        for i in range(0, n, 16):
            chunk = DATA[off + i:off + i + 16]
            print("%#x  %s" % (off + i, " ".join("%02x" % b for b in chunk)))
    else:
        print("unknown command")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
