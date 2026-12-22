# Graphics — Card e-Reader+ (Japan)

[← e-Reader+ JP](../README.md) · [areas](areas.md) · [memory](memory.md)

The graphics are compressed with the GBA BIOS LZ77 format (type byte `0x10`). The extractor finds
them by trying to unpack every 4-aligned `0x10` byte and keeping those whose unpacked size is
reproduced exactly; the 62 streams in [`atlas.tsv`](../data/atlas.tsv) (`lz_<offset>`) are what
survived that test. Together they pack 117,493 bytes into 387,409.

Nothing from them is published here; this page is where each lives and how big it is.

**Six of the 62 are not graphics.** `lz_54FA60`, `lz_550C88`, `lz_551464`, `lz_5517FC`,
`lz_552BD8` and `lz_5533F4` are the NES emulator's code and data. The module at `0x54FA24` unpacks
them with the BIOS LZ77 call into IWRAM `0x03000000`, `0x03002E9C` and `0x03004100` and into VRAM
(found by the US comparison, [usa](usa.md); their rows say where each lands). The size classes below
still count them.

## Size classes

| unpacked size | streams | reading |
|---:|---:|---|
| 8,192 | 24 | 256 tiles of 4 bits per pixel: a 32 by 64 tile sheet, or 8 KiB of tile data |
| 14,336 | 4 | 448 tiles; each is named twice by one table |
| 1,280 | 10 | 40 tiles, or a 20 by 32 tilemap |
| 273-281 | 6 | tiny, 98 to 99 percent zero: mostly empty maps |
| 65,809 | 1 | the largest: one stream at `0x631E04` |
| 4,872, 7,472, 8,012, 11,936, 4,208, 3,972, 2,432, 2,240, 2,048, 1,560, 1,520, 904, 512, 508, 341, 145 | one each | single objects |

The reading column is from size and the zero fraction alone, not from drawing them.

## Where the tables are

A table is a run of consecutive 32-bit ROM pointers that each name one stream.

| table | entries | points at |
|---|---:|---|
| `0x33D088` | 8 | eight 8,192-byte streams at `0x6A2958-0x6A57C0` |
| `0x657A38` | 8 | four 14,336-byte streams at `0x677F48-0x67934C`, each named by two entries |
| `0x657AD8` | 16 | sixteen 8,192-byte streams at `0x691FF8-0x69697C` |
| `0x6B18C0` | 5 | 1,280-byte streams at `0x6B18DC-0x6B1D9C` |
| `0x04F498`, `0x04F584` | 2 each | pairs of 1,280-byte streams at `0x6B1F64-0x6B2388` |

The 16-entry table of 8 KiB sheets and the 8-entry one are the same size class as the animation
sheets a card-viewer app would hold, but what they depict was not checked here.

## Not done

Palettes were not located (BGR555 runs are ambiguous in 16-bit data without the code that loads
them), and no tilemap was matched to its tile sheet.
