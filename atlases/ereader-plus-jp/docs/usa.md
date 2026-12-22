# The US Card e-Reader beside the Japanese e-Reader+

[← e-Reader+ JP](../README.md) · [scan flow and apps](scan-and-apps.md) · [hidden Picross](picross.md) · [memory](memory.md) · [method](method.md)

The English cartridge, `e-Reader (USA)` (header title `CARDE READER`, game code `PSAE`, maker `01`,
version 0, 8 MiB, SHA-1 `4b7005e81ee9ffee333b3f6095c3611800b56588`), compared with the Japanese
e-Reader+ this atlas describes. Both are Aaron's own dumps. **No bytes, pictures or text from either
ROM or save are in this repository**: offsets, sizes, counts and short descriptions only.

Evidence classes, as on the rest of this atlas: **ROM** (read from the image, offset cited), **ROM+tool**
(derived by running a script over the images), **RUNTIME** (seen while the US cartridge ran on mGBA
0.10.5 through the same headless C host as [method](method.md), with PC coverage, call edges and
memory watchpoints), **COMMUNITY** (not re-derived here).

## In one table

| question | answer | evidence |
|---|---|---|
| Is the US firmware the same program? | Yes, re-linked. 2,591 of 3,339 JP function starts match a US function (2,144 by hash of the instruction stream with call targets and pointers masked, 124 through the call graph, 323 by similarity between matched neighbours); 3.2 MiB of the JP image sits in byte-identical runs of 64 bytes or more. | ROM+tool |
| The three IWRAM overlays | Present, same roles, loaded to `0x03000000` by three loaders. A (menu) is shorter, B (scanner) is 99% alike and shifted by `-0x14`, C (error correction) is the same length and differs only in three EWRAM pointers (`0x0203xxxx` in JP, `0x0202xxxx` in US). | ROM, RUNTIME |
| Scanner, demodulation, Reed-Solomon | Same registers, same 1,024-byte demodulation table (byte-identical), same GF tables. A US-region card of our own scanned, decoded and ran. | ROM, RUNTIME |
| Hidden Pokémon Picross | **Not in the US ROM**, in any form. | ROM+tool |
| NES emulator | In both ROMs: the same self-unpacking module, an ARM 6502 core with a threaded 256-entry opcode table at `0x030000C8`. Excitebike from the save ran on it. | ROM, RUNTIME |
| Z80 interpreter | In both, in overlay A at the same IWRAM offsets; a Z80 card of our own ran on the US cartridge. | ROM, RUNTIME |
| Region | Each cartridge refuses the other's cards with its own message. | RUNTIME |
| GameCube link | Not a JP+ feature: the US ROM has the same link-window classes and English "Load application from Nintendo GameCube" text. | ROM |

## 1. How the two images line up

| | JP e-Reader+ | US e-Reader |
|---|---|---|
| used image | `0x000000-0x6C754F` | `0x000000-0x714223` (about 307 KiB more) |
| overlay A (menu, Z80, `vpk0`) | ROM `0x6B6774`, `0x6580` bytes | ROM `0x704228`, `0x57B4` bytes |
| overlay B (scanner) | ROM `0x6BCCF4`, `0x669C` | ROM `0x7099DC`, `0x6688` |
| overlay C (Reed-Solomon) | ROM `0x6C3390`, `0x41C0` | ROM `0x710064`, `0x41C0` |
| overlay loaders | C `0x08009A64`, B `0x08009A9C`, A `0x08009AD4` and `0x08009B10` | C `0x080099A0`, B `0x080099C8`, A `0x080099F0` only |
| NES module | `0x0854FA24` | `0x085F7A80` |

Code below `0x40000` moves by small, slowly growing deltas (`-0x44` to `-0x74` near the start,
`-0x9C8` to `-0x14A8` by `0x30000`); after the Picross block the rest of the JP code sits `0xFBF8` to
`0x16168` earlier in the US image, and a block of JP code at `0x270000-0x2E0000` sits `0x53C30` later. ROM+tool.

The second JP overlay-A loader (`0x08009AD4`, which also calls `0x08006678`) has no US counterpart.
ROM+tool.

**How the map was made** (ROM+tool). Two passes over the two images, nothing run:

