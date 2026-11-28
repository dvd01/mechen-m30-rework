"""Build a self-contained before/after page from two folders of same-named PNGs.

usage: python -I make_compare.py BEFORE_DIR AFTER_DIR OUT.html "Title" [label=caption ...]
"""
import base64
import html
import os
import sys


def uri(path):
    return 'data:image/png;base64,' + base64.b64encode(open(path, 'rb').read()).decode('ascii')


def main(before, after, out, title, *captions):
    cap = dict(c.split('=', 1) for c in captions)
    names = sorted(n for n in os.listdir(after) if n.endswith('.png') and os.path.exists(os.path.join(before, n)))
    rows = ''.join(
        '<section><h2>%s</h2><div class="pair"><figure><img src="%s" alt=""><figcaption>Stock</figcaption></figure>'
        '<figure><img src="%s" alt=""><figcaption>M30 Rework</figcaption></figure></div></section>'
        % (html.escape(cap.get(n[:-4], n[:-4])), uri(os.path.join(before, n)), uri(os.path.join(after, n)))
        for n in names)
    page = '''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>%s</title><style>
:root{--bg:#f4f4f2;--fg:#1d1d1f;--muted:#6b6b70;--card:#fff;--line:#dcdcd8}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#0e0e10;--fg:#ececee;--muted:#9a9aa0;--card:#18181b;--line:#2b2b30}}
:root[data-theme="dark"]{--bg:#0e0e10;--fg:#ececee;--muted:#9a9aa0;--card:#18181b;--line:#2b2b30}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,"Segoe UI",sans-serif}
main{max-width:1100px;margin:0 auto;padding:20px 16px 48px}h1{font-size:22px;margin:0 0 4px}p.lead{color:var(--muted);margin:0 0 8px;max-width:80ch}
h2{font-size:16px;margin:24px 0 8px}.pair{display:flex;flex-wrap:wrap;gap:14px}
figure{margin:0;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:8px;max-width:100%%}
img{display:block;width:640px;max-width:100%%;height:auto;image-rendering:pixelated;border-radius:3px}
figcaption{font-size:13px;color:var(--muted);margin-top:6px}
</style></head><body><main><h1>%s</h1>
<p class="lead">Screens composed from the real firmware bitmaps at the positions read from its style records, shown at 2&times;. The text uses a desktop font instead of the player's, at the same position and in the same colors.</p>
%s</main></body></html>''' % (html.escape(title), html.escape(title), rows)
    open(out, 'w', encoding='utf-8').write(page)
    print('wrote', out, '(%d screens)' % len(names))


if __name__ == '__main__':
    main(*sys.argv[1:])
