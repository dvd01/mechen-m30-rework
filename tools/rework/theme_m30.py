"""Draw the MECHEN M30 Rework theme bitmaps.

usage: python -I tools/rework/theme_m30.py themes/m30-rework [PREVIEW_DIR] [--diag]

Writes THEME_DIR/<sty-stem>_<index>.ppm and THEME_DIR/layout.json (text boxes, listbox
text, strings and checked code constants), which build.sh --theme applies through
tools/theme/layout.py after every code patch; with PREVIEW_DIR, the same images as PNG
plus full-screen previews. Needs Pillow and PyMuPDF.

On this branch the theme targets entropiee12's main: it leaves out the 0.1.0 "always
manual" indexing patch (main has Settings > Library indexing, Manual by default) and the
0.1.0 version strings (main has its own version patch, docs/versioning.md).

Every bitmap is drawn as SVG in screen coordinates and rasterised at its exact slot size
with PyMuPDF. The theme background is #191819, the stock UI base color, so stock icons that
are not repainted yet still sit on a matching background.
"""
import json
import math
import os
import sys

import pymupdf
from PIL import Image, ImageDraw, ImageFont

# ---------- palette ----------
BG = '#191819'      # stock base color: every unthemed icon has this background
SURF = '#252425'    # wheel ring, cards
SURF2 = '#302f30'   # knob
FAINT = '#4f4e4f'   # far icons, idle ticks
DIM = '#8c8c8c'     # near icons
TEXT = '#ffffff'
ACC = '#2fd27a'     # green accent
ON_ACC = '#0b2416'  # icon color on the accent

# ---------- icons (24x24 grid, stroked) ----------
ICON = {
    'music':  '<path d="M9 18V5l11-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="17" cy="16" r="3"/>',
    'folder': '<path d="M3 6.5A1.5 1.5 0 0 1 4.5 5H9l2 2.5h8.5A1.5 1.5 0 0 1 21 9v9.5a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 18.5z"/>',
    'heart':  '<path d="M12 20s-7.5-4.6-7.5-10.2A4.3 4.3 0 0 1 12 7.2a4.3 4.3 0 0 1 7.5 2.6C19.5 15.4 12 20 12 20z"/>',
    'eq':     '<path d="M5 4v16M12 4v16M19 4v16"/><circle cx="5" cy="14" r="2" fill="currentColor"/>'
              '<circle cx="12" cy="8" r="2" fill="currentColor"/><circle cx="19" cy="16" r="2" fill="currentColor"/>',
    'play2':  '<circle cx="12" cy="12" r="9"/><path d="M10 8.5v7l5.5-3.5z" fill="currentColor"/>',
    # cog outline with eight teeth (the earlier spokes + ring read as a ship's wheel)
    'gear':   '<circle cx="12" cy="12" r="3.2"/>'
              '<path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 '
              '1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1'
              '-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9'
              'a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51'
              'V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06a1.65 '
              '1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
}

# Main menu items in the order of the stock dial (clockwise), with the mainmenu.sty slot
# that shows each one selected.
ITEMS = [('music', 19), ('gear', 23), ('play2', 0), ('heart', 22), ('eq', 21), ('folder', 15)]


def icon(name, cx, cy, size, color, sw=1.6):
    s = size / 24.0
    body = ICON[name].replace('currentColor', color)
    return ('<g transform="translate(%.2f %.2f) scale(%.4f)" fill="none" stroke="%s" stroke-width="%.3f" '
            'stroke-linecap="round" stroke-linejoin="round">%s</g>' % (cx - size / 2, cy - size / 2, s, color, sw / s, body))


SS = 4   # supersampling: draw at 4x and box-filter down, for smooth curved edges


def render(svg_body, x, y, w, h):
    """Rasterise the screen-coordinate SVG region (x, y, w, h) to a w x h RGB image.

    The SVG is drawn at SS times the size and averaged down, so each edge pixel gets a
    coverage-weighted color (up to SS*SS levels) instead of the renderer's single AA step.
    """
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="%d %d %d %d" width="%d" height="%d">%s</svg>'
           % (x, y, w, h, w * SS, h * SS, svg_body))
    pix = pymupdf.open(stream=svg.encode(), filetype='svg')[0].get_pixmap(alpha=False)
    if (pix.width, pix.height) != (w * SS, h * SS):
        raise SystemExit('render size %dx%d, expected %dx%d' % (pix.width, pix.height, w * SS, h * SS))
    big = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
    return big.reduce(SS)


# ---------- main menu: large carousel ----------
# The item name is the firmware's own localized title in the top bar. On every wheel step the
# firmware briefly repaints a 24-row band right under the top bar (y 29..53, seen on video as a
# dark stripe across the old tile) before the new frame arrives, so nothing bright may sit there:
# the artwork starts at y 56 and that band stays plain background.
CLEAR_TOP = 56


def main_menu(sel):
    """Full-screen SVG of the main menu with item `sel` selected (status bar left to the firmware)."""
    n = len(ITEMS)
    prev, nxt = ITEMS[(sel - 1) % n][0], ITEMS[(sel + 1) % n][0]
    top, size = CLEAR_TOP, 140
    cy = top + size / 2                                   # 126
    s = '<rect x="0" y="0" width="320" height="240" fill="%s"/>' % BG
    s += '<rect x="-44" y="%g" width="88" height="88" rx="22" fill="%s"/>' % (cy - 44, SURF) + icon(prev, 6, cy, 34, FAINT, 2.2)
    s += '<rect x="276" y="%g" width="88" height="88" rx="22" fill="%s"/>' % (cy - 44, SURF) + icon(nxt, 314, cy, 34, FAINT, 2.2)
    s += '<rect x="90" y="%d" width="%d" height="%d" rx="30" fill="%s"/>' % (top, size, size, ACC)
    s += icon(ITEMS[sel][0], 160, cy, 72, ON_ACC, 3.0)
    for i in range(n):
        x = 160 - (n - 1) * 7 + i * 14
        if i == sel:
            s += '<rect x="%d" y="219.5" width="16" height="5" rx="2.5" fill="%s"/>' % (x - 8, ACC)
        else:
            s += '<circle cx="%d" cy="222" r="2.5" fill="%s"/>' % (x, FAINT)
    return s


def flat(w, h, color=None):
    return '<rect x="0" y="0" width="%d" height="%d" fill="%s"/>' % (w, h, color or BG)


# ---------- lists (common.sty, geometry from the listbox records, see listbox.py) ----------
# Every list is: background common_26, one 310x29 bar per row at (0, 31 + 30k) (row
# background common_130/131, selection common_80), a 26x26 icon at (5, 33 + 30k), an
# option check at (275, 33 + 30k), text at x 35 or 5, and a scrollbar at (310, 30).
# Icons carry their background, so selected-row icons are drawn on SEL and the others on BG.
SEL = '#353435'
NOTCH = (0, 6, 3, 17)     # green notch on the left of the selection bar: x, y, w, h (bar coords)


def sel_bar():
    s = flat(310, 29)
    s += '<path d="M0 0H302a8 8 0 0 1 8 8V21a8 8 0 0 1-8 8H0z" fill="%s"/>' % SEL   # square left, round right
    x, y, w, h = NOTCH
    s += '<rect x="%d" y="%d" width="%d" height="%d" rx="1.5" fill="%s"/>' % (x, y, w, h, ACC)
    return s


def row_icon(name, selected, size=18):
    bg = SEL if selected else BG
    color = ACC if selected else DIM
    return flat(26, 26, bg) + icon(name, 13, 13, size, color, 1.8)


def check_icon(selected):
    bg = SEL if selected else BG
    color = ACC if selected else DIM
    return flat(26, 26, bg) + ('<path d="M7 13.5l4 4 8-9" fill="none" stroke="%s" stroke-width="2.2" '
                               'stroke-linecap="round" stroke-linejoin="round"/>' % color)