- byte-identical runs: every 32-byte window at an even offset that is unique in both images, merged
  while the JP-to-US delta stays the same;
- function matching: Thumb `push {…, lr}` and ARM `stmfd sp!, {…, lr}` starts, the instruction stream
  hashed with `bl` targets and pointer-looking words masked; unique hashes pair first, then the n-th
  call of each matched pair, then a similarity test between two matched neighbours.

Each JP atlas row was then placed by the run it falls in, by finding its bytes inside the matched US
function or overlay, or by a unique match of its first 32 bytes. The full table is at the end of the
page.

## 2. Pokémon Picross: not in the US ROM

Nothing of it survives, translated or changed:

- **Code.** Of the 245 function starts in JP `0x3FD00-0x4E6A8`, none was matched. Measured against
  every US function by 12-byte shingles, the median best Jaccard similarity is 0.03. Only three exceed
  0.5, and their US matches (`0x080430BD`, `0x08043799`, `0x08043919`) are small library routines that
  the Picross program shares with the e-Reader. 340 of the 59,816 bytes have an identical US run.
- **Header.** The only GBA header with the Nintendo logo in the US image is its own at `0x0`. The JP
  image has two (`0x0` and the `POKE PICROSS` image at `0x4E6A8`). No `ACNJ`, `ACNE`, `PICROSS` or
  `POKE` bytes at all.
- **Tutorial and puzzles.** 0 of the 5,092 tutorial bytes and 0 of the 1,024 record-table bytes have
  a US counterpart. JP has one table of 365 pointers 12 bytes apart (`0x33FCCC`); the US image has no
  such table of 64 or more entries anywhere.

ROM+tool.

## 3. The NES emulator

**Booting the saved app.** Aaron's US save holds one app: title `EXCITEBIKE` (ASCII), type word
`0x050C`, size `0x4CC0`, a `vpk0` stream at `+0x36`; the CRC matches. Through the e-Reader's own menu
(Access saved data, then the app) it reached the Excitebike title, the track menu and a race. A
31-second clip with its sound was recorded to a file, never played aloud (kept locally, not in this
repository). RUNTIME.

**How it gets there** (RUNTIME unless marked):

1. The saved record is copied out of flash bank 1 by a loop in IWRAM (reads at `0x03007D9B` and
   `0x03007DAB`).
2. `0x08017EC0` (JP `0x08018998`, the same function) places it in a 4 KiB-aligned buffer ending at
   `0x0201E800`. It tests **bit 3 of the type word's low byte** (ROM). If it is set, it calls the NES
   launcher `0x08026EE0` (JP `0x080280CC`, identical) with the data at `+0x34`; the call edge
   `0x08017EEF → 0x08026EE1` was seen. Otherwise it goes to `0x08017BCC`, the same dispatcher that
   card launches use.
3. The launcher enters the module at ROM `0x085F7A80`. The module is position-independent ARM: it
   saves registers, finds itself with `sub fp, pc, #0xC`, and makes a BIOS `SWI 0x11` (LZ77 to RAM).
   It carries a table of seven offsets to LZ77 streams:

| module offset | unpacked size | lands at | what |
|---|---:|---|---|
| `+0x1DC8` | `0x2E9C` | IWRAM `0x03000000` | the ARM 6502 core and its tables |
| `+0x1A30` | `0x388` | IWRAM `0x03002E9C` | code that follows the core |
| `+0x3C` | `0x1D1C` | IWRAM `0x03004100` | Thumb frame code: the PPU and APU side |
| `+0x1254` | `0x8C0` | VRAM `0x0600E000` | data |
| `+0x39BC` | `0x1FC` | VRAM `0x06007400` | data |
| `+0x31A0` | `0xF84` | (unpacked by the stub itself) | the loader; code was seen running from VRAM at `0x0600C1B8` while it wrote the IWRAM images |

"Lands at" is ROM+tool: each stream was unpacked with a plain LZ77 decoder, and the result was found
byte for byte in a RAM dump taken during the race (11,903 of 11,932 bytes for the core, whose tail is
live data). The JP atlas lists these six streams as graphics (`lz_54FA60` to `lz_5533F4`); they are
the emulator.

**The 6502 core** (ROM, with RUNTIME register samples taken while the opcode handlers ran):

