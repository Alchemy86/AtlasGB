# Make your own e-Reader card — Card e-Reader+ (Japan)

[← e-Reader+ JP](../README.md) · [scan flow and apps](scan-and-apps.md) · [hidden Picross](picross.md)

[`tools/ecard.py`](../../../tools/ecard.py) turns your own bytes into a dot-code strip that this
cartridge accepts. It writes the strip as a `.raw` (2,912 bytes), the form mGBA's e-Reader scan reads.
The tool is ours: the format comes from public documentation (nedclib, GBATEK) and from this
cartridge's own decoder, described in [scan flow and apps](scan-and-apps.md). No card or ROM bytes
are in it.

## Commands

```
python3 tools/ecard.py make prog.bin -o prog.raw                  # GBA (ARM/Thumb) program, stored
python3 tools/ecard.py make prog.z80 --type z80 -o prog.raw       # Z80 program for the interpreter
python3 tools/ecard.py make prog.nes --type nes -o prog.raw       # 6502 program for the NES emulator
python3 tools/ecard.py make prog.bin --vpk -o prog.raw            # pack the program with our vpk0 packer
python3 tools/ecard.py make app.vpk --packed -o app.raw           # a payload that is already vpk0
python3 tools/ecard.py decode prog.raw -o prog.bin                # correct and read a strip back
python3 tools/ecard.py dots prog.raw -o prog.png                  # printable dots, 1,200 dpi PNG
python3 tools/ecard.py dots prog.raw -o prog.pdf                  # A4 PDF, strip at its true size
python3 tools/ecard.py selftest                                   # round trips, packers, error correction
```

