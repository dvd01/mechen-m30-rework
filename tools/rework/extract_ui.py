"""Export every UI bitmap of an unpacked M30 firmware to PNG.

usage: python -I extract_ui.py FW_DIR OUT_DIR

FW_DIR is the fw/ folder written by fwu_unpack.py. For each .sty file with bitmaps,
writes OUT_DIR/<stem>/<stem>_<index>.png (the index sty.py and build.sh --theme use)
and OUT_DIR/index.json with the size of every bitmap.
"""
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'theme'))
import sty  # noqa: E402
from PIL import Image  # noqa: E402


def main(fw_dir, out_dir):
    index = {}
    total = 0
    for name in sorted(os.listdir(fw_dir)):
        if not name.endswith('.sty'):
            continue
        d = open(os.path.join(fw_dir, name), 'rb').read()
        bms = sty.bitmaps(d)
        if not bms:
            continue
        stem = name[:-4]
        os.makedirs(os.path.join(out_dir, stem), exist_ok=True)
        index[stem] = []
        for i, off, ln, w, h in bms:
            rgb = sty.to_rgb888(struct.unpack('<%dH' % (ln // 2), d[off:off + ln]))
            Image.frombytes('RGB', (w, h), rgb).save(os.path.join(out_dir, stem, '%s_%d.png' % (stem, i)))
            index[stem].append({'i': i, 'w': w, 'h': h})
        total += len(bms)
        print('%-10s %3d bitmaps' % (stem, len(bms)))
    json.dump(index, open(os.path.join(out_dir, 'index.json'), 'w'), indent=1)
    print('total %d bitmaps -> %s' % (total, out_dir))


if __name__ == '__main__':
    main(*sys.argv[1:3])
