"""Embed the main-menu preview PNGs into the proposal page as data URIs.

usage: python -I embed_previews.py PREVIEW_DIR PAGE.html

Replaces the /*PREVIEWS*/ ... /*END PREVIEWS*/ block of PAGE.html with every
screen_menu_*.png of PREVIEW_DIR (written by theme_m30.py), so the page shows the real
bitmaps even when opened as a local file. Run it again after regenerating the theme.
"""
import base64
import json
import os
import re
import sys


def main(preview_dir, page):
    data = {}
    for name in sorted(os.listdir(preview_dir)):
        if name.startswith('screen_menu_') and name.endswith('.png'):
            raw = open(os.path.join(preview_dir, name), 'rb').read()
            data[name] = 'data:image/png;base64,' + base64.b64encode(raw).decode('ascii')
    if not data:
        raise SystemExit('no screen_menu_*.png in %s' % preview_dir)
    html = open(page, encoding='utf-8').read()
    block = '/*PREVIEWS*/const PREVIEWS = %s;/*END PREVIEWS*/' % json.dumps(data)
    new, n = re.subn(r'/\*PREVIEWS\*/.*?/\*END PREVIEWS\*/', lambda m: block, html, flags=re.S)
    if n != 1:
        raise SystemExit('marker block not found exactly once in %s' % page)
    open(page, 'w', encoding='utf-8').write(new)
    print('embedded %d previews (%d KB) into %s' % (len(data), len(block) // 1024, page))


if __name__ == '__main__':
    main(*sys.argv[1:3])
