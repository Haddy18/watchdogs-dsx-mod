"""Find every 4-byte rip-relative displacement that resolves to a target.

Usage: python riprefs.py <dump> <base> <target va> [range start] [range end]

This does not decode instructions, so it cannot desync.  It reports the
offset of the displacement; the instruction starts a few bytes before it.
"""
import struct
import sys


def main():
    path = sys.argv[1]
    base = int(sys.argv[2], 0)
    target = int(sys.argv[3], 0)
    with open(path, "rb") as f:
        data = f.read()
    start = int(sys.argv[4], 0) if len(sys.argv) > 4 else 0
    end = int(sys.argv[5], 0) if len(sys.argv) > 5 else len(data)

    hits = []
    for i in range(start, min(end, len(data)) - 4):
        disp = struct.unpack_from("<i", data, i)[0]
        if base + i + 4 + disp == target:
            hits.append(i)
    print("%d hits" % len(hits))
    for h in hits:
        print("%#x  (va %#x)" % (h, base + h))


if __name__ == "__main__":
    main()