def number_icon(n, selected):
    """14x13 row number at (0, 40 + 30k): on the selected row it also carries the notch."""
    s = flat(14, 13, SEL if selected else BG)
    if selected:                                   # notch rows 6..22 of the bar = icon rows -3..13
        s += '<rect x="0" y="-3" width="3" height="17" rx="1.5" fill="%s"/>' % ACC
    s += ('<text x="9" y="10.5" font-family="Segoe UI, Arial" font-size="10.5" font-weight="700" '
          'text-anchor="middle" fill="%s">%d</text>' % (ACC if selected else DIM, n))
    return s


def track(h):
    return flat(10, h) + '<rect x="4" y="2" width="2" height="%d" rx="1" fill="%s"/>' % (h - 4, '#2c2b2c')


def thumb():
    return track(40) + '<rect x="3" y="2" width="4" height="36" rx="2" fill="%s"/>' % DIM


ICON['note'] = '<path d="M9 18V5l11-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="17" cy="16" r="3"/>'


# ---------- now playing (music.sty; positions decoded from its style data) ----------
# art 150x150 at (0,28); row icons 20x20 at (160, 40/75/111/147) next to text boxes at x 190
# cleared with music_10; track number (45,181) and times (70,202)/(235,202) built from 8x12
# digit bitmaps; progress at (70,220) = base music_17 + 1x6 fill/empty columns; play state
# 40x40 at (15,197); repeat (90,3) and shuffle (65,3) icons and "EQ:" (music_6 at 115,0) up top.
TRACK = '#3d3c3d'
DIGIT = '#a9a8a9'

ICON.update({
    'user': '<circle cx="12" cy="8" r="3.8"/><path d="M4.5 20a7.5 7.5 0 0 1 15 0"/>',
    'disc': '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="2.2"/>',
    'tag': '<path d="M3.5 12.2V4.5a1 1 0 0 1 1-1h7.7l8.3 8.3a1.4 1.4 0 0 1 0 2l-6.5 6.5a1.4 1.4 0 0 1-2 0z"/><circle cx="8" cy="8" r="1.4"/>',
    'list': '<path d="M5 7h14M5 12h14M5 17h14"/>',
    'repeat': '<path d="M5 11V9a3 3 0 0 1 3-3h11"/><path d="M16 3l3 3-3 3"/><path d="M19 13v2a3 3 0 0 1-3 3H5"/><path d="M8 21l-3-3 3-3"/>',
    'shuffle': '<path d="M3 7h3.5c5 0 6 10 11 10H21M3 17h3.5c2.3 0 3.6-2 4.6-4.2M14.3 9.2C15.3 7.8 16.4 7 18 7h3"/>'
               '<path d="M18.5 4.5L21 7l-2.5 2.5M18.5 14.5L21 17l-2.5 2.5"/>',
    'repfolder': '<path d="M3 7.5A1.5 1.5 0 0 1 4.5 6H9l1.8 2h8.7A1.5 1.5 0 0 1 21 9.5v8a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 17.5z"/>'
                 '<path d="M9.5 13.5a2.5 2.5 0 1 0 2.5-2.5h1.5"/><path d="M12.5 9.5l1.5 1.5-1.5 1.5"/>',
})


def text_svg(x, y, s, size, color, weight=600, anchor='middle'):
    return ('<text x="%g" y="%g" font-family="Segoe UI, Arial" font-size="%g" font-weight="%d" '
            'text-anchor="%s" fill="%s">%s</text>' % (x, y, size, weight, anchor, color, s))


def small_icon(name, w, h, color, size=None, sw=1.7, extra=''):
    size = size or min(w, h)
    return flat(w, h) + icon(name, w / 2, h / 2, size, color, sw) + extra


def play_button(kind):
    s = flat(40, 40) + '<circle cx="20" cy="20" r="19" fill="%s"/>' % ACC
    if kind == 'play':
        s += '<path d="M16 12.5v15l12-7.5z" fill="%s"/>' % ON_ACC
    elif kind == 'pause':
        s += '<rect x="14" y="12.5" width="4.2" height="15" rx="1.4" fill="%s"/><rect x="21.8" y="12.5" width="4.2" height="15" rx="1.4" fill="%s"/>' % (ON_ACC, ON_ACC)
    else:                                            # rew / ffw: two triangles
        d = 1 if kind == 'ffw' else -1
        for ox in (-5, 4):
            x0 = 20 + d * ox
            s += '<path d="M%g 13.5v13l%g -6.5z" fill="%s"/>' % (x0 - d * 4.5, d * 9, ON_ACC)
    return s


def progress_strip(w, color):
    """Base/fill/empty pieces of the 6 px progress bar: a 4 px line on rows 1..4."""
    return flat(w, 6) + '<rect x="0" y="1" width="%d" height="4" fill="%s"/>' % (w, color)


def music_bitmaps():
    out = {}
    art = flat(150, 150) + '<rect x="8" y="8" width="134" height="134" rx="14" fill="%s"/>' % SURF
    art += icon('music', 75, 75, 50, FAINT, 2.0)
    out[('music', 0)] = render(art, 0, 0, 150, 150)
    for i, (w, h) in {1: (118, 20), 9: (20, 20), 10: (129, 20), 16: (64, 12), 28: (8, 12),
                      38: (70, 12), 39: (124, 24)}.items():             # erasers / text backdrops
        out[('music', i)] = render(flat(w, h), 0, 0, w, h)
    for i, (name, color) in {37: ('music', ACC), 3: ('user', DIM), 2: ('disc', DIM), 4: ('tag', DIM)}.items():
        out[('music', i)] = render(small_icon(name, 20, 20, color, 16, 1.7), 0, 0, 20, 20)
    for n in range(10):                                                 # time / track digits
        out[('music', 18 + n)] = render(flat(8, 12) + text_svg(4, 10.5, n, 12, DIGIT), 0, 0, 8, 12)
    out[('music', 5)] = render(flat(4, 12) + text_svg(2, 9.5, ':', 11, DIGIT), 0, 0, 4, 12)
    out[('music', 36)] = render(flat(4, 12) + '<path d="M3.2 2.5L0.8 10.5" stroke="%s" stroke-width="1.2" stroke-linecap="round"/>' % DIGIT, 0, 0, 4, 12)
    out[('music', 17)] = render(progress_strip(231, TRACK), 0, 0, 231, 6)  # progress base
    out[('music', 33)] = render(progress_strip(231, TRACK), 0, 0, 231, 6)
    out[('music', 31)] = render(progress_strip(1, ACC), 0, 0, 1, 6)        # elapsed column
    out[('music', 32)] = render(progress_strip(1, TRACK), 0, 0, 1, 6)      # remaining column
    for i, kind in {30: 'play', 29: 'pause', 7: 'rew', 8: 'ffw'}.items():
        out[('music', i)] = render(play_button(kind), 0, 0, 40, 40)
    # repeat modes (box 0 frames 15,14,12,13,11 = off, one, all, intro, folder) and shuffle off/on
    one = text_svg(10, 12.5, '1', 7, ACC, 800)
    rep = {15: small_icon('list', 20, 18, FAINT, 15),
           14: small_icon('repeat', 20, 18, ACC, 15, 1.6, '<rect x="7" y="5.5" width="6" height="7" fill="%s"/>' % BG + one),
           12: small_icon('repeat', 20, 18, ACC, 15, 1.6),
           13: flat(20, 18) + text_svg(10, 13, 'I', 11, ACC, 800) + '<circle cx="10" cy="9" r="7" fill="none" stroke="%s" stroke-width="1.5"/>' % ACC,
           11: small_icon('repfolder', 20, 18, ACC, 16, 1.5)}
    for i, s in rep.items():
        out[('music', i)] = render(s, 0, 0, 20, 18)
    out[('music', 34)] = render(small_icon('shuffle', 20, 18, FAINT, 15, 1.6), 0, 0, 20, 18)
    out[('music', 35)] = render(small_icon('shuffle', 20, 18, ACC, 15, 1.6), 0, 0, 20, 18)
    # "EQ:" label drawn by box 5 at (115,0); the firmware writes the preset name from x 149
    out[('music', 6)] = render(flat(124, 24) + text_svg(32, 17, 'EQ', 11, DIM, 700, 'end'), 0, 0, 124, 24)
    return out


