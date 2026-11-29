# MECHEN M30 Rework

*[Leggi in italiano](README.it.md)*

A complete redesign of the **MECHEN M30** MP3 player interface: a dark, flat theme with a single green accent color, in place of the stock red, chrome-style artwork.

![Main menu, folder view, now playing and volume knob in MECHEN M30 Rework](docs/img/m30-rework.png)

The theme is applied on top of **[entropiee12/mechen-m30-firmware](https://github.com/entropiee12/mechen-m30-firmware) 0.1.0**, which in turn includes the [averagenative/mechen-m30-firmware](https://github.com/averagenative/mechen-m30-firmware) patches: fixed shuffle, whole-card shuffle, fast wheel scrolling, buttons with the screen off, a larger library and M3U playlists. This repository is a GitHub fork of entropiee12's, to credit the work it builds on; the `m30-rework` branch contains only this project's files, and their firmware sources stay in [their repository](https://github.com/entropiee12/mechen-m30-firmware).

The firmware gets new artwork, layout tweaks and a few recolored code-drawn fills, plus a single behavior change: **the file list is no longer rebuilt automatically**. With the 0.1.0 whole-card library, the rebuild ran after every USB session and took 20–25 minutes on large cards. Now you start it when you need it. This is the "always manual" form of the gate entropiee12 added in their development branch.

> **Warning:** unofficial firmware made by reverse engineering. A failed install can leave the player unable to boot: read [Recovery](#recovery) before installing. Use it at your own risk.

## Branches

This branch, `m30-rework`, is the stable **0.1.0** line: the theme on top of entropiee12's 0.1.0 release. It stays as it is. Development continues on two more branches:

- [`main`](https://github.com/dvd01/mechen-m30-rework/tree/main): a copy of entropiee12's `main`, kept in sync with their repository;
- [`develop`](https://github.com/dvd01/mechen-m30-rework/tree/develop): their `main` with every file kept, plus this theme and a few general changes meant to go back to them as pull requests. Builds from it are published as pre-releases. See [docs/m30-rework.md](https://github.com/dvd01/mechen-m30-rework/blob/develop/docs/m30-rework.md) on that branch.

For daily use, the 0.1.0 release is the one to install.

## Status

| Screen | Status |
|---|---|
| Main menu | Done. Large carousel, the item's own localized name at the top (follows the player language) |
| Lists (folders, library, settings, options, favorites) | Done, scrolling names included |
| Now playing | Done. Panel, rows, times, progress bar, buttons, shuffle and repeat |
| Italian upgrade prompt | Fixed: "Aggiorna con [file]" instead of "N/A" |
| File list (library) | **Manual only**: no longer rebuilt after every USB session. Update it from Setting → Update Playlist |
| Status bar (volume, card, play state, battery) | Done |
| Volume and brightness popups (bar and knob) | Done. The knob shows the value in the center and a green level arc |
| Equalizer | Done (presets and custom) |
| Messages, animated check, key lock, big digits, buttons | Done; not every one of these screens has been seen on the player |
| Update Playlist (progress) | Done. Card narrower than the screen, so the scrollbar stays visible; the indicator is a sliding segment, the real progress is the percentage |
| Power off, charging | Done |
| Boot logo | Left as is: the MECHEN logo lives in the boot record (`norbrec.bin`), outside the UI, and changing it is risky |
| USB (storage and sound card) and upgrade screen | Done; not every one of these screens has been seen on the player |

![Equalizer, Update Playlist, question with buttons, key lock, USB and charging](docs/img/more-screens.png)

The previews are rendered by `build_all.py` from the real firmware bitmaps at their real positions; the text is simulated with a desktop font.

The theme was tested on a MECHEN M30 (Actions ATJ2127 firmware, MECHEN release 2025-06-26). A few rare screens have not shown up on the player during testing: they are marked in the table.

## Download a release

The current version is **0.1.0**. The player shows it under **Setting → Information**: software version `0.1.0 - dvd01`, build ID `m30-rework`. The version number is set in `tools/rework/theme_m30.py` (`RELEASE`).

Each release has:
- `MECHEN_M30.HEX`: the ready firmware, to copy to the card (see [Install on the player](#install-on-the-player));
- `MECHEN_M30-rework-X.Y.Z.bps`: a patch that turns the stock MECHEN **2025-06-26** firmware (`MECHEN_M30.HEX`, SHA-256 `6c7e27c8c90c4942664d66a0d6c9f9e48f8d3bc7d2d24223568255e233551258`) into the same file. The [`patches`](patches) folder holds the same patch;
- `SHA256SUMS.txt`: the file hashes.

To apply the patch without Python, open [Rom Patcher JS](https://www.marcrobledo.com/RomPatcher.js/), pick the stock `MECHEN_M30.HEX` as the ROM and the `.bps` as the patch, then rename the result to `MECHEN_M30.HEX`. [Floating IPS](https://github.com/Alcaro/Flips) works too. With Python:
```
python tools/bps.py apply MECHEN_M30.HEX patches/MECHEN_M30-rework-0.1.0.bps MECHEN_M30_new.HEX
```
If the input is not the stock 2025-06-26 file, the patch stops with an error and writes nothing.

It only works on the MECHEN M30 with the Actions firmware, not on the "Version 2.0" with the Rockchip chip.

## Building it yourself: requirements

- Python 3 (tested with 3.14) with **Pillow** and **PyMuPDF**:
  ```
  pip install pillow pymupdf
  ```
- The base firmware `MECHEN_M30.HEX` from **entropiee12's 0.1.0 release** (SHA-256 `9385c18c29e43ba9af80b5baa16d93947ca6890f425d6da2919c95bda02e1e1d`).

No compiler, `atjboottool` or Linux is needed: decrypting, editing and re-encrypting the firmware is done in Python, Windows included.

## Build the firmware

1. Copy the base firmware to `local/firmware/MECHEN_M30_entropiee12_0.1.0.HEX`.
2. From the repository root run:
   ```
   python -I tools/rework/build_all.py
   ```

The script:
1. decrypts the base firmware into `local/work/`;
2. draws every theme bitmap into `local/theme/rework/`;
3. renders stock and themed previews, with a side-by-side page, into `local/preview/screens/`;
4. builds **`local/build/MECHEN_M30_rework.HEX`** and verifies it. The check decrypts the result again, validates every checksum and confirms that only the expected files changed;
5. regenerates `docs/resource-map.md`.

The build is reproducible: the same base always gives the same file (current SHA-256 `32da203e54fd0341ebf9a157aa58fc8b79a68752f52c16168cbc4529c5b4eb50`).

## Install on the player

1. Connect the player to the computer.
2. In the root folder of the card, delete any `MECHEN_M30.HEX` and `MECHEN_M30~.HEX`.
3. Copy the firmware (from a release, or built and renamed) as **`MECHEN_M30.HEX`**. It must be the only `.HEX` on the card.
4. Unplug the player, go to **Setting → Auto upgrade** and confirm. Do not turn the player off until the upgrade has finished.

After the upgrade the player renames the file to `MECHEN_M30~.HEX`, so it doesn't install it again. Then run **Setting → Update Playlist** to build the library.

**After adding or removing music**, run **Setting → Update Playlist** to refresh the library views (All songs, Artists, Albums, Genres). **Folder view** reads the card directly, so it is always current without it.

## Recovery

- **If the player still boots:** reinstall a working firmware, such as entropiee12's 0.1.0 or the stock MECHEN one, the same way.
- **If it is stuck on the logo or on a black screen:** use the USB recovery mode (ADFU). With the player off and unplugged, **hold Menu while you plug in the USB cable**. Then install the stock M30 `.fw` image with MECHEN's Windows upgrade tool. entropiee12 documented the recovery key. Download and keep the stock `.fw` before experimenting.

## Repository layout

```
README.md                 this file (Italian: README.it.md)
LICENSE                   MIT
docs/findings.md          what we learned about the firmware: formats, traps, offsets
docs/scoperte.md          the same, in Italian
docs/resource-map.md      every UI bitmap: role, where it is drawn, whether the theme repaints it
                          (generated by the build, do not edit by hand)
docs/img/                 previews
patches/MECHEN_M30-rework-*.bps   the patch of each release, against stock 2025-06-26
tools/rework/             this project's tools (below)
tools/bps.py, tools/repack_fw.py, tools/fwu_repack.py, tools/theme/sty.py
                          averagenative's / entropiee12's tools, copied unchanged (MIT):
                          the build needs them to decrypt, repack and patch the firmware
local/                    local only, ignored by git: firmware, decrypted files, builds,
                          previews with stock artwork, release files
```

### Tools in `tools/rework/`

| Script | Purpose |
|---|---|
| `build_all.py` | The whole pipeline in one command: decrypt, theme, previews, verified firmware |
| `theme_m30.py` | Defines the theme: draws every bitmap as SVG, rasterizes it with 4× supersampling, writes `layout.json` |
| `build_fw.py` | Applies a theme to a firmware: bitmaps, hidden copies, layout, strings, code constants. Re-encrypts and verifies |
| `fwu_unpack.py` | Decrypts a `.HEX` and unpacks `FWIMAGE.FW` without `atjboottool` |
| `preview_ui.py` | Previews lists, now playing, popups and system screens with the real firmware bitmaps and positions |
| `listbox.py` | Decodes the 7 list styles of `common.sty` |
| `sty_layout.py` | Prints the scenes, picture boxes and text boxes of a `.sty` |
| `sty_strings.py` | Prints or compares the translated strings of a `.sty` |
| `mips16_find.py` | Finds constants (colors, coordinates) in the apps' MIPS16 code |
| `resource_map.py` | Generates `docs/resource-map.md` from the firmware data |
| `extract_ui.py`, `make_gallery.py` | Extract every bitmap of a firmware as PNG, with an HTML gallery |
| `make_compare.py`, `embed_previews.py` | Comparison and preview HTML pages |

## Next steps

1. When they show up on the player: check the buttons, big digits and upgrade bar, whose position is set by the code.

Set aside for now:
- Screen layouts: positions and sizes are in the `.sty` records and can be changed (see `docs/findings.md`).
- Color variants (the palette is already separate in `theme_m30.py`).
- Library after USB: at the end of a USB session the firmware marks the list as stale, and the library views stay empty until **Update Playlist**. To study: keep the previous list valid, so the songs already there show up at once.

## Credits and license

- [averagenative/mechen-m30-firmware](https://github.com/averagenative/mechen-m30-firmware): firmware decrypt and rebuild tools, the original patches.
- [entropiee12/mechen-m30-firmware](https://github.com/entropiee12/mechen-m30-firmware): the 0.1.0 release used as the base, the `sty.py` and `bps.py` tools, the recovery key documentation.
- [berkankarakus/mechen-m30-firmware](https://github.com/berkankarakus/mechen-m30-firmware): list layout research that the listbox decoding started from.

The code is released under the MIT license (see `LICENSE`). The MECHEN M30 firmware belongs to its owners and is not included in this repository. This project is not affiliated with MECHEN or Actions Semiconductor.
