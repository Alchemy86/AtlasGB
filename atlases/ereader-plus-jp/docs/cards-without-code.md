# Cards without code: types 6/7 and the attack screens — Card e-Reader+ (Japan)

[← e-Reader+ JP](../README.md) · [scan flow and apps](scan-and-apps.md) · [make your own card](make-your-own-card.md)

Some cards carry no program, only data, and the cartridge's own screens draw it. This page shows what
such a card holds, what the ROM supplies, and the smallest card that drives those screens. It is a
**partial map**: it covers the attack card (type 6/7) far enough to put our own text and pictures on
screen, but not its animation classes.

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

**What comes from the card:** the text, one palette and up to 125 tiles. More fields are read further
in (`+0x77A-0x7E9`, `+0x8E5-0x953`, `+0x9F0-0xA00`), but our probe gave them nonsense values, so
their meaning is not known.

## The smallest data card

Our probe ([`scanrun.py`](../../../tools/gba-observe/scanrun.py)'s `attack_data()`):
- the text "テスト";
- a 16-colour palette;
- 125 tiles built from 8 distinct patterns.

It unpacks to 4,352 bytes and packs into **172 bytes** of HAL stream, a single long strip. The evidence
run scans it, and the unpacked bytes at `0x02023898` match ours up to `+0x810` (invariant), with
`0x0802D198` and the text renderer called (RUNTIME). A clip of it is in the project's local outputs
(`attack-card.mp4`, not published).

## Not mapped yet

- The attack animation classes (`TechAnimBase`, `TechAnim`, `TechDropAnim`, `DamageAnim`,
  `SpStateAnim`) and which bytes select them. Using the attack on the playmat did not start an
  animation with our data.
- The Pokémon viewer (types 0/1): our data gave a black screen.
- The map animations (`MapAnimBase`, `HopMapAnim`, `DropMapAnim1`) and the sound animations
  (`SndAnimBase`, `SndKeyAnim`).

The class names sit at `0x5BBCC-0x5CA7C`, each name with one pointer to it at `0x5B3B0-0x5B79C`.
These look like C++ type-information records, the way into the vtables, but they were not followed.