# ---------- status bar and volume / brightness popups (common.sty) ----------
# Status bar: speaker common_3 + volume digits common_4..13 (code-drawn at about (4,3) and
# (25,7)), card (247,0) frames 34 none / 33 present / 35 active, play state (267,0) frames
# 0 none / 1 pause / 2 play, battery (287,0) frames 32,27,28,29,30,31 = levels 0..5.
# Popups: scenes 19 (volume) and 22 (brightness): bar base common_126 (220x24) at (50,105)
# filled with 1x24 columns common_124 / common_125, arrows common_117 / common_120, icons
# common_121 (speaker), common_114 (mute), common_95 (sun), value cleared with common_36.
# Scene 23: full-screen common_122 with the value in text box 6, cleared with common_123.
TEXT2 = '#c6c3c6'      # = list text gray 0xC618
LOW = '#ff5f56'        # only for an almost empty battery

ICON.update({
    'speaker': '<path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z" fill="currentColor"/><path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11"/>',
    'mute': '<path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z" fill="currentColor"/><path d="M16 9.5l5 5M21 9.5l-5 5"/>',
    'sun': '<circle cx="12" cy="12" r="3.6"/><path d="M12 3v2.2M12 18.8V21M3 12h2.2M18.8 12H21M5.6 5.6l1.6 1.6M16.8 16.8l1.6 1.6M5.6 18.4l1.6-1.6M16.8 7.2l1.6-1.6"/>',
    'lock': '<rect x="5" y="10.5" width="14" height="9.5" rx="2"/><path d="M8.5 10.5V8a3.5 3.5 0 0 1 7 0v2.5"/>',
    'radio': '<rect x="3" y="8" width="18" height="12" rx="2"/><path d="M6.5 8L16 4"/><circle cx="15.5" cy="14" r="2.5"/><path d="M6.5 12.5h4M6.5 15.5h4"/>',
    'mic': '<rect x="9" y="3.5" width="6" height="11" rx="3"/><path d="M6 11.5a6 6 0 0 0 12 0M12 17.5V21M9 21h6"/>',
    'chev_l': '<path d="M14.5 6l-6 6 6 6"/>',
    'chev_r': '<path d="M9.5 6l6 6-6 6"/>',
    'sdcard': '<path d="M8 3h8.5a1.5 1.5 0 0 1 1.5 1.5v15a1.5 1.5 0 0 1-1.5 1.5h-10A1.5 1.5 0 0 1 5 19.5V6z"/><path d="M10 6.5v2.5M12.5 6.5v2.5M15 6.5v2.5"/>',
})


def battery(w, h, level, bw, bh, x0=None, y0=None):
    """Battery outline bw x bh centered in w x h, with level 0..1 filled."""
    x0 = (w - bw - 2) / 2 if x0 is None else x0
    y0 = (h - bh) / 2 if y0 is None else y0
    s = flat(w, h)
    s += '<rect x="%g" y="%g" width="%g" height="%g" rx="2.2" fill="none" stroke="%s" stroke-width="1.3"/>' % (x0 + .65, y0 + .65, bw - 1.3, bh - 1.3, DIM)
    s += '<rect x="%g" y="%g" width="2" height="%g" rx="1" fill="%s"/>' % (x0 + bw + .3, y0 + bh * .3, bh * .4, DIM)
    inner = bw - 5
    fill = max(level * inner, 1.6 if level == 0 else 0)
    color = LOW if level <= 0.2 else TEXT2
    s += '<rect x="%g" y="%g" width="%g" height="%g" rx="1" fill="%s"/>' % (x0 + 2.5, y0 + 2.5, fill, bh - 5, color)
    return s


def level_strip(w, color):
    """Pieces of the 24 px tall popup bar: a 4 px line on rows 10..13."""
    return flat(w, 24) + '<rect x="0" y="10" width="%d" height="4" fill="%s"/>' % (w, color)


# The code draws the volume level over common_122 along a point table in drv_ui.drv
# (0xfe6c..0xff9a, 151 byte pairs for the left half, mirrored): a circle of center (160,120),
# radius 60, open at the bottom between (140,177) and (180,177). Filled part in 0xD2A2
# orange, the rest in 0x4A69, the stock popup gray. The dial is built on that circle and the
# two colors are patched (KNOB_ARC below): filled -> accent, rest -> ARC_TRACK, the exact
# color of the track drawn under the arc.
KNOB_C = (160, 120)
ARC_R = 60
ARC_TRACK = '#3d3c3d'          # RGB565 0x39E7


def knob_screen():
    """common_122: full-screen volume popup, a dial like the scroll wheel; the value
    (text box 6) is moved into the hub, on SURF (common_123)."""
    cx, cy = KNOB_C
    s = flat(320, 240)
    # track = the arc's own span: open at the bottom between (140,177) and (180,177)
    s += ('<path d="M140 177 A%d %d 0 1 1 180 177" fill="none" stroke="%s" stroke-width="6" '
          'stroke-linecap="round"/>' % (ARC_R, ARC_R, ARC_TRACK))
    for k in range(36):                                     # wheel ticks outside the track
        a = math.radians(10 * k)
        x1, y1 = cx + (ARC_R + 8) * math.cos(a), cy - (ARC_R + 8) * math.sin(a)
        x2, y2 = cx + (ARC_R + 13) * math.cos(a), cy - (ARC_R + 13) * math.sin(a)
        s += '<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="%s" stroke-width="1.5" stroke-linecap="round"/>' % (
            x1, y1, x2, y2, FAINT)
    s += '<circle cx="%d" cy="%d" r="44" fill="%s"/>' % (cx, cy, SURF)
    s += icon('speaker', cx, cy - 15, 18, DIM, 1.6)
    s += '<path d="M%d %dh10" stroke="%s" stroke-width="2" stroke-linecap="round"/>' % (cx - 98, cy + 78, DIM)
    s += '<path d="M%d %dh10M%d %dv10" stroke="%s" stroke-width="2" stroke-linecap="round"/>' % (cx + 88, cy + 78, cx + 93, cy + 73, DIM)
    return s


KNOB_VALUE_BOX = (142, 115, 36, 20)            # text box 6, in the hub of knob_screen()

# 0xD2A2 (EXTEND f2ba + LI v3 6b02) -> accent 0x2E8F (f685 6b0f);
# 0x4A69 (f269 6b09) -> 0x39E7 (f1e7 6b07); same layout in all seven apps that link the popup.
KNOB_ARC = {}
for _member, _base in (('browser.ap', 0x1de00), ('config.ap', 0x15f00), ('mainmenu.ap', 0x1fc00),
                       ('music.ap', 0x32700), ('playlist.ap', 0x1c500), ('setting.ap', 0x14800),
                       ('upgrade.ap', 0xaf00)):
    KNOB_ARC[_member] = [
        {'offset': '%#x' % (_base + 0x24), 'expect': 'baf2026b', 'replace': '85f60f6b', 'why': 'volume arc filled 0xD2A2 -> accent'},
        {'offset': '%#x' % (_base + 0x74), 'expect': 'baf2026b', 'replace': '85f60f6b', 'why': 'volume arc filled 0xD2A2 -> accent'},
        {'offset': '%#x' % (_base + 0x8e), 'expect': '69f2096b', 'replace': 'e7f1076b', 'why': 'volume arc empty 0x4A69 -> track'},
    ]


