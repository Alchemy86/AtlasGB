# Cards without code: types 6/7 and the attack screens — Card e-Reader+ (Japan)

[← e-Reader+ JP](../README.md) · [scan flow and apps](scan-and-apps.md) · [make your own card](make-your-own-card.md)

Some cards carry no program, only data, and the cartridge's own screens draw it. This page shows what
such a card holds, what the ROM supplies, and the smallest card that drives those screens. It is a
**partial map**: it covers the attack card (type 6/7) far enough to put our own text and pictures
on screen and play the ROM's own attack animations from a 199-byte card. It does not cover the viewer
cards.

**How this was learned (RUNTIME).** We built cards that differ only in the card-type nibble (header
byte 1, high nibble), scanned them through Read a Card, and logged every read of the unpacked data
([method](method.md)). Our test data came from our own generator, not from any Nintendo card.

## What each card type does with our data

| header byte 1 | what runs | evidence |
|---|---|---|
| `0x0_`, `0x1_` (Pokémon viewer) | black screen with our data | RUNTIME; the format is not mapped |
| `0x2_`, `0x3_` | the e-Reader resets to its credits | RUNTIME |
| `0x6_`, `0x7_` (attack) | "RECOGNIZE" screen, then the attack panel with our text and pictures, "use this attack? Yes/No", then the card-game playmat | RUNTIME |
| `0xE_` | a program (GBA, Z80 or NES), as in [scan flow and apps](scan-and-apps.md) | RUNTIME |

## The type 6/7 data

Everything from card offset `0x0C` on is one stream in **HAL Laboratory's LZ format**. It is unpacked
by `0x0802D198` to EWRAM `0x02023898` (RUNTIME: our 16-byte stream unpacked to exactly 0x1100
bytes). The format:

| command (top 3 bits of the byte) | effect | argument bytes |
|---|---|---|
| 0 | copy *n* literal bytes | *n* |
| 1 | repeat one byte *n* times | 1 |
| 2 | repeat a byte pair *n* times | 2 |
| 3 | write *n* bytes counting up from a start value | 1 |
| 4 | copy *n* bytes from earlier output, absolute 16-bit big-endian offset | 2 |
| 5 | the same copy, each byte bit-reversed | 2 |
| 6 | the same copy, reading backwards | 2 |
| 7 | long form: the next 3 bits are the command, 10 bits the length | 1 + the command's |

*n* is the low 5 bits plus 1, or the long form's 10 bits plus 1. `0xFF` ends the stream.
`tools/ecard.py` packs and unpacks it (`hal_pack`, `hal_unpack`).

The unpacked layout, as far as the screens read it:

| offset | what | read by | evidence |
|---|---|---|---|
| `+0x00` | selector byte, passed to `0x0803517C` and `0x08034DCC`. 0: the RECOGNIZE intro ("this Pokémon can use one more attack"); 1: an ANALYZE intro ("this Pokémon's ability was analysed"); 2, 3, 8, 16 and 40 gave the RECOGNIZE intro again | `0x08037681` | RUNTIME |
| `+0x01` | mode: 0 takes the path that reads `+0x03`; 1 and 2 looked the same on screen | `0x0803577D` | RUNTIME read; ROM branch |
| `+0x02` | palette index into a ROM table, x 32 bytes | `0x08035623` | RUNTIME read; ROM |
| `+0x03` | a count; that many words from `+0x810` are released at exit | `0x080374C9` | RUNTIME read; ROM |
| `+0x09` | Shift-JIS text: 17 characters a line, `0x0A` new line, 12-pixel font, NUL end | `0x08035498` | RUNTIME: our text drawn on screen |
| `+0xDA` | 16-colour palette (32 bytes) | BIOS CpuSet | RUNTIME: our colours on screen |
| `+0xFA` | 125 4bpp tiles (4,000 bytes) | DMA | RUNTIME: our tiles drawn in the attack panel's banner |
| `+0x810` on | the screen's own workspace (pointers), not card data | `0x080374D3` | RUNTIME |

**What comes from the ROM:**
- the screens themselves: RECOGNIZE, the attack panel and the playmat;
- the fonts;
- the panel frame;
- the playmat graphics;
- one palette chosen by `+0x02`.

