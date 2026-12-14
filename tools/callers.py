"""Find E8 rel32 calls that land on a target address.

Usage: python callers.py <dump> <base> <target va> [max]

Prints the call site and the 40 bytes before it, disassembled.
"""
import struct
import sys

import capstone

md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)


def main():
    path = sys.argv[1]
    base = int(sys.argv[2], 0)
    target = int(sys.argv[3], 0)
    limit = int(sys.argv[4]) if len(sys.argv) > 4 else 20
    with open(path, "rb") as f:
        data = f.read()

    hits = []
    for i in range(0, len(data) - 5):
        if data[i] != 0xE8:
            continue
        rel = struct.unpack_from("<i", data, i + 1)[0]
        if base + i + 5 + rel == target:
            hits.append(i)
            if len(hits) >= limit:
                break

    print("%d hits" % len(hits))
    for h in hits:
        start = max(0, h - 40)
        print("--- call at %#x" % (base + h))
        for ins in md.disasm(data[start:h + 5], base + start):
            mark = ">>" if ins.address == base + h else "  "
            print("%s %#x  %-8s %s" % (mark, ins.address, ins.mnemonic, ins.op_str))


if __name__ == "__main__":
    main()
