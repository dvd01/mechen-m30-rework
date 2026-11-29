"""Apply a full theme (bitmaps + layout.json) to the unpacked firmware files of a build.

usage: python -I layout.py STOCK_FW_DIR WORK_DIR THEME_DIR

build.sh --theme DIR runs this instead of the plain sty.py repaint when DIR holds a
layout.json. It runs after every code patch, right before the repack: each file is read
from WORK_DIR if an earlier step already patched it, else from STOCK_FW_DIR, and the
changed files are written to WORK_DIR. The last output line is "changed: <files>".

On top of the sty.py repaint rules (same size only, pixel bytes only) it handles:
- the unlisted twin copy some .sty files keep right after a bitmap (the firmware redraws
  scrolling text from it); a theme may give it its own pixels as <stem>_<i>_twin.ppm;
- layout.json, per .sty stem: "text" (text-box records), "listbox" (row text x),
  "string_patch" (a new string inside a language block), and top-level "hidden" (unlisted
  pixel areas) and "binpatch" (constants in app code, each checked against the expected
  original bytes).
No file changes size and nothing in the image moves.
"""
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import listbox  # noqa: E402
import sty  # noqa: E402


def unlisted_copies(data):
    """{bitmap index: offset} of unlisted twins: right after some bitmaps the .sty keeps a
    second copy of the same pixels that no table entry describes. A twin is only recognized
    when the bytes are identical, so this runs on the stock file."""
    entries = sty.parse(data)
    starts = {off for _, off, _, _, _ in entries}
    out = {}
    for i, off, ln, w, h in sty.bitmaps(data):
        nxt = off + ln
        if nxt in starts or nxt + ln > len(data):
            continue
        covered = any(o < nxt + ln and nxt < o + l for _, o, l, _, _ in entries)
        if not covered and data[nxt:nxt + ln] == data[off:off + ln]:
            out[i] = nxt
    return out


def repaint(data, stem, theme_dir, twins):
    d = bytearray(data)
    done = []
    for i, off, ln, w, h in sty.bitmaps(d):
        path = os.path.join(theme_dir, '%s_%d.ppm' % (stem, i))
        if not os.path.exists(path):
            continue
        pw, ph, px = sty.read_ppm(path)
        if (pw, ph) != (w, h):
            raise SystemExit('%s: %dx%d does not fit slot %d (%dx%d)' % (path, pw, ph, i, w, h))
        words = sty.to_rgb565(px)
        if len(words) * 2 != ln:
            raise SystemExit('%s: wrong pixel count' % path)
        d[off:off + ln] = struct.pack('<%dH' % len(words), *words)
        if i in twins:
            tpath = os.path.join(theme_dir, '%s_%d_twin.ppm' % (stem, i))
            if os.path.exists(tpath):
                tw, th, tpx = sty.read_ppm(tpath)
                if (tw, th) != (w, h):
                    raise SystemExit('%s: %dx%d does not fit the twin of slot %d' % (tpath, tw, th, i))
                tw_words = sty.to_rgb565(tpx)
                d[twins[i]:twins[i] + ln] = struct.pack('<%dH' % len(tw_words), *tw_words)
                done.append('%d_twin' % i)
            else:
                d[twins[i]:twins[i] + ln] = d[off:off + ln]
        done.append(i)
    return bytes(d), done


def text_records(data):
    off = struct.unpack_from('<I', data, 8)[0]
    magic, _, directory, _, _ = struct.unpack_from('<4sIIHH', data, off)
    if magic != b'sty\0':
        raise SystemExit('no style header')
    return struct.unpack_from('<II', data, directory + 2 * 8)