Options: `--region jp|us|jp+` (default `jp+`, this cartridge's) and `--title TEXT`. Leave the title
empty and the e-Reader starts the program as soon as the strip is read; with a title it first shows
the title screen.

## What goes on the strip

| layer | bytes | what |
|---|---:|---|
| card header | 12 | region, type `0xE0`, card count, payload length x 2, flags |
| title | 33 | Shift-JIS (ASCII for `us`); may be empty |
| payload | up to 2,031 | GBA: 4-byte length, 2 zero bytes, program. Z80/NES: 2-byte length, program |
| strip | 2,076 + 48-byte strip header → 44 codewords of 48 bytes | each gets 16 Reed-Solomon parity bytes over GF(2^8), polynomial `0x187`, first root alpha^120, parity inverted |
| interleave | 2,816 | byte *i* of codeword *w* at *i* x 44 + *w* |
| blocks | 28 x 104 = 2,912 | each block starts with 2 bytes of a fixed 24-byte block header; the tail is filler |
| dots | 2 symbols a byte | each nibble becomes one of 16 five-bit codes, laid out in 28 blocks of 35 x 44 dots with sync marks and address bars |

**Stored payloads need no packer.** If bit 15 of the payload length is set, the cartridge copies the
program as it is instead of unpacking `vpk0`. This is the branch at `0x08018EE8` ([memory](memory.md)),
and our card used it (RUNTIME). So the smallest useful card is the program and nothing else:

| card | payload | strip | what it does | evidence |
|---|---:|---:|---|---|
| marker | 24 bytes ARM | 2,912 | writes a word to EWRAM and loops | RUNTIME: runs at `0x02000000`, the word appears |
| Z80 loop | 10 bytes (padded to 32) | 2,912 | `LD A,1; HALT; JR` | RUNTIME: the interpreter's HALT handler is dispatched each frame |
| NES loop | 8 bytes (padded to 32) | 2,912 | `LDA; STA; JMP` | RUNTIME: the 6502 opcode table at `0x030000C8` is read |
| Picross launcher | 140 bytes ARM | 2,912 | starts the hidden Pokémon Picross tutorial | RUNTIME ([hidden Picross](picross.md)) |
| marker, packed | 40 bytes vpk0 (from 24) | 2,912 | the same marker program, packed by our `vpk_pack` | RUNTIME: unpacked by the ROM's decompressor `0x03004980` |
| animation | 648 bytes ARM and art, 464 as vpk0 | 2,912 | a 16x16 ball of our own bounces with a squash frame and a beep per bounce | RUNTIME |
| mini game | 1,104 bytes ARM and art, 704 as vpk0 | 2,912 | catch the ball: LEFT/RIGHT paddle, score dots, faster each catch, beeps | RUNTIME |
| attack data, no code | 172 bytes HAL stream (unpacks to 4,352) | 2,912 | the ROM's attack screens show our text, palette and tiles | RUNTIME ([cards without code](cards-without-code.md)) |
| attack animation, no code | 199 bytes HAL stream | 2,912 | the same, and on "use this attack" the ROM plays its TechAnim, a 30-damage DamageAnim and a burn | RUNTIME ([cards without code](cards-without-code.md)) |
| cartoon, no art | 255 bytes Z80, 220 as vpk0 | 2,912 | Jynx chases a hopping Pikachu across a ROM background with ROM sounds | RUNTIME ([sprites and cartoons](catalogue.md)) |
| two-strip program | 3,024 bytes stored | 2 x 2,912 | marker program plus 3,000 bytes, read across two strips | RUNTIME: runs, and all 3,024 bytes arrive intact at `0x02000000` |
| twelve-strip program | 24,324 bytes stored | 12 x 2,912 | the same at the limit | RUNTIME: runs, payload intact |

The animation and the game are plain ARM, assembled from a short source (keystone) with their
pixel art as data after the code: 128 bytes of tiles per 16x16 frame. They use the GBA's own sprites
and sound channel 1, not the e-Reader's animation classes, so the program is the whole card. A data
card is the opposite: no code, and the ROM does the drawing ([cards without code](cards-without-code.md)).

The tiny Z80 and NES programs are padded to 32 bytes because nedclib's `nedcmake` crashes on inputs
under about 16 bytes; `ecard.py` has no such limit.

## How it was checked

- **Byte for byte against nedclib.**
  - For three payloads, `ecard.py`'s strip is identical to the one nedclib's `nedcmake` makes from
    the same card data, and its decoder reads nedclib's strips back exactly (ROM+tool).
  - The dot image is pixel-identical to nedclib's `raw2bmp` at 300 dpi for two strips.
  - Our `vpk0` streams unpack correctly with nedclib's decoder.
  - Our `vpk0` decoder unpacks all four of the ROM's streams and the saved app exactly as nedclib does.
- **On the cartridge.** Every card in the table above was built by `ecard.py`, scanned through Read a
  Card on mGBA with this ROM, and ran (RUNTIME).
  - mGBA turns the `.raw` into a dot image.
  - The cartridge's own scanner overlay reads the dots back. The strip it rebuilds at EWRAM
    `0x0200805C` is byte-identical to ours.
  - Its corrected data at `0x020279EF` matches ours from the payload on.
- **Error correction.** The selftest damages three bytes in each of the 28 blocks and recovers the
  card. CI runs it on every push.

## Bigger programs: multi-strip sets

`make` splits a payload that does not fit one strip into a set: `prog-01.raw`, `prog-02.raw` and so on.
Each strip carries the full 12-byte header and a 33-byte title area. The header's byte 4 holds the
set's size (bits 5-7, with bit 0 of byte 5 as the fourth bit) and the strip's number (bits 1-4). The
payload simply continues from strip to strip, 2,031 bytes per strip.

Our bins are byte-identical to `nedcmake`'s for a two-strip set. Scanned in order, a two-strip set and
a twelve-strip set ran with every byte intact (RUNTIME).

| reader | strips in a set | stored payload | as vpk0 |
|---|---:|---:|---|
| e-Reader+ JP (and US) | 12 | 24,366 bytes | more: as much as packs into 24,360 bytes |
| original Japanese e-Reader | 8 | 16,242 bytes | (COMMUNITY: nedclib's limit; not tested) |

So a game on this reader can be about 24 KiB of code and art, or more if it packs well. It runs from
EWRAM, which is 256 KiB.

## Printing

- `dots` draws the strip one dot per 300-dpi pixel, scaled to a 1,200-dpi PNG by default (`--scale`),
  or as an A4 PDF with the strip at its true size: 989 x 44 dots, 83.7 x 3.7 mm.
- The layout is nedclib's: sync marks above and below every block boundary, a 16-bit address bar
  per block side (Olympus's address code, starting at 25 for a long strip), the "Z" dots, then each
  block's 1,040 data dots in three bands. It is not mirrored.
- **Not yet tried on paper.** No strip of ours has been printed and swiped through a real e-Reader.
  Print at 100% with no fit-to-page, on a printer that can resolve 300-dpi dots.

## Not done

- Short strips (18 blocks).
- The attack animation classes and the Pokémon viewer format ([cards without code](cards-without-code.md)).
- A print run on real hardware.
