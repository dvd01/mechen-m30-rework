# MECHEN M30 firmware findings

*Italian version: [scoperte.md](scoperte.md).*

What we learned while redesigning the MECHEN M30 interface (Actions ATJ2127, 320×240 RGB565 screen). Only things that were not already documented in the [averagenative](https://github.com/averagenative/mechen-m30-firmware), [entropiee12](https://github.com/entropiee12/mechen-m30-firmware) and [berkankarakus](https://github.com/berkankarakus/mechen-m30-firmware) repositories are here, or things that were only a guess there and have now been verified on the player.

Offsets and numbers are for the MECHEN **2025-06-26** release and for **entropiee12's 0.1.0**. Unless noted, the files mentioned are identical in both (`common.sty`, `music.sty`, `mainmenu.sty`, and `music.ap` at the given offsets). The tools mentioned are in `tools/rework/`.

---

## 1. Decrypting the firmware without `atjboottool`

The FWU cipher (see `tools/fwu_repack.py`) restarts at every 512-byte sector with the same key words k1..k7, and each 32-byte block depends on the encrypted word 7 of the previous block. Two things follow:

- an all-zero plaintext sector encrypts, in its first block, to the key words themselves (`c[0..6] = k1..k7`, `c[7] = k1 ^ k4`);
- zero sectors are the most frequent ones in the payload.

So the key comes from the most frequent first block (checked with `c[7] == k1 ^ k4`), and then everything can be decrypted. `fwu_unpack.py` does this and checks every checksum: the FWU sum, the AFI header, the `FWIMAGE.FW` entry and directory, every file. Decrypting and re-encrypting with `repack_fw.py` without changes gives a file **byte-identical** to the original. All the work can therefore be done on Windows, without Linux or `atjboottool`.

## 2. `.sty` files also hold the layout

Besides bitmaps and translated strings, every `.sty` with a UI has a style table:

- the u32 at `0x08` points to `'sty\0'`, u32 count, u32 directory, u16 height, u16 width;
- the directory holds 11 `{u32 offset, u32 count}` pairs, one per group.

| Group | Record | Contents |
|---|---|---|
| 0 | 20 B | **Scenes**: at `+12` a u16 element count, a u32 pointer to `{u16 visible, u16 widget}` pairs, with widget = group×0x1000 + index |
| 1 | 32 B | **Picture box**: u16, s16 x, s16 y, u8 flag, u8 n, 12×u16 frames |
| 2 | 20 B | **Text**: u16, s16 x, s16 y, u16 w, u16 h, s16 backdrop x, s16 backdrop y, u16 backdrop, u16 ink (RGB565), u16 flags |
| 3 | 28 B | **Number** (e.g. "3/18"): x, y, w, h, first digit, separator, …, eraser bitmap |
| 4 | 36 B | **Time**: x, y, w, h, first digit, `:` separator, …, eraser bitmap at `+30` |
| 5 | 36 B | **Progress bar**: base, x, y, track, filled column, empty column |
| 6 | 28 B | **Listbox**, in `common.sty` only (see §3) |

- **Bitmap references:** a value ≥ `0x8000` is a `common.sty` bitmap (value − 0x8000), `0xFFFF` means none.
- **Text backdrops:** the backdrop field is a bitmap index if it is smaller than the file's bitmap count, otherwise an RGB565 color.

These fields **can be changed** without changing the file size: positions, sizes, ink color, backdrop color or bitmap. The theme does it through `layout.json`. The tool is `sty_layout.py`.

## 3. Lists: the listbox records of `common.sty`

Group 6 of `common.sty` holds 7 list styles. Each record has 4 u32 pointers to header, scrollbar, rows and tail, then the background (`0x801A` = `common_26`) and some flags. Rows are **44-byte** records, all identical; **the 30 px pitch is added by the code**.

```
s16 ?, pic normal icon, pic selected icon, x, y                (26×26 icon at 5,33)
pic row background, pic selection bar, x, y                    (310×29 at 0,31)
pic normal check, pic selected check, x, y                     (active option, at 275,33)
text x, y, w, h, u16 normal color, u16 selected color          (C618 / FFFF)
```

| Listbox | Rows | Icon | Text | Notes |
|---|---|---|---|---|
| 0 | 7 | folder `73`/`75` (song `74`/`76`) | x 35, w 205 | folder view |
| 1, 2, 5 | 7 | none | x 5, w 205/237 | menus and options with a check |
| 3 | 7 | number `57+k`/`50+k` at (0,40) | x 20, w 237 | numbered list |
| 4 | 6 | none | x 5, y 67 | header at (0,37), rows from y 61, scrollbar `140` |
| 6 | 5 | none | x 5 | uses row background `131` and check `66` |

- **Scrollbar:** track `137` (10×210) at (310,30), thumb `138`. The alternative thumb `139` is a slice of track that erases the thumb's previous position.
- **Icons:** their background is baked into the bitmap. Icons of the selected row must be drawn on the selection bar color, the others on the background color.
- **Text position:** moving `text x` in the records moves the text of every row. The theme uses it to move the text away from the green notch of the selection bar.

Tools: `listbox.py` decodes them, `preview_ui.py` rebuilds the screens.

## 4. Hidden copies of bitmaps

Right after some bitmaps, the `.sty` files hold a **second identical copy** of the pixels that **no table entry lists**. The firmware uses these copies to redraw. If only the listed bitmap is repainted, the copy stays stock. That is how red appeared behind scrolling text.

| File | Hidden copy of | Copy offset |
|---|---|---|
| `common.sty` | `common_80` selection bar 310×29 | `0x4b6cc` |
| `common.sty` | `common_49` 110×20 | `0x3f6f8` |
| `mainmenu.sty` | `mainmenu_17` title backdrop 160×24 | `0x1129c0` |
| `music.sty` | `music_10` rows background 129×20 | `0x11bc0` |
| `music.sty` | `music_16` time eraser 64×12 | `0x143f8` |
| `music.sty` | `music_17` progress bar 231×6 | `0x154cc` |
| `music.sty` | `music_38` number eraser 70×12 | `0x19b7c` |
| `playlist.sty` | `playlist_1` 320×3 | `0x1780` |

**Trap:** the copy of `common_80` (the background of scrolling text in lists) is read **with a row width other than 310**. A non-uniform bitmap, such as a bar with a colored notch on the left, gets smeared into diagonal dots. This copy must therefore be **a single uniform color**.

`build_fw.py` finds the copies on its own (an unlisted area right after the bitmap, with identical bytes) and repaints them with the bitmap. The theme can give a copy its own image with `<stem>_<i>_twin.ppm`.

## 5. Colors and rectangles painted by the code

Not all of the background comes from bitmaps. `music.ap` fills some rectangles with fixed colors, loaded with a MIPS16 `EXTEND + LI v2, imm16` pair next to the rectangle's coordinates:

| Offset in `music.ap` | Rectangle | Stock color | What |
|---|---|---|---|
| `0x3646` | (0, 28, 320×151) | `0x39E7` #3A3D3A | panel behind cover and info |
| `0xea78` | (0, 28, 150×150) | `0x39E7` | cover area |
| `0x2f36` | (0, 28, 150×150) | `0x528A` #525152 | cover area on the lyrics screen |
| `0x3610` | top bar | `0x18C3` #191819 | (already the background color) |

In the stock UI the bars behind the rows (`music_10`) and the icons had the same gray as the panel, so nothing showed. A dark theme must change these constants too: the theme does it with `binpatch`, which checks the stock bytes before writing.

**How to find them:** `mips16_find.py li <fw> 0x39e7` lists the loads of a value; `mips16_find.py ctx <file> <offset>` shows the nearby constants (x, y, w, h). An RGB565 color is encoded as `EXTEND (imm[10:5]<<5 | imm[15:11])` followed by `LI rx, imm[4:0]`.

The list apps (browser, settings, library) have no fixed red color: there the red came only from bitmaps and their hidden copies.

## 6. Main menu

- **Bitmaps and scenes:** six 320×211 bitmaps at (0,29), one per selected item, in the stock wheel order: Music `19`, Settings `23`, Now playing `0`, Favorites `22`, Equalizer `21`, Folders `15`. `mainmenu_20` (320×176, orange) is not used (§12b). The top bar is `mainmenu_1` (320×29).
- **Misaligned title boxes:** the firmware writes the item name in boxes that in the stock UI are **not the same for every item**. Music has (80,4) 160×20, Favorites and Settings (82,0) 160×24, the others (80,0) 160×24. So the name jumps by 2 px between items. The theme makes them all (80,3) 160×24, with the backdrop moved the same way.
- **Repainted band:** on every wheel step the firmware briefly repaints a band about 24 px tall **right below the bar** (y 29–53) before the new bitmap. It is probably the title backdrop (160×24) or its copy. On the player it shows as a dark line over anything bright there. The theme keeps that band at the background color, and the generator refuses to draw in it.
- **Drawing order:** the new bitmap comes first, written progressively (on video two icons overlap for a moment), then the title. There is no animation.
- **Hidden elements:** the y 185–209 band holds hidden text boxes with a `#191819` backdrop. A diagnostic build showed they are not drawn during normal navigation.

## 6b. Equalizer (`mainmenu.sty`, scene 9)

- **Graph:** picture box 8 at (0,24), 320×150. Frames `2`–`8` for the presets, `9` empty for custom.
- **Tracks:** 7, centered at x = 46 + 40·k.
- **Knobs:** centers measured on the stock presets, in graph coordinates: +6 → 16, +5 → 28, +4 → 38, +2 → 60, 0 → 78, −2 → 100, −4 → 122.
- **Custom preset:** the code pastes knob `mainmenu_10` (17×10) centered on the track and, when it moves, **erases with `mainmenu_13`** (17×10, a slice of the track). Slice and tracks must match to the pixel. A horizontal line across the tracks would be cut by the patch: the theme draws the 0 dB line only between tracks.
- **Bottom strip:** `mainmenu_11` (320×66) at (0,174), with frequencies and arrows. It is also the backdrop of the preset name (text 17 at (50,204) 220×24).
- **Selected band marker:** `mainmenu_12` (9×9, a small down arrow in the stock UI) with its eraser `mainmenu_14` (10×9), drawn by the code. Measured on the player: they sit at x = track center − 5, y = graph top + 1. So the marker's center is column 5 of the bitmap, not 4. When the selection moves, the eraser clears graph rows 1–9 above the band it left: tracks must start at y ≥ 10, otherwise their top gets cut (the theme starts them at y 11).

## 7. Now playing screen (`music.sty`)

| Element | Position |
|---|---|
| Cover or placeholder | `music_0` 150×150 at (0,28). The real cover is drawn over it |
| Row icons (20×20) | at x 160: title `37` (y 40), artist `3` (75), album `2` (111), fourth row `4` (147) |
| Row texts | at x 190, 129×20, cleared with `music_10` (and its hidden copy when the text scrolls) |
| Track number | (45,181); digits `music_18`–`27` (8×12), `/` separator `music_36`, eraser `music_38` |
| Times | (70,202) and (235,202), **h:mm:ss** format; `:` separator `music_5`, eraser `music_16` |
| Progress bar | (70,220): base `music_17` 231×6, then 1×6 columns `music_31` (filled) and `music_32` (empty) |
| Button | picture box 4 at (15,197): frames `30` play, `29` pause, `8`, `7` |
| Repeat | (90,3), frames `15,14,12,13,11` (normal, one, all, intro, folder) |
| Shuffle | (65,3): `34` off, `35` on |
| EQ preset | `music_6` (124×24, with "EQ:" inside the bitmap) at (115,0); the preset name is text 5 at (149,3) |
| Scene 1 (lyrics) | text 6 (0,51) 150×128 with color backdrop `0x528A`, text 7 (151,157) with `0x39E7` |

Text ink can be changed in the records. The theme keeps the title white and sets artist, album, fourth row and preset to `0xC618`.

## 8. Status bar, popups and the scenes of `common.sty`

| Element | Position and bitmaps |
|---|---|
| Current app icon | (10,3): `20,25,21,22,18,24,23,19,127,128,129` |
| Battery | (287,0): `32,27,28,29,30,31` |
| Card | (247,0): `34,33,35` |
| Play state | (267,0): `0,1,2` |

All stock icons have a `#191819` background. Using **exactly** that color as the theme background lets the UI be redrawn one piece at a time, without boxes around icons not yet touched.

The **volume in the status bar** is in no scene: the code draws it with the speaker `common_3` (about (4,3)) and digits `common_4`–`13` (10×15) right after, verified on photos of the player.

**Scenes of `common.sty`:**

| Scene | Elements | What |
|---|---|---|
| 0 | pic 0 (app icon, hidden), 1, 2, 3 | status bar |
| 2 | texts 0, 1; pics 5–8 | message with a 57×57 icon (check `16` or warning `17`) and big battery `14`/`15` |
| 3 | pics 9, 10 | key lock: 180×180 padlock `81`–`83` at (70,30) |
| 5–7 | group 8, records 0–2 | dialog frames: (19,12) 300×225, (40,20) 240×180, (100,0) 140×40 |
| 8–14 | group 6 | the 7 listboxes (§3) |
| 15–18 | group 7 | numeric fields with 1, 2 or 3 values: probably the date and time setting (see below) |
| 19 | pics 11–16, group 5 rec. 0, text 2 | **volume bar popup** |
| 21 | text 3, pic 17 | check animation (`common_38`–`45`, 36×26) at (140,50) |
| 22 | group 5 rec. 1, pics 18–20, texts 4, 5 | **brightness bar popup** |
| 23 | pic 21, text 6 | **full-screen volume popup**: `common_122` with the value in text 6 at (142,38), backdrop `common_123` |

**Popup bar** (group 5, 36-byte records):
- base `common_126` (220×24) at (50,105);
- filled with 1×24 columns: **`common_124`** for the filled part (red in the stock UI) and `common_125` for the empty part;
- a marker `common_141`;
- arrows `117`/`120` at (18,105) and (278,105);
- icon `121` (volume), `114` (mute) or `95` (brightness), with the value in a text box cleared with `common_36`.

**Correction of an earlier guess:** at first we blamed `common_124` for the red behind scrolling text. In fact `common_124` is the volume bar fill, and the red came from the hidden copy of `common_80` (§4).

**Group 7 (64-byte records), second reading:** we first took it for the dialogs with buttons, but the numbers don't fit. After the three string pointers there are:
- the number of fields (1, 2, 3, 3);
- their x (45 | 67, 213 | 40, 140, 225 | 40, 140, 240) with width 66 or 80;
- in the 2- and 3-field records, a separator `common_101` or `common_100` (4×12) at (162,115) or (113,115).

Two 148 px buttons at x 67 and 213 would overlap; three 66 px fields with a separator in between are instead an hours:minutes or day/month/year editor, with the big digits `common_102`–`111` (18×28), `112` (blank) and the colon `113`. Where the firmware draws buttons `common_46`–`48` is still to be seen on the player.

**Other theme elements in `common.sty`:**
- `16`/`17`: the message icons of scene 2 (success, warning);
- `38`–`45`: the animated check of scene 21, eight frames in which the stroke grows;
- `81`–`83`: the key-lock padlock, `83` closed (still), `81` → `83` the closing animation;
- `37`, `49`: plain erasers.

The theme moves text 6 into the center of the knob, at (142,115): more proof that text records can be repositioned.

**Level arc of the knob popup:** it is not a bitmap, the code draws it over `common_122`.
- **Path:** a table of **151 one-byte (x,y) pairs** in `drv_ui.drv` (`0xfe6c`–`0xff9a`) for the left half, mirrored for the right. It is a circle with **center (160,120) and radius 60** (max error 0.5 px), open at the bottom between (140,177) and (180,177).
- **Colors:** filled part `0xD2A2` (orange), empty part `0x4A69` (the stock popup's background gray, so invisible). They are loaded with `EXTEND+LI v3` in the popup block shared by 7 apps (`browser`, `config`, `mainmenu`, `music`, `playlist`, `setting`, `upgrade`) at offsets +`0x24`/+`0x74` (filled) and +`0x8e` (empty) from the start of the block (e.g. `mainmenu.ap` `0x1fc00`).

A different backdrop has to be built around that circle, and both colors are worth changing. The theme uses green for the filled part and, for the empty one, the exact gray of the track drawn under the arc.

## 9. Translated strings (`setting.sty` and others)

- **Structure:** each language is a type-1 group. It starts with a `{u32 offset, u32 length}` table, one entry per key, in the order of the names in the `<ResDescriptor>` XML at the end of the file. **The offsets are absolute in the file**, and the language blocks are packed, with no free bytes. In the stock file no entry points outside its own language block. The tool is `sty_strings.py`.
- **"N/A" in the upgrade prompt:** `s_select_file_upgrade` ("Select to upgrade with[%s]") is translated only in English, Czech, Greek, Danish and Chinese. Every other language, Italian included, has the **"N/A"** placeholder, so the file name never shows.
- **How we fixed it:** in Italian "Informazioni lettore" is stored twice (keys 117 and 118). Pointing 118 at 117's copy frees 42 bytes inside the Italian block, where we wrote "Aggiorna con [%s]". Everything stays inside the language block, as in the stock file.
- **The firmware name with the typo:** the name shown for `%s` is fixed in the code with a MECHEN typo: `MECHE_M30.HEX` in `setting.ap` (offset `0x5e0c`). Next to it are `MECHE_M30 HEX` and `MECHEN_M30.HEX` (UTF-16, the one used to open the file). The same pattern is in `upgrade.ap`. We left it alone, since it is part of the upgrade function.
- **Version in Information:** the "Software version" and "Build ID" rows of the player information are not translated strings. In the stock firmware they point to `"  V1.101.10"` and `"2025-06-25"` in `setting.ap`. entropiee12's 0.1.0 points the two rows at two `0x20`-byte slots in the free tail of the same bank (file `0x33b8` and `0x33d8`), where it writes `0.1.0-release` and `0.1.0` (see their `docs/versioning.md`). The theme replaces only the two strings: `0.1.0 - dvd01` and `m30-rework`. The "Build ID" label is already written by them in `setting.sty`.

## 9b. Boot logo, Update Playlist, power off, charging

- **The boot logo is not in `logo.sty`.** `logo.sty` holds 7 320×240 frames of an **"aigo"** logo, a leftover of the chip vendor's SDK that the player never shows. The **MECHEN** logo at power-on is a 320×240 RGB565 image inside the **boot record `norbrec.bin`**, one of the AFI container entries outside `FWIMAGE.FW` (around offset `0x3200` of the entry; data read from there shows the logo, though not perfectly aligned). The boot record runs before the firmware: changing it risks a player that can only be recovered in ADFU mode. The theme leaves it alone.
- **Update Playlist** ("Crea lista", `playlist.sty`, scene 0):
  - band `playlist_3` (320×53) at (0,90);
  - indicator at (107,124) with frames `4`–`10` and `11` (idle). In the stock UI they are 7 dots lighting up one at a time, and the firmware **cycles them in a loop** while it works: they are not progress. The real progress is only the percentage. A filling bar, as in the theme's first version, looked out of step with the percentage on the player; it is now a segment sliding along the track;
  - label in text 1 at (20,96), cleared with `playlist_2` (160×24);
  - value in text 0 at (180,96), cleared with `playlist_0` (50×24).

  The band is drawn over the current screen. It is as wide as the screen, so it also covers the list's scrollbar (x 310–319). The theme narrows the card (x 16–302), redraws the scrollbar's track line inside the band and moves both texts inside the card (label at x 28, value at x 196).
- **Power off** (`end.sty`): an 80×80 icon at (120,80). The stock one has "Power off" written inside the bitmap. The screen around it is **black**, not `#191819`: the stock icon has a pure black background. With the theme background, a square showed around the icon on the player.
- **Charging** (`config.sty`): backdrop `config_0` (320×240) and a 145×180 battery at (90,30), frames `config_1`–`6`, empty to full.

## 9c. USB and upgrade screens

- **USB storage** (`udisk.sty`, scene 0): full backdrop `udisk_6` (320×240), label `udisk_7` (English) or `udisk_8` (Chinese) at (182,136) 92×18, battery `udisk_0`–`5` at (287,0). "USB connect" is **a bitmap**, not a translated string: it is used for every language except Chinese. Hidden: player icon `9`, MSC/MTP labels `10`/`11`, dots `12`–`21` at (82, 103+12k), text (20,40) over `udisk_22`.
- **USB sound card** (`usound.sty`, scene 0, the player used as a DAC): USB icon `usound_0` at (11,4), player `usound_1` at (43,144), MSC/MTP label `2`/`3` at (134,96), title in text 0 at (102,58), five dots at (115+30k, 177). The screen has no backdrop bitmap: the text backdrop is `#191819`.
- **Firmware upgrade** (`upgrade.sty`, scene 0): title (85,40), message (35,110) 250×48, five dots at (72+40k, 185). The progress bar is not in the scene: the code draws it with base `upgrade_12` (275×6) and 1×6 columns `10` (filled, green in the stock UI) and `11` (empty).
- **Waiting dots:** in all three screens each dot has two frames, the even index lit and the odd one dark.

## 10. Automatic file-list rebuild

The firmware starts the `MUSIC.LIB` rebuild from three places. The offsets are the same in the stock MECHEN firmware and in 0.1.0; entropiee12 found them (branch `main`, commit `e86c4b7`) and gates them behind a Manual/Automatic setting:

| Site | Stock instruction | What it decides |
|---|---|---|
| `config.ap` `0x1e0c` | `beqz v0, 0x1e28` (`0d22`) | boot, card change, after an upgrade, "dirty" settings |
| `udisk.ap` `0x1908` | `beqz v0, 0x191a` (`0822`) | end of a USB session |
| event bank `0x48bd4600` (bank file offset + `0x3de`) in `mainmenu.ap` (`0x21d00`), `browser.ap` (`0x1ff00`), `music.ap` (`0x34800`), `setting.ap` (`0x16900`), `config.ap` (`0x18000`), `playlist.ap` (`0x1e600`) | `EXTEND+LI v0, 0x861C` (`10f61c6a`) | "card changed → rebuild" message |

**The "always manual" form, without a compiler:**
- the two `beqz` become unconditional branches to the path the stock code already takes when no rebuild is needed (`0d10` and `0810`);
- the message becomes `LI v0, 0 ; NOP` (`006a0065`), the value their gate leaves in manual mode.

**Setting → Update Playlist** stays and rebuilds the list on request.

## 11. Screen, colors and testing

- **Antialiasing:** on the roughly 200 ppi screen, edges with single-level antialiasing look rough. Drawing at 4× and averaging down (`theme_m30.py`) gives visibly better edges, even after the reduction to RGB565.
- **Photos and videos:** under warm light a phone shifts the display colors toward blue and cyan. Colors have to be judged by looking at the screen itself.
- **Diagnosis:** the quickest way to find what draws an unknown element is a **diagnostic build** that paints each candidate a different loud color. Short-lived effects need a 60 fps video extracted frame by frame with `ffmpeg`.
- **Recovery:** the USB recovery mode key (ADFU, `10d6:10d6`) is **Menu**, held while plugging in the cable with the player off. entropiee12 documented it.

## 12. Still to understand

- Where the code draws buttons `common_46`–`48`, the `upgrade_12` bar and the big digits; the meaning of the group 8 records (dialog frames).
- The exact composition of the volume popup and of the equalizer screen.
- The exact meaning of `music_4` (the book icon of the fourth row), and confirmation on the player of how the repeat icons map to modes.

## 12b. Bitmaps never seen: SDK leftovers

Eighteen bitmaps appear in no scene, and the code has no traceable reference to them. The code doesn't use the `0x8000 + n` ids as constants, so a direct search finds nothing, not even for bitmaps known to be drawn by the code. The clues say they are leftovers of the chip vendor's SDK:
- **`common_84`–`93`** (74×1 lines): six are entirely the `#191819` background color, four have just 2 dark gray pixels in the middle. Invisible even if used.
- **`common_96`–`99`, `119`**: blue, green and gray bar pieces and a teal square, colors from another skin (the stock M30 UI is red). They look like pieces of level meters, but the firmware has no radio or recorder app.
- **`common_72`**: a green folder on a `#4a494a` gray that no M30 list uses (the stock selection is red).
- **`common_94`**: a light dashed 265×1 line, with no clue.
- **`mainmenu_20`**: the main menu in **orange**, with other icons, used by scenes 5 and 8, which are not part of the 6-item carousel. The `mainmenu.sty` strings also contain a color theme choice (Blue, Grey, Green, Pink, Red) and items such as EBook, Video, Pictures and Tools that the M30 doesn't have.

The theme neutralizes them: lines in the background or track color, the green piece in the accent color, the folder like the theme's own, `mainmenu_20` as a carousel frame. If one ever shows up, it won't clash. Only the 7 frames of the "aigo" logo in `logo.sty` are left out, since the player never shows them.
