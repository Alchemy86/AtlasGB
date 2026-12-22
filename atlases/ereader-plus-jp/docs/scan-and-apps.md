# The scan flow and the apps — Card e-Reader+ (Japan)

[← e-Reader+ JP](../README.md) · [areas](areas.md) · [memory](memory.md) · [hidden Picross](picross.md) · [cards without code](cards-without-code.md) · [make your own card](make-your-own-card.md) · [bugs](bugs.md)

How a strip of dots becomes a running program, from the scanner registers to the jump. Every address
here is in [`atlas.tsv`](../data/atlas.tsv) with its evidence tier.

**How this was learned.** Cards we built ourselves ([make your own card](make-your-own-card.md)) were
scanned through the real Read a Card path, on mGBA 0.10.5 with this ROM. mGBA draws the dots and the
cartridge's own code reads them. A small host ([method](method.md)) logged every access to the scanner
registers, every call, and which IWRAM overlay was loaded at the time. **RUNTIME** marks what that
showed; **ROM** marks what was read from the disassembly only.

## Why the first slice found nothing

None of the scanner, demodulation or error-correction code runs from ROM. All of it lives in three
**overlays**, images copied in turn to IWRAM `0x03000000` (RUNTIME: the IWRAM bytes match the ROM):

| overlay | ROM image | size | loaded by | holds |
|---|---|---:|---|---|
| A, menu | `0x6B6774` | `0x6580` | `0x08009AD4`, `0x08009B10` | Z80 interpreter, `vpk0` decompressor |
| B, scanner | `0x6BCCF4` | `0x669C` | `0x08009A9C` | camera, scanline DMA, dot reading, demodulation |
| C, error correction | `0x6C3390` | `0x41C0` | `0x08009A64` | GF(2^8) tables, Reed-Solomon, deinterleave |

The registers are reached through base registers, not 32-bit literals, so a literal search finds
none. The GF(2^8) tables are not stored at all: they are built at run time.

## The scan path

1. **Camera on** (overlay B).
   - The reset register `0x0DFA0000` is read and written at `0x030002F4`.
   - The camera is set up over a bit-banged serial line on `0x0E00FFB0` (`0x03002C30-0x03002FAC`).
   - The LED on-time goes to `0x0E00FFB2`; it is exactly the calibration block's value at save `+0xD048`.
2. **Exposure.**
   - The darkest pixel `0x0DFC0088` (read at `0x03001F1C`) and the 48 block maxima `0x0DFC0028-87`
     (read at `0x03001F38`) are read.
   - New thresholds are written to `0x0E00FF80-AF` at `0x030022D8`, repeatedly while scanning.
   - GBATEK says the calibration boundaries are copied there. Here they are recomputed from the live
     image instead.
3. **Scanlines.** For each line, DMA copies 20 halfwords from `0x0DFC0000` (started at `0x03000508`).
   The line flag, bit 1 of `0x0E00FFB1`, is polled and cleared at `0x03000620-0x03000644`. One scan
   read about 16,000 lines.
4. **Dots to symbols to bytes.**
   - `0x0300418C` runs once per block (28 times). It calls `0x030042AC`, then `0x030054D8`.
   - `0x030054D8` turns each of 104 10-bit symbol pairs into a byte through the 1,024-byte table at
     `0x03006228` (ROM `0x6C2F1C`): `byte = table[mod[hi] << 5 | mod[lo]]`.
   - The table is plain after all, only wider than the 16/32-entry tables the first search looked for.
   - The strip, still uncorrected, lands at EWRAM `0x0200805C`, byte-identical to the card's `.raw`.
   - The address bars use two GF(32) tables at `0x03006668` (ROM `0x6C335C`).
5. **Error correction** (overlay C, entered at `0x03000000` through the veneer `0x080544C8`).
   `0x03001A6C` decodes the strip:
   - `0x03002E40` builds the antilog table at `0x03000A6C` and the log table at `0x03000B6C`, from the
     polynomial table at `0x0300414C` (entry 8, `0x87`, gives `0x187`).
   - `0x03002EFC` fills a table of root exponents `(0x78 + i) * j` through `0x0300375C`; the first root
     is alpha^120, nedclib's `b0 = 0x78`.
   - `0x03002F7C` decodes each codeword through `0x030037B4`: 45 per strip, the block header and 44
     data codewords.
   - `0x03002AA8` fetches each interleaved byte (2,817 calls).
   - The corrected data goes to `0x03000250`, then to EWRAM `0x020279EF`.