def status_bitmaps():
    out = {}
    out[('common', 3)] = render(small_icon('speaker', 21, 24, DIM, 18, 1.6), 0, 0, 21, 24)
    for n in range(10):
        out[('common', 4 + n)] = render(flat(10, 15) + text_svg(5, 12.5, n, 13, TEXT2, 600), 0, 0, 10, 15)
    out[('common', 0)] = render(flat(15, 24), 0, 0, 15, 24)
    out[('common', 1)] = render(flat(15, 24) + '<rect x="3.5" y="7" width="3" height="10" rx="1" fill="%s"/><rect x="8.5" y="7" width="3" height="10" rx="1" fill="%s"/>' % (DIM, DIM), 0, 0, 15, 24)
    out[('common', 2)] = render(flat(15, 24) + '<path d="M4 6.5v11l8.5-5.5z" fill="%s"/>' % DIM, 0, 0, 15, 24)
    out[('common', 34)] = render(flat(16, 24), 0, 0, 16, 24)
    out[('common', 33)] = render(small_icon('sdcard', 16, 24, DIM, 15, 1.5), 0, 0, 16, 24)
    out[('common', 35)] = render(small_icon('sdcard', 16, 24, ACC, 15, 1.5), 0, 0, 16, 24)
    for slot, level in zip((32, 27, 28, 29, 30, 31), (0, .2, .4, .6, .8, 1.0)):
        out[('common', slot)] = render(battery(28, 24, level, 22, 11), 0, 0, 28, 24)
    out[('common', 14)] = render(battery(51, 21, 1.0, 44, 17), 0, 0, 51, 21)   # big battery: full
    out[('common', 15)] = render(battery(51, 21, 0.0, 44, 17), 0, 0, 51, 21)   # big battery: low
    for slot, name in {18: 'folder', 19: 'lock', 20: 'music', 21: 'music', 22: 'radio', 23: 'mic',
                       24: 'gear', 25: 'music', 127: 'music', 128: 'music', 129: 'lock'}.items():
        out[('common', slot)] = render(small_icon(name, 24, 24, DIM, 18, 1.6), 0, 0, 24, 24)
    # popups
    out[('common', 126)] = render(level_strip(220, TRACK), 0, 0, 220, 24)
    out[('common', 124)] = render(level_strip(1, ACC), 0, 0, 1, 24)
    out[('common', 125)] = render(level_strip(1, TRACK), 0, 0, 1, 24)
    out[('common', 141)] = render(flat(2, 5, ACC), 0, 0, 2, 5)
    # 1 px columns of the popup scenes at (50,105) / (50,104): stock white/blue markers at the
    # start of the bar; here they continue the green line so they leave no light thread.
    out[('common', 115)] = render(level_strip(1, ACC), 0, 0, 1, 24)
    out[('common', 116)] = render(level_strip(1, ACC), 0, 0, 1, 24)
    out[('common', 118)] = render(flat(1, 28) + '<rect x="0" y="11" width="1" height="4" fill="%s"/>' % ACC, 0, 0, 1, 28)
    out[('common', 117)] = render(small_icon('chev_l', 24, 24, DIM, 20, 2.0), 0, 0, 24, 24)
    out[('common', 120)] = render(small_icon('chev_r', 24, 24, DIM, 20, 2.0), 0, 0, 24, 24)
    out[('common', 121)] = render(small_icon('speaker', 29, 28, TEXT, 22, 1.7), 0, 0, 29, 28)
    out[('common', 114)] = render(small_icon('mute', 29, 28, TEXT, 22, 1.7), 0, 0, 29, 28)
    out[('common', 95)] = render(small_icon('sun', 29, 28, TEXT, 22, 1.7), 0, 0, 29, 28)
    out[('common', 36)] = render(flat(36, 20), 0, 0, 36, 20)
    out[('common', 122)] = render(knob_screen(), 0, 0, 320, 240)
    out[('common', 123)] = render(flat(36, 20, SURF), 0, 0, 36, 20)
    return out


# ---------- equalizer (mainmenu.sty) ----------
# Graph 320x150 at (0,24): picture box 8, frames 2..8 = presets, 9 = empty (custom EQ).
# Tracks centered at x 46 + 40k; knob centers measured on the stock presets (frame coords):
# +6 -> 16, +4 -> 38, +2 -> 60, 0 -> 78, -2 -> 100, -4 -> 122 (+5 -> 28 in one preset).
# For the custom EQ the code draws knob mainmenu_10 (17x10) and erases with mainmenu_13
# (17x10, a slice of the track), so tracks are crisp 3 px rects and the 0 dB line runs only
# between the tracks, where the patch never lands. The selected band gets marker mainmenu_12
# (9x9) at (center - 5, 1) in graph coords, erased with mainmenu_14 (10x9): tracks start at
# y 11 so that eraser never cuts them (seen on the device when they started at y 6). mainmenu_11 (320x66) at (0,174): band
# labels and arrows, also the backdrop of the preset name (text box 17 at (50,204) 220x24).
EQ_X = [46 + 40 * k for k in range(7)]
EQ_PRESETS = {
    2: [78, 78, 78, 78, 78, 78, 78],
    3: [16, 38, 60, 100, 60, 38, 16],
    4: [38, 78, 78, 78, 78, 100, 100],
    5: [78, 78, 60, 60, 78, 60, 60],
    6: [38, 78, 78, 100, 78, 60, 38],
    7: [78, 78, 78, 100, 100, 100, 122],
    8: [28, 60, 78, 78, 78, 78, 16],
}
EQ_TRACK = '#3d3c3d'


def eq_graph(knobs):
    s = flat(320, 150)
    for y, label in ((16, '+6'), (78, '0'), (144, '-6')):
        s += text_svg(22, y + 3.5, label, 10, DIM, 600, 'end')
    for a, b in zip(EQ_X, EQ_X[1:]):                         # 0 dB line, only between tracks
        s += '<rect x="%d" y="78" width="%d" height="1" fill="%s"/>' % (a + 10, b - a - 20, '#2a292a')
    for x in EQ_X:                                           # from y 11: the band marker above
        s += '<rect x="%d" y="11" width="3" height="139" fill="%s"/>' % (x - 1, EQ_TRACK)  # owns y 1..9
    for x, y in zip(EQ_X, knobs or []):
        s += eq_knob_at(x - 8, y - 5)
    return s


def eq_knob_at(x, y):
    return ('<rect x="%g" y="%g" width="17" height="10" rx="5" fill="%s"/>'
            '<rect x="%g" y="%g" width="7" height="2" rx="1" fill="%s"/>' % (x, y, ACC, x + 5, y + 4, ON_ACC))


def eq_bitmaps():
    out = {}
    for slot, knobs in EQ_PRESETS.items():
        out[('mainmenu', slot)] = render(eq_graph(knobs), 0, 0, 320, 150)
    out[('mainmenu', 9)] = render(eq_graph(None), 0, 0, 320, 150)
    out[('mainmenu', 10)] = render(flat(17, 10) + eq_knob_at(0, 0), 0, 0, 17, 10)
    out[('mainmenu', 13)] = render(flat(17, 10) + '<rect x="7" y="0" width="3" height="10" fill="%s"/>' % EQ_TRACK, 0, 0, 17, 10)
    out[('mainmenu', 14)] = render(flat(10, 9), 0, 0, 10, 9)
    # selected-band marker: the code draws it (and its eraser mainmenu_14, 10x9) at x = track
    # center - 5, y = graph top + 1 (measured on the device), so its center is column 5
    out[('mainmenu', 12)] = render(flat(9, 9) + '<circle cx="5.5" cy="4.5" r="2.5" fill="%s"/>' % ACC, 0, 0, 9, 9)
    bottom = flat(320, 66)
    for x, label in zip(EQ_X, ('80', '200', '500', '1K', '4K', '8K', '16K')):
        bottom += text_svg(x, 13, label, 10, DIM, 600)
    bottom += icon('chev_l', 26, 42, 20, DIM, 2.0) + icon('chev_r', 294, 42, 20, DIM, 2.0)
    out[('mainmenu', 11)] = render(bottom, 0, 0, 320, 66)
    return out