def relayout(data, stem, layout):
    """Text-box records (20 bytes): u16 ?, s16 x, s16 y, u16 w, u16 h, s16 backdrop x,
    s16 backdrop y, u16 backdrop, u16 ink, u16 flags. A spec is [x, y, w, h] or
    {"box": [...], "backdrop_at": [bx, by], "back": int, "ink": int}."""
    spec = layout.get(stem, {}).get('text', {})
    if not spec:
        return data
    d = bytearray(data)
    start, count = text_records(d)
    for idx, entry in sorted(spec.items(), key=lambda kv: int(kv[0])):
        i = int(idx)
        if not 0 <= i < count:
            raise SystemExit('%s: text record %d does not exist (%d records)' % (stem, i, count))
        if isinstance(entry, list):
            entry = {'box': entry}
        base = start + i * 20
        for key, off, fmt in (('box', 2, '<hhHH'), ('backdrop_at', 10, '<hh'), ('back', 14, '<H'), ('ink', 16, '<H')):
            if key in entry:
                new = tuple(entry[key]) if isinstance(entry[key], list) else (entry[key],)
                struct.pack_into(fmt, d, base + off, *new)
    return bytes(d)


def string_patch(data, stem, layout):
    """[{"group", "key", "expect", "text", "space_from": {"key": a, "alias_to": b}}]: key a
    is pointed at key b's identical copy, the new UTF-16 text goes in a's old bytes and key
    k points at it. Every pointer stays inside the language's own block."""
    patches = layout.get(stem, {}).get('string_patch', [])
    if not patches:
        return data
    d = bytearray(data)
    groups = [e for e in sty.parse(d) if e[0] == 1]
    for p in patches:
        _, goff, glen, count, _ = groups[p['group']]
        ent = lambda k: struct.unpack_from('<II', d, goff + 8 * k)  # noqa: E731
        text = lambda so, sl: bytes(d[so:so + sl]).decode('utf-16-le').rstrip('\x00')  # noqa: E731
        k, a, b = p['key'], p['space_from']['key'], p['space_from']['alias_to']
        if max(k, a, b) >= count:
            raise SystemExit('%s: string key out of range' % stem)
        if text(*ent(k)) != p['expect']:
            raise SystemExit('%s group %d key %d is %r, expected %r' % (stem, p['group'], k, text(*ent(k)), p['expect']))
        new = p['text'].encode('utf-16-le') + b'\0\0'
        (ao, al), (bo, bl) = ent(a), ent(b)
        if (ao, al) == (bo, bl):
            # already shared: tools/community/port.py add_strings repacks every language
            # block without duplicates, which leaves the end of the block unreferenced
            end = max([goff + 8 * count] + [o + ln for o, ln in (ent(j) for j in range(count))])
            end += end & 1
            if end + len(new) > goff + glen:
                raise SystemExit('%s: no room for %r in language %d' % (stem, p['text'], p['group']))
            d[end:end + len(new)] = new
            struct.pack_into('<II', d, goff + 8 * k, end, len(new))
            continue
        if bytes(d[ao:ao + al]) != bytes(d[bo:bo + bl]):
            raise SystemExit('%s: keys %d and %d are not copies of the same text' % (stem, a, b))
        if len(new) > al or not (goff <= ao and ao + al <= goff + glen):
            raise SystemExit('%s: %r does not fit the %d freed bytes' % (stem, p['text'], al))
        struct.pack_into('<II', d, goff + 8 * a, bo, bl)
        d[ao:ao + al] = new + b'\0' * (al - len(new))
        struct.pack_into('<II', d, goff + 8 * k, ao, len(new))
    return bytes(d)


def relist(data, stem, layout):
    """"listbox": {box: {"text_x": X}} moves the text of every row of that listbox to x = X,
    keeping its right edge."""
    spec = layout.get(stem, {}).get('listbox', {})
    if not spec:
        return data
    d = bytearray(data)
    off = struct.unpack_from('<I', d, 8)[0]
    _, _, directory, _, _ = struct.unpack_from('<4sIIHH', d, off)
    start, _ = struct.unpack_from('<II', d, directory + 6 * 8)
    boxes = listbox.decode(bytes(d))
    for key, change in spec.items():
        b = int(key)
        items = struct.unpack_from('<I', d, start + b * 28 + 8)[0]
        for r in range(len(boxes[b]['rows'])):
            base = items + 44 * r
            x, _, w = struct.unpack_from('<hhh', d, base + 26)
            nx = change['text_x']
            struct.pack_into('<h', d, base + 26, nx)
            struct.pack_into('<h', d, base + 30, w - (nx - x))
    return bytes(d)


