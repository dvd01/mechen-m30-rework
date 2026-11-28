"""One command for the whole MECHEN M30 Rework pipeline.

usage: python -I tools/rework/build_all.py [BASE.HEX] [--name NAME]

Defaults: BASE = local/firmware/MECHEN_M30_entropiee12_0.1.0.HEX, NAME = rework.
Steps (all outputs under local/, which git ignores):
  1. decrypt and unpack BASE                 -> local/work/<base name>/
  2. draw the theme bitmaps + layout.json    -> local/theme/<NAME>/
  3. render previews: stock and themed       -> local/preview/screens/{stock,<NAME>}/
     and a side-by-side page                 -> local/preview/screens/compare.html
  4. build and verify the firmware           -> local/build/MECHEN_M30_<NAME>.HEX
  5. regenerate the resource map             -> docs/resource-map.md
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, HERE)
import build_fw  # noqa: E402
import fwu_unpack  # noqa: E402
import make_compare  # noqa: E402
import preview_ui  # noqa: E402
import resource_map  # noqa: E402
import theme_m30  # noqa: E402

CAPTIONS = {
    'list_0': 'Folder view (folders and songs)',
    'list_0_scroll': 'Long name scrolling on the selected row',
    'list_1': 'Menu (e.g. Settings)',
    'list_2': 'Options with a check mark (e.g. Repeat mode)',
    'list_3': 'Numbered list (e.g. Favorites)',
    'list_4': 'List with a header (e.g. albums of an artist)',
    'list_5': 'Wide list (e.g. All songs)',
    'list_6': '5-row variant (e.g. Equalizer)',
    'np_1_cover': 'Now playing, song with cover art',
    'np_2_no_cover': 'Now playing, song without cover art, paused',
    'vol_1_bar': 'Volume bar popup (drawn over the current screen)',
    'vol_2_brightness': 'Brightness bar popup',
    'vol_3_knob': 'Full-screen volume popup (knob)',
    'eq_1_preset': 'Equalizer, Rock preset',
    'eq_2_custom': 'Custom equalizer: knobs drawn by the code (with a simulated erase)',
    'sys_1_update_playlist': 'Update Playlist: progress band over Settings (simulated text)',
    'sys_2_power_off': 'Power off',
    'sys_3_charging': 'Charging (frame 4 of 6 of the animation)',
    'msg_1_ok': 'Success message',
    'msg_2_warning': 'Warning message',
    'msg_3_done': 'Done (last frame of the animated check)',
    'msg_4_question': 'Question with buttons (button position assumed)',
    'msg_5_lock': 'Key lock on',
    'msg_6_unlock': 'Key lock: first frame, padlock open',
    'msg_7_clock': 'Big digits of the time setting (layout assumed)',
    'usb_1_disk': 'Connected to a computer (USB)',
    'usb_2_audio': 'USB sound card (DAC)',
    'usb_3_upgrade': 'Firmware upgrade (bar position assumed)',
}


def local(*parts):
    return os.path.join(ROOT, 'local', *parts)


def main(argv):
    name = 'rework'
    if '--name' in argv:
        i = argv.index('--name')
        name = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    base = argv[0] if argv else local('firmware', 'MECHEN_M30_entropiee12_0.1.0.HEX')
    base_name = os.path.splitext(os.path.basename(base))[0].replace('MECHEN_M30_', '')
    work = local('work', base_name)
    if not os.path.isdir(os.path.join(work, 'fw')):
        print('== 1. decrypting the base')
        fwu_unpack.main(base, work)
    fw = os.path.join(work, 'fw')
    print('== 2. drawing theme', name)
    theme = local('theme', name)
    theme_m30.main(theme, local('preview', 'bitmaps', name))
    print('== 3. previews')
    shots = local('preview', 'screens')
    preview_ui.main(fw, os.path.join(shots, 'stock'))
    preview_ui.main(fw, os.path.join(shots, name), theme)
    caps = ['%s=%s' % kv for kv in CAPTIONS.items()]
    make_compare.main(os.path.join(shots, 'stock'), os.path.join(shots, name),
                      os.path.join(shots, 'compare.html'), 'Stock and %s' % name, *caps)
    print('== 4. firmware')
    out = local('build', 'MECHEN_M30_%s.HEX' % name)
    build_fw.main(base, theme, out)
    print('== 5. resource map')
    resource_map.main(fw, theme, os.path.join(ROOT, 'docs', 'resource-map.md'))


if __name__ == '__main__':
    main(sys.argv[1:])
