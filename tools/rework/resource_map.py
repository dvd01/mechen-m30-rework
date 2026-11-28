"""Generate docs/mappa-risorse.md: every UI bitmap of the firmware, what it is, where the
firmware draws it, and whether the theme repaints it.

usage: python -I resource_map.py FW_DIR THEME_DIR OUT.md

"Dove" is read from the style data (picture boxes with their position, listbox records,
text-box backdrops, number/time/progress widgets, unlisted twin copies); "Ruolo" comes from
ROLES below, which collects what has been worked out so far. Re-run after each change.
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'theme'))
import build_fw  # noqa: E402  (unlisted_copies)
import listbox  # noqa: E402
import sty  # noqa: E402

R = {}
R['common'] = {
    0: 'play state: none', 1: 'play state: paused', 2: 'play state: playing',
    3: 'status bar: volume speaker', **{4 + n: 'status bar: volume digit %d' % n for n in range(10)},
    14: 'big battery: charged', 15: 'big battery: low', 16: 'message: done (check)', 17: 'message: warning',
    18: 'app icon: folders', 19: 'app icon: lock', 20: 'app icon: music', 21: 'app icon: music',
    22: 'app icon: radio', 23: 'app icon: recorder', 24: 'app icon: settings', 25: 'app icon: music',
    26: 'list background', **{27 + n: 'battery level %d' % (n + 1) for n in range(5)}, 32: 'battery level 0',
    33: 'SD card present', 34: 'no card', 35: 'SD card active', 36: 'value backdrop (bar popup)',
    37: 'eraser 100x20', **{38 + n: 'check animation, frame %d' % (n + 1) for n in range(8)},
    46: 'dialog button', 47: 'dialog button', 48: 'dialog button, selected', 49: 'eraser 110x20',
    **{50 + n: 'row number %d, selected row' % (n + 1) for n in range(7)},
    **{57 + n: 'row number %d' % (n + 1) for n in range(7)},
    64: 'option check, selected row', **{65 + n: 'option check' for n in range(7)},
    72: 'folder on gray (SDK leftover, never seen; neutralized)', 73: 'row icon: folder', 74: 'row icon: song',
    75: 'row icon: folder, selected', 76: 'row icon: song, selected', 77: 'row icon: folder (variant)',
    78: 'row icon: folder (variant)', 79: 'row icon: folder (variant)', 80: 'list selection bar',
    81: 'key lock (padlock)', 82: 'key lock (padlock)', 83: 'key lock (padlock)',
    **{84 + n: '74x1 line (already background color; never seen)' for n in range(10)},
    94: 'dashed line (never seen; neutralized)', 95: 'brightness icon',
    96: 'blue bar piece (SDK leftover; neutralized)', 97: 'green bar piece (SDK leftover; neutralized)',
    98: 'blue bar piece (SDK leftover; neutralized)', 99: 'gray bar piece (SDK leftover; neutralized)',
    119: 'dark blue square (SDK leftover; neutralized)',
    100: 'small separator (date/time)', 101: 'small separator (date/time)', **{102 + n: 'big digit %d' % n for n in range(10)},
    112: 'big digit, blank', 113: 'big colon', 114: 'mute icon (popup)', 117: 'left arrow (popup)',
    115: '1x24 column of the bar popup (marker)', 116: '1x24 column of the bar popup (marker)',
    118: '1x28 column of the bar popup (marker)', 120: 'right arrow (popup)', 121: 'volume icon (popup)',
    122: 'full-screen volume popup (knob)',
    123: 'value backdrop (knob popup)', 124: 'volume/brightness bar: filled column',
    125: 'volume/brightness bar: empty column', 126: 'volume/brightness bar: base', 127: 'app icon: music',
    128: 'app icon: music', 129: 'app icon: lock', **{130 + n: 'list row background' for n in range(7)},
    137: 'scrollbar: track', 138: 'scrollbar: thumb', 139: 'scrollbar: thumb eraser', 140: 'scrollbar: short track',
    141: 'bar marker',
}
R['mainmenu'] = {0: 'menu: Now playing selected', 1: 'menu: top bar', **{2 + n: 'equalizer: preset %d' % (n + 1) for n in range(8)},
                 10: 'equalizer: knob', 11: 'equalizer: frequency labels', 12: 'equalizer: selected band marker',
                 13: 'equalizer: knob eraser', 14: 'equalizer: marker eraser', 15: 'menu: Folders selected',
                 16: 'title backdrop 320x24', 17: 'title backdrop', 18: 'backdrop 290x20', 19: 'menu: Music selected',
                 20: 'SDK orange menu (scenes 5 and 8, outside the carousel; neutralized)', 21: 'menu: Equalizer selected',
                 22: 'menu: Favorites selected', 23: 'menu: Settings selected'}
R['music'] = {0: 'cover placeholder', 1: 'eraser 118x20', 2: 'album icon', 3: 'artist icon', 4: 'fourth-row icon',
              5: 'time colon', 6: 'EQ label', 7: 'rewind', 8: 'fast forward', 9: 'eraser 20x20',
              10: 'text rows background', 11: 'repeat folder', 12: 'repeat all', 13: 'intro', 14: 'repeat one',
              15: 'repeat off', 16: 'time eraser', 17: 'progress bar: base',
              **{18 + n: 'digit %d' % n for n in range(10)}, 28: 'blank digit', 29: 'pause', 30: 'play',
              31: 'progress bar: filled column', 32: 'progress bar: empty column',
              33: 'progress bar: base (variant)', 34: 'shuffle off', 35: 'shuffle on', 36: 'track number bar',
              37: 'title icon', 38: 'track number eraser', 39: 'eraser 124x24'}
R['config'] = {0: 'boot / charging backdrop', **{1 + n: 'charging battery, frame %d' % (n + 1) for n in range(6)}}
R['logo'] = {n: 'SDK "aigo" logo, frame %d (not the logo shown at boot)' % (n + 1) for n in range(7)}
R['end'] = {0: 'power-off icon'}
R['udisk'] = {**{n: 'battery level %d' % n for n in range(6)}, 6: 'USB screen (full backdrop)',
              7: '"USB connect" label (English)', 8: '"USB connected" label (Chinese)', 9: 'player icon (hidden)',
              10: 'MSC label (hidden)', 11: 'MTP label (hidden)',
              **{12 + n: 'mode dot, %s (hidden)' % ('lit' if n % 2 == 0 else 'dark') for n in range(10)},
              22: 'text backdrop (hidden)'}
R['usound'] = {0: 'USB icon', 1: 'player icon', 2: 'MSC label', 3: 'MTP label',
               **{4 + n: 'waiting dot, %s' % ('lit' if n % 2 == 0 else 'dark') for n in range(10)}}
R['upgrade'] = {**{n: 'waiting dot, %s' % ('lit' if n % 2 == 0 else 'dark') for n in range(10)},
                10: 'upgrade bar: filled column', 11: 'upgrade bar: empty column',
                12: 'upgrade bar: base'}
R['playlist'] = {0: 'Update Playlist: value backdrop', 1: 'line 320x3', 2: 'Update Playlist: label backdrop',
                 3: 'Update Playlist: band', **{4 + n: 'Update Playlist: activity indicator, frame %d (looped)' % (n + 1) for n in range(7)},
                 11: 'Update Playlist: idle indicator', 12: 'line 1x3', 13: 'line 320x3'}


def pic(v):
    return None if v == 0xFFFF else (v - 0x8000 if v >= 0x8000 else v)


def uses(fw_dir):
    """{(stem, index): [where...]} from picture boxes, text backdrops, widgets, listboxes."""
    out = {}

    def add(stem, i, where):
        out.setdefault((stem, i), []).append(where)

    for name in sorted(os.listdir(fw_dir)):
        if not name.endswith('.sty'):
            continue
        stem = name[:-4]
        d = open(os.path.join(fw_dir, name), 'rb').read()
        nbit = len(sty.bitmaps(d))
        off = struct.unpack_from('<I', d, 8)[0]
        if d[off:off + 4] != b'sty\0':
            continue
        directory = struct.unpack_from('<I', d, off + 8)[0]
        g = list(struct.iter_unpack('<II', d[directory:directory + 88]))
        st, c = g[1]
        for k in range(c):
            _, x, y, _, n, *fr = struct.unpack_from('<HhhBB12H', d, st + k * 32)
            for f in fr[:n]:
                p = pic(f)
                if p is None:
                    continue
                add('common' if f >= 0x8000 else stem, p, 'picture box %s.%d at (%d,%d)' % (stem, k, x, y))
        st, c = g[2]
        for k in range(c):
            _, x, y, w, h, bx, by, back, ink, fl = struct.unpack_from('<HhhHHhhHHH', d, st + k * 20)
            if back >= 0x8000 and back != 0xFFFF:
                add('common', back - 0x8000, 'text backdrop %s.%d at (%d,%d)' % (stem, k, bx, by))
            elif back < nbit:
                add(stem, back, 'text backdrop %s.%d at (%d,%d)' % (stem, k, bx, by))
        if stem == 'music':
            num = struct.unpack_from('<hhHHHH', d, g[3][0])
            for n in range(10):
                add(stem, num[4] + n, 'number/time digits')
            prog = struct.unpack_from('<HhhHHH', d, g[5][0])
            for p, what in zip(prog[3:], ('base', 'filled', 'empty')):
                add(stem, p, 'progress (%s) at (%d,%d)' % (what, prog[1], prog[2]))
        if stem == 'common':
            for b in listbox.decode(d):
                add('common', b['background'], 'listbox %d background' % b['index'])
                r = b['rows'][0]
                for p in r['icon'] + r['bar'] + r['mark'] + [b['scrollbar']['track'], b['scrollbar']['thumb'], b['scrollbar']['thumb_alt']]:
                    if p is not None:
                        add('common', p, 'listbox %d' % b['index'])
            st5, c5 = g[5]
            for k in range(c5):
                f = struct.unpack_from('<HhhhHH', d, st5 + 36 * k)
                for p, what in ((f[0], 'base'), (f[4], 'filled'), (f[5], 'empty')):
                    if pic(p) is not None:
                        add('common', pic(p), 'level bar %d (%s) at (%d,%d)' % (k, what, f[1], f[2]))
    return out


def main(fw_dir, theme_dir, out_md):
    where = uses(fw_dir)
    themed = {n[:-4] for n in os.listdir(theme_dir) if n.endswith('.ppm')} if os.path.isdir(theme_dir) else set()
    lines = ['# UI bitmap map', '',
             'Generated by `tools/rework/resource_map.py` from the base firmware: **do not edit by hand**, regenerate it.', '',
             'For each bitmap: index (the theme and `build_fw.py` call it `<file>_<index>`), size, '
             'role (as far as it is understood), where the firmware draws it according to the style data, '
             'and whether the theme repaints it. An empty "Where" means the bitmap is drawn directly by '
             'the code, or not used.', '']
    order = ['common', 'mainmenu', 'music', 'playlist', 'config', 'logo', 'end', 'udisk', 'usound', 'upgrade']
    for stem in order:
        path = os.path.join(fw_dir, stem + '.sty')
        if not os.path.exists(path):
            continue
        d = open(path, 'rb').read()
        bms = sty.bitmaps(d)
        twins = build_fw.unlisted_copies(d)
        done = sum(1 for i, *_ in bms if '%s_%d' % (stem, i) in themed)
        lines += ['## %s.sty · %d bitmaps · %d in the theme' % (stem, len(bms), done), '',
                  '| # | Size | Role | Where | Theme |', '|---|---|---|---|---|']
        for i, off, ln, w, h in bms:
            w_ = '; '.join(sorted(set(where.get((stem, i), []))))
            if i in twins:
                w_ += ('; ' if w_ else '') + 'hidden copy at %#x' % twins[i]
            mark = 'yes' if '%s_%d' % (stem, i) in themed else ''
            lines.append('| %d | %dx%d | %s | %s | %s |' % (i, w, h, R.get(stem, {}).get(i, ''), w_, mark))
        lines.append('')
    open(out_md, 'w', encoding='utf-8').write('\n'.join(lines))
    print('wrote', out_md)


if __name__ == '__main__':
    main(*sys.argv[1:4])
