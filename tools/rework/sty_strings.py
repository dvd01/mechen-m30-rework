"""Dump or compare the localized strings of an M30 .sty file.

usage: python -I sty_strings.py FILE.sty [KEY_SUBSTRING]
       python -I sty_strings.py --diff A.sty B.sty

Table 2 of a .sty holds one type-1 group per language; each group's data starts with a
table of {u32 absolute file offset, u32 byte length} pairs, one per string key, in the
order of the key names in the trailing <ResDescriptor> XML. Strings are UTF-16LE.
"""
import os
import struct
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'theme'))
import sty  # noqa: E402


def load(path):
    d = open(path, 'rb').read()
    xo = struct.unpack_from('<I', d, 0x30)[0]
    xe = d.index(b'</ResDescriptor>', xo) + len(b'</ResDescriptor>')
    root = ET.fromstring(d[xo:xe].decode('utf-8-sig'))
    langs = root.findall(".//ResEntry[@Type='Language']")
    groups = [e for e in sty.parse(d) if e[0] == 1]
    out = {}
    for li, (lang, (_, off, ln, a, b)) in enumerate(zip(langs, groups)):
        keys = [s.attrib['Name'] for s in lang.findall('String')]
        table = {}
        for k in range(a):
            so, sl = struct.unpack_from('<II', d, off + 8 * k)
            raw = d[so:so + sl]
            table[keys[k] if k < len(keys) else '#%d' % k] = raw.decode('utf-16-le', 'replace').rstrip('\x00')
        out[lang.attrib['Name']] = table
    return out


def main(argv):
    if argv[0] == '--diff':
        a, b = load(argv[1]), load(argv[2])
        for lang in a:
            for k in a[lang]:
                if a[lang].get(k) != b.get(lang, {}).get(k):
                    print('%-12s %-28s %r -> %r' % (lang, k, a[lang].get(k), b.get(lang, {}).get(k)))
        return
    data = load(argv[0])
    sub = argv[1] if len(argv) > 1 else ''
    for lang, table in data.items():
        for k, v in table.items():
            if sub.lower() in k.lower() or sub.lower() in v.lower():
                print('%-12s %-28s %r' % (lang, k, v))


if __name__ == '__main__':
    main(sys.argv[1:])