# ---------- "Update Playlist" / "Crea lista" (playlist.sty), power off (end.sty), charging (config.sty) ----------
# playlist scene 0: band playlist_3 (320x53) at (0,90), activity picture box at (107,124)
# frames 4..10 (cycled in a loop while working; playlist_11 = idle), label text box (20,96) cleared with
# playlist_2 (160x24), value text box (180,96) cleared with playlist_0 (50x24).
# end: power-off icon 80x80 at (120,80). config: backdrop config_0 (320x240) and the
# charging battery at (90,30), frames config_1..6 = empty..full.
# The boot logo the player shows (MECHEN) is not here: it is a 320x240 image inside the boot
# record norbrec.bin, outside FWIMAGE.FW; logo.sty holds an unused SDK "aigo" logo.
# The band is a full-width bitmap, so it also covers the list's scrollbar (x 310..319): the
# card stops at x 302 and the band carries on the scrollbar's track line (track() at x 310),
# so the scrollbar reads as unbroken behind it. Label and value text boxes move inside the card.
CARD_X0, CARD_X1 = 16, 302
CREATE_LABEL_X, CREATE_VALUE_X = 28, 196


def list_card():
    """playlist_3: the band at (0,90), a card of SURF with the scrollbar track to its right."""
    s = flat(320, 53) + '<rect x="%d" y="0" width="%d" height="53" rx="12" fill="%s"/>' % (CARD_X0, CARD_X1 - CARD_X0, SURF)
    s += '<g transform="translate(310 -60)">%s</g>' % track(210)       # band y 90 = track row 60
    return s


def progress_dots(step):
    """107x12 activity indicator inside the card. Stock frames 4..10 light 1..7 of 7 dots and
    the firmware cycles them in a loop while it works: they are not progress (the percentage
    is). A filling bar looked out of step with the percentage on the device, so each frame is a
    short segment sliding along the track; step 0 (playlist_11) = idle track."""
    s = flat(107, 12, SURF)
    s += '<rect x="2" y="4" width="103" height="4" rx="2" fill="%s"/>' % SURF2
    if step:
        seg = 25
        x = 2 + (103 - seg) * (step - 1) / 6
        s += '<rect x="%.2f" y="4" width="%d" height="4" rx="2" fill="%s"/>' % (x, seg, ACC)
    return s


def power_icon():
    # The power-off screen around the picture is black (the stock icon has a pure black
    # background around a dark disc), so this one is black too: a BG square showed on device.
    s = flat(80, 80, '#000000') + '<circle cx="40" cy="40" r="32" fill="%s"/>' % SURF
    s += '<path d="M31 28.5a14 14 0 1 0 18 0" fill="none" stroke="%s" stroke-width="3" stroke-linecap="round"/>' % TEXT
    s += '<path d="M40 22v16" stroke="%s" stroke-width="3" stroke-linecap="round"/>' % ACC
    return s


def charging_battery(level):
    """145x180 at (90,30): vertical battery, level 0..1 filled, bolt in the middle."""
    x, y, w, h = 40.5, 34.5, 64, 118
    s = flat(145, 180)
    s += '<rect x="%g" y="%g" width="24" height="8" rx="3" fill="%s"/>' % (72.5 - 12, y - 8, DIM)
    s += '<rect x="%g" y="%g" width="%g" height="%g" rx="12" fill="none" stroke="%s" stroke-width="3"/>' % (x, y, w, h, DIM)
    inner = h - 12
    if level > 0:
        fh = inner * level
        s += '<rect x="%g" y="%g" width="%g" height="%g" rx="7" fill="%s"/>' % (x + 6, y + 6 + inner - fh, w - 12, fh, ACC)
    bolt = ON_ACC if level >= 0.6 else TEXT
    s += '<path d="M76 70l-14 24h10l-4 18 15-26h-10z" fill="%s"/>' % bolt
    return s


def misc_bitmaps():
    out = {}
    out[('playlist', 3)] = render(list_card(), 0, 0, 320, 53)
    for k in range(7):
        out[('playlist', 4 + k)] = render(progress_dots(k + 1), 0, 0, 107, 12)
    out[('playlist', 11)] = render(progress_dots(0), 0, 0, 107, 12)
    out[('playlist', 0)] = render(flat(50, 24, SURF), 0, 0, 50, 24)          # value backdrop
    out[('playlist', 2)] = render(flat(160, 24, SURF), 0, 0, 160, 24)        # label backdrop
    for i, (w, h) in {1: (320, 3), 12: (1, 3), 13: (320, 3)}.items():        # rules (unused here)
        out[('playlist', i)] = render(flat(w, h), 0, 0, w, h)
    out[('end', 0)] = render(power_icon(), 0, 0, 80, 80)
    out[('config', 0)] = render(flat(320, 240), 0, 0, 320, 240)
    for k in range(6):
        out[('config', 1 + k)] = render(charging_battery(k / 5), 0, 0, 145, 180)
    return out


# ---------- messages, key lock, big digits (common.sty) ----------
# common scene 2: message box, icon common_16 (done) / common_17 (warning), 57x57 at (131,91),
#   text box (50,171) 240x20 on the stock background, big battery 14/15 at (265,5).
# scene 21: "done", check animation common_38..45 (36x26) at (140,50), text (80,110) 160x40.
# scene 3: key lock, 180x180 at (70,30): common_83 alone, or the animation 81 -> 82 -> 83.
# group 7: date / time editor: digits common_102..111 (18x28), 112 blank, 113 colon (8x23),
#   small separators 100 / 101 (4x12). Buttons common_46 / 47 (148x39), 48 selected;
#   37 (100x20) and 49 (110x20) are plain erasers.
def badge(kind):
    s = flat(57, 57)
    if kind == 'ok':
        s += '<circle cx="28.5" cy="28.5" r="27" fill="%s"/>' % ACC
        s += '<path d="M17 29.5l8 8 15-16" fill="none" stroke="%s" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>' % ON_ACC
    else:
        s += '<circle cx="28.5" cy="28.5" r="25.5" fill="%s" stroke="%s" stroke-width="3"/>' % (SURF, TEXT2)
        s += '<path d="M28.5 15v18" stroke="%s" stroke-width="5" stroke-linecap="round"/>' % TEXT
        s += '<circle cx="28.5" cy="41.5" r="3" fill="%s"/>' % TEXT
    return s


