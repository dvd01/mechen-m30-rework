"""Build a local HTML gallery of the extracted UI bitmaps.

usage: python -I make_gallery.py UI_DIR

UI_DIR is the folder written by extract_ui.py (with index.json). Writes UI_DIR/gallery.html
with every PNG embedded, so the page works on its own.
"""
import base64
import html
import json
import os
import sys

NOTES = {
    'mainmenu': 'Main menu. One 320×211 frame per selected item, with icons and wheel; the firmware only '
                'writes the item name on the 320×29 bar at the top. There is also an unused orange '
                '320×176 frame.',
    'common': 'Shared by every list (folders, settings, library): 320×240 backgrounds, selection bar and '
              'other 310×29 bars, status-bar icons, digits, volume popup. List text is white and drawn '
              'by the code.',
    'music': 'Now playing: 150×150 cover box, buttons, 231×6 progress bar, small info icons.',
    'logo': 'Unused full-screen SDK logo (aigo).',
    'config': 'Backdrop and six 145×180 charging frames.',
    'playlist': 'Library rebuild (Update Playlist) band and indicator.',
    'udisk': 'USB storage screen.',
    'usound': 'USB audio (DAC) screen.',
    'upgrade': 'Firmware upgrade screen.',
    'end': 'Power-off icon.',
}
ORDER = ['mainmenu', 'common', 'music', 'logo', 'config', 'playlist', 'udisk', 'usound', 'upgrade', 'end']


def main(ui_dir):
    ix = json.load(open(os.path.join(ui_dir, 'index.json')))
    stems = [s for s in ORDER if s in ix] + sorted(s for s in ix if s not in ORDER)
    total = sum(len(v) for v in ix.values())
    nav = ''.join('<a href="#%s">%s <span>%d</span></a>' % (s, s, len(ix[s])) for s in stems)
    sections = []
    for s in stems:
        cards = []
        for b in ix[s]:
            name = '%s_%d' % (s, b['i'])
            png = open(os.path.join(ui_dir, s, name + '.png'), 'rb').read()
            src = 'data:image/png;base64,' + base64.b64encode(png).decode('ascii')
            cards.append(
                '<figure data-w="%d" data-h="%d"><div class="pic"><img src="%s" width="%d" height="%d" '
                'alt="%s"></div><figcaption><b>%s</b><span>%d×%d</span></figcaption></figure>'
                % (b['w'], b['h'], src, b['w'], b['h'], name, name, b['w'], b['h']))
        sections.append('<section id="%s"><h2>%s.sty <small>%d bitmaps</small></h2><p>%s</p>'
                        '<div class="grid">%s</div></section>'
                        % (s, s, len(ix[s]), html.escape(NOTES.get(s, '')), ''.join(cards)))

    page = TEMPLATE.replace('{{NAV}}', nav).replace('{{SECTIONS}}', ''.join(sections)) \
                   .replace('{{TOTAL}}', str(total))
    out = os.path.join(ui_dir, 'gallery.html')
    open(out, 'w', encoding='utf-8').write(page)
    print('wrote', out)


