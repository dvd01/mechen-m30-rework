"""Decode the listbox styles of the M30 common.sty (style group 6).

usage: python -I listbox.py common.sty

Each of the 7 group-6 records is 28 bytes: four u32 file offsets (head, scrollbar,
items, tail), the background picture (0x801A = common_26), and a few flags. The items
block holds one 44-byte record per visible row:

  s16 ?, pic icon_normal, pic icon_selected, x, y,           (row icon)
  pic row_background, pic selection_bar, x, y,                (row bar, 310x29)
  pic mark_normal, pic mark_selected, x, y,                   (check mark of the active option)
  text x, y, w, h, u16 color_normal, u16 color_selected, ...

Picture ids >= 0x8000 are common.sty bitmaps (id - 0x8000); 0xFFFF means none.
All row records of a box are identical: the code adds the 30 px row pitch itself (the
separator lines of common_26 sit every 30 px). head = [x, y, w, h, ?, last row index].
"""
ROW_PITCH = 30
import json
import struct
import sys

NONE = 0xFFFF


def pic(v):
    return None if v == NONE else (v - 0x8000 if v >= 0x8000 else v)


def decode(data):
    off = struct.unpack_from('<I', data, 8)[0]
    _, _, directory, _, _ = struct.unpack_from('<4sIIHH', data, off)
    start, count = struct.unpack_from('<II', data, directory + 6 * 8)
    boxes = []
    for i in range(count):
        base = start + i * 28
        head, scroll, items, tail = struct.unpack_from('<4I', data, base)
        bg, = struct.unpack_from('<H', data, base + 16)
        flags = struct.unpack_from('<5H', data, base + 18)
        sc = struct.unpack_from('<HhhHHhhh', data, scroll)
        box = {
            'index': i,
            'background': pic(bg),
            'head': list(struct.unpack_from('<hhhhhh', data, head)),
            'scrollbar': {'track': pic(sc[0]), 'x': sc[1], 'y': sc[2],
                          'thumb': pic(sc[3]), 'thumb_alt': pic(sc[4]),
                          'thumb_x': sc[5], 'thumb_y': sc[6], 'travel': sc[7]},
            'flags': list(flags),
            'rows': [],
        }
        # The items block is followed by other data; keep the rows that repeat row 0's layout.
        first = None
        for r in range(7):
            f = struct.unpack_from('<hHHhhHHhhHHhhhhhhHHHHH', data, items + 44 * r)
            if first is None:
                first = f
            elif f[5:9] != first[5:9] or f[13:17] != first[13:17]:
                break
            box['rows'].append({
                'icon': [pic(f[1]), pic(f[2])], 'icon_at': [f[3], f[4]],
                'bar': [pic(f[5]), pic(f[6])], 'bar_at': [f[7], f[8]],
                'mark': [pic(f[9]), pic(f[10])], 'mark_at': [f[11], f[12]],
                'text': [f[13], f[14], f[15], f[16]],
                'color': ['#%04x' % f[17], '#%04x' % f[18]],
                'raw_tail': list(f[19:]),
            })
        boxes.append(box)
    return boxes


if __name__ == '__main__':
    boxes = decode(open(sys.argv[1], 'rb').read())
    for b in boxes:
        r0, r1 = b['rows'][0], b['rows'][1] if len(b['rows']) > 1 else None
        print('listbox %d: %d rows, bg common_%s, head %s, scroll %s, flags %s'
              % (b['index'], len(b['rows']), b['background'], b['head'], b['scrollbar'], b['flags']))
        for k, r in enumerate(b['rows']):
            print('   row %d: icon %s at %s | bar %s at %s | mark %s at %s | text %s colors %s %s'
                  % (k, r['icon'], r['icon_at'], r['bar'], r['bar_at'], r['mark'], r['mark_at'], r['text'], r['color'], r['raw_tail']))
    if len(sys.argv) > 2:
        json.dump(boxes, open(sys.argv[2], 'w'), indent=1)
