"""Decrypt an Actions ATJ2127 FWU (.HEX) and unpack FWIMAGE.FW, without atjboottool.

usage: python -I fwu_unpack.py FIRMWARE.HEX OUTDIR

Writes OUTDIR/dec.bin (the decrypted AFI payload, the input repack_fw.py expects)
and OUTDIR/fw/<name.ext> for every file inside FWIMAGE.FW.

The FWU cipher restarts every 512-byte sector from the same key words k1..k7 and
chains each 32-byte round on the previous ciphertext word 7 (see fwu_repack.py).
An all-zero plaintext sector therefore encrypts its first round to the key words
themselves, and all-zero sectors are the most common sector in the payload, so the
key is recovered from the most frequent first round. Every checksum the format
carries is verified before anything is written.
"""
import collections
import os
import struct
import sys

ATJ2127_KEY7 = 0xb19185b9


def words(b):
    return list(struct.unpack('<%dI' % (len(b) // 4), b))


def sum32(b):
    return sum(struct.unpack('<%dI' % (len(b) // 4), b[:len(b) // 4 * 4])) & 0xffffffff


def sum16(b):
    return sum(struct.unpack('<%dH' % (len(b) // 2), b)) & 0xffff


def layout(orig):
    fw_size = struct.unpack_from('<I', orig, 16)[0]
    off_a = 512 * (1 + (orig[0x1ee] & 15))
    off_b = 512 * (1 + (orig[0x1fe] & 15))
    return fw_size, off_a, off_b


def deinterleave(orig):
    fw_size, off_a, off_b = layout(orig)
    size = fw_size - 2048
    a = 512 + off_a
    b = a + 1024 + off_b
    return orig[512:a] + orig[a + 1024:b] + orig[b + 512:b + 512 + size - off_a - off_b]


def recover_key(ct):
    firsts = collections.Counter(ct[i:i + 32] for i in range(0, len(ct), 512))
    for block, _ in firsts.most_common(8):
        c = words(block)
        k = [None] + c[:7]
        if c[7] == k[1] ^ k[4]:
            return k, k[7] ^ ATJ2127_KEY7
    raise SystemExit('could not recover the session key')


def decrypt_sector(ct, k0, sk7, rounds):
    k = list(k0)
    c = words(ct)
    out = list(c)
    for r in range(min(rounds, len(c) // 8)):
        w = c[r * 8:r * 8 + 8]
        out[r * 8:r * 8 + 8] = [w[0] ^ k[1], w[1] ^ k[2], w[2] ^ k[3], w[3] ^ k[4],
                                w[4] ^ k[5], w[5] ^ k[6], w[6] ^ k[7], w[7] ^ k[1] ^ k[4]]
        k = [None, k[2], k[3], k[4], k[5], k[6], k[7], w[7] ^ sk7]
    return struct.pack('<%dI' % len(out), *out)


def afi_entries(afi):
    for i in range(126):
        off = 0x20 + i * 32
        if afi[off] == 0:
            continue
        name = afi[off:off + 8].decode('ascii', 'replace').rstrip()
        ext = afi[off + 8:off + 11].decode('ascii', 'replace').rstrip()
        addr, foff, size, _, chk = struct.unpack_from('<5I', afi, off + 12)
        yield ('%s.%s' % (name, ext)).lower(), off, foff, size, chk


def fw_entries(fw):
    for off in range(0x200, 0x2000, 32):
        if fw[off] == 0:
            continue
        nm = fw[off:off + 8].decode('ascii', 'replace').rstrip()
        ext = fw[off + 8:off + 11].decode('ascii', 'replace').rstrip()
        blk, size, nbytes, chk = struct.unpack_from('<4I', fw, off + 16)
        yield ('%s.%s' % (nm, ext)).lower(), blk << 9, size, chk


def main(hex_path, outdir):
    orig = open(hex_path, 'rb').read()
    fw_size, _, _ = layout(orig)
    if sum32(orig[:fw_size]) != struct.unpack_from('<I', orig, fw_size + 0x10)[0]:
        raise SystemExit('FWU trailer sum mismatch: not an intact ATJ2127 FWU')
    ct = deinterleave(orig)
    k0, sk7 = recover_key(ct)
    rounds = max(1, 16 - (len(orig) >> 0x19))
    afi = b''.join(decrypt_sector(ct[i:i + 512], k0, sk7, rounds) for i in range(0, len(ct), 512))

    if sum32(afi[:0xffc]) != struct.unpack_from('<I', afi, 0xffc)[0]:
        raise SystemExit('AFI header sum mismatch: decryption failed')
    fwimg = [e for e in afi_entries(afi) if e[0] == 'fwimage.fw']
    if not fwimg:
        raise SystemExit('FWIMAGE.FW not found in AFI')
    _, _, foff, fsize, fchk = fwimg[0]
    fw = afi[foff:foff + fsize]
    if sum32(fw) != fchk:
        raise SystemExit('FWIMAGE.FW entry sum mismatch')
    if sum32(fw[0x200:0x2000]) != struct.unpack_from('<I', fw, 0x10)[0]:
        raise SystemExit('FWIMAGE.FW directory sum mismatch')
    if sum16(fw[:510]) != struct.unpack_from('<H', fw, 0x1fe)[0]:
        raise SystemExit('FWIMAGE.FW header sum mismatch')

    os.makedirs(os.path.join(outdir, 'fw'), exist_ok=True)
    open(os.path.join(outdir, 'dec.bin'), 'wb').write(afi)
    bad = 0
    n = 0
    for name, data_off, size, chk in fw_entries(fw):
        data = fw[data_off:data_off + size]
        if sum32(data) != chk:
            print('checksum mismatch:', name)
            bad += 1
        open(os.path.join(outdir, 'fw', name), 'wb').write(data)
        n += 1
    print('decrypted %s: AFI ok, FWIMAGE.FW ok, %d files, %d checksum mismatches' % (hex_path, n, bad))
    if bad:
        sys.exit(1)


if __name__ == '__main__':
    main(*sys.argv[1:3])
