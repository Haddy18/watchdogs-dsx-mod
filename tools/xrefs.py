"""Find rip-relative references to an address in the memory dump.

Usage: python xrefs.py <dump> <base> <target va> [context lines]

Scans the whole image for instructions whose memory operand resolves to the
target address, and prints the instruction plus the few before it.
"""
import sys

import capstone

md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = True


def main():
    path = sys.argv[1]
    base = int(sys.argv[2], 0)
    target = int(sys.argv[3], 0)
    ctx = int(sys.argv[4]) if len(sys.argv) > 4 else 6
    with open(path, "rb") as f:
        data = f.read()

    hits = []
    for ins in md.disasm(data, base):
        if not ins.operands:
            continue
        for op in ins.operands:
            if op.type == capstone.x86.X86_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
                addr = ins.address + ins.size + op.mem.disp
                if addr == target:
                    hits.append(ins.address)
                    break

    print("%d hits" % len(hits))
    for h in hits:
        off = h - base
        start = max(0, off - 48)
        print("--- %#x" % h)
        for ins in md.disasm(data[start:off + 16], base + start):
            mark = ">>" if ins.address == h else "  "
            print("%s %#x  %-8s %s" % (mark, ins.address, ins.mnemonic, ins.op_str))


if __name__ == "__main__":
    main()
