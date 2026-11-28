"""Find constants in the MIPS16e code of M30 apps and drivers (.ap / .drv).

usage:
  python -I mips16_find.py li   FW_DIR VALUE [VALUE...]   EXTEND+LI rx, imm16 loading VALUE
  python -I mips16_find.py ctx  FILE OFFSET [OFFSET...]   immediates around an offset
  python -I mips16_find.py pcref FILE OFFSET              PC-relative LW reading OFFSET
  python -I mips16_find.py dis  FILE START END            rough MIPS16e disassembly (common subset)

How the theme found the now-playing panel colors: a 16-bit RGB565 color is usually built
with one EXTEND + LI pair (imm[15:11] and imm[10:5] in the EXTEND word, imm[4:0] in LI),
next to the LI immediates of the rectangle (x, y, w, h) it fills. "li" lists every such
load of the given values, "ctx" shows the small immediates around it, so a fill such as
(0, 28, 320, 151, 0x39E7) reads directly off the listing. 32-bit constants live in literal
pools instead; "pcref" finds the LW (pc) instructions that read one.
"""
import os
import struct
import sys


def ext_imm(a, b):
    return ((a & 0x1F) << 11) | (((a >> 5) & 0x3F) << 5) | (b & 0x1F)


def find_li(fw_dir, values):
    for name in sorted(os.listdir(fw_dir)):
        if not name.endswith(('.ap', '.drv')):
            continue
        d = open(os.path.join(fw_dir, name), 'rb').read()
        for p in range(0, len(d) - 3, 2):
            a, b = struct.unpack_from('<HH', d, p)
            if (a >> 11) == 0x1E and (b >> 11) == 0x0D and (b & 0xE0) == 0:
                v = ext_imm(a, b)
                if v in values:
                    print('%-14s %#07x  LI v%d, %#06x' % (name, p, (b >> 8) & 7, v))


def context(path, offsets, before=60, after=50):
    d = open(path, 'rb').read()
    for p0 in offsets:
        print('=== %s around %#x' % (os.path.basename(path), p0))
        p = max(0, p0 - before)
        while p < min(len(d) - 3, p0 + after):
            a = struct.unpack_from('<H', d, p)[0]
            if (a >> 11) == 0x1E:
                b = struct.unpack_from('<H', d, p + 2)[0]
                if (b >> 11) == 0x0D:
                    v = ext_imm(a, b)
                    print('  %06x  LI v%d, %d (%#x)%s' % (p, (b >> 8) & 7, v, v, '   <==' if p == p0 else ''))
                p += 4
                continue
            if (a >> 11) == 0x0D:
                print('  %06x  LI v%d, %d' % (p, (a >> 8) & 7, a & 0xFF))
            p += 2


REG = ['s0', 's1', 'v0', 'v1', 'a0', 'a1', 'a2', 'a3']


def sx(v, bits):
    return v - (1 << bits) if v & (1 << (bits - 1)) else v


