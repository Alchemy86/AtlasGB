# Card e-Reader+ (Japan)

[← AtlasGB](../../README.md) · [areas](docs/areas.md) · [graphics](docs/graphics.md) ·
[memory](docs/memory.md) · [scan flow and apps](docs/scan-and-apps.md) · [bugs](docs/bugs.md) ·
[method](docs/method.md)

The Japanese Card e-Reader+ cartridge (game code `PSAJ`, 8 MiB, SHA-1
`2af41785dd72c664e8a1c0f1e1ce0edcd105dd5e`): what is in the image, which addresses we confirmed by
running it, and how its scan flow and built-in apps are put together.

**This is a first slice, and it says so.** It is the one atlas here for a Game Boy Advance cartridge, so
it differs from [Pokémon Red and Blue](../pokemon-rb/) in two honest ways: there is no disassembly to
derive names from, and the pages are written by hand rather than generated. The rows in
[`data/atlas.tsv`](data/atlas.tsv) use the same eleven columns and the same evidence tiers; the
platform is read from [`meta.json`](meta.json) by [`tools/platforms.py`](../../tools/platforms.py).

**No ROM or save bytes, no extracted pictures and no text dumps are in this repository.** Rows are
offsets, sizes and kinds; descriptions are ours.

## What is here

| | |
|---|---|
| [`data/atlas.tsv`](data/atlas.tsv) | 117 rows: ROM areas and objects, the hardware registers and work-RAM addresses we measured, and the save layout |
| [`data/evidence.json`](data/evidence.json) | the run that wrote the `verify` column: mGBA 0.10.5, headless, fixed button script |
| [areas](docs/areas.md) | the ROM's code and data regions and how they were told apart |
| [graphics](docs/graphics.md) | the 62 compressed streams, the tables that point at them, and what size classes they fall into |
| [memory](docs/memory.md) | every address, marked verified at run time or static |
| [scan flow and apps](docs/scan-and-apps.md) | the menu, the scan prompt, how a saved app is unpacked and run, the `vpk0` blobs and the hidden multiboot image |
| [bugs](docs/bugs.md) | what we found that is wrong, with evidence, and what we could not reproduce |

## Bank column on ROM rows

ROM rows overlap by nature (a text region contains a table), so the `bank` column names a layer
rather than a bank: `0` areas, `1` binary objects (streams, tables, images), `2` text regions, `3` the
debug strings inside the class-name block, `4` the rules glossary. Inside one layer rows never overlap.

## Evidence on this atlas

`R` for a hardware or work-RAM row means the address appears as a 32-bit literal in the ROM.
`L` means the value changed during the script. `I` means a stated invariant held: a byte range is
identical to a ROM range, the save's CRC matches, two copies are identical.

## Not done yet

- The scanner path: no card was scanned, so the dot-code decode, error correction and the scan
  animations were not run. See [scan flow and apps](docs/scan-and-apps.md).
- Disassembly of the four `vpk0` blobs and of the saved app.
- Palettes: the graphics are classified by size and table, not yet by palette or tile layout.
- Names for work-RAM variables beyond the interrupt vector and the app slot. The menu cursor lives
  in a stack frame in this build; a stable variable was not found.
- A confirmed cartridge bug reproduced end to end. Candidates are in [bugs](docs/bugs.md).