def check_stroke(frac, w=36, h=26):
    """A check mark drawn up to `frac` of its length (frame of the "done" animation)."""
    pts = [(9, 13.5), (15.5, 20), (28, 7.5)]
    segs = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
    left = frac * sum(segs)
    path = 'M%g %g' % pts[0]
    for (a, b), ln in zip(zip(pts, pts[1:]), segs):
        t = min(1.0, left / ln) if ln else 1.0
        if t <= 0:
            break
        path += 'L%.2f %.2f' % (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        left -= ln
    return flat(w, h) + ('<path d="%s" fill="none" stroke="%s" stroke-width="3.6" stroke-linecap="round" '
                         'stroke-linejoin="round"/>' % (path, ACC))


def button(selected):
    s = flat(148, 39)
    if selected:
        s += '<rect x="3" y="3" width="142" height="33" rx="10" fill="%s" stroke="%s" stroke-width="2"/>' % (SEL, ACC)
    else:
        s += '<rect x="3.5" y="3.5" width="141" height="32" rx="10" fill="%s" stroke="%s" stroke-width="1"/>' % (BG, FAINT)
    return s


def key_lock(lift):
    """180x180: padlock in a disc; lift 0 = closed (accent body), > 0 = shackle raised."""
    s = flat(180, 180) + '<circle cx="90" cy="90" r="80" fill="%s"/>' % SURF
    top = 64 - lift
    right = 92 if lift == 0 else top + 12                 # open: the right leg leaves the body
    s += ('<path d="M72 94V%g a18 18 0 0 1 36 0V%g" fill="none" stroke="%s" stroke-width="8" '
          'stroke-linecap="round"/>' % (top, right, TEXT2))
    s += '<rect x="57" y="88" width="66" height="50" rx="11" fill="%s"/>' % (ACC if lift == 0 else DIM)
    hole = ON_ACC if lift == 0 else SURF
    s += '<circle cx="90" cy="108" r="5.5" fill="%s"/><rect x="87.5" y="110" width="5" height="12" rx="2.5" fill="%s"/>' % (hole, hole)
    return s


def big_digit(n):
    return flat(18, 28) + ('' if n is None else text_svg(9, 23, n, 26, TEXT, 500))


def message_bitmaps():
    out = {}
    out[('common', 16)] = render(badge('ok'), 0, 0, 57, 57)
    out[('common', 17)] = render(badge('warn'), 0, 0, 57, 57)
    for k in range(8):
        out[('common', 38 + k)] = render(check_stroke((k + 1) / 8), 0, 0, 36, 26)
    out[('common', 46)] = render(button(False), 0, 0, 148, 39)
    out[('common', 47)] = render(button(False), 0, 0, 148, 39)
    out[('common', 48)] = render(button(True), 0, 0, 148, 39)
    out[('common', 37)] = render(flat(100, 20), 0, 0, 100, 20)
    out[('common', 49)] = render(flat(110, 20), 0, 0, 110, 20)
    for slot, lift in ((81, 14), (82, 7), (83, 0)):
        out[('common', slot)] = render(key_lock(lift), 0, 0, 180, 180)
    for n in range(10):
        out[('common', 102 + n)] = render(big_digit(n), 0, 0, 18, 28)
    out[('common', 112)] = render(big_digit(None), 0, 0, 18, 28)
    out[('common', 113)] = render(flat(8, 23) + '<circle cx="4" cy="7" r="2" fill="%s"/><circle cx="4" cy="17" r="2" fill="%s"/>' % (TEXT, TEXT), 0, 0, 8, 23)
    for slot in (100, 101):
        out[('common', slot)] = render(flat(4, 12) + '<circle cx="2" cy="3.5" r="1.4" fill="%s"/><circle cx="2" cy="8.5" r="1.4" fill="%s"/>' % (TEXT2, TEXT2), 0, 0, 4, 12)
    return out


# ---------- USB screens (udisk.sty, usound.sty) and firmware upgrade (upgrade.sty) ----------
# udisk scene 0: backdrop udisk_6 (320x240), label udisk_7 (English) / udisk_8 (Chinese) at
#   (182,136) 92x18, battery udisk_0..5 at (287,0); hidden: device 9, mode dots 12..21 at
#   (82,103+12k), text box (20,40) on udisk_22.
# usound scene 0 (USB audio / DAC): USB icon usound_0 at (11,4), device usound_1 at (43,144),
#   mode usound_2 / 3 at (134,96), five dots at (115+30k,177), frames 4..13 (even = lit).
# upgrade scene 0: title (85,40), message (35,110) 250x48, five dots at (72+40k,185),
#   frames 0..9 (even = lit); progress bar drawn by code: base 12 (275x6), columns 10 / 11.
# Every dot pair is (lit, dark) and the stock text backdrops are the theme background.
ICON['usb'] = ('<path d="M12 21V4"/><path d="M9 6.5l3-3 3 3"/><path d="M12 16l-5-3V10"/><path d="M12 13.5l5-3V8"/>'
               '<circle cx="7" cy="9" r="1.2" fill="currentColor"/><rect x="16" y="6.8" width="2" height="2" fill="currentColor"/>'
               '<circle cx="12" cy="21" r="1.6" fill="currentColor"/>')


def dot(size, lit):
    c = size / 2
    if lit:
        return flat(size, size) + '<circle cx="%g" cy="%g" r="%g" fill="%s"/>' % (c, c, size * .3, ACC)
    return flat(size, size) + '<circle cx="%g" cy="%g" r="%g" fill="%s"/>' % (c, c, size * .2, FAINT)


def player_outline(x, y, w, h, sw):
    """A small player: rounded body, screen, wheel."""
    s = '<rect x="%g" y="%g" width="%g" height="%g" rx="%g" fill="none" stroke="%s" stroke-width="%g"/>' % (
        x, y, w, h, w * .16, DIM, sw)
    s += '<rect x="%g" y="%g" width="%g" height="%g" rx="%g" fill="%s"/>' % (
        x + w * .14, y + h * .09, w * .72, h * .36, w * .05, SURF2)
    s += '<circle cx="%g" cy="%g" r="%g" fill="none" stroke="%s" stroke-width="%g"/>' % (
        x + w / 2, y + h * .72, w * .24, DIM, sw * .8)
    s += '<circle cx="%g" cy="%g" r="%g" fill="%s"/>' % (x + w / 2, y + h * .72, w * .07, DIM)
    return s


def usb_screen():
    """udisk_6: player on the left, USB plug and cable on the right; the label (182,136)
    92x18 goes under the plug."""
    s = flat(320, 240)
    s += player_outline(62, 58, 76, 124, 3)
    s += '<path d="M186 120H300" stroke="%s" stroke-width="6" stroke-linecap="round"/>' % SURF2
    s += '<rect x="178" y="106" width="44" height="28" rx="6" fill="%s"/>' % ACC
    s += '<rect x="152" y="111" width="28" height="18" rx="2" fill="none" stroke="%s" stroke-width="3"/>' % ACC
    s += '<rect x="159" y="116" width="5" height="4" fill="%s"/><rect x="168" y="116" width="5" height="4" fill="%s"/>' % (ACC, ACC)
    s += icon('usb', 200, 120, 18, ON_ACC, 1.8)
    return s


def cjk_label(text, w, h, size, color):
    """A label in a CJK font (PyMuPDF's SVG text has no CJK glyphs); None if no font."""
    path = next((p for p in (r'C:\Windows\Fonts\msyh.ttc', r'C:\Windows\Fonts\simsun.ttc') if os.path.exists(p)), None)
    if not path:
        return None
    big = Image.new('RGB', (w * SS, h * SS), BG)
    d = ImageDraw.Draw(big)
    f = ImageFont.truetype(path, size * SS)
    d.text((w * SS / 2, h * SS / 2), text, font=f, fill=color, anchor='mm')
    return big.reduce(SS)


def usb_bitmaps():
    out = {}
    out[('udisk', 6)] = render(usb_screen(), 0, 0, 320, 240)
    out[('udisk', 7)] = render(flat(92, 18) + text_svg(46, 13.5, 'USB connected', 12, TEXT2, 600), 0, 0, 92, 18)
    label = cjk_label('USB已连接', 92, 18, 13, TEXT2)          # "USB connected"
    if label is not None:
        out[('udisk', 8)] = label
    for k, level in enumerate((0, .2, .4, .6, .8, 1.0)):
        out[('udisk', k)] = render(battery(28, 24, level, 22, 11), 0, 0, 28, 24)
    out[('udisk', 9)] = render(flat(20, 28) + player_outline(3, 2, 14, 24, 1.4), 0, 0, 20, 28)
    out[('udisk', 10)] = render(flat(25, 11) + text_svg(12.5, 9.5, 'MSC', 9, DIM, 700), 0, 0, 25, 11)
    out[('udisk', 11)] = render(flat(25, 11) + text_svg(12.5, 9.5, 'MTP', 9, DIM, 700), 0, 0, 25, 11)
    for i in range(12, 22):
        out[('udisk', i)] = render(dot(12, i % 2 == 0), 0, 0, 12, 12)
    out[('udisk', 22)] = render(flat(280, 16), 0, 0, 280, 16)
    out[('usound', 0)] = render(small_icon('usb', 30, 30, DIM, 24, 1.6), 0, 0, 30, 30)
    out[('usound', 1)] = render(flat(46, 64) + player_outline(5, 3, 36, 58, 2.2), 0, 0, 46, 64)
    out[('usound', 2)] = render(flat(52, 20) + text_svg(26, 16, 'MSC', 15, TEXT2, 700), 0, 0, 52, 20)
    out[('usound', 3)] = render(flat(52, 20) + text_svg(26, 16, 'MTP', 15, TEXT2, 700), 0, 0, 52, 20)
    for i in range(4, 14):
        out[('usound', i)] = render(dot(16, i % 2 == 0), 0, 0, 16, 16)
    for i in range(10):
        out[('upgrade', i)] = render(dot(16, i % 2 == 0), 0, 0, 16, 16)
    out[('upgrade', 12)] = render(progress_strip(275, TRACK), 0, 0, 275, 6)
    out[('upgrade', 10)] = render(progress_strip(1, ACC), 0, 0, 1, 6)
    out[('upgrade', 11)] = render(progress_strip(1, TRACK), 0, 0, 1, 6)
    return out


# ---------- leftovers never seen on the device ----------
# No scene or traceable code reference uses these; their colors belong to other SDK skins
# (blue / teal level-meter pieces, a folder on a gray no M30 list uses) and the firmware has
# no radio or recorder app. mainmenu_20 is the SDK's orange menu (scenes 5 and 8, outside the
# 6-item carousel; the menu strings also hold the SDK theme colors and Ebook / Video items).
# They are neutralized so that a rare appearance still fits the theme.
def leftover_bitmaps():
    out = {}
    for i in range(84, 94):                                   # 74x1 lines: already background
        out[('common', i)] = render(flat(74, 1), 0, 0, 74, 1)
    out[('common', 94)] = render(flat(265, 1, '#2c2b2c'), 0, 0, 265, 1)   # dashed rule -> faint rule
    out[('common', 96)] = render(flat(27, 1, TRACK), 0, 0, 27, 1)
    out[('common', 97)] = render(flat(11, 1, ACC), 0, 0, 11, 1)          # green segment -> accent
    out[('common', 98)] = render(flat(11, 1, TRACK), 0, 0, 11, 1)
    out[('common', 99)] = render(flat(11, 1, TRACK), 0, 0, 11, 1)
    out[('common', 119)] = render(flat(16, 16), 0, 0, 16, 16)
    out[('common', 72)] = render(row_icon('folder', True), 0, 0, 26, 26)  # folder on a light row
    out[('mainmenu', 20)] = render(main_menu(0), 0, 29, 320, 176)         # a carousel frame
    return out


def list_bitmaps():
    out = {}
    out[('common', 26)] = render(flat(320, 240), 0, 0, 320, 240)            # list background, no separators
    for i in range(130, 137):                                                # row backgrounds
        out[('common', i)] = render(flat(310, 29), 0, 0, 310, 29)
    out[('common', 80)] = render(sel_bar(), 0, 0, 310, 29)                  # selection bar
    # Its unlisted twin is the scrolling-name background, which the firmware reads with a
    # different row stride: the notch would scatter into diagonal green dots, so the twin is
    # plain SEL (any stride gives the same gray).
    out[('common', '80_twin')] = render(flat(310, 29, SEL), 0, 0, 310, 29)
    # (common_124 is not the scrolling-name background but the fill column of the volume /
    # brightness bar: see status_bitmaps.)
    for i, (name, sel) in {73: ('folder', False), 75: ('folder', True), 74: ('note', False), 76: ('note', True),
                           77: ('folder', False), 78: ('folder', False), 79: ('folder', False)}.items():
        out[('common', i)] = render(row_icon(name, sel), 0, 0, 26, 26)
    out[('common', 64)] = render(check_icon(True), 0, 0, 26, 26)
    for i in range(65, 72):
        out[('common', i)] = render(check_icon(False), 0, 0, 26, 26)
    for k in range(7):                                                       # numbered rows 1..7
        out[('common', 50 + k)] = render(number_icon(k + 1, True), 0, 0, 14, 13)
        out[('common', 57 + k)] = render(number_icon(k + 1, False), 0, 0, 14, 13)
    out[('common', 137)] = render(track(210), 0, 0, 10, 210)               # scrollbar track
    out[('common', 140)] = render(track(180), 0, 0, 10, 180)
    out[('common', 138)] = render(thumb(), 0, 0, 10, 40)                    # thumb
    out[('common', 139)] = render(track(40), 0, 0, 10, 40)                  # thumb eraser: a track slice
    return out


# Title text boxes of the main menu scenes. Stock mixes (80,4) 160x20, (80,0) 160x24 and
# (82,0) 160x24, so the localized title jumps by 2 px between items. All get one 160x24
# box, moved down 3 px from the top edge together with its backdrop (bitmap 17, plain
# background), so it still ends inside the 29 px top bar (y 3..27). Flags stay as they are.
TITLE_Y = 3
TITLES = (0, 2, 4, 6, 8, 10, 12, 13, 15)
LAYOUT = {
    'mainmenu': {'text': {i: {'box': [80, TITLE_Y, 160, 24], 'backdrop_at': [80, TITLE_Y]} for i in TITLES}},
    # Stock Italian has "N/A" for the auto-upgrade prompt (s_select_file_upgrade, key 133),
    # so the file name never shows. The Italian block (group 7) is packed, so the room comes
    # from "Informazioni lettore", stored twice for keys 117 and 118: 118 shares 117's copy.
    # Lists without row icons start their text at x 5, right against the green notch of the
    # selection bar (x 0..2): move it to x 14, keeping the right edge.
    'common': {'listbox': {b: {'text_x': 14} for b in (1, 2, 4, 5, 6)},
               # full-screen volume popup: its value moves from the top (142,38) into the hub
               'text': {6: {'box': [142, 115, 36, 20], 'backdrop_at': [142, 115]}}},
    # Now playing: title stays white, artist / album / 4th row and the EQ preset go list gray;
    # the two solid backdrops (scene 1 info boxes) follow the theme surfaces.
    'music': {'text': {2: {'ink': 0xC618}, 3: {'ink': 0xC618}, 4: {'ink': 0xC618}, 5: {'ink': 0xC618},
                       6: {'back': 0x2124}, 7: {'back': 0x18C3}}},
    # (Unlisted twin copies of bitmaps, e.g. the second selection bar behind scrolling names,
    # are repainted automatically by build_fw.py together with their bitmap.)
    # music.ap paints the now-playing panels with fixed colors (MIPS16 EXTEND+LI v2, imm16):
    # (0,28,320,151) and the art box (0,28,150,150) in stock gray 0x39E7, the lyrics art box in
    # 0x528A. They become the theme background 0x18C3 and surface 0x2124.
    'binpatch': {'music.ap': [
        {'offset': '0x3646', 'expect': 'e7f1076a', 'replace': 'c3f0036a', 'why': 'panel (0,28,320,151) 0x39E7 -> 0x18C3'},
        {'offset': '0xea78', 'expect': 'e7f1076a', 'replace': 'c3f0036a', 'why': 'cover box 0x39E7 -> 0x18C3'},
        {'offset': '0x2f36', 'expect': '8af20a6a', 'replace': '24f1046a', 'why': 'lyrics box 0x528A -> 0x2124'},
    ]},
    # Update Playlist (Crea lista): label (stock (20,96) 160x16) and value (stock (180,96) 120x24) moved inside
    # the narrower card; their backdrops (playlist_2 160 wide, playlist_0 50 wide) follow.
    'playlist': {'text': {1: {'box': [CREATE_LABEL_X, 96, 150, 16], 'backdrop_at': [CREATE_LABEL_X, 96]},
                          0: {'box': [CREATE_VALUE_X, 96, 100, 24], 'backdrop_at': [CREATE_VALUE_X, 96]}}},
    'setting': {'string_patch': [{'group': 7, 'key': 133, 'expect': 'N/A', 'text': 'Aggiorna con [%s]',
                                  'space_from': {'key': 118, 'alias_to': 117}}]},
}

# Diagnostic build (--diag). The first round (mainmenu_13/14/16/18 and the main-menu text
# boxes in loud colors) left the stray line dark, so this round colors the shared common.sty
# resources the UI code draws over the area of the selected item:
#   orange = the 8-frame check animation common_38..45 (36x26, drawn at 140,50)
#   cyan   = common_123 (36x20), backdrop of the common text box at 142,38
#   still dark = neither: look further
DIAG_COLORS = {('common', i): ((36, 26), '#ff8000') for i in range(38, 46)}
DIAG_COLORS[('common', 123)] = ((36, 20), '#00e5ff')


# ---------- output ----------
def solid(w, h, color):
    return Image.new('RGB', (w, h), color)


def build(diag=False):
    """{(stem, index): PIL image} for every bitmap this theme repaints."""
    out = {}
    bg = tuple(int(BG[i:i + 2], 16) for i in (1, 3, 5))
    for sel, (_, slot) in enumerate(ITEMS):
        img = render(main_menu(sel), 0, 29, 320, 211)
        band = img.crop((0, 0, 320, CLEAR_TOP - 29))       # screen rows 29..CLEAR_TOP-1
        if [c for _, c in band.getcolors(1 << 16)] != [bg]:
            raise SystemExit('main menu frame %d draws inside the repaint band y 29..%d' % (slot, CLEAR_TOP - 1))
        out[('mainmenu', slot)] = img
    out[('mainmenu', 1)] = render(flat(320, 29), 0, 0, 320, 29)     # top bar
    out[('mainmenu', 16)] = render(flat(320, 24), 0, 0, 320, 24)    # title backdrops
    out[('mainmenu', 17)] = render(flat(160, 24), 0, 0, 160, 24)
    out[('mainmenu', 18)] = render(flat(290, 20), 0, 0, 290, 20)
    out.update(list_bitmaps())
    out.update(music_bitmaps())
    out.update(status_bitmaps())
    out.update(eq_bitmaps())
    out.update(misc_bitmaps())
    out.update(message_bitmaps())
    out.update(usb_bitmaps())
    out.update(leftover_bitmaps())
    if diag:
        for key, ((w, h), color) in DIAG_COLORS.items():
            out[key] = solid(w, h, color)
    return out


# ---------- functional patch: manual library indexing ----------
# Stock firmware rebuilds the file list (MUSIC.LIB) after every USB session, card change and
# firmware update; with the 0.1.0 whole-card library that takes 20-25 min on 16,000 songs.
# entropiee12 (main, commit e86c4b7, after dev-zetta's V1.206 policy) gates the three
# triggers behind a Manual/Automatic setting. This is the "always manual" form of the same
# gates, without their compiled menu: each trigger takes the path the stock code already
# takes when no rebuild is needed. The list is rebuilt on demand from Settings > Create list.
MANUAL_INDEX = {
    'config.ap': [{'offset': '0x1e0c', 'expect': '0d22', 'replace': '0d10',
                   'why': 'boot/card change: beqz v0 -> b 0x1e28 (skip the rebuild)'}],
    'udisk.ap': [{'offset': '0x1908', 'expect': '0822', 'replace': '0810',
                  'why': 'after USB: beqz v0 -> b 0x191a (skip the rebuild)'}],
}
# The "card changed -> rebuild" message 0x861C in the shared event bank of six apps:
# EXTEND+LI v0,0x861C becomes LI v0,0 ; NOP (what entropiee12's gate leaves in manual mode).
for _member, _bank in (('mainmenu.ap', 0x21d00), ('browser.ap', 0x1ff00), ('music.ap', 0x34800),
                       ('setting.ap', 0x16900), ('config.ap', 0x18000), ('playlist.ap', 0x1e600)):
    MANUAL_INDEX.setdefault(_member, []).append(
        {'offset': '%#x' % (_bank + 0x3de), 'expect': '10f61c6a', 'replace': '006a0065',
         'why': 'card-changed event 0x861C -> 0'})


# ---------- version shown in Settings > Information ----------
# entropiee12 0.1.0 already redirects the "Software version" and "Build ID" rows of the
# Information screen (setting.ap bank 0x40114c00) to two 0x20-byte string slots in the bank's
# zero tail, file 0x33b8 and 0x33d8 (their docs/versioning.md). Only the two strings change.
RELEASE = '0.1.0'
AUTHOR = 'dvd01'
VERSION_ROW = '%s - %s' % (RELEASE, AUTHOR)
BUILD_ROW = 'm30-rework'


def _slot(text, size=16):
    raw = text.encode('ascii')
    if len(raw) >= size:
        raise SystemExit('version string too long: %r' % text)
    return (raw + b'\0' * (size - len(raw))).hex()


VERSION_INFO = {'setting.ap': [
    {'offset': '0x33b8', 'expect': _slot('0.1.0-release'), 'replace': _slot(VERSION_ROW),
     'why': 'Information: software version -> %s' % VERSION_ROW},
    {'offset': '0x33d8', 'expect': _slot('0.1.0'), 'replace': _slot(BUILD_ROW),
     'why': 'Information: build ID -> %s' % BUILD_ROW},
]}


def layout(diag=False, manual_index=False, version_info=False):
    lay = json.loads(json.dumps(LAYOUT))
    if version_info:
        for member, patches in VERSION_INFO.items():
            lay.setdefault('binpatch', {}).setdefault(member, []).extend(patches)
    for member, patches in KNOB_ARC.items():
        lay.setdefault('binpatch', {}).setdefault(member, []).extend(patches)
    if manual_index:
        for member, patches in MANUAL_INDEX.items():
            lay.setdefault('binpatch', {}).setdefault(member, []).extend(patches)
    return lay


def write_ppm(path, img):
    img = img.convert('RGB')
    with open(path, 'wb') as f:
        f.write(b'P6\n%d %d\n255\n' % img.size + img.tobytes())


def main(theme_dir, preview_dir=None, diag=False):
    os.makedirs(theme_dir, exist_ok=True)
    for name in os.listdir(theme_dir):             # start clean: no stale slots from older runs
        if name.endswith('.ppm') or name == 'layout.json':
            os.remove(os.path.join(theme_dir, name))
    images = build(diag)
    for (stem, i), img in sorted(images.items(), key=lambda kv: (kv[0][0], str(kv[0][1]))):
        write_ppm(os.path.join(theme_dir, '%s_%s.ppm' % (stem, i)), img)
    print('wrote %d bitmaps to %s%s' % (len(images), theme_dir, ' (DIAGNOSTIC colors)' if diag else ''))
    lay = layout(diag)
    with open(os.path.join(theme_dir, 'layout.json'), 'w') as f:
        json.dump(lay, f, indent=1)
    print('wrote layout.json (%d text boxes)' % sum(len(v.get('text', {})) for v in lay.values()))
    if preview_dir:
        os.makedirs(preview_dir, exist_ok=True)
        for (stem, i), img in images.items():
            img.save(os.path.join(preview_dir, '%s_%s.png' % (stem, i)))
        # full-screen previews of the main menu: top bar + frame (firmware text not drawn)
        for sel, (name, slot) in enumerate(ITEMS):
            screen = Image.new('RGB', (320, 240))
            screen.paste(images[('mainmenu', 1)], (0, 0))
            screen.paste(images[('mainmenu', slot)], (0, 29))
            screen.save(os.path.join(preview_dir, 'screen_menu_%d_%s.png' % (sel, name)))
        print('previews in', preview_dir)


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if a != '--diag']
    main(*args[:2], diag='--diag' in sys.argv[1:])