def dis_one(d, p, base=0):
    """Decode one MIPS16e instruction at p. Returns (length, text). Covers the common subset."""
    a = struct.unpack_from('<H', d, p)[0]
    op = a >> 11
    ext = None
    if op == 0x1E:                                   # EXTEND
        ext = (a & 0x7FF)
        b = struct.unpack_from('<H', d, p + 2)[0]
        op2 = b >> 11
        imm = ((ext & 0x1F) << 11) | (((ext >> 5) & 0x3F) << 5) | (b & 0x1F)
        rx, ry = REG[(b >> 8) & 7], REG[(b >> 5) & 7]
        names = {0x0D: 'li %s, %#x' % (rx, imm), 0x09: 'addiu %s, %d' % (rx, sx(imm, 16)),
                 0x0E: 'cmpi %s, %#x' % (rx, imm), 0x13: 'lw %s, %d(%s)' % (ry, sx(imm, 16), rx),
                 0x1B: 'sw %s, %d(%s)' % (ry, sx(imm, 16), rx), 0x12: 'lw %s, %d(sp)' % (rx, sx(imm, 16)),
                 0x1A: 'sw %s, %d(sp)' % (rx, sx(imm, 16)), 0x16: 'lw %s, %#x(pc)' % (rx, imm),
                 0x02: 'b %#x' % (p + 4 + sx(imm, 16) * 2 + base),
                 0x04: 'beqz %s, %#x' % (rx, p + 4 + sx(imm, 16) * 2 + base),
                 0x05: 'bnez %s, %#x' % (rx, p + 4 + sx(imm, 16) * 2 + base),
                 0x00: 'addiu %s, sp, %d' % (rx, imm), 0x10: 'lb %s, %d(%s)' % (ry, sx(imm, 16), rx),
                 0x14: 'lbu %s, %d(%s)' % (ry, sx(imm, 16), rx), 0x18: 'sb %s, %d(%s)' % (ry, sx(imm, 16), rx),
                 0x11: 'lh %s, %d(%s)' % (ry, sx(imm, 16), rx), 0x15: 'lhu %s, %d(%s)' % (ry, sx(imm, 16), rx),
                 0x19: 'sh %s, %d(%s)' % (ry, sx(imm, 16), rx)}
        return 4, names.get(op2, 'ext op%#x imm %#x' % (op2, imm))
    rx, ry, rz = REG[(a >> 8) & 7], REG[(a >> 5) & 7], REG[(a >> 2) & 7]
    imm8 = a & 0xFF
    if op == 0x03:                                   # JAL / JALX
        b = struct.unpack_from('<H', d, p + 2)[0]
        t = (((a >> 5) & 0x1F) << 21) | ((a & 0x1F) << 16) | b
        return 4, '%s %#x' % ('jalx' if a & 0x400 else 'jal', t << 2)
    if op == 0x0D: return 2, 'li %s, %d' % (rx, imm8)
    if op == 0x0E: return 2, 'cmpi %s, %d' % (rx, imm8)
    if op == 0x09: return 2, 'addiu %s, %d' % (rx, sx(imm8, 8))
    if op == 0x08: return 2, 'addiu %s, %s, %d' % (ry, rx, sx(a & 0xF, 4))
    if op == 0x02: return 2, 'b %#x' % (p + 2 + sx(a & 0x7FF, 11) * 2 + base)
    if op == 0x04: return 2, 'beqz %s, %#x' % (rx, p + 2 + sx(imm8, 8) * 2 + base)
    if op == 0x05: return 2, 'bnez %s, %#x' % (rx, p + 2 + sx(imm8, 8) * 2 + base)
    if op == 0x12: return 2, 'lw %s, %d(sp)' % (rx, imm8 * 4)
    if op == 0x1A: return 2, 'sw %s, %d(sp)' % (rx, imm8 * 4)
    if op == 0x13: return 2, 'lw %s, %d(%s)' % (ry, (a & 0x1F) * 4, rx)
    if op == 0x1B: return 2, 'sw %s, %d(%s)' % (ry, (a & 0x1F) * 4, rx)
    if op == 0x14: return 2, 'lbu %s, %d(%s)' % (ry, a & 0x1F, rx)
    if op == 0x18: return 2, 'sb %s, %d(%s)' % (ry, a & 0x1F, rx)
    if op == 0x15: return 2, 'lhu %s, %d(%s)' % (ry, (a & 0x1F) * 2, rx)
    if op == 0x19: return 2, 'sh %s, %d(%s)' % (ry, (a & 0x1F) * 2, rx)
    if op == 0x16: return 2, 'lw %s, %#x(pc)  ; [%#x]' % (rx, imm8 * 4, ((p + base) & ~3) + imm8 * 4)
    if op == 0x00: return 2, 'addiu %s, sp, %d' % (rx, imm8 * 4)
    if op == 0x06: return 2, '%s %s, %s, %d' % (['sll', '?', 'srl', 'sra'][a & 3], rx, ry, ((a >> 2) & 7) or 8)
    if op == 0x0C:
        f = (a >> 8) & 7
        if f == 0: return 2, 'bteqz %#x' % (p + 2 + sx(imm8, 8) * 2 + base)
        if f == 1: return 2, 'btnez %#x' % (p + 2 + sx(imm8, 8) * 2 + base)
        if f == 3: return 2, 'addiu sp, %d' % (sx(imm8, 8) * 8)
        if f == 4: return 2, ('save' if a & 0x80 else 'restore') + ' %d%s' % ((a & 0xF) * 8, ', ra' if a & 0x40 else '')
        if f == 5: return 2, 'move r%d, %s' % (((a >> 3) & 3) << 3 | (a & 7), REG[(a >> 5) & 7])
        if f == 7: return 2, 'move %s, r%d' % (ry, a & 0x1F)
    if op == 0x1C: return 2, '%s %s, %s, %s' % ('subu' if a & 3 == 3 else 'addu', rz, rx, ry)
    if op == 0x1D:
        f = a & 0x1F
        if f == 0:
            sub = (a >> 5) & 7
            return 2, {0: 'jr %s' % rx, 1: 'jr ra', 2: 'jalr %s' % rx, 4: 'jrc %s' % rx, 5: 'jrc ra', 6: 'jalrc %s' % rx}.get(sub, 'j? %#x' % a)
        names = {0x0A: 'cmp', 0x02: 'slt', 0x03: 'sltu', 0x0B: 'neg', 0x0C: 'and', 0x0D: 'or', 0x0E: 'xor', 0x0F: 'not',
                 0x10: 'mfhi', 0x12: 'mflo', 0x18: 'mult', 0x19: 'multu', 0x1A: 'div', 0x1B: 'divu', 0x04: 'sllv', 0x06: 'srlv'}
        return 2, '%s %s, %s' % (names.get(f, 'rr%#x' % f), rx, ry)
    if op == 0x0A: return 2, 'slti %s, %d' % (rx, imm8)
    if op == 0x0B: return 2, 'sltiu %s, %d' % (rx, imm8)
    return 2, '.half %#06x' % a