def hidden_bitmaps(data, stem, layout, theme_dir):
    """"hidden": {stem: [{"offset", "w", "h", "from", "expect"}]}: an unlisted w*h area that
    must be plain "expect" gets the pixels of THEME_DIR/<from>.ppm."""
    spec = layout.get('hidden', {}).get(stem, [])
    d = bytearray(data)
    for h in spec:
        off, w, hh = int(h['offset'], 16), h['w'], h['h']
        n = w * hh
        if set(struct.unpack_from('<%dH' % n, d, off)) != {int(h['expect'], 16)}:
            raise SystemExit('%s @%#x: hidden area is not plain %s' % (stem, off, h['expect']))
        pw, ph, px = sty.read_ppm(os.path.join(theme_dir, h['from'] + '.ppm'))
        if (pw, ph) != (w, hh):
            raise SystemExit('%s: %s is %dx%d, hidden area is %dx%d' % (stem, h['from'], pw, ph, w, hh))
        struct.pack_into('<%dH' % n, d, off, *sty.to_rgb565(px))
    return bytes(d)


def binpatch(data, name, layout):
    """"binpatch": {member: [{"offset", "expect", "replace", "why"}]} (hex strings)."""
    d = bytearray(data)
    for p in layout.get('binpatch', {}).get(name, []):
        off = int(p['offset'], 16)
        exp, rep = bytes.fromhex(p['expect']), bytes.fromhex(p['replace'])
        if len(exp) != len(rep):
            raise SystemExit('%s @%#x: replacement changes the length' % (name, off))
        if bytes(d[off:off + len(exp)]) != exp:
            raise SystemExit('%s @%#x: found %s, expected %s (%s)'
                             % (name, off, d[off:off + len(exp)].hex(), exp.hex(), p.get('why', '')))
        d[off:off + len(rep)] = rep
    return bytes(d)


def main(stock_dir, work_dir, theme_dir):
    with open(os.path.join(theme_dir, 'layout.json')) as f:
        layout = json.load(f)
    known = {n[:-4] for n in os.listdir(theme_dir) if n.endswith('.ppm')}
    used, changed = set(), []

    def current(name):
        p = os.path.join(work_dir, name)
        return open(p if os.path.exists(p) else os.path.join(stock_dir, name), 'rb').read()

    for name in sorted(os.listdir(stock_dir)):
        if not name.endswith('.sty'):
            continue
        stem = name[:-4]
        stock = open(os.path.join(stock_dir, name), 'rb').read()
        old = current(name)
        new, slots = repaint(old, stem, theme_dir, unlisted_copies(stock))
        new = relayout(new, stem, layout)
        new = string_patch(new, stem, layout)
        new = relist(new, stem, layout)
        new = hidden_bitmaps(new, stem, layout, theme_dir)
        used.update('%s_%s' % (stem, i) for i in slots)
        if new != old:
            open(os.path.join(work_dir, name), 'wb').write(new)
            changed.append(name)
            print('%-13s %3d bitmaps repainted' % (name, len([s for s in slots if isinstance(s, int)])))
    for name in sorted(layout.get('binpatch', {})):
        old = current(name)
        new = binpatch(old, name, layout)
        if new != old:
            open(os.path.join(work_dir, name), 'wb').write(new)
            changed.append(name)
            print('%-13s %3d code constants' % (name, len(layout['binpatch'][name])))
    unused = sorted(known - used)
    if unused:
        raise SystemExit('theme files that match no bitmap slot: %s' % ', '.join(unused))
    print('changed: ' + ' '.join(changed))


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:4])
