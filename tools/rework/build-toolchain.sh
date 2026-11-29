#!/bin/bash
# Install the build.sh toolchain on Ubuntu (tested on Ubuntu 26.04 under WSL 2), as root.
#
# usage: sudo tools/rework/build-toolchain.sh [PREFIX]      (default PREFIX: /opt/m30)
#
# Ubuntu ships no mips64-linux-gnu cross compiler, and the patch blobs link at fixed
# addresses that only match the code GCC 16.2 emits (the toolchain of the releases is
# Fedora 44's GCC 16.2.1 / binutils 2.46.1, docs/qemu-workspace-audit.md). With another
# GCC, build.sh stops at the playall.h address check. So this builds a bare C-only
# mips64-linux-gnu cross compiler from the GNU sources, plus atjboottool from Rockbox,
# pinned to the last revision with the --fwu/--afi/--fw options build.sh uses (Rockbox
# 792afde, 2026-11-16, renamed --fwu to --fwu-decrypt).
#
# Afterwards: PATH=$PREFIX/cross/bin:$PATH ATJBOOTTOOL=$PREFIX/rockbox/utils/atj2137/atjboottool/atjboottool \
#             QEMU=qemu-mipsel ./build.sh --test STOCK.HEX build      (or tools/rework/wsl-build.sh)
set -euo pipefail
P=${1:-/opt/m30}
BINUTILS=2.46.1 GCC=16.2.0 ROCKBOX=d54b9e6f8d6f43224aa39b94036486ac2aceee91
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
# qemu-user (static binaries, qemu-mipsel) and gcc-multilib (32-bit host tests) for --test
apt-get install -y -qq g++ make libgmp-dev libmpfr-dev libmpc-dev flex bison texinfo xz-utils curl git \
  zlib1g-dev python3 qemu-user gcc-multilib >/dev/null

mkdir -p "$P/src"; cd "$P/src"
[ -f binutils-$BINUTILS.tar.xz ] || curl -sSfLO https://ftp.gnu.org/gnu/binutils/binutils-$BINUTILS.tar.xz
[ -f gcc-$GCC.tar.xz ] || curl -sSfLO https://ftp.gnu.org/gnu/gcc/gcc-$GCC/gcc-$GCC.tar.xz
rm -rf binutils-$BINUTILS gcc-$GCC b-binutils b-gcc
tar xf binutils-$BINUTILS.tar.xz; tar xf gcc-$GCC.tar.xz
J=$(nproc)
mkdir b-binutils; cd b-binutils
../binutils-$BINUTILS/configure --target=mips64-linux-gnu --prefix="$P/cross" --disable-nls --disable-werror \
  --disable-gdb --disable-gdbserver --disable-sim --disable-gprofng >/dev/null
make -s -j"$J" >/dev/null; make -s install >/dev/null
cd "$P/src"; mkdir b-gcc; cd b-gcc
PATH="$P/cross/bin:$PATH" ../gcc-$GCC/configure --target=mips64-linux-gnu --prefix="$P/cross" --enable-languages=c \
  --without-headers --disable-nls --disable-shared --disable-threads --disable-multilib \
  --disable-libssp --disable-libgomp --disable-libquadmath --disable-libatomic --disable-libsanitizer \
  --disable-bootstrap >/dev/null
PATH="$P/cross/bin:$PATH" make -s -j"$J" all-gcc >/dev/null; make -s install-gcc >/dev/null

cd "$P"
[ -d rockbox ] || git clone -q --depth 1 --filter=blob:none --sparse https://github.com/Rockbox/rockbox.git rockbox
cd rockbox
git sparse-checkout set utils/atj2137/atjboottool
git fetch -q --depth 1 origin $ROCKBOX && git checkout -q FETCH_HEAD
make -s -C utils/atj2137/atjboottool >/dev/null 2>&1
"$P/cross/bin/mips64-linux-gnu-gcc" --version | head -1
utils/atj2137/atjboottool/atjboottool --help 2>&1 | grep -q -- '--fwu ' && echo "atjboottool ok"