TEMPLATE = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>UI MECHEN M30</title>
<style>
:root { --bg:#f4f4f2; --fg:#1d1d1f; --muted:#6b6b70; --card:#fff; --line:#dcdcd8; --accent:#c0392b;
        --chk1:#e9e9e6; --chk2:#fff; }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {
  --bg:#141416; --fg:#ececee; --muted:#9a9aa0; --card:#1d1d21; --line:#2e2e33; --accent:#ff6b5b;
  --chk1:#26262b; --chk2:#1d1d21; } }
:root[data-theme="dark"] { --bg:#141416; --fg:#ececee; --muted:#9a9aa0; --card:#1d1d21; --line:#2e2e33;
  --accent:#ff6b5b; --chk1:#26262b; --chk2:#1d1d21; }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--fg); font:15px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; }
header { position:sticky; top:0; z-index:5; background:var(--bg); border-bottom:1px solid var(--line); padding:12px 16px; }
h1 { font-size:18px; margin:0 0 8px; }
h1 small { color:var(--muted); font-weight:400; font-size:14px; }
.bar { display:flex; flex-wrap:wrap; gap:6px 14px; align-items:center; }
nav { display:flex; flex-wrap:wrap; gap:6px; }
nav a { text-decoration:none; color:var(--fg); border:1px solid var(--line); border-radius:999px; padding:2px 10px; font-size:13px; }
nav a span { color:var(--muted); }
nav a:hover { border-color:var(--accent); }
.ctl { display:flex; gap:6px; align-items:center; font-size:13px; color:var(--muted); }
.ctl button { font:inherit; border:1px solid var(--line); background:var(--card); color:var(--fg); border-radius:6px; padding:2px 8px; cursor:pointer; }
.ctl button[aria-pressed="true"] { border-color:var(--accent); color:var(--accent); }
main { padding:8px 16px 48px; max-width:1400px; margin:0 auto; }
section { padding-top:16px; scroll-margin-top:110px; }
h2 { font-size:17px; margin:8px 0 4px; }
h2 small { color:var(--muted); font-weight:400; font-size:13px; }
section > p { margin:0 0 12px; color:var(--muted); max-width:80ch; }
.grid { display:flex; flex-wrap:wrap; gap:12px; align-items:flex-start; }
figure { margin:0; background:var(--card); border:1px solid var(--line); border-radius:8px; padding:8px; max-width:100%; }
.pic { background-color:var(--chk2); background-image:linear-gradient(45deg,var(--chk1) 25%,transparent 25%,transparent 75%,var(--chk1) 75%),
       linear-gradient(45deg,var(--chk1) 25%,transparent 25%,transparent 75%,var(--chk1) 75%);
       background-size:12px 12px; background-position:0 0,6px 6px; display:flex; align-items:center; justify-content:center;
       min-width:40px; min-height:40px; overflow:auto; max-width:100%; }
img { image-rendering:pixelated; display:block; }
figcaption { display:flex; justify-content:space-between; gap:12px; font-size:12px; margin-top:6px; }
figcaption b { font-weight:600; }
figcaption span { color:var(--muted); font-variant-numeric:tabular-nums; }
</style>
</head>
<body>
<header>
  <h1>UI MECHEN M30 <small>firmware entropiee12 0.1.0 · {{TOTAL}} bitmaps · 320×240 screen</small></h1>
  <div class="bar">
    <nav>{{NAV}}</nav>
    <div class="ctl">Zoom
      <button data-z="1">1×</button><button data-z="2" aria-pressed="true">2×</button><button data-z="3">3×</button>
    </div>
  </div>
</header>
<main>{{SECTIONS}}</main>
<script>
(function () {
  var key = 'm30-gallery-zoom', z = window.innerWidth < 760 ? 1 : 2;
  try { z = parseInt(localStorage.getItem(key), 10) || z; } catch (e) {}
  function apply(n) {
    z = n;
    document.querySelectorAll('figure').forEach(function (f) {
      var w = +f.dataset.w, h = +f.dataset.h, s = n;
      if (w * h < 400 && n < 3) s = n + 1;           // tiny icons get one extra step
      var img = f.querySelector('img'); img.width = w * s; img.height = h * s;
    });
    document.querySelectorAll('.ctl button').forEach(function (b) {
      b.setAttribute('aria-pressed', String(+b.dataset.z === n));
    });
    try { localStorage.setItem(key, String(n)); } catch (e) {}
  }
  document.querySelectorAll('.ctl button').forEach(function (b) {
    b.addEventListener('click', function () { apply(+b.dataset.z); });
  });
  apply(z);
})();
</script>
</body>
</html>
'''

if __name__ == '__main__':
    main(sys.argv[1])