def disasm(path, start, end, base=0):
    d = open(path, 'rb').read()
    p = start
    while p < end:
        n, text = dis_one(d, p, base)
        raw = d[p:p + n].hex()
        print('  %06x  %-8s  %s' % (p, raw, text))
        p += n


def pcref(path, target):
    d = open(path, 'rb').read()
    print('word at %#x: %#010x' % (target, struct.unpack_from('<I', d, target)[0]))
    for p in range(0, len(d) - 3, 2):
        a = struct.unpack_from('<H', d, p)[0]
        if (a >> 11) == 0x16 and ((p & ~3) + (a & 0xFF) * 4) == target:
            print('  LW v%d <- [%#x] at %#x' % ((a >> 8) & 7, target, p))
        if (a >> 11) == 0x1E:
            b = struct.unpack_from('<H', d, p + 2)[0]
            if (b >> 11) == 0x16:
                imm = ext_imm(a, b)
                imm = imm - 0x10000 if imm & 0x8000 else imm
                if (p & ~3) + imm == target:
                    print('  EXT LW v%d <- [%#x] at %#x' % ((b >> 8) & 7, target, p))


if __name__ == '__main__':
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    cmd = sys.argv[1]
    if cmd == 'li':
        find_li(sys.argv[2], {int(v, 0) for v in sys.argv[3:]})
    elif cmd == 'ctx':
        context(sys.argv[2], [int(v, 0) for v in sys.argv[3:]])
    elif cmd == 'pcref':
        pcref(sys.argv[2], int(sys.argv[3], 0))
    elif cmd == 'dis':
        disasm(sys.argv[2], int(sys.argv[3], 0), int(sys.argv[4], 0))
    else:
        sys.exit(__doc__)
