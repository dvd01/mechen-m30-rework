"""Apply a theme directory to a MECHEN M30 firmware and verify the result.

usage: python -I build_fw.py BASE.HEX THEME_DIR OUT.HEX

1. decrypts BASE.HEX and unpacks FWIMAGE.FW (fwu_unpack.py)
2. repaints the .sty bitmaps named in THEME_DIR (<stem>_<index>.ppm, same rules as
   build.sh --theme: same size only, pixel bytes only) and their unlisted twin copies,
   then applies THEME_DIR/layout.json: text-box fields, listbox text x, string patches,
   and "binpatch" constants in app code (each checked against the expected original bytes)
3. repacks with tools/repack_fw.py, which recomputes every checksum
4. decrypts OUT.HEX again and checks that every checksum is valid and that exactly the
   changed members differ from BASE.HEX, byte for byte as intended
File sizes and layout of the image never change.
"""
import hashlib
import json
import os
import shutil
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, '..')                 # upstream tools: repack_fw.py, fwu_repack.py, theme/sty.py
sys.path.insert(0, HERE)
sys.path.insert(0, TOOLS)
sys.path.insert(0, os.path.join(TOOLS, 'theme'))
import fwu_unpack  # noqa: E402
import repack_fw  # noqa: E402
import sty  # noqa: E402


def unlisted_copies(data):
    """{bitmap index: offset} of unlisted twins: right after some bitmaps the .sty keeps a
    second copy of the same pixels that no table entry describes (the firmware redraws from
    it, e.g. behind scrolling text). A twin is only recognized when the bytes are identical."""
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


def repaint(data, stem, theme_dir):
    """Return (new bytes, [slots]) for one .sty image; slots is empty if nothing changed.

    A repainted bitmap's unlisted twin (see unlisted_copies) gets the same new pixels."""
    d = bytearray(data)
    done = []
    twins = unlisted_copies(bytes(data))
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
            # the firmware may read a twin with another row stride (scrolling text does),
            # so a theme can give it its own, stride-proof pixels: <stem>_<i>_twin.ppm
            tpath = os.path.join(theme_dir, '%s_%d_twin.ppm' % (stem, i))
            if os.path.exists(tpath):
                tw, th, tpx = sty.read_ppm(tpath)
                if (tw, th) != (w, h):
                    raise SystemExit('%s: %dx%d does not fit the twin of slot %d (%dx%d)' % (tpath, tw, th, i, w, h))
                tw_words = sty.to_rgb565(tpx)
                d[twins[i]:twins[i] + ln] = struct.pack('<%dH' % len(tw_words), *tw_words)
                done.append('%d_twin' % i)
                print('  %-13s hidden copy of %s_%d @%#x <- own image' % (stem + '.sty', stem, i, twins[i]))
            else:
                d[twins[i]:twins[i] + ln] = d[off:off + ln]
                print('  %-13s hidden copy of %s_%d @%#x repainted' % (stem + '.sty', stem, i, twins[i]))
        done.append(i)
    return bytes(d), [x for x in done if isinstance(x, int)] + [x for x in done if not isinstance(x, int)]


def text_records(data):
    """(file offset, count) of the 20-byte text-box records of a .sty style table."""
    off = struct.unpack_from('<I', data, 8)[0]
    magic, _, directory, _, _ = struct.unpack_from('<4sIIHH', data, off)
    if magic != b'sty\0':
        raise SystemExit('no style header')
    return struct.unpack_from('<II', data, directory + 2 * 8)


def relayout(data, stem, layout):
    """Apply layout.json text-box changes to the 20-byte text records of a .sty file.

    Record layout: u16 ?, s16 x, s16 y, u16 w, u16 h, s16 backdrop x, s16 backdrop y,
    u16 backdrop (bitmap slot or RGB565 color), u16 ink, u16 flags. A spec entry is either
    [x, y, w, h] or {"box": [x, y, w, h], "backdrop_at": [bx, by], "back": int, "ink": int};
    only the named fields are rewritten.
    """
    spec = layout.get(stem, {}).get('text', {})
    if not spec:
        return data, 0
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
            if key not in entry:
                continue
            new = tuple(entry[key]) if isinstance(entry[key], list) else (entry[key],)
            old = struct.unpack_from(fmt, d, base + off)
            struct.pack_into(fmt, d, base + off, *new)
            if old != new:
                print('  %-13s text %2d %-11s %s -> %s' % (stem + '.sty', i, key, old, new))
    return bytes(d), len(spec)


