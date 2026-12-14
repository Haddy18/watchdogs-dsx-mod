"""Disassemble a range of the memory dump.

Usage: python dis.py <dump> <base> <offset> <length>
"""
import sys

import capstone

md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = True


def main():
    path, base, off, n = sys.argv[1], int(sys.argv[2], 0), int(sys.argv[3], 0), int(sys.argv[4], 0)
    base = int(sys.argv[2], 0)
    with open(path, "rb") as f:
        data = f.read()
    if off > 0x7ff900000000:
        off -= base
    code = data[off:off + n]
    for ins in md.disasm(code, base + off):
        extra = ""
        if ins.mnemonic == "call" or ins.mnemonic == "jmp":
            try:
                extra = "   -> %#x" % ins.operands[0].imm
            except Exception:
                pass
        print("%#x  %-8s %s%s" % (ins.address, ins.mnemonic, ins.op_str, extra))


if __name__ == "__main__":
    main()
