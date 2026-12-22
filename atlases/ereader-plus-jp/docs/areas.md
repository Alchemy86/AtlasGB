# Areas — Card e-Reader+ (Japan)

[← e-Reader+ JP](../README.md) · [memory](memory.md) · [graphics](graphics.md)

How the 8 MiB image divides up. Every offset here is a ROM file offset; the CPU address is
`0x08000000` plus it.

| span | what | how we know |
|---|---|---|
| `0x000000-0x0000BF` | cartridge header: title `CARDEREADER+`, code `PSAJ`, maker `01` | read from the image |
| `0x0000C0-0x32FFFF` | code, almost all Thumb | every 64 KiB block holds 300 to 2,000 Thumb `BL` pairs; first block count 1,163 |
| `0x330000-0x33FFFF` | data: tables, the kana grid at `0x33CB28`, the hidden Picross tutorial at `0x33E8E8-0x33FCCB` and its pointer table at `0x33FCCC`; the other "Shift-JIS" runs found earlier here decode to nonsense and are binary data | no `BL` pairs at all in this block |
| `0x340000-0x6C754F` | data: tables, text, compressed streams, an embedded image | `BL` counts fall to tens per block, then to zero from `0x6D0000` |
| `0x6C7550-0x7FFFFF` | blank: all `FF`, about 1.2 MiB | read from the image |

**The density test is noisy past `0x330000`.** It also marks `0x3B0000-0x3CFFFF`, `0x460000-0x46FFFF`,
`0x5F0000-0x60FFFF`, `0x670000-0x67FFFF` and `0x690000-0x6AFFFF` as code. The last two overlap
known compressed graphics streams (see [graphics](graphics.md)), so they are most likely tile data
that happens to look like `BL` pairs; the others are unchecked. Only `0x0000C0-0x32FFFF` is solid
code. Treat the later islands as candidates.

The row names in [`atlas.tsv`](../data/atlas.tsv) for these are `rom_code_*` and `rom_data_*`
(layer `0`); the split is by instruction-pair density and has not been checked against a disassembly.

## Objects inside the data

| offset | size | what |
|---|---:|---|
| `0x03FCFC-0x04E6A7` | about 58 KiB | the hidden Pokémon Picross program ([hidden Picross](picross.md)) |
| `0x04E6A8` | `0x23C` | Picross's start-up block: GBA header, crt0, interrupt dispatcher; e-Reader code resumes at `0x4E8E4` |
| `0x54FA24` | | the NES emulator's position-independent loader |
| `0x655FF0` | 24 bytes | pointers to the built-in Z80 programs at `0x656004`, `0x656A5B`, `0x657321` (stored), `0x657371` |
| `0x6B6774-0x6C754F` | 68 KiB | the three IWRAM overlays A, B, C ([scan flow and apps](scan-and-apps.md)) |
| `0x54E93E`, `0x656004`, `0x656A5B`, `0x657371` | 112 / 4,967 / 3,533 / 10,331 bytes unpacked | four `vpk0` streams |
| `0x33FCCC` | 256 records of 12 bytes | a table of fixed-size records; not an opcode dispatch table |
| `0x5BBCC-0x5CA7C` | about 3.8 KiB | 23 C++ class names, among them `ERoot`, `AGBComWin` and `GCComWin` |
| `0x5C5E8` | 20 bytes | two developer test strings just before the class names |
| `0x4CC348-0x4DFFFF` | about 78 KiB | about 350 Shift-JIS runs of a card-game rules glossary |
| `0x4DC5E4-0x4DC7DC` | about 0.5 KiB | the menu and scan messages, including the region-mismatch message at `0x4DC7FC` |

The class names are the strongest clue to how the cartridge is built: it is C++ with run-time type
information kept in, a root class, font builders for 8, 10 and 12 pixel fonts, animation base
classes, and two communication windows (`AGBComWin`, `GCComWin`) for the Game Boy Advance link and
the GameCube link.

The last data before the blank tail, `0x6B6774-0x6C754F`, is code after all: the three IWRAM overlay
images.

## Code copied into work RAM

Two byte ranges in IWRAM were found to be identical to ROM ranges at run time, so they are code the
cartridge copies there at start-up: 386 bytes from ROM `0x102` at `0x0300438A` (the interrupt
handler the BIOS vector points into) and 896 bytes from ROM `0x3DCA8` at `0x03006200`. See
[memory](memory.md).