def string_patch(data, stem, layout):
    """Write a new string for one key of one language, inside that language's own block.

    Each language is a type-1 group whose data starts with {u32 absolute offset, u32 byte
    length} per string key; the blocks are packed with no free bytes. layout.json
    "string_patch": [{"group": g, "key": k, "expect": old text, "text": new text,
    "space_from": {"key": a, "alias_to": b}}] frees room by pointing key a at key b's copy
    of the identical text (checked), then writes the new UTF-16 text in a's old bytes and
    points key k at it. Every pointer stays inside the language's own block, like stock.
    """
    patches = layout.get(stem, {}).get('string_patch', [])
    if not patches:
        return data
    d = bytearray(data)
    groups = [e for e in sty.parse(d) if e[0] == 1]
    for p in patches:
        _, goff, glen, count, _ = groups[p['group']]
        ent = lambda k: struct.unpack_from('<II', d, goff + 8 * k)
        text = lambda so, sl: bytes(d[so:so + sl]).decode('utf-16-le').rstrip('\x00')
        k, a, b = p['key'], p['space_from']['key'], p['space_from']['alias_to']
        if max(k, a, b) >= count:
            raise SystemExit('%s: string key out of range' % stem)
        if text(*ent(k)) != p['expect']:
            raise SystemExit('%s group %d key %d is %r, expected %r' % (stem, p['group'], k, text(*ent(k)), p['expect']))
        (ao, al), (bo, bl) = ent(a), ent(b)
        if (ao, al) == (bo, bl) or bytes(d[ao:ao + al]) != bytes(d[bo:bo + bl]):
            raise SystemExit('%s: keys %d and %d are not separate copies of the same text' % (stem, a, b))
        new = p['text'].encode('utf-16-le') + b'\0\0'
        if len(new) > al or not (goff <= ao and ao + al <= goff + glen):
            raise SystemExit('%s: %r (%d bytes) does not fit the %d freed bytes' % (stem, p['text'], len(new), al))
        struct.pack_into('<II', d, goff + 8 * a, bo, bl)               # a now shares b's copy
        d[ao:ao + al] = new + b'\0' * (al - len(new))                  # reuse a's old bytes
        struct.pack_into('<II', d, goff + 8 * k, ao, len(new))         # k points at the new text
        print('  %-13s language %d, string %d: %r -> %r' % (stem + '.sty', p['group'], k, p['expect'], p['text']))
    return bytes(d)


def relist(data, stem, layout):
    """Apply layout.json "listbox": {box: {"text_x": X}} to common.sty listbox rows.

    Moves the text box of every row of that listbox to x = X, keeping its right edge
    (the width shrinks or grows by the same amount). Only those two s16 fields change.
    """
    spec = layout.get(stem, {}).get('listbox', {})
    if not spec:
        return data
    import listbox
    d = bytearray(data)
    off = struct.unpack_from('<I', d, 8)[0]
    _, _, directory, _, _ = struct.unpack_from('<4sIIHH', d, off)
    start, count = struct.unpack_from('<II', d, directory + 6 * 8)
    boxes = listbox.decode(bytes(d))
    for key, change in spec.items():
        b = int(key)
        items = struct.unpack_from('<I', d, start + b * 28 + 8)[0]
        for r in range(len(boxes[b]['rows'])):
            base = items + 44 * r
            x, y, w = struct.unpack_from('<hhh', d, base + 26)
            nx = change['text_x']
            struct.pack_into('<h', d, base + 26, nx)
            struct.pack_into('<h', d, base + 30, w - (nx - x))
        print('  %-13s listbox %d: text x %d -> %d (%d rows)' % (stem + '.sty', b, x, nx, len(boxes[b]['rows'])))
    return bytes(d)


def hidden_bitmaps(data, stem, layout, theme_dir):
    """Repaint pixel areas that the .sty bitmap table does not list.

    layout.json "hidden": {stem: [{"offset", "w", "h", "from", "expect"}]}: the w*h RGB565
    words at offset must all equal "expect" (stock color) and are replaced by the pixels of
    THEME_DIR/<from>.ppm, which must be w x h. Used for the unlisted copy of the selection
    bar that common.sty keeps right after common_80 (the scrolling-text background).
    """
    spec = layout.get('hidden', {}).get(stem, [])
    if not spec:
        return data
    d = bytearray(data)
    for h in spec:
        off, w, hh = int(h['offset'], 16), h['w'], h['h']
        n = w * hh
        cur = set(struct.unpack_from('<%dH' % n, d, off))
        if cur != {int(h['expect'], 16)}:
            raise SystemExit('%s @%#x: hidden area is not plain %s (%d colors)' % (stem, off, h['expect'], len(cur)))
        pw, ph, px = sty.read_ppm(os.path.join(theme_dir, h['from'] + '.ppm'))
        if (pw, ph) != (w, hh):
            raise SystemExit('%s: %s is %dx%d, hidden area is %dx%d' % (stem, h['from'], pw, ph, w, hh))
        struct.pack_into('<%dH' % n, d, off, *sty.to_rgb565(px))
        print('  %-13s @%#x hidden area %dx%d <- %s' % (stem + '.sty', off, w, hh, h['from']))
    return bytes(d)


