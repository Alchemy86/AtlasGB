# Pokémon sprites, backgrounds and cartoons from the ROM — Card e-Reader+ (Japan)

[← e-Reader+ JP](../README.md) · [scan flow and apps](scan-and-apps.md) · [cards without code](cards-without-code.md) · [make your own card](make-your-own-card.md)

The cartridge carries a library of Pokémon sprites, backgrounds and sounds. A card can use them by
number, through the Z80 API: background 1, sprite 22, sound 19. So a cartoon card needs no art of
its own, only a short program of calls. This page is the catalogue (offsets, sizes and formats only;
no pictures are published here) and how a commands-only cartoon is built.

**Evidence.** Every sprite and background below was drawn at run time through the ROM's own API, by
commands-only cards of ours scanned on mGBA 0.10.5 (RUNTIME). Names were read off the rendered
sprites by eye and are blank where not certain. US offsets were found by matching the same lookup
code and tables in the US cartridge's image, and the art was compared byte for byte (ROM+tool).

## Get the sprites from your own cartridge

The pictures are the cartridge's, so they are not in this repository. You can produce them from
your own dump with one command. It needs mGBA built as in
[`tools/gba-observe`](../../../tools/gba-observe/README.md) (`build/libgbatrace.so`) and Pillow:

```
python3 tools/gba-observe/extract-sprites.py YOUR-ereader-plus-jp.gba
```

- It writes every Pokémon sprite frame, every extra sprite and every background, plus three contact
  sheets and a `catalog.tsv`, into `extracted/ereader-sprites/`. `.gitignore` keeps that folder out.
- `--only pokemon|extra|backgrounds` limits the run; `--save` passes your save file, which is not
  needed.
- Each picture is drawn by the cartridge through its own API (a tiny commands-only card per ID,
  scanned in mGBA) and cut out against a plain background, so frames, palettes and sizes are exactly
  what a card would get.
- The whole run takes a few minutes. Only the Japanese e-Reader+ (`PSAJ`) is supported.

The catalogue itself, without pictures, is data:
[`data/sprites.tsv`](../data/sprites.tsv). Its 580 rows give table, ID, JP offset, bytes, size in tiles and
pixels, frames, format, name where known, the US offset, and whether the US art is the same.
[`tools/build-ereader-sprites.py`](../../../tools/build-ereader-sprites.py) writes it from the two
images.

| table | rows | US |
|---|---:|---|
| system sprites (Pokémon) | 159: 58 in JP+, 158 in US | 57 shared IDs with the same art; 1 JP only; 101 US only |
| extra sprites | 320 | 276 found byte for byte in the US image; 44 not found |
| backgrounds | 101 | all 101 point at the same tileset, map and palette numbers |

## The Z80 API that reaches them