**What comes from the card:**
- the text, one palette and up to 125 tiles;
- the **effect records** below, which choose the ROM's animations.

The reads at `+0x8E5-0x953` and `+0x9F0-0xA00` come after `+0x810`, in the screen's workspace, so
they were not card data.

## Attack effects: card bytes that play the ROM's animations

Pressing A on the playmat ("use this attack") runs `0x08037350` (RUNTIME):

1. It draws five rolls of 1-100 into EWRAM `0x02024104` (rolls 1-5).
2. It runs four effect records from the card data, each through `0x08036BE0`:

| record | at | runs for |
|---|---|---|
| 1 | `+0x77A` | one side, first pass |
| 2 | `+0x7A3` | the other side, first pass |
| 3 | `+0x7BF` | one side, second pass |
| 4 | `+0x7E8` | the other side, second pass |

Each record is 28 bytes:

| bytes | meaning |
|---|---|
| 0 | roll number for the condition (0 = record off) |
| 1, 2 | low and high: the record fires when that roll is in range |
| 3 | roll number for the outcome |
| 4-27 | 24 cumulative weights: the outcome is the first index *k* whose running total reaches the roll |

When a record fires, a **TechAnim** plays: sparks, a creature sprite and effect sprites from the ROM,
picked by the TechAnim index. Outcome *k* then shows a **DamageAnim** burst of *k* x 10 on each target
slot. Index 0 shows "no effect" (こうかなし).

Special states come from 1 roll-number byte plus 12 cumulative weights at `+0x796` (first pass) and
`+0x7DB` (second pass). They are drawn by **SpStateAnim**. Seen so far: index 1 poison (どく), 2 burn
(やけど), 4 paralysis (マヒ). 3 and 5-11 were not tried.

How we know (RUNTIME, with our own cards):
- Cards with outcome 1, 3 and 6 showed 10, 30 and 60 bursts.
- Special states 1, 2 and 4 showed the labels above.
- The evidence run sees `0x08037350`, `0x08036BE0` and the TechAnim, DamageAnim and SpStateAnim
  constructors called.

**How the classes were found** (ROM):
- Each class name at `0x5BBCC-0x5CA7C` has a GCC 2.95 type-info function at `0x5B360-0x5B7A4`.
- That function's address sits in exactly one vtable at `0x6B63D4-0x6B6610`.
- The constructors load those vtables:

| class | vtable | constructor |
|---|---|---|
| TechAnim | `0x086B6584` | `0x080377B4` |
| SpStateAnim | `0x086B6574` | `0x08037A2C` |
| TechDropAnim | `0x086B6564` | `0x08037CEC` |
| DamageAnim | `0x086B6554` | `0x08037E5C` |

- The map classes (HopMapAnim, DropMapAnim1, MapAnimBase) are built at `0x08030A80-0x08031300`.
- The sound classes (SndKeyAnim, SndAnimBase) are built at `0x080346D8-0x08034D84`.

## The smallest data cards

[`scanrun.py`](../../../tools/gba-observe/scanrun.py)'s `attack_data()` builds ours:
- the text "テスト";
- a 16-colour palette;
- 125 tiles built from 8 distinct patterns;
- four effect records that always fire with outcome 3, and a burn (special state 2).

| card | HAL stream | what it does |
|---|---:|---|
| text, palette, tiles only | 172 bytes | the ROM's intro and attack panel show our text and art |
| the same plus the effect records | 199 bytes | on "use this attack", the ROM plays TechAnim, a 30-damage DamageAnim on every target slot and the burn SpStateAnim |

Both unpack to 4,352 bytes and fit one long strip.

The evidence run scans the second card and presses A on the playmat. It checks that:
- the unpacked bytes at `0x02023898` match ours up to `+0x810` (invariant);
- the unpacker, the text renderer, the resolver and the three animation constructors are called
  (RUNTIME).

## Not mapped yet

- Which TechAnim index each card gets, where TechDropAnim is used, and the special states not tried.
- The Pokémon viewer (types 0/1). With our data it shows a black screen and B returns to the menu.
  Its path leaves the common one at `0x080093EF`; no unpacker is called.
- The map animations (`MapAnimBase`, `HopMapAnim`, `DropMapAnim1`) and the sound animations
  (`SndAnimBase`, `SndKeyAnim`).