def binpatch(data, name, layout):
    """Apply layout.json "binpatch": {member: [{"offset", "expect", "replace"}]} (hex strings).

    Used for constants inside app code, e.g. the fill colors music.ap passes in a MIPS16
    EXTEND+LI pair. Every patch checks the exact original bytes first and keeps the length.
    """
    patches = layout.get('binpatch', {}).get(name, [])
    if not patches:
        return data
    d = bytearray(data)
    for p in patches:
        off = int(p['offset'], 16)
        exp, rep = bytes.fromhex(p['expect']), bytes.fromhex(p['replace'])
        if len(exp) != len(rep):
            raise SystemExit('%s @%#x: replacement changes the length' % (name, off))
        if bytes(d[off:off + len(exp)]) != exp:
            raise SystemExit('%s @%#x: found %s, expected %s' % (name, off, d[off:off + len(exp)].hex(), exp.hex()))
        d[off:off + len(rep)] = rep
        print('  %-13s @%#07x %s -> %s  %s' % (name, off, exp.hex(), rep.hex(), p.get('why', '')))
    return bytes(d)


def main(base_hex, theme_dir, out_hex):
    layout_path = os.path.join(theme_dir, 'layout.json')
    layout = json.load(open(layout_path)) if os.path.exists(layout_path) else {}
    known = set()
    for name in os.listdir(theme_dir):
        if name.endswith('.ppm'):
            known.add(name[:-4])
    tmp = tempfile.mkdtemp(prefix='m30build-')
    try:
        fwu_unpack.main(base_hex, os.path.join(tmp, 'base'))
        fw_dir = os.path.join(tmp, 'base', 'fw')
        repl, used = {}, set()
        for name in sorted(os.listdir(fw_dir)):
            if not name.endswith('.sty'):
                continue
            stem = name[:-4]
            old = open(os.path.join(fw_dir, name), 'rb').read()
            new, slots = repaint(old, stem, theme_dir)
            new, _ = relayout(new, stem, layout)
            new = string_patch(new, stem, layout)
            new = relist(new, stem, layout)
            new = hidden_bitmaps(new, stem, layout, theme_dir)
            used.update('%s_%s' % (stem, i) for i in slots)
            if new != old:
                p = os.path.join(tmp, 'new_' + name)
                open(p, 'wb').write(new)
                repl[name] = p
                print('  %-13s %3d bitmaps repainted' % (name, len(slots)))
        for name in sorted(layout.get('binpatch', {})):                  # constants in app code
            old = open(os.path.join(fw_dir, name), 'rb').read()
            new = binpatch(old, name, layout)
            if new != old:
                p = os.path.join(tmp, 'new_' + name)
                open(p, 'wb').write(new)
                repl[name] = p
        unused = sorted(known - used)
        if unused:
            raise SystemExit('theme files that match no bitmap slot: %s' % ', '.join(unused))
        if not repl:
            raise SystemExit('the theme changes nothing')

        os.makedirs(os.path.dirname(os.path.abspath(out_hex)), exist_ok=True)
        repack_fw.main(base_hex, os.path.join(tmp, 'base', 'dec.bin'), out_hex, repl)

        # verify: decrypt the output and compare every file with the base
        fwu_unpack.main(out_hex, os.path.join(tmp, 'out'))
        out_dir = os.path.join(tmp, 'out', 'fw')
        changed = []
        for name in sorted(os.listdir(fw_dir)):
            a = open(os.path.join(fw_dir, name), 'rb').read()
            b = open(os.path.join(out_dir, name), 'rb').read()
            if a != b:
                changed.append(name)
                if name not in repl or b != open(repl[name], 'rb').read():
                    raise SystemExit('VERIFY FAILED: %s differs unexpectedly' % name)
        if sorted(changed) != sorted(repl):
            raise SystemExit('VERIFY FAILED: changed %s, expected %s' % (changed, sorted(repl)))
        if os.path.getsize(out_hex) != os.path.getsize(base_hex):
            raise SystemExit('VERIFY FAILED: size differs from base')
        digest = hashlib.sha256(open(out_hex, 'rb').read()).hexdigest()
        print('VERIFY OK: checksums valid, only these change: %s' % ', '.join(changed))
        print('SHA-256 %s  %s' % (digest, out_hex))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:4])