A Z80 card program calls the reader with `RST 0` or `RST 8` followed by a function byte
(COMMUNITY: GBATEK's function names; ROM: the dispatchers and tables below).

| call | does | registers | ROM |
|---|---|---|---|
| `RST 0`, `19h` | set the background mode | A = 0 | `0x08025E10` |
| `RST 0`, `10h` | load system background | A = number (1-101), E = BG layer | `0x0801E88C` |
| `RST 0`, `30h` | create system sprite | DE = sprite ID, A = palette slot; returns HL = handle | `0x0801F9B4` |
| `RST 0`, `32h` | set sprite position | HL = handle, DE = X, BC = Y | |
| `RST 0`, `36h` | set sprite frame | HL = handle, E = frame | |
| `RST 0`, `46h` | show sprite | HL = handle | |
| `RST 0`, `48h` | mirror sprite | HL = handle | |
| `RST 0`, `00h` | fade in | A = speed | `0x08025BE8` |
| `RST 8`, `05h` | play system sound | HL = number | `0x08024B48` → `0x08017AD0` |
| `HALT` | wait A frames | A | the interpreter |

- The `RST 0` table at `0x4DF37C` has 248 entries; functions `F8h`-`FFh` alias `RST 8 00h-07h`.
- The `RST 8` table is at `0x4DF75C`.
- Sprite lookup is `0x0801E434`. An ID below `0x1000` indexes the system sprite table; `0x1000+n`
  indexes the extra directory.
- A sprite sharing a palette slot with another takes that slot's colours. Give each sprite its own
  slot (A).

## The catalogue

| table | ROM (JP+) | entries | US | US entries |
|---|---|---:|---|---:|
| system sprites (Pokémon) | `0x34A600`, 12-byte records | 58 of 214 slots | `0x3B6700` | 158 |
| extra sprites (effects, mini-game words) | `0x44484C`, 8-byte records | 321 | `0x565CE4` | 242 |
| system backgrounds | `0x3B2BFC`, 8-byte records: tileset, map, palette | 101 | `0x4D9AB4` | |
| background tilesets / palettes / maps | `0x3B2F2C` / `0x407054` / `0x407D24` | 77 / 70 / 101 | `0x4D9DE4` / `0x5284EC` / `0x5291BC` | |

**Sprite format.**
- Each frame is width x height tiles of raw 4bpp; the frames follow one another, then 15 palette
  colours (30 bytes); colour 0 is transparent.
- A system sprite record is: offset from `0x34A600` (u32), width and height in tiles, frame count, a
  zero, then width and height in pixels.
- An extra-directory record has the same offset, then width, height and frames.

**What the extra sprites are:** clouds, sparkles, explosions, faces, coins, a card, and the words
mini-games show, in Japanese and English: START, READY, GO!, FIGHT!, TIME UP, GAME OVER, CLEAR, WIN,
LOSE, HI-SCORE, NEW RECORD, CONTINUE, END.

**What the backgrounds include:** for example 1 grass field, 2 night sky, 5 sea, 10 bushes, 20 rocks,
43 the END screen, 60 a beach cliff, 80 the card-game playmat in English, 100 the card e-reader logo.

### System sprites (Pokémon)

The 57 IDs present in both cartridges have byte-identical art. ID 67 is JP+ only.

| ID | Pokémon | art (JP+) | bytes | size | frames | US art | US |
|---:|---|---|---:|---|---:|---|---|
| 7 | Totodile | `0x34C2A4` | 1,566 | 32x32 (4x4 tiles) | 3 | `0x3C21D8` | same bytes |
| 11 | Pidgeotto | `0x34CEC2` | 3,390 | 56x40 (7x5 tiles) | 3 | `0x3C8910` | same bytes |
| 12 | Pidgeot | `0x34E920` | 5,214 | 72x48 (9x6 tiles) | 3 | `0x3CA36E` | same bytes |
| 13 |  | `0x3511BE` | 2,334 | 48x32 (6x4 tiles) | 3 | `0x3CCC0C` | same bytes |
| 15 |  | `0x3523DC` | 2,430 | 40x40 (5x5 tiles) | 3 | `0x3D0308` | same bytes |
| 17 | Rattata | `0x3536BA` | 2,590 | 40x32 (5x4 tiles) | 4 | `0x3D3584` | same bytes |
| 21 | Pichu | `0x354AD8` | 1,566 | 32x32 (4x4 tiles) | 3 | `0x3D7E7C` | same bytes |
| 22 | Pikachu | `0x3556F6` | 2,430 | 40x40 (5x5 tiles) | 3 | `0x3D8A9A` | same bytes |
| 26 | Butterfree | `0x3569D4` | 2,430 | 40x40 (5x5 tiles) | 3 | `0x3DD6D2` | same bytes |
| 29 | Beedrill | `0x357CB2` | 2,430 | 40x40 (5x5 tiles) | 3 | `0x3DF8CE` | same bytes |
| 37 | Zubat | `0x358F90` | 2,910 | 48x40 (6x5 tiles) | 3 | `0x3E0BAC` | same bytes |
| 40 |  | `0x35A62E` | 1,566 | 32x32 (4x4 tiles) | 3 | `0x3E6186` | same bytes |
| 41 | Clefairy | `0x35B24C` | 1,566 | 32x32 (4x4 tiles) | 3 | `0x3E6DA4` | same bytes |
| 42 | Clefable | `0x35BE6A` | 2,430 | 40x40 (5x5 tiles) | 3 | `0x3E79C2` | same bytes |
| 46 | Togepi | `0x35D148` | 1,566 | 32x32 (4x4 tiles) | 3 | `0x3EBB7A` | same bytes |
| 50 | Ekans | `0x35DD66` | 2,334 | 48x32 (6x4 tiles) | 3 | `0x3ED6B6` | same bytes |
| 56 |  | `0x35EF84` | 1,566 | 32x32 (4x4 tiles) | 3 | `0x3F1E6E` | same bytes |
| 59 | Haunter | `0x35FBA2` | 2,910 | 48x40 (6x5 tiles) | 3 | `0x3F5888` | same bytes |
| 64 | Bellsprout | `0x361240` | 1,950 | 32x40 (4x5 tiles) | 3 | `0x3F8204` | same bytes |
| 67 | Hoppip | `0x36215E` | 1,950 | 40x32 (5x4 tiles) | 3 | — | JP only |
| 72 | Poliwag | `0x36307C` | 1,950 | 40x32 (5x4 tiles) | 3 | `0x3FE95A` | same bytes |
| 74 | Poliwhirl | `0x363F9A` | 2,430 | 40x40 (5x5 tiles) | 3 | `0x400B56` | same bytes |
| 76 | Magikarp | `0x365278` | 2,910 | 48x40 (6x5 tiles) | 3 | `0x401E34` | same bytes |
| 78 | Goldeen | `0x367456` | 1,566 | 32x32 (4x4 tiles) | 3 | `0x405530` | same bytes |
| 84 |  | `0x367A74` | 1,950 | 40x32 (5x4 tiles) | 3 | `0x40A9C6` | same bytes |
| 85 | Vileplume | `0x368992` | 2,430 | 40x40 (5x5 tiles) | 3 | `0x40B8E4` | same bytes |
| 102 |  | `0x369C70` | 1,566 | 32x32 (4x4 tiles) | 3 | `0x4220E6` | same bytes |
| 106 | Sudowoodo | `0x36A88E` | 2,910 | 40x48 (5x6 tiles) | 3 | `0x422D04` | same bytes |
| 107 | Wobbuffet | `0x36BF2C` | 3,230 | 40x40 (5x5 tiles) | 4 | `0x4243A2` | same bytes |
| 114 |  | `0x36D84A` | 2,430 | 40x40 (5x5 tiles) | 3 | `0x42AE1A` | same bytes |
| 118 | Magnemite | `0x36EB28` | 1,950 | 40x24 (5x3 tiles) | 4 | `0x432252` | same bytes |
| 120 | Voltorb | `0x36FA46` | 2,078 | 32x32 (4x4 tiles) | 4 | `0x43510E` | same bytes |
| 121 | Electrode | `0x370A64` | 3,230 | 40x40 (5x5 tiles) | 4 | `0x43612C` | same bytes |
| 130 | Marill | `0x372382` | 1,566 | 32x32 (4x4 tiles) | 3 | `0x43DEC2` | same bytes |
| 133 | Dugtrio | `0x372FA0` | 1,566 | 32x32 (4x4 tiles) | 3 | `0x440CDC` | same bytes |
| 136 | Meowth | `0x373BBE` | 1,566 | 32x32 (4x4 tiles) | 3 | `0x4418FA` | same bytes |
| 138 | Psyduck | `0x3747DC` | 2,430 | 40x40 (5x5 tiles) | 3 | `0x444136` | same bytes |
| 139 | Golduck | `0x375ABA` | 4,062 | 48x56 (6x7 tiles) | 3 | `0x445414` | same bytes |
| 140 |  | `0x377A58` | 1,950 | 32x40 (4x5 tiles) | 3 | `0x4473B2` | same bytes |
| 141 |  | `0x378976` | 4,638 | 48x64 (6x8 tiles) | 3 | `0x4482D0` | same bytes |
| 142 |  | `0x37AD94` | 6,174 | 64x64 (8x8 tiles) | 3 | `0x44A6EE` | same bytes |
| 150 | Smoochum | `0x37DDB2` | 1,566 | 32x32 (4x4 tiles) | 3 | `0x452E84` | same bytes |
| 151 | Magby | `0x37E9D0` | 3,486 | 48x48 (6x6 tiles) | 3 | `0x453AA2` | same bytes |
| 152 |  | `0x3804EE` | 1,566 | 32x32 (4x4 tiles) | 3 | `0x4555C0` | same bytes |
| 153 | Jynx | `0x38110C` | 3,486 | 48x48 (6x6 tiles) | 3 | `0x4561DE` | same bytes |
| 154 | Elekid | `0x382C2A` | 1,566 | 32x32 (4x4 tiles) | 3 | `0x457CFC` | same bytes |
| 155 | Electabuzz | `0x383848` | 3,486 | 48x48 (6x6 tiles) | 3 | `0x45891A` | same bytes |
| 158 | Farfetch'd | `0x385366` | 1,950 | 32x40 (4x5 tiles) | 3 | `0x45C634` | same bytes |
| 161 |  | `0x386284` | 1,566 | 32x32 (4x4 tiles) | 3 | `0x45F08E` | same bytes |
| 162 |  | `0x3868A2` | 2,334 | 32x48 (4x6 tiles) | 3 | `0x45F6AC` | same bytes |
| 165 | Kingler | `0x3871C0` | 4,638 | 64x48 (8x6 tiles) | 3 | `0x460A68` | same bytes |
| 176 | Seel | `0x3883DE` | 2,334 | 48x32 (6x4 tiles) | 3 | `0x4682BA` | same bytes |
| 191 |  | `0x3895FC` | 1,950 | 40x32 (5x4 tiles) | 3 | `0x47A9A2` | same bytes |
| 193 | Teddiursa | `0x38A51A` | 1,566 | 32x32 (4x4 tiles) | 3 | `0x47B8C0` | same bytes |
| 194 |  | `0x38B138` | 3,390 | 40x56 (5x7 tiles) | 3 | `0x47C4DE` | same bytes |
| 196 |  | `0x38CB96` | 5,150 | 64x40 (8x5 tiles) | 4 | `0x47F75A` | same bytes |
| 199 | Doduo | `0x38F3B4` | 3,486 | 48x48 (6x6 tiles) | 3 | `0x481F78` | same bytes |
| 202 | Rapidash | `0x390ED2` | 6,174 | 64x48 (8x6 tiles) | 4 | `0x487D92` | same bytes |

US-only IDs (101): 1, 2, 3, 4, 5, 6, 8, 9, 10, 14, 16, 18, 19, 20, 23, 24, 25, 27, 38, 39, 43, 44, 45, 47, 53, 54, 55, 57, 58, 60, 65, 66, 68, 69, 73, 77, 80, 81, 82, 83, 86, 87, 88, 89, 90, 91, 93, 94, 95, 96, 97, 98, 99, 100, 110, 111, 113, 115, 116, 117, 119, 123, 124, 125, 126, 131, 132, 137, 143, 144, 145, 146, 156, 157, 159, 160, 164, 166, 169, 170, 171, 174, 175, 177, 178, 180, 181, 182, 183, 184, 185, 186, 187, 188, 195, 200, 201, 203, 204, 209, 210


## A commands-only cartoon

[`tools/ecard_cartoon.py`](../../../tools/ecard_cartoon.py) writes one. By default Jynx (153) chases
Pikachu (22) across the grass field (background 1). Pikachu hops with sound 19 on every jump, then
drops off the bottom with sound 10, and the scene loops.

- The card carries no pictures and no sounds: 255 bytes of Z80, **220 bytes** packed with our `vpk0`,
  on one strip.
- The loop keeps its state in Z80 RAM at `0x0F00` and runs once every 2 frames:
  - x position;
  - a 16-step hop table for y;
  - a 16-step frame table;
  - the chaser 52 pixels behind.
- RUNTIME: the evidence run scans it and sees the API dispatchers, the sprite lookup,
  `CreateSystemSprite`, `LoadSystemBackground` and the sound player called.

```
python3 tools/ecard_cartoon.py cartoon.bin --runner 22 --chaser 153 --bg 1
python3 tools/ecard.py make cartoon.bin --type z80 --vpk -o cartoon.raw
```

Any sprite ID from the table above and any background from 1-101 can be swapped in. Each extra
character costs about 17 bytes to create and place, plus whatever its movement needs.

**Sold cartoon cards** (for example the US Expedition set's animations) are not decoded here. Public
sources say some carry their own art across several strips. Whether any of them uses these system
sprites was not checked, because no card data was available. The format is the same either way:
- a Z80 program;
- custom art goes through `CreateCustomSprite` (`RST 0 4Dh`), which was not tried yet.