- **Dispatch.** The register `ip` holds `0x030000C8`, a 256-entry opcode table. Every handler ends
  with `ldrb r1, [r5], #1; ldrlt pc, [ip, r1, lsl #2]`: fetch the next opcode, and jump while cycles
  remain (threaded dispatch). Otherwise it branches to `0x03002E9C`. The first dispatch is at
  `0x030004CC`.
- **CPU state.** `r5` is the 6502 PC as a GBA pointer into the PRG in EWRAM (`0x0200xxxx` seen), `r7`
  is A and `r8` is X. The top byte of `r4` counts cycles: `LDA #` adds 2, `JMP abs` 3, `STA abs` 4.
  `sp` points at NES RAM, IWRAM `0x03007400`, through the IWRAM mirror (`0x03827400` seen).
- **Memory map.** A store to `$2000-$FFFF` jumps through `ip - page*4`, eight write handlers in the
  32 bytes in front of the opcode table (`0x030000A8`). `$2000` goes to `0x03000680`, which sub-dispatches
  on the PPU register. `$4000` goes to `0x03000964`, which sub-dispatches the APU and I/O registers.
  `$6000` goes to `0x03000650`, and `$8000-$FFFF` to `0x03000640`, which ignores the write (Excitebike
  is NROM). Loads use a second page table addressed from `fp`, at `0x03000064-0x03000080`.
- **Picture and sound.** The GBA's display registers (`0x04000000-0x0400005F`) were written from
  Thumb code at `0x03005A03-0x03005C6F`, and the sound registers (`0x04000060-0x040000AF`) from
  `0x03004BEC` and `0x03005058-0x03005084`. All of it is in the `+0x3C` stream at `0x03004100`, run
  once a frame, not from the opcode handlers (RUNTIME, write watchpoints).

**The JP e-Reader+ has the same emulator** (ROM+tool). Its module is at `0x0854FA24`, with the same
seven-offset layout and every stream the same size within 20 bytes. Similarity of the unpacked
streams, JP against US: core 0.981, `+0x1A30` 0.997, VRAM `0x0600E000` 0.999, loader 0.998, VRAM
`0x06007400` identical, frame code 0.992. The core's tables unpack to the same IWRAM addresses
(`0x030000A8`, `0x030000C8`) in both.

## 4. App types in both ROMs

There is **no switch on the whole type word** anywhere: no code loads `0x0204`, `0x0C05`, `0x0400` or
`0x0602` as a constant. (The three `0x050C` literals in both ROMs are a structure offset.) ROM+tool.

- **Saved apps** (above): bit 3 of the type's low byte picks NES. Excitebike's `0x050C` (low byte
  `0x0C`) has it set and ran on the NES path. The JP save's `0x0602` (low byte `0x02`) does not, so it
  goes the GBA/Z80 way. `0x0204` and `0x0400` likewise do not. The test is the same function in both
  ROMs. ROM; RUNTIME for `0x050C`.
- **Cards**: the GBA-or-not test (`0x08017348`, JP `0x08017D20`), the `vpk0`-or-stored unpacker
  (`0x080183CC`, JP `0x08018EE8`, bit 15 of the length means stored) and the NES launcher are the
  same code in both. A stored GBA card, a 6502 card and a Z80 card of our own (made with
  [`tools/ecard.py`](../../../tools/ecard.py), US region) all ran on the US cartridge. The GBA card
  wrote its marker at `0x0203F000`. The NES card brought the 6502 core up (the opcode table was live
  at `0x030000C8`). The Z80 card ran the interpreter step at `0x030001A0` 836 times, called from
  `0x08044309`. RUNTIME.
- **The Z80 interpreter** is in overlay A at the same IWRAM offsets in both: step `0x030001A0`,
  `HALT` handler `0x030002DC` (both run), opcode table `0x03003A04` (US ROM `0x08707C2C`, byte-identical
  to JP `0x086BA178`). ROM, RUNTIME.

## 5. Every region difference we found

