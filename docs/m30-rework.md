# MECHEN M30 Rework on entropiee12's main

This is the `develop` branch of [dvd01/mechen-m30-rework](https://github.com/dvd01/mechen-m30-rework).
It is entropiee12's `main`, with every file kept, plus a few commits on top. The goal is to stay
compatible with their project and to send the general changes back as pull requests.

The repository has two lines:

| Branch | What it is |
|---|---|
| `m30-rework` | The MECHEN M30 Rework **0.1.0** release: the theme applied to entropiee12's 0.1.0 HEX. It is stable and in daily use. Nothing on this branch changes. |
| `main` | A copy of entropiee12's `main`, kept in sync. |
| `develop` | This branch: entropiee12's `main` plus the commits below. Builds from it are pre-releases. |

## What this branch adds

- **Full themes in `build.sh --theme DIR`.** When `DIR` holds a `layout.json`, `tools/theme/layout.py` runs after every code patch, right before the repack, instead of the plain `sty.py` repaint. Each file is read from the work directory if an earlier step already patched it, else from stock. On top of the repaint rules (same size, pixel bytes only), it handles:
  - the unlisted twin copy that some `.sty` files keep right after a bitmap (the firmware redraws scrolling text from it);
  - text-box records (position, size, backdrop, ink);
  - listbox row text x;
  - strings inside a language block;
  - constants in app code, each checked against the expected original bytes.

  Nothing changes size and nothing in the image moves. A theme without `layout.json` takes the old path unchanged.
- **The m30-rework theme** in `themes/m30-rework`: 279 bitmaps and a `layout.json`. Its generator is `tools/rework/theme_m30.py` (Pillow and PyMuPDF): `python -I tools/rework/theme_m30.py themes/m30-rework`. On this branch it leaves out two 0.1.0 patches that `main` already covers: the "always manual" indexing gate (main has Settings > Library indexing, Manual by default) and the version strings (main has its own, see `docs/versioning.md`).
- **A test that follows the code.** `tools/coverflow/test_library_queue.py` now checks three slots, as `FLOW_SLOTS=3` has since f99a436.
- **An Ubuntu/WSL toolchain.** `tools/rework/build-toolchain.sh` and `tools/rework/wsl-build.sh`, see below.

## Build

```sh
sudo tools/rework/build-toolchain.sh            # once: GCC 16.2 + binutils 2.46.1 cross, atjboottool
tools/rework/wsl-build.sh /path/to/stock/MECHEN_M30.HEX build-rework --test --theme themes/m30-rework
```

The stock file is the 2025-06-26 `MECHEN_M30.HEX` (SHA-256 `6c7e27c8…1258`). From Windows, run the same script through `wsl -d Ubuntu -- bash tools/rework/wsl-build.sh …`. A script file keeps `wsl.exe` from expanding the variables of an inline command. A full build with `--test` takes about 2.5 minutes.

## Status (2026-11-29, base fbcb978)

- `--test --theme themes/m30-rework`: every QEMU test passes, and so does the repack check. On the player, every screen matches 0.1.0. M3U playlists were not tried.
- `--sd-theme`: the packs load once `/m30/settings.cfg` is 512 bytes (see below). The nightbay wallpaper is written for the stock art. It recognizes stock matte colors and resource offsets, so on top of this theme it leaves dark pixels in place. It also misses three things: the 24 px title band the firmware repaints under the top bar on every wheel step in the main menu, the unlisted twin of the selection bar, and parts of the status bar. The fix is to make the wallpaper aware of the base theme (planned).
- `--coverflow`: since 8b6dc08 (`FLOW_LIVE_DECODE=0`), ordinary playback shows only the large center cover and hides the title, artist and album. Neighbors need a prepared `.CF7` pack. The automatic QEMU test (`tools/coverflow/test_packed.py`) still expects five decodes, so `--test --coverflow` fails there.

## Upstream issues found while porting

- **A `/m30/settings.cfg` shorter than 512 bytes blocked every save** (fixed on this branch). The firmware rewrites the file in place as one sector and checks the length, and the kernel cannot grow an existing file. With a hand-written file, as `docs/sd-themes.md` suggests, or one written by `tools/theme/sdtheme.py select`, Theme, Cover Flow and Shuffle choices never applied. `save()` now deletes such a file and creates it again at 512 bytes. This was checked on the player with a 43-byte file on an exFAT card: one entry is left, and chkdsk is clean.
- **The player's exFAT driver stores a wrong name hash for lower-case names it creates.** It hashes the name as given, without the up-case step the format requires, so chkdsk flags a `settings.cfg` or `m30` that the player created. Stock only creates upper-case names (`MUSIC.LIB`, `ALBUM.PIC`), so it never shows. Lookups ignore case, which was checked on the player, so this branch creates `M30` and `SETTINGS.CFG` and still opens `settings.cfg`.
- **The nightly workflow never runs.** `.github/workflows/nightly.yml` is not valid YAML. Inside the `run: |` block of its last step, the release-notes lines 73–76 start at column 0, which ends the block early. GitHub cannot parse the file, so every push to `main` produces a run marked "No jobs were run" (a fork that mirrors `main` gets the same runs and failure e-mails; disable Actions in the fork's settings). Fixing the indentation alone would not be enough. On `ubuntu-latest` the next steps would fail too: Ubuntu has no `gcc-mips64-linux-gnu` package, and current Rockbox `atjboottool` renamed `--fwu` to `--fwu-decrypt`. `tools/rework/build-toolchain.sh` handles both.
- **`release.yml` runs on any tag shaped like `X.Y.Z`.** In a fork, such a tag starts a release build that needs the `STOCK_HEX_B64` secret, so it fails unless the secret is set. This branch's pre-release tags should use another shape, for example `m30-rework-0.2.0-dev.1`.
- **The coverflow tests** are behind the three-slot change (see above).
