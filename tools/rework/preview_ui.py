"""Render M30 list screens from the real firmware bitmaps and listbox geometry.

usage: python -I preview_ui.py FW_DIR OUT_DIR [THEME_DIR]

Writes OUT_DIR/list_<box>.png for the 7 list styles, list_0_scroll.png (a scrolling name)
and np_*.png (now playing with and without cover).

FW_DIR is an unpacked fw/ folder (fwu_unpack.py). Bitmaps come from its .sty files,
replaced by THEME_DIR/<stem>_<i>.ppm when a theme is given, and are shown after the
RGB565 rounding the panel applies. Positions come from the listbox records of
common.sty (listbox.py) and the status-bar picture boxes. Only the text is approximate:
it is drawn with a desktop font at the box positions and colors the firmware uses.
"""
import json
import math
import os
import struct
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'theme'))
import listbox  # noqa: E402
import sty  # noqa: E402

FONT_PATHS = [r'C:\Windows\Fonts\segoeui.ttf', r'C:\Windows\Fonts\arial.ttf']


def rgb565(v):
    return (sty.up((v >> 11) & 31, 5), sty.up((v >> 5) & 63, 6), sty.up(v & 31, 5))


class Bitmaps:
    """(stem, index) -> RGB image, from the firmware with optional theme overrides."""

    def __init__(self, fw_dir, theme_dir=None):
        self.fw_dir, self.theme_dir, self.cache = fw_dir, theme_dir, {}
        self.raw = {}

    def get(self, stem, i):
        key = (stem, i)
        if key in self.cache:
            return self.cache[key]
        img = None
        if self.theme_dir:
            p = os.path.join(self.theme_dir, '%s_%d.ppm' % (stem, i))
            if os.path.exists(p):
                w, h, px = sty.read_ppm(p)
                words = sty.to_rgb565(px)                       # what the panel will show
                img = Image.frombytes('RGB', (w, h), sty.to_rgb888(words))
        if img is None:
            if stem not in self.raw:
                d = open(os.path.join(self.fw_dir, stem + '.sty'), 'rb').read()
                self.raw[stem] = (d, {e[0]: e for e in sty.bitmaps(d)})
            d, table = self.raw[stem]
            _, off, ln, w, h = table[i]
            img = Image.frombytes('RGB', (w, h), sty.to_rgb888(struct.unpack('<%dH' % (ln // 2), d[off:off + ln])))
        self.cache[key] = img
        return img


def font(size):
    for p in FONT_PATHS:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


VOLUME = '20'


def status_bar(img, bm, title, f_title, playing=True, battery=5):
    """Top bar: volume speaker common_3 + digit bitmaps common_4..13 (drawn by code; position
    read off device photos), card (247,0) frames 34/33/35, play state (267,0) frames 0/1/2,
    battery (287,0) frames 32,27,28,29,30,31 (picture boxes 2, 3, 1 of common.sty)."""
    img.paste(bm.get('common', 3), (4, 3))
    x = 25
    for ch in VOLUME:
        g = bm.get('common', 4 + int(ch)); img.paste(g, (x, 7)); x += g.width
    img.paste(bm.get('common', 35), (247, 0))
    img.paste(bm.get('common', 2 if playing else 1), (267, 0))
    img.paste(bm.get('common', [32, 27, 28, 29, 30, 31][battery]), (287, 0))
    if title:
        d = ImageDraw.Draw(img)
        w = d.textlength(title, font=f_title)
        d.text((160 - w / 2, 5), title, font=f_title, fill=(255, 255, 255))


def render_level_popup(bm, kind='volume', level=0.6, value='20', under=None):
    """Scenes 19 (volume) and 22 (brightness) of common.sty, drawn over the current screen:
    bar = base common_126 at (50,105) + 1x24 columns common_124 (filled) / common_125 (empty),
    arrows common_117 (18,105) / common_120 (278,105), icon common_121 / common_95 and the
    value in a text box cleared with common_36."""
    img = under.copy() if under is not None else Image.new('RGB', (320, 240), (25, 24, 25))
    base = bm.get('common', 126)
    img.paste(base, (50, 105))
    cut = int(base.width * level)
    for xx in range(base.width):
        img.paste(bm.get('common', 124 if xx < cut else 125), (50 + xx, 105))
    img.paste(bm.get('common', 117), (18, 105))
    img.paste(bm.get('common', 120), (278, 105))
    if kind == 'volume':
        img.paste(bm.get('common', 121), (115, 160))
        img.paste(bm.get('common', 36), (158, 163))
        ImageDraw.Draw(img).text((160, 164), value, font=font(15), fill=(255, 255, 255))
    else:
        img.paste(bm.get('common', 95), (151, 163))
        ImageDraw.Draw(img).text((185, 166), value, font=font(15), fill=(255, 255, 255))
    return img


def render_eq(bm, frame, name, knobs=None, moved_from=None, marker=None, marker_from=None):
    """Equalizer (mainmenu scene 9): top bar mainmenu_16, graph frame at (0,24), bottom strip
    mainmenu_11 at (0,174) with the preset name in text box 17 (50,204) 220x24. For the custom
    EQ the code pastes knob mainmenu_10 (17x10) per band and erases a moved one with
    mainmenu_13: `moved_from` simulates that, to show the patch leaves no mark."""
    img = Image.new('RGB', (320, 240), (25, 24, 25))
    img.paste(bm.get('mainmenu', 16), (0, 0))
    img.paste(bm.get('mainmenu', frame), (0, 24))
    for k, y in enumerate(moved_from or []):
        img.paste(bm.get('mainmenu', 13), (46 + 40 * k - 8, 24 + y - 5))
    for k, y in enumerate(knobs or []):
        img.paste(bm.get('mainmenu', 10), (46 + 40 * k - 8, 24 + y - 5))
    if marker_from is not None:                      # the selection left this band: eraser
        img.paste(bm.get('mainmenu', 14), (46 + 40 * marker_from - 5, 24 + 1))
    if marker is not None:                           # selected band marker (measured on device)
        img.paste(bm.get('mainmenu', 12), (46 + 40 * marker - 5, 24 + 1))
    img.paste(bm.get('mainmenu', 11), (0, 174))
    d = ImageDraw.Draw(img)
    w = d.textlength(name, font=font(15))
    d.text((160 - w / 2, 206), name, font=font(15), fill=(255, 255, 255))
    status_bar(img, bm, 'Equalizer', font(15))
    return img


def render_create_list(bm, under, done=3, label='Update Playlist...', value='43%', label_x=20, value_x=180):
    """playlist.sty scene 0 over the current screen: band playlist_3 at (0,90), progress frame
    playlist_4..10 (or 11 for none) at (107,124), label (text 1, stock x 20) on playlist_2,
    value (text 0, stock x 180) on playlist_0."""
    img = under.copy()
    img.paste(bm.get('playlist', 3), (0, 90))
    img.paste(bm.get('playlist', 2), (label_x, 96))
    img.paste(bm.get('playlist', 0), (value_x, 96))
    img.paste(bm.get('playlist', 3 + done if done else 11), (107, 124))
    d = ImageDraw.Draw(img)
    d.text((label_x, 96), label, font=font(14), fill=(255, 255, 255))
    d.text((value_x, 96), value, font=font(14), fill=(255, 255, 255))
    return img


def render_power_off(bm):
    img = Image.new('RGB', (320, 240), (0, 0, 0))     # the power-off screen is black
    img.paste(bm.get('end', 0), (120, 80))
    return img


def render_charging(bm, frame=4):
    img = bm.get('config', 0).copy()
    img.paste(bm.get('config', frame), (90, 30))
    return img


BG_RGB = (25, 24, 25)


def centered(d, cx, y, text, size, fill=(255, 255, 255)):
    f = font(size)
    d.text((cx - d.textlength(text, font=f) / 2, y), text, font=f, fill=fill)


def render_message(bm, icon=16, text='Format complete'):
    """common scene 2: icon common_16 / 17 at (131,91), text box (50,171) 240x20."""
    img = Image.new('RGB', (320, 240), BG_RGB)
    img.paste(bm.get('common', icon), (131, 91))
    centered(ImageDraw.Draw(img), 170, 171, text, 15)
    status_bar(img, bm, '', None)
    return img


def render_done(bm, frame=8, text='Completato'):
    """common scene 21: check animation common_38..45 at (140,50), text box (80,110) 160x40."""
    img = Image.new('RGB', (320, 240), BG_RGB)
    img.paste(bm.get('common', 37 + frame), (140, 50))
    centered(ImageDraw.Draw(img), 160, 118, text, 15)
    return img


def render_key_lock(bm, slot=83):
    img = Image.new('RGB', (320, 240), BG_RGB)
    img.paste(bm.get('common', slot), (70, 30))
    return img


def render_buttons(bm, text='Restore factory settings?', labels=('Yes', 'No'), selected=0):
    """Two-button question. Button bitmaps are common_46/47 and 48 (selected); their place on
    screen is not decoded yet, so they are shown side by side at the bottom."""
    img = Image.new('RGB', (320, 240), BG_RGB)
    d = ImageDraw.Draw(img)
    img.paste(bm.get('common', 17), (131, 50))
    centered(d, 160, 125, text, 15)
    for k, lab in enumerate(labels):
        x = 10 + k * 152
        img.paste(bm.get('common', 48 if k == selected else 46), (x, 180))
        centered(d, x + 74, 189, lab, 15)
    return img


def render_clock(bm, text='12:45'):
    """Time editor: big digits common_102..111 (18x28) and colon common_113."""
    img = Image.new('RGB', (320, 240), BG_RGB)
    x = 160 - (len(text.replace(':', '')) * 18 + text.count(':') * 8) // 2
    for ch in text:
        g = bm.get('common', 113 if ch == ':' else 102 + int(ch))
        img.paste(g, (x, 106 if ch != ':' else 108))
        x += g.width
    status_bar(img, bm, 'Date and time', font(15))
    return img


def render_usb(bm, lit=None):
    img = bm.get('udisk', 6).copy()
    img.paste(bm.get('udisk', 7), (182, 136))
    img.paste(bm.get('udisk', 5), (287, 0))
    return img


def render_usound(bm, lit=2):
    img = Image.new('RGB', (320, 240), BG_RGB)
    img.paste(bm.get('usound', 0), (11, 4))
    img.paste(bm.get('usound', 1), (43, 144))
    img.paste(bm.get('usound', 2), (134, 96))
    d = ImageDraw.Draw(img)
    centered(d, 172, 58, 'USB audio', 15)
    for k in range(5):
        img.paste(bm.get('usound', 4 + 2 * k + (0 if k == lit else 1)), (235 - 30 * k, 177))
    return img


def render_upgrade(bm, lit=1, progress=0.4):
    img = Image.new('RGB', (320, 240), BG_RGB)
    d = ImageDraw.Draw(img)
    centered(d, 160, 40, 'Upgrade', 15)
    centered(d, 160, 118, 'Do not turn off the player', 15)
    for k in range(5):
        img.paste(bm.get('upgrade', 2 * k + (0 if k == lit else 1)), (72 + 40 * k, 185))
    base = bm.get('upgrade', 12)                   # position assumed: the code draws the bar
    img.paste(base, (22, 160))
    for xx in range(int(base.width * progress)):
        img.paste(bm.get('upgrade', 10), (22 + xx, 160))
    return img


def li_color(hex4):
    """RGB565 value of an 'EXTEND; LI' byte pair as written in layout.json binpatch."""
    b = bytes.fromhex(hex4)
    a, c = int.from_bytes(b[0:2], 'little'), int.from_bytes(b[2:4], 'little')
    return ((a & 0x1F) << 11) | (((a >> 5) & 0x3F) << 5) | (c & 0x1F)


def knob_arc_colors(lay):
    full, rest = 0xD2A2, 0x4A69                      # stock
    for patches in lay.get('binpatch', {}).values():
        for p in patches:
            if 'filled' in p.get('why', ''):
                full = li_color(p['replace'])
            elif 'empty' in p.get('why', ''):
                rest = li_color(p['replace'])
    return rgb565(full), rgb565(rest)


def render_knob_popup(bm, value='20', box=(142, 38, 36, 20), level=0.6, colors=None):
    """Scene 23 of common.sty: full-screen common_122, the level arc the code draws over it
    (point table in drv_ui.drv: circle center (160,120), radius 60, open at the bottom between
    (140,177) and (180,177)) and the value in text box 6 (stock at (142,38)) on common_123."""
    img = bm.get('common', 122).copy()
    full, rest = colors or (rgb565(0xD2A2), rgb565(0x4A69))
    d0 = ImageDraw.Draw(img)
    cx, cy, r = 160, 120, 60
    start = math.degrees(math.atan2(-(177 - 120), 140 - 160)) % 360          # 250.7 deg
    sweep = 2 * (start - 180) + 180                                           # 321.3 deg
    steps = 320
    for k in range(steps):
        a = math.radians(start - sweep * k / steps)
        col = full if k / steps < level else rest
        x, y = cx + r * math.cos(a), cy - r * math.sin(a)
        d0.ellipse((x - 1.5, y - 1.5, x + 1.5, y + 1.5), fill=col)
    x, y, w, h = box
    img.paste(bm.get('common', 123), (x, y))
    d = ImageDraw.Draw(img)
    tw = d.textlength(value, font=font(15))
    d.text((x + w / 2 - tw / 2, y + 1), value, font=font(15), fill=(255, 255, 255))
    return img


def render_list(bm, box, items, selected=0, title='', marked=None, scroll=0.0, header=None,
                file_rows=(), numbered=False, marquee=0):
    """One list screen. items: row texts; marked: row index showing the option mark."""
    img = bm.get('common', box['background']).copy()
    d = ImageDraw.Draw(img)
    f = font(15)
    if header is not None:                           # listbox 4: a header line above the rows
        hx, hy, hw, hh = box['head'][:4]
        d.text((hx + 5, hy), header, font=f, fill=rgb565(0xC618))
    for k, text in enumerate(items[:len(box['rows'])]):
        r = box['rows'][k]
        sel = k == selected
        dy = k * listbox.ROW_PITCH
        bar = r['bar'][1 if sel else 0]
        if bar is not None:
            img.paste(bm.get('common', bar), (r['bar_at'][0], r['bar_at'][1] + dy))
        icon = r['icon'][1 if sel else 0]
        if icon is not None:
            if numbered:                             # numbered rows use one bitmap per row
                icon += k
            elif k in file_rows:                     # files: the music-note variant
                icon = {73: 74, 75: 76}.get(icon, icon)
            img.paste(bm.get('common', icon), (r['icon_at'][0], r['icon_at'][1] + dy))
        if marked == k and r['mark'][1 if sel else 0] is not None:
            img.paste(bm.get('common', r['mark'][1 if sel else 0]), (r['mark_at'][0], r['mark_at'][1] + dy))
        tx, ty, tw, th = r['text']
        color = int(r['color'][1 if sel else 0][1:], 16)
        if sel and marquee:
            # a scrolling long name: the firmware clears the text box with the 1x24 column
            # common_124 tiled across it, then draws the text shifted left by the offset
            col = bm.get('common', 124)
            for x in range(tx, tx + tw):
                img.paste(col, (x, ty + dy - 4))
        clip = Image.new('RGB', (tw, th + 4))
        clip.paste(img.crop((tx, ty + dy - 2, tx + tw, ty + dy + th + 2)))
        ImageDraw.Draw(clip).text((-marquee if sel else 0, -1), text, font=f, fill=rgb565(color))
        img.paste(clip, (tx, ty + dy - 2))
    sb = box['scrollbar']
    if sb['track'] is not None:
        img.paste(bm.get('common', sb['track']), (sb['x'], sb['y']))
        img.paste(bm.get('common', sb['thumb']), (sb['thumb_x'], sb['thumb_y'] + int(sb['travel'] * scroll)))
    status_bar(img, bm, title, font(15))
    return img


# Sample content for each listbox type (which app uses which box is inferred from its parts).
SAMPLES = [
    (0, 'Cartelle (icone cartella/brano)', dict(title='Folder view', file_rows=(4, 5, 6), selected=2, scroll=0.1,
        items=['Arctic Monkeys', 'Bon Iver', 'Daft Punk', 'Fleetwood Mac', '01 - Intro.flac', '02 - Midnight City.flac', '03 - Reunion.mp3'])),
    (1, 'Menu senza icone', dict(title='Setting', selected=1, scroll=0.3,
        items=['Language', 'Display', 'Sleep timer', 'Date and time', 'Information', 'Format device', 'Factory settings'])),
    (2, 'Opzioni con spunta', dict(title='Repeat mode', selected=1, marked=3, scroll=0.0,
        items=['Repeat off', 'Repeat one', 'Repeat folder', 'Repeat all', 'Shuffle', 'Intro', 'Play speed'])),
    (3, 'Lista numerata', dict(title='My favorite', selected=0, numbered=True, scroll=0.0,
        items=['Midnight City', 'Reunion', 'Wait', 'Outro', 'Steve McQueen', 'Claudia Lewis', 'Echoes of Mine'])),
    (4, 'Lista con intestazione', dict(title='Artist', header='M83', selected=1, scroll=0.2,
        items=['Hurry Up, We\'re Dreaming', 'Saturdays = Youth', 'Junk', 'Dead Cities', 'Before the Dawn', 'Digital Shades'])),
    (5, 'Lista larga', dict(title='All songs', selected=3, scroll=0.6,
        items=['A Real Hero', 'Bloodbuzz Ohio', 'Cherry-coloured Funk', 'Digital Love', 'Electric Feel', 'Fade Into You', 'Gold Lion'])),
    (6, 'Variante (barra 131, spunta 66)', dict(title='Equalizer', selected=0, marked=2,
        items=['Normal', 'Rock', 'Pop', 'Classical', 'Jazz', 'Custom'])),
]
# A long name scrolling on the selected row (marquee), in the folder view.
MARQUEE = (0, 'Nome lungo che scorre', dict(title='Folder view', file_rows=(3, 4, 5, 6), selected=3, marquee=60,
    items=['Arctic Monkeys', 'Bon Iver', 'Daft Punk', '04 - Hurry Up, We\'re Dreaming (Extended Version).flac',
           '05 - Midnight City.flac', '06 - Reunion.mp3', '07 - Wait.mp3']))


def style_groups(data):
    off = struct.unpack_from('<I', data, 8)[0]
    _, _, directory, _, _ = struct.unpack_from('<4sIIHH', data, off)
    return list(struct.iter_unpack('<II', data[directory:directory + 88]))


def music_layout(data, layout=None):
    """Picture boxes, text boxes, number/time/progress widgets of music.sty (scene 0)."""
    g = style_groups(data)
    pics = []
    st, c = g[1]
    for i in range(c):
        _, x, y, _, n, *frames = struct.unpack_from('<HhhBB12H', data, st + i * 32)
        pics.append((x, y, list(frames[:n])))
    texts = []
    st, c = g[2]
    for i in range(c):
        _, x, y, w, h, bx, by, back, ink, flags = struct.unpack_from('<HhhHHhhHHH', data, st + i * 20)
        texts.append(dict(box=[x, y, w, h], at=[bx, by], back=back, ink=ink))
    for i, e in (layout or {}).get('music', {}).get('text', {}).items():     # theme text edits
        t = texts[int(i)]
        if 'box' in e: t['box'] = e['box']
        if 'backdrop_at' in e: t['at'] = e['backdrop_at']
        if 'back' in e: t['back'] = e['back']
        if 'ink' in e: t['ink'] = e['ink']
    num = struct.unpack_from('<hhHHHH', data, g[3][0])
    times = [struct.unpack_from('<hhHHHH', data, g[4][0] + 36 * i) for i in range(g[4][1])]
    erasers = [struct.unpack_from('<h', data, g[4][0] + 36 * i + 30)[0] for i in range(g[4][1])]
    prog = struct.unpack_from('<HhhHHH', data, g[5][0])
    return dict(pics=pics, texts=texts, number=num, number_eraser=38, times=times, time_erasers=erasers, progress=prog)


def digits(img, bm, x, y, text, first, sep_colon, sep_slash):
    for ch in text:
        if ch.isdigit():
            g = bm.get('music', first + int(ch)); img.paste(g, (x, y)); x += g.width
        else:
            g = bm.get('music', sep_colon if ch == ':' else sep_slash); img.paste(g, (x, y)); x += g.width


def render_now_playing(bm, lay, rows, cover=None, eq='Normal', track='3/18', elapsed='01:42', total='04:03',
                       progress=0.42, playing=True, shuffle=True, repeat=2):
    img = Image.new('RGB', (320, 240), (25, 24, 25))
    status_bar(img, bm, '', font(15))
    d = ImageDraw.Draw(img)
    f = font(15)
    P = lay['pics']
    # top bar: repeat mode (box 0, frames 15,14,12,13,11) and shuffle (box 1, frames 34 off / 35 on)
    img.paste(bm.get('music', P[0][2][repeat]), (P[0][0], P[0][1]))
    img.paste(bm.get('music', P[1][2][1 if shuffle else 0]), (P[1][0], P[1][1]))
    t5 = lay['texts'][5]                                    # "EQ:" backdrop + preset name
    img.paste(bm.get('music', t5['back']), tuple(t5['at']))
    d.text((t5['box'][0], t5['box'][1] + 1), eq, font=f, fill=rgb565(t5['ink']))
    # album art: the placeholder, or a cover drawn over the same 150x150 box
    img.paste(cover if cover is not None else bm.get('music', P[2][2][0]), (P[2][0], P[2][1]))
    # info rows: icon picture boxes 7, 6, 5, 8 and text boxes 1..4 (each cleared with its backdrop)
    for pi, ti, text in zip((7, 6, 5, 8), (1, 2, 3, 4), rows):
        x, y, fr = P[pi]
        img.paste(bm.get('music', fr[0]), (x, y))
        t = lay['texts'][ti]
        img.paste(bm.get('music', t['back']), tuple(t['at']))
        bx, by, bw, bh = t['box']
        clip = Image.new('RGB', (bw, bh)); clip.paste(img.crop((bx, by, bx + bw, by + bh)))
        ImageDraw.Draw(clip).text((0, 0), text, font=f, fill=rgb565(t['ink']))
        img.paste(clip, (bx, by))
    # play state (box 4: frames 30 play, 29 pause, 8, 7)
    x, y, fr = P[4]
    img.paste(bm.get('music', fr[1] if playing else fr[0]), (x, y))
    # track number and times: eraser bitmap, then digit bitmaps (music_18..27, ':' 5, '/' 36)
    nx, ny = lay['number'][:2]
    img.paste(bm.get('music', lay['number_eraser']), (nx, ny))
    digits(img, bm, nx, ny, track, 18, 5, 36)
    for (tx, ty, *_), er, text in zip(lay['times'], lay['time_erasers'], (elapsed, total)):
        img.paste(bm.get('music', er), (tx, ty))
        digits(img, bm, tx, ty, text, 18, 5, 36)
    # progress: base track, then the fill column over the elapsed part, the empty column after it
    base, px, py, trk, fill, empty = lay['progress']
    track_img = bm.get('music', trk)
    img.paste(track_img, (px, py))
    cut = int(track_img.width * progress)
    for xx in range(track_img.width):
        img.paste(bm.get('music', fill if xx < cut else empty), (px + xx, py))
    return img


def sample_cover():
    img = Image.new('RGB', (150, 150))
    d = ImageDraw.Draw(img)
    for yy in range(150):
        t = yy / 149
        d.line([(0, yy), (149, yy)], fill=(int(240 - 150 * t), int(120 - 60 * t), int(90 + 60 * t)))
    d.ellipse((41, 41, 109, 109), outline=(255, 255, 255), width=2)
    return img


def main(fw_dir, out_dir, theme_dir=None):
    os.makedirs(out_dir, exist_ok=True)
    boxes = listbox.decode(open(os.path.join(fw_dir, 'common.sty'), 'rb').read())
    lay_path = os.path.join(theme_dir, 'layout.json') if theme_dir else None
    if lay_path and os.path.exists(lay_path):               # same listbox edits build_fw.py applies
        for b, change in json.load(open(lay_path)).get('common', {}).get('listbox', {}).items():
            for r in boxes[int(b)]['rows']:
                x, y, w, h = r['text']
                r['text'] = [change['text_x'], y, w - (change['text_x'] - x), h]
    bm = Bitmaps(fw_dir, theme_dir)
    for idx, label, kw in SAMPLES:
        img = render_list(bm, boxes[idx], **kw)
        img.save(os.path.join(out_dir, 'list_%d.png' % idx))
    idx, _, kw = MARQUEE
    render_list(bm, boxes[idx], **kw).save(os.path.join(out_dir, 'list_0_scroll.png'))
    # now playing
    lay = json.load(open(lay_path)) if lay_path and os.path.exists(lay_path) else {}
    music = music_layout(open(os.path.join(fw_dir, 'music.sty'), 'rb').read(), lay)
    rows = ['Midnight City', 'M83', "Hurry Up, We're Dreaming", 'Electronic']
    render_now_playing(bm, music, rows, cover=sample_cover(), elapsed='0:01:42', total='0:04:03') \
        .save(os.path.join(out_dir, 'np_1_cover.png'))
    render_now_playing(bm, music, rows, playing=False, shuffle=False, repeat=0, progress=0.1,
                       elapsed='0:00:21', total='0:04:03').save(os.path.join(out_dir, 'np_2_no_cover.png'))
    print('rendered now playing to', out_dir)
    # volume / brightness popups, over the folder list as the backdrop
    under = render_list(bm, boxes[0], **SAMPLES[0][2])
    render_level_popup(bm, 'volume', 0.6, '20', under).save(os.path.join(out_dir, 'vol_1_bar.png'))
    render_level_popup(bm, 'brightness', 0.8, '4', under).save(os.path.join(out_dir, 'vol_2_brightness.png'))
    knob_box = tuple(lay.get('common', {}).get('text', {}).get('6', {}).get('box', (142, 38, 36, 20)))
    render_knob_popup(bm, '20', knob_box, 0.6, knob_arc_colors(lay)).save(os.path.join(out_dir, 'vol_3_knob.png'))
    print('rendered popups to', out_dir)
    render_eq(bm, 3, 'Rock').save(os.path.join(out_dir, 'eq_1_preset.png'))
    render_eq(bm, 9, 'Custom', knobs=[38, 60, 78, 89, 78, 60, 28],
              moved_from=[78, 78, 78, 78, 100, 78, 78], marker=0, marker_from=2) \
        .save(os.path.join(out_dir, 'eq_2_custom.png'))
    print('rendered equalizer to', out_dir)
    under_settings = render_list(bm, boxes[1], **SAMPLES[1][2])
    pl = lay.get('playlist', {}).get('text', {})
    render_create_list(bm, under_settings, label_x=pl.get('1', {}).get('box', [20])[0],
                       value_x=pl.get('0', {}).get('box', [180])[0]).save(os.path.join(out_dir, 'sys_1_update_playlist.png'))
    render_power_off(bm).save(os.path.join(out_dir, 'sys_2_power_off.png'))
    render_charging(bm, 4).save(os.path.join(out_dir, 'sys_3_charging.png'))
    render_message(bm, 16).save(os.path.join(out_dir, 'msg_1_ok.png'))
    render_message(bm, 17, 'No card').save(os.path.join(out_dir, 'msg_2_warning.png'))
    render_done(bm).save(os.path.join(out_dir, 'msg_3_done.png'))
    render_buttons(bm).save(os.path.join(out_dir, 'msg_4_question.png'))
    render_key_lock(bm, 83).save(os.path.join(out_dir, 'msg_5_lock.png'))
    render_key_lock(bm, 81).save(os.path.join(out_dir, 'msg_6_unlock.png'))
    render_clock(bm).save(os.path.join(out_dir, 'msg_7_clock.png'))
    render_usb(bm).save(os.path.join(out_dir, 'usb_1_disk.png'))
    render_usound(bm).save(os.path.join(out_dir, 'usb_2_audio.png'))
    render_upgrade(bm).save(os.path.join(out_dir, 'usb_3_upgrade.png'))
    print('rendered system screens to', out_dir)
    print('rendered %d list screens to %s%s' % (len(SAMPLES), out_dir, ' (theme %s)' % theme_dir if theme_dir else ''))


if __name__ == '__main__':
    main(*sys.argv[1:4])