| | JP e-Reader+ | US e-Reader | evidence |
|---|---|---|---|
| card from the other region | US-region card: リージョンコードがちがいます ("the region code is different"), then "press any button" | JP (0) and JP+ (2) region cards: "Region Error", "Incompatible Version", "press any button" | RUNTIME, the same stored GBA program built for each region |
| original-JP (region 0) GBA card | the cartridge went back to its title screen | refused, as above | RUNTIME; why JP+ restarts is not traced |
| error messages | pointer table at `0x084DC83C`, used from `0x08011394` and `0x08011AE8` | three-entry table at `0x085EC430` (could not read, no dot code, incompatible version), used from `0x08010ECC` | ROM |
| text | Shift-JIS throughout; saved-app titles Shift-JIS | ASCII; UI strings at `0x5EC2B0-0x5EC42F`; the saved title `EXCITEBIKE` is ASCII in the same 0x24-byte field | ROM |
| saved-app record | CRC, title, type, size, data at `+0x34`, in flash bank 1 | the same layout, the same CRC (reflected CRC-32, init `0xAA478422`, over title to `0x34 + size`) | ROM+tool on each save |
| system block | `Card-E Reader 2001` at `0xD000` and `0xE000` | the same magic, the same two identical copies | ROM (save) |
| after a GBA app is unpacked | calls `0x080399E0`, which is a bare `bx lr` | calls `0x080388B4` (US only): if the word at `0x02000008`, taken as an offset from `0x02000000`, is beyond the app's length, it subtracts `0x1610C` from it | ROM; RUNTIME: in our first test program the third word was an instruction; the US cartridge rewrote it there, so its store never happened. With a small value in that word it ran |
| launcher special cases | `0x0801827A`: if the card word at `+4` is 1 and `+0x60` is `0x64EF`, sets a mode of 4. `0x080180E0`: if header `+6` is 3 and the text at `+0x1A` equals a Shift-JIS sentence about sunflower seeds (`0x0805C61F`, the hamster-mascot strings), sets two flags to 5 | absent: the matched US functions (`0x08017818`, `0x08017644`) lack both blocks | ROM (instruction diff of the matched functions) |
| Pokémon card rules glossary | Japanese, `0x4CC348` | English card-game rules text (Bench, Energy and other terms around `0x5DD000-0x5E3700`) | ROM |
| GameCube link | `GCComWin`, `AGBComWin`; menu text for loading from the GameCube | the same class names (`0x4BA7D`, `0x4BA91`) and "Load application from Nintendo GameCube." | ROM |
| debug leftovers | `Kingler`, `Thumb Sample` at `0x5C5E8` | the same two at `0x4B710` | ROM |
| Picross | present, unreachable | absent | ROM+tool |

The card-header region nibble values (0 JP, 1 US, 2 JP+) are COMMUNITY (nedclib), and our cards used
them.

**Scanner addresses, US** (RUNTIME, from the PCs that touched the e-Reader registers during the US scan,
each `0x14` below its JP twin): the scanline DMA at `0x030004F4`, the line flag at
`0x0300060C-0x03000630`, the darkest pixel at `0x03001F08`, the block maxima at `0x03001F24`, the
thresholds at `0x030022C4`.

## Corrections this comparison makes to the JP pages

- The six `lz_54FA60` to `lz_5533F4` streams are the NES emulator's code and data, not graphics.
- `0x080399E0`, called after a GBA app is unpacked, does nothing in the JP+ ROM. The US ROM does real
  work at that call.

## Still open

- Why the JP+ restarts on a region-0 GBA card, and the exact compare that raises the region message in
  each ROM.
- What the JP+ launcher's two special cases are for, and what the US `+8` fix-up was for.
- The US-only code around `0x081A0000-0x082C0000` (868 US function starts with no JP partner, most
  of them there): new apps or data that only looks like code. Not read yet.

## JP to US, every mapped atlas address

`how`: `segment`, inside a byte-identical run; `func+bytes`, the instruction found inside the matched
US function; `func`, the function matched, with the address placed by the same offset from its start;
`overlay-X`, 16 bytes at that overlay offset found in the US overlay; `nes-core`, found in the unpacked
US core; `bytes-unique`, the first 32 bytes unique in the US image. **—** with `no byte match` means
the JP object has no byte-identical counterpart (most graphics streams: the US art differs). This is
not evidence that it is absent.

