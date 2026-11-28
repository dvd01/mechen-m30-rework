"""Print the widget layout of an M30 .sty file: picture boxes and text boxes.

usage: python -I sty_layout.py FILE.sty

Uses the style-table layout decoded by the entropiee12 atlas tool (groups at the style
directory: 1 = PictureBox records of 32 bytes, 2 = Text records of 20 bytes). Coordinates
are screen pixels. Backdrop values below the bitmap count are bitmap slots of this file,
other values are RGB565 colors.
"""
import struct
import sys
import os

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'theme'))
import sty  # noqa: E402


def rgb(v):
    return '#%02x%02x%02x' % (sty.up((v >> 11) & 31, 5), sty.up((v >> 5) & 63, 6), sty.up(v & 31, 5))


def main(path):
    data = open(path, 'rb').read()
    bits = {i: (w, h) for i, _, _, w, h in sty.bitmaps(data)}
    off = struct.unpack_from('<I', data, 8)[0]
    magic, styles, directory, height, width = struct.unpack_from('<4sIIHH', data, off)
    if magic != b'sty\0':
        raise SystemExit('no style header')
    groups = list(struct.iter_unpack('<II', data[directory:directory + 88]))
    print('%s: canvas %dx%d, groups %s' % (os.path.basename(path), width, height,
                                         [(i, c) for i, (_, c) in enumerate(groups) if c]))
    start, count = groups[0]
    print('Scenes (widget = group*0x1000 + index; 1 = picture, 2 = text):')
    for sc in range(count):
        length, members = struct.unpack_from('<HI', data, start + 20 * sc + 12)
        ws = []
        for k in range(length):
            visible, widget = struct.unpack_from('<HH', data, members + k * 4)
            kind = {1: 'pic', 2: 'txt'}.get(widget >> 12, 'g%d' % (widget >> 12))
            ws.append('%s%d%s' % (kind, widget & 0xfff, '' if visible else '(hidden)'))
        print('  scene %d: %s' % (sc, ' '.join(ws)))
    start, count = groups[1]
    print('PictureBox records:')
    for i in range(count):
        base, x, y, flag, n, *slots = struct.unpack_from('<HhhBB12H', data, start + i * 32)
        frames = slots[:n] if n <= 12 else slots
        sizes = sorted({'%dx%d' % bits[f] for f in frames if f in bits})
        print('  %2d at (%4d,%4d) flag %d frames %s %s' % (i, x, y, flag, list(frames), sizes))
    start, count = groups[2]
    print('Text records:')
    for i in range(count):
        _, x, y, w, h, bx, by, back, ink, flags = struct.unpack_from('<HhhHHhhHHH', data, start + i * 20)
        bdesc = ('bitmap %d %dx%d' % (back, *bits[back])) if back in bits else 'color %s' % rgb(back)
        print('  %2d box (%d,%d) %dx%d ink %s backdrop %s at (%d,%d) flags %#06x'
              % (i, x, y, w, h, rgb(ink), bdesc, bx, by, flags))


if __name__ == '__main__':
    main(sys.argv[1])
