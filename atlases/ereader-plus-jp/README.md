# Card e-Reader+ (Japan)

[← AtlasGB](../../README.md) · [areas](docs/areas.md) · [graphics](docs/graphics.md) ·
[memory](docs/memory.md) · [scan flow and apps](docs/scan-and-apps.md) · [hidden Picross](docs/picross.md) ·
[cards without code](docs/cards-without-code.md) · [sprites and cartoons](docs/catalogue.md) ·
[make your own card](docs/make-your-own-card.md) ·
[bugs](docs/bugs.md) ·
[US e-Reader](docs/usa.md) · [method](docs/method.md)

The Japanese Card e-Reader+ cartridge (game code `PSAJ`, 8 MiB, SHA-1
`2af41785dd72c664e8a1c0f1e1ce0edcd105dd5e`): what is in the image, which addresses we confirmed by
running it, and how its scan flow and built-in apps are put together.

**This is a second slice, and it says what is still open.** It is the one atlas here for a Game Boy Advance cartridge, so
it differs from [Pokémon Red and Blue](../pokemon-rb/) in two honest ways: there is no disassembly to
derive names from, and the pages are written by hand rather than generated. The rows in
[`data/atlas.tsv`](data/atlas.tsv) use the same eleven columns and the same evidence tiers; the
platform is read from [`meta.json`](meta.json) by [`tools/platforms.py`](../../tools/platforms.py).

**No ROM or save bytes, no extracted pictures and no text dumps are in this repository.** Rows are
offsets, sizes and kinds; descriptions are ours.

## What is here

| | |
|---|---|
| [`data/atlas.tsv`](data/atlas.tsv) | 193 rows: ROM areas and objects, the scan path's overlays, functions and tables, the e-Reader's own registers, the hardware and work-RAM addresses we measured, and the save layout with its calibration fields |
| [`data/evidence.json`](data/evidence.json) | the run that wrote the `verify` column: mGBA 0.10.5, headless, a fixed button script, then four cards of our own scanned through Read a Card |
| [areas](docs/areas.md) | the ROM's code and data regions and how they were told apart |
| [graphics](docs/graphics.md) | the 62 compressed streams, the tables that point at them, and what size classes they fall into |
| [memory](docs/memory.md) | every address, marked verified at run time or static |
| [scan flow and apps](docs/scan-and-apps.md) | the scan path from scanner registers to the jump: overlays, demodulation, Reed-Solomon, header, unpacking; the Z80 interpreter, the NES emulator and the built-in Z80 programs |
| [cards without code](docs/cards-without-code.md) | card types 6/7: HAL-compressed data, the effect records that play the ROM's attack animations, our own 199-byte animation card, what is not mapped |
| [Pokémon sprites and cartoons](docs/catalogue.md) | the ROM's 58 Pokémon sprites, 321 effect and word sprites and 101 backgrounds, reached by number from a card; a 220-byte commands-only cartoon; JP and US offsets |
| [hidden Pokémon Picross](docs/picross.md) | a whole Picross program in the image that nothing calls, and the 140-byte card that starts it |
| [make your own card](docs/make-your-own-card.md) | `tools/ecard.py`: your own bytes to a strip this cartridge runs: stored, `vpk0` or HAL-packed, an animation and a mini game, and a printable dot image, with the sizes |
| [bugs](docs/bugs.md) | what we found that is wrong, with evidence, and what we could not reproduce |
| [US e-Reader](docs/usa.md) | the English cartridge beside this one: a JP-to-US address map, Picross absent, the NES emulator both share, the app types, every region difference |

## Bank column on ROM rows

ROM rows overlap by nature (a text region contains a table), so the `bank` column names a layer
rather than a bank: `0` areas, `1` binary objects (streams, tables, images), `2` text regions, `3` the
debug strings inside the class-name block, `4` the rules glossary, `5` the overlay images and the
Picross and NES modules, `6` functions and tables found by disassembly. Inside one layer rows never
overlap.

Work-RAM and save rows use the same idea where they overlap: IWRAM `1` the three overlays, `3`, `4`, `5`
the rows inside overlay A, B and C, `6` the NES emulator; EWRAM `1` Picross's arguments; SAVE `1` the
calibration fields inside the system block.

## Evidence on this atlas

`R` for a hardware or work-RAM row means the address appears as a 32-bit literal in the ROM.
`L` means the value changed during the script; on scan-path code, that it ran or was called while its
overlay was loaded; on an e-Reader register (`CARTIO`), that the cartridge used it during a scan. `I` means a stated invariant held: a byte range is
identical to a ROM range, the save's CRC matches, two copies are identical.

## Not done yet

- The Pokémon viewer (types 0/1). The attack cards (6/7) are mapped far enough to play the ROM's
  attack animations from our own 199-byte card ([cards without code](docs/cards-without-code.md)).
- Which index starts each built-in Z80 program, and the 112-byte `vpk0` at `0x54E93E`.
- A print of our dot images swiped on real hardware
  ([make your own card](docs/make-your-own-card.md)).
- The saved app's own code, and the `0x0602` type word.
- Palettes: the graphics are classified by size and table, not yet by palette or tile layout.
- Names for work-RAM variables beyond the interrupt vector and the app slot. The menu cursor lives
  in a stack frame in this build; a stable variable was not found.
- A confirmed cartridge bug reproduced end to end. Candidates are in [bugs](docs/bugs.md).