| JP symbol | JP | US | delta | how |
|---|---|---|---|---|
| `iw_z80_step` | `030001A0` | `030001A0` | +0x0 | overlay-A |
| `iw_z80_op_out` | `030002AC` | `030002AC` | +0x0 | overlay-A-via-rom-segment |
| `iw_z80_op_halt` | `030002DC` | `030002DC` | +0x0 | overlay-A |
| `iw_z80_optable` | `03003A04` | `03003A04` | +0x0 | overlay-A |
| `iw_vpk_unpack` | `03004980` | `03004D0C` | +0x38c | overlay-A |
| `iw_scan_reset_site` | `030002F4` | `030002E0` | -0x14 | overlay-B |
| `iw_scan_dma_site` | `03000508` | `030004F4` | -0x14 | overlay-B |
| `iw_scan_lineflag_site` | `03000620` | `0300060C` | -0x14 | overlay-B |
| `iw_scan_brightness_site` | `03001F1C` | `03001F08` | -0x14 | overlay-B |
| `iw_scan_threshold_site` | `030022D8` | `030022C4` | -0x14 | overlay-B |
| `iw_scan_camera_serial` | `03002C30` | `03002C1C` | -0x14 | overlay-B |
| `iw_scan_block` | `0300418C` | `03004178` | -0x14 | overlay-B |
| `iw_scan_demod_block` | `030054D8` | `030054C4` | -0x14 | overlay-B |
| `iw_scan_demod_table` | `03006228` | `03006214` | -0x14 | overlay-B-via-rom-segment |
| `iw_scan_gf32_table` | `03006668` | `03006654` | -0x14 | overlay-B |
| `iw_rs_entry` | `03000000` | `03000000` | +0x0 | overlay-C-same-length |
| `iw_rs_out` | `03000250` | `03000250` | +0x0 | overlay-C-same-length |
| `iw_gf_exp` | `03000A6C` | `03000A6C` | +0x0 | overlay-C-same-length |
| `iw_gf_log` | `03000B6C` | `03000B6C` | +0x0 | overlay-C-same-length |
| `iw_rs_decode_strip` | `03001A6C` | `03001A6C` | +0x0 | overlay-C |
| `iw_rs_helper` | `03001EB4` | `03001EB4` | +0x0 | overlay-C |
| `iw_rs_deinterleave` | `03002AA8` | `03002AA8` | +0x0 | overlay-C |
| `iw_gf_init` | `03002E40` | `03002E40` | +0x0 | overlay-C |
| `iw_rs_root_table` | `03002EFC` | `03002EFC` | +0x0 | overlay-C |
| `iw_rs_codeword` | `03002F7C` | `03002F7C` | +0x0 | overlay-C |
| `iw_gf_mul_exp` | `0300375C` | `0300375C` | +0x0 | overlay-C |
| `iw_rs_syndrome` | `030037B4` | `030037B4` | +0x0 | overlay-C |
| `iw_gf_polys` | `0300414C` | `0300414C` | +0x0 | overlay-C |
| `iw_nes_vectors` | `030000A8` | `030000A8` | +0x0 | nes-core |
| `iw_nes_optable` | `030000C8` | `030000C8` | +0x0 | nes-core |
| `rom_header` | `08000000` | `08000000` | +0x0 | segment |
| `rom_multiboot_header` | `0804E6A8` | — |  | absent: the only Nintendo-logo header in the US ROM is its own at 0x0 |
| `tbl_lz_04F498` | `0804F498` | `0803F2D8` | -0x101c0 | func |
| `tbl_lz_04F584` | `0804F584` | `0803F3C4` | -0x101c0 | func |
| `tbl_lz_33D088` | `0833D088` | — |  | no byte match |
| `rom_picross_records` | `0833FCCC` | — |  | no byte match |
| `lz_350284` | `08350284` | `083CBCD2` | +0x7ba4e | segment |
| `lz_350940` | `08350940` | `083CC38E` | +0x7ba4e | segment |
| `lz_39A51C` | `0839A51C` | `084AB17A` | +0x110c5e | segment |
| `lz_39B0D8` | `0839B0D8` | `084B0C50` | +0x115b78 | segment |
| `lz_39B910` | `0839B910` | `084B1488` | +0x115b78 | segment |
| `lz_39C328` | `0839C328` | — |  | no byte match |
| `lz_44D94C` | `0844D94C` | `0856EB6C` | +0x121220 | segment |
| `vpk0_54E93E` | `0854E93E` | `085F699A` | +0xa805c | segment |
| `lz_54FA60` | `0854FA60` | `085F7ABC` | +0xa805c | NES module offset table (+0x3C): Thumb frame code for IWRAM 0x03004100 |
| `lz_550C88` | `08550C88` | `085F8CD4` | +0xa804c | NES module offset table (+0x1254): VRAM 0x0600E000 data |
| `lz_551464` | `08551464` | `085F94B0` | +0xa804c | NES module offset table (+0x1A30): IWRAM 0x03002E9C |
| `lz_5517FC` | `085517FC` | `085F9848` | +0xa804c | NES module offset table (+0x1DC8): the ARM 6502 core for IWRAM 0x03000000 |
| `lz_552BD8` | `08552BD8` | `085FAC20` | +0xa8048 | NES module offset table (+0x31A0): the loader the stub unpacks first |
| `lz_5533F4` | `085533F4` | `085FB43C` | +0xa8048 | NES module offset table (+0x39BC): VRAM 0x06007400 data, identical |
| `lz_631BFC` | `08631BFC` | — |  | no byte match |
| `lz_631E04` | `08631E04` | — |  | no byte match |
| `vpk0_656004` | `08656004` | — |  | no byte match |
| `vpk0_656A5B` | `08656A5B` | `086FA105` | +0xa36aa | bytes-unique |
| `vpk0_657371` | `08657371` | — |  | no byte match |
| `tbl_lz_657A38` | `08657A38` | — |  | no byte match |
| `tbl_lz_657AD8` | `08657AD8` | — |  | no byte match |
| `lz_677F48` | `08677F48` | — |  | no byte match |
| `lz_6785F4` | `086785F4` | — |  | no byte match |
| `lz_678CA0` | `08678CA0` | — |  | no byte match |
| `lz_67934C` | `0867934C` | — |  | no byte match |
| `lz_691FF8` | `08691FF8` | — |  | no byte match |
| `lz_692428` | `08692428` | — |  | no byte match |
| `lz_692870` | `08692870` | — |  | no byte match |
| `lz_692CBC` | `08692CBC` | — |  | no byte match |
| `lz_6930EC` | `086930EC` | — |  | no byte match |
| `lz_693534` | `08693534` | — |  | no byte match |
| `lz_693974` | `08693974` | — |  | no byte match |
| `lz_693D7C` | `08693D7C` | — |  | no byte match |
| `lz_694184` | `08694184` | — |  | no byte match |
| `lz_6946B8` | `086946B8` | — |  | no byte match |
| `lz_694B60` | `08694B60` | — |  | no byte match |
| `lz_69505C` | `0869505C` | — |  | no byte match |
| `lz_69580C` | `0869580C` | — |  | no byte match |
| `lz_695DBC` | `08695DBC` | — |  | no byte match |
| `lz_696530` | `08696530` | — |  | no byte match |
| `lz_69697C` | `0869697C` | — |  | no byte match |
| `lz_696DC8` | `08696DC8` | — |  | no byte match |
| `lz_6A2958` | `086A2958` | — |  | no byte match |
| `lz_6A2F50` | `086A2F50` | — |  | no byte match |
| `lz_6A34E0` | `086A34E0` | — |  | no byte match |
| `lz_6A39E0` | `086A39E0` | — |  | no byte match |
| `lz_6A43B8` | `086A43B8` | — |  | no byte match |
| `lz_6A4C28` | `086A4C28` | — |  | no byte match |
| `lz_6A5310` | `086A5310` | — |  | no byte match |
| `lz_6A57C0` | `086A57C0` | — |  | no byte match |
| `lz_6AC5AC` | `086AC5AC` | — |  | no byte match |
| `lz_6ACDA4` | `086ACDA4` | — |  | no byte match |
| `tbl_lz_6B18C0` | `086B18C0` | — |  | no byte match |
| `lz_6B18DC` | `086B18DC` | `086FF3AC` | +0x4dad0 | segment |
| `lz_6B1B28` | `086B1B28` | `086FF5F8` | +0x4dad0 | segment |
| `lz_6B1BF8` | `086B1BF8` | `086FF6C8` | +0x4dad0 | segment |
| `lz_6B1CCC` | `086B1CCC` | `086FF79C` | +0x4dad0 | segment |
| `lz_6B1D9C` | `086B1D9C` | `086FF86C` | +0x4dad0 | segment |
| `lz_6B1E58` | `086B1E58` | `086FF928` | +0x4dad0 | segment |
| `lz_6B1F64` | `086B1F64` | `086FFA34` | +0x4dad0 | segment |
| `lz_6B20C8` | `086B20C8` | `086FFB98` | +0x4dad0 | segment |
| `lz_6B2220` | `086B2220` | `086FFCF0` | +0x4dad0 | segment |
| `lz_6B2388` | `086B2388` | `086FFE58` | +0x4dad0 | segment |
| `lz_6B24E8` | `086B24E8` | `086FFFB8` | +0x4dad0 | segment |
| `lz_6B3C88` | `086B3C88` | `08701758` | +0x4dad0 | segment |
| `lz_6B3E74` | `086B3E74` | — |  | no byte match |
| `lz_6B52E8` | `086B52E8` | `08702D84` | +0x4da9c | bytes-unique |
| `lz_6B579C` | `086B579C` | `08703238` | +0x4da9c | segment |
| `lz_6B5818` | `086B5818` | `087032B4` | +0x4da9c | segment |
| `rom_rtti_names` | `0805BBCC` | `0804ACEC` | -0x10ee0 | func+bytes |
| `rom_picross_text` | `0833E8E8` | — |  | no byte match |
| `rom_ui_strings_scan` | `084DC5E4` | — |  | no byte match |
| `rom_debug_strings` | `0805C5E8` | `0804B710` | -0x10ed8 | segment |
| `rom_rules_glossary` | `084CC348` | — |  | no byte match |
| `rom_picross_code` | `0803FCFC` | — |  | no byte match |
| `rom_nes_module` | `0854FA24` | `085F7A80` | +0xa805c | segment |
| `rom_overlay_a` | `086B6774` | `08704228` | +0x4dab4 | loader-pool 0x080099E8.. (US overlay A, 0x57B4 bytes) |
| `rom_overlay_b` | `086BCCF4` | `087099DC` | +0x4cce8 | loader-pool (US overlay B, 0x6688 bytes) |
| `rom_overlay_c` | `086C3390` | `08710064` | +0x4ccd4 | segment |
| `fn_vpk_unpack_veneer` | `0800537C` | `0800532C` | -0x50 | segment |
| `fn_load_overlay_c` | `08009A64` | `080099A0` | -0xc4 | func |
| `fn_load_overlay_b` | `08009A9C` | `080099C8` | -0xd4 | func |
| `fn_load_overlay_a` | `08009AD4` | — |  | JP-only second overlay-A loader (also calls 0x08006678); US has one A loader at 0x080099F0 |
| `fn_load_overlay_a_reset` | `08009B10` | `080099F0` | -0x120 | func |
| `fn_is_gba_payload` | `08017D20` | `08017348` | -0x9d8 | segment |
| `site_z80_frame` | `08018DD0` | `080182B4` | -0xb1c | func |
| `fn_unpack_gba` | `08018EE8` | `080183CC` | -0xb1c | func |
| `fn_unpack_other` | `08018FC0` | `080184A4` | -0xb1c | func+bytes |
| `fn_launch_nes` | `080280CC` | `08026EE0` | -0x11ec | func+bytes |
| `fn_picross_main` | `0803FCFC` | — |  | no byte match |
| `fn_picross_agbmain` | `0803FEC0` | — |  | no byte match |
| `rom_builtin_z80_table` | `08655FF0` | `086F968C` | +0xa369c | segment |
| `rom_builtin_z80_stored` | `08657321` | `086FA9CB` | +0xa36aa | segment |
| `rom_z80_optable` | `086BA178` | `08707C2C` | +0x4dab4 | segment |
| `rom_demod_table` | `086C2F1C` | `0870FBF0` | +0x4ccd4 | segment |
| `rom_gf32_tables` | `086C335C` | `08710030` | +0x4ccd4 | segment |
| `rom_gf_polys` | `086C74DC` | `087141B0` | +0x4ccd4 | segment |