6. **Header and launch** (back in ROM, overlay A reloaded by `0x08009B10`).
   - The card header is read at `0x08018A01-0x08018A15`.
   - `0x08017D20` decides "GBA program": the header's length field must equal the payload length
     plus 2, plus 4 when four zero bytes follow.
   - `0x08018EE8` unpacks to `0x02000000`:
     - length bit 15 set: a stored copy;
     - otherwise, `'v','p','k'` checked byte by byte, then the IWRAM decompressor `0x03004980` (via
       `0x0800537C`);
     - otherwise, the HAL LZ unpacker `0x0802D198` ([cards without code](cards-without-code.md)).
   - `0x08018358` then calls `0x08039A00`. That stores `0x08039901` at IWRAM `0x030075FC` and jumps to
     `0x02000000` through the veneer `0x080544B0` (RUNTIME: the call and the jump edge).
   - `0x080399E0`, called just before, is a bare `bx lr`; `0x080399E4` is a twin of `0x08039A00`.

Steps 1-5 and the stored branch of step 6 are RUNTIME. The `vpk0` branch is RUNTIME as well, now with a card packed by our own `vpk_pack`: the
decompressor `0x03004980` (byte reader `0x030053AC`, writer `0x03005324`) unpacked it and the program
ran.

## Program types

| type | how it runs | evidence |
|---|---|---|
| GBA (ARM/Thumb) | unpacked to `0x02000000` and jumped to | RUNTIME |
| Z80 | interpreted from overlay A | RUNTIME |
| NES | an emulator unpacked from ROM | RUNTIME |
| saved type `0x0602` (Aaron's save) | `0x08018998` tests bit 3 of the type's low byte: set means NES (launched at `+0x34` by `0x080280CC`), clear goes to the GBA/Z80 dispatcher `0x080186A8`. `0x02` has it clear, so the app runs as GBA | ROM (the test; found by the US comparison, [usa](usa.md)); RUNTIME (the app runs) |

**The Z80 interpreter** (overlay A).
- `0x08018DD0` calls the step `0x030001A0` once per frame. The step fetches opcodes at the Z80 PC
  and dispatches through the 256-entry table at `0x03003A04` (ROM `0x6BA178`). The loop is unrolled
  four times.
- It runs until `HALT` (`0x030002DC`, A frames) or `OUT (n),A` (`0x030002AC`, n frames) sets a
  frame-wait count. There is no cycle count: pacing is the program's own HALTs.
- 24 opcodes share one "not implemented" handler: the CB/DD/ED/FD prefixes, EX AF,AF', EXX, DAA,
  DI, EI, IN, the parity-flag jumps, calls and returns, CALL P, CALL M, and six RSTs. RST 0 and RST 8
  go to system calls in ROM (`0x08022CE1`, `0x08022CB9`).
- `LD HL,(nn)` special-cases `0x9F00-0x9F12`, which act as system registers.
- So this is an 8080-like subset, not a full Z80 (ROM, the table; RUNTIME, our card's HALT dispatched
  each frame).

**The NES emulator.**
- `0x080280CC` unpacks the payload to `0x02000000`, moves the stack, and enters
  position-independent ARM at ROM `0x54FA24`. That code unpacks the emulator into IWRAM and VRAM
  from six BIOS LZ77 streams, `lz_54FA60` to `lz_5533F4`. The first slice listed these as graphics;
  their rows now say where each lands.
- The 6502 opcode table at `0x030000C8` has 256 entries, after 8 vector entries at `0x030000A8`.
  NOP, CLD and SED share the handler of the undocumented opcodes, so there is no decimal mode, as on
  the console's 2A03.
- Handlers are threaded ARM:
  - each adds the opcode's cycles to the top byte of `r4`;
  - while `r4` is still negative, it fetches the next opcode through `r5` and jumps through the table;
  - zero page sits at the stack pointer;
  - 8 KiB pages go through a handler table at `fp`.
- Evidence: RUNTIME (table read while our NES card ran); handler details from the IWRAM dump.

**Built-in Z80 programs.**
- A six-pointer table at `0x655FF0` names four programs: three `vpk0` streams (`0x656004`,
  `0x656A5B`, `0x657371`) and one 78-byte program stored uncompressed (`0x657321`, length word with bit
  15 set, org `0x0100`).
- The launcher at `0x08018124` picks one by an index.
- These are the three "Game-Boy-looking" `vpk0` blobs of the first slice: Z80, which shares much of
  its encoding with the Game Boy CPU. Their RST 0/RST 8 calls are the e-Reader system calls.
- Which card type selects which index was not traced (ROM).

The fourth `vpk0` stream, at `0x54E93E` (112 bytes unpacked), sits just in front of the NES module.
Its job was not traced.

## The menu, as run (first slice)

1. Boot.
2. Title.
3. START opens Read a Card, Communication and Start the Saved Game.
4. Starting the saved app unpacks it to `0x02000000`. `IE` gains the serial interrupt and `RCNT` goes
   to `0xC000`.

The two communication entries were opened and left waiting for a partner. Nothing in them reads the
Picross block.

## Unknown

- The Pokémon viewer (types 0/1) and the animation classes; types 6/7 are mapped as far as text,
  palette and tiles ([cards without code](cards-without-code.md)).
- What the high byte of a type word (`0x06` in `0x0602`) means; only bit 3 of the low byte is tested.
- Which index selects each built-in Z80 program; what the 112-byte `vpk0` at `0x54E93E` is.
