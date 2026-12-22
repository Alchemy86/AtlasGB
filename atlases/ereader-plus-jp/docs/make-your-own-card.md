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
python3 tools/ecard.py make app.vpk --packed -o app.raw           # a payload that is already vpk0
python3 tools/ecard.py decode prog.raw -o prog.bin                # correct and read a strip back
python3 tools/ecard.py dots prog.raw -o prog.dots                 # the 5-bit symbol stream
python3 tools/ecard.py selftest                                   # round trip, error correction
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
| dots | 2 symbols a byte | each nibble becomes one of 16 five-bit codes |

**Stored payloads need no packer.** If bit 15 of the payload length is set, the cartridge copies the
program as it is instead of unpacking `vpk0`. This is the branch at `0x08018EE8` ([memory](memory.md)),
and our card used it (RUNTIME). So the smallest useful card is the program and nothing else:

| card | payload | strip | what it does | evidence |
|---|---:|---:|---|---|
| marker | 24 bytes ARM | 2,912 | writes a word to EWRAM and loops | RUNTIME: runs at `0x02000000`, the word appears |
| Z80 loop | 10 bytes (padded to 32) | 2,912 | `LD A,1; HALT; JR` | RUNTIME: the interpreter's HALT handler is dispatched each frame |
| NES loop | 8 bytes (padded to 32) | 2,912 | `LDA; STA; JMP` | RUNTIME: the 6502 opcode table at `0x030000C8` is read |
| Picross launcher | 140 bytes ARM | 2,912 | starts the hidden Pokémon Picross tutorial | RUNTIME ([hidden Picross](picross.md)) |

The tiny Z80 and NES programs are padded to 32 bytes because nedclib's `nedcmake` crashes on inputs
under about 16 bytes; `ecard.py` has no such limit.

## How it was checked

- **Byte for byte against nedclib.** For three payloads, `ecard.py`'s strip is identical to the one
  nedclib's `nedcmake` makes from the same card data. Its decoder reads nedclib's strips back exactly
  (ROM+tool).
- **On the cartridge.** Every card in the table above was built by `ecard.py`, scanned through Read a
  Card on mGBA with this ROM, and ran (RUNTIME).
  - mGBA turns the `.raw` into a dot image.
  - The cartridge's own scanner overlay reads the dots back. The strip it rebuilds at EWRAM
    `0x0200805C` is byte-identical to ours.
  - Its corrected data at `0x020279EF` matches ours from the payload on.
- **Error correction.** The selftest damages three bytes in each of the 28 blocks and recovers the
  card. CI runs it on every push.

## Not done

- **A `vpk0` packer.** Stored payloads make one unnecessary for anything that fits a strip. Payloads
  that need several strips are not handled either.
- **A printable dot image** (anchors, address bars and the 300 dpi layout): `dots` writes only the
  5-bit symbol stream.
- **Short strips** (18 blocks), and the Pokémon-viewer card types 0 and 1, whose payload is data for a
  built-in program rather than code.
