# Memory — Card e-Reader+ (Japan)

[← e-Reader+ JP](../README.md) · [areas](areas.md) · [bugs](bugs.md)

Every address in [`atlas.tsv`](../data/atlas.tsv) outside the ROM, with how it is known. Two kinds
of evidence are kept apart:

- **verified at run time**: observed on mGBA 0.10.5 running the cartridge headless with a fixed
  button script ([method](method.md)), by reading or comparing memory. These carry `L` or `I`.
- **static**: derived from the image or the save file without running it, or standard hardware
  knowledge. These carry at most `R`.

No row here was confirmed by writing: see [bugs](bugs.md) for why, and the limits section below.

## Hardware registers (`IO`)

Names are the standard GBA register names. The cartridge reads the value of each while it
runs; the table is what the script observed. Every one has `R`: its address is a 32-bit literal in
the ROM.

| address | register | boot | menu | saved app | status |
|---|---|---|---|---|---|
| `0x04000000` | DISPCNT | `0x0080` | `0x1940` | `0x1F40` | verified at run time (changes with the screen) |
| `0x04000004` | DISPSTAT | | `0x0009` | | verified at run time |
| `0x04000008-0E` | BG0CNT..BG3CNT | | `0x1701`, `0`, `0`, `0x1F0C` | `0x0600`, `0x0E05`, `0x160A`, `0x1E0F` | verified at run time |
| `0x04000200` | IE | | `0x0001` | `0x0081` | verified at run time: serial interrupt joins vblank when the app runs |
| `0x04000134` | RCNT | | `0x8000` | `0xC000` | verified at run time: serial mode changes when the app starts |
| `0x04000128` | SIOCNT | | `0` | `0` | static (observed constant) |
| `0x04000130` | KEYINPUT | | | | static |

The rest (BLDCNT, SOUNDCNT_X, TM0, DMA3SAD, WAITCNT, IME) are in the table with their observed
values; `L` there only means the value moved between boot and the menu, which hardware
initialisation explains by itself. Do not read it as game state.

## Work RAM

| address | what | status |
|---|---|---|
| `0x03007FFC` | interrupt vector word; holds `0x0300438C` on the menu, inside the next row | verified at run time |
| `0x0300438A`, 386 bytes | interrupt-handler code, byte-identical to ROM `0x102` | verified at run time (comparison) |
| `0x03006200`, 896 bytes | code, byte-identical to ROM `0x3DCA8` | verified at run time (comparison) |
| `0x02000000`, `0x706C` bytes | where the saved app is unpacked | verified at run time: after Game Start the first eight bytes are an ARM `ldr r1,[pc]; bx r1` stub; length static |

What we could **not** pin: the menu cursor. Diffing IWRAM and EWRAM across DOWN, DOWN, UP found the
values `0, 1, 2, 1` in several stack slots at `0x03007D68`, `0x03007D74` and others, which are
copies in a running function's frame, not a variable. The rest of the match list was graphics
attribute bytes. A real variable needs a write-and-watch test or a watchpoint; neither was done
(see the front page).

## Cartridge registers (`CARTIO`)

The e-Reader's own scanner registers, outside the GBA's I/O space. Names follow GBATEK (COMMUNITY).
A row is **live** when the cartridge read or wrote it while scanning one of our cards.

| address | register | used at | status |
|---|---|---|---|
| `0x0DF80000` | unused | not touched | static |
| `0x0DFA0000` | reset | `0x030002F4` | live |
| `0x0DFC0000`, 40 bytes | scanline, 320 x 1 bit | DMA from `0x03000508` | live |
| `0x0DFC0028`, 96 bytes | brightest pixel per 8x6 block | `0x03001F38` | live |
| `0x0DFC0088` | darkest pixel | `0x03001F1C` | live |
| `0x0E00FF80`, 48 bytes | block thresholds | written at `0x030022D8` | live |
| `0x0E00FFB0` | control 0 | camera serial `0x03002C30-0x03002FAC` | live |
| `0x0E00FFB1` | control 1, line flag | `0x03000620-0x03000644` | live |
| `0x0E00FFB2`, 2 bytes | LED on-time | `0x0300231C` | live; the value written is the calibration block's `+0x48` |

## IWRAM overlays and what lives in them

Three images share `0x03000000` (bank `1` in the table); the rows inside each have their own bank
(`3` A, `4` B, `5` C, `6` the NES emulator), because they overlap one another. See
[scan flow and apps](scan-and-apps.md) for what each does.

| address | what | status |
|---|---|---|
| `0x03000000` | overlay A (menu: Z80, `vpk0`), B (scanner) or C (error correction) | invariant: matches the ROM image while loaded |
| `0x03000A6C`, `0x03000B6C` | GF(2^8) antilog and log tables (overlay C) | invariant: equal to tables built from `0x187` |
| `0x03006228` | 1,024-byte demodulation table (overlay B) | invariant: decodes all 256 codes; copied from ROM |
| `0x03003A04` | Z80 opcode table (overlay A) | live |
| `0x030000C8` | 6502 opcode table (NES emulator) | live |

## Work RAM added by the scan path

| address | what | status |
|---|---|---|
| `0x0200805C`, 2,912 bytes | the demodulated strip, before correction | invariant: byte-identical to the card we scanned |
| `0x020279EF`, 2,076 bytes | the corrected card data | invariant: equal to ours from the payload on |
| `0x02000F60`, 10 bytes | Pokémon Picross's start arguments | live ([hidden Picross](picross.md)) |
| `0x02023898`, 2 KiB | a type 6/7 card's unpacked data (text, palette, tiles) | invariant: equal to our data card's ([cards without code](cards-without-code.md)) |

## Save file (`SAVE`, file offsets)

| offset | what | status |
|---|---|---|
| `0x0D000`, `0x0E000` | two copies of the system block | static; `I`: the copies are identical |
| `0x10000`, `0x24E0` bytes | the saved app record | `I`: CRC checks out; the title appears on the menu at run time |
| `0x124E0`, 1,226 bytes | non-`FF` bytes after the app | `I`: present; origin not reproduced |

The system block is the scanner's **calibration**. Its fields (bank `1`), with GBATEK's names:

| offset | field | status |
|---|---|---|
| `0xD000` | identifier string | invariant: present and the same in both copies |
| `0xD014` | checksum: NOT(x + x/0x10000) over all other halfwords of the 4 KiB sector | invariant: holds for both copies |
| `0xD016`, 48 bytes | block brightness boundaries | static |
| `0xD046`, `0xD047` | camera vertical start; brightness/contrast | static |
| `0xD048`, 2 bytes | LED on-time (`0x0440` here) | live: written to `0x0E00FFB2` unchanged |
| `0xD04C`, 2 bytes | signed boundary adjustment | static |
| `0xD052` | camera type, 1 here | static |

The block is read whole at boot by a byte-copy loop running from the stack at `0x03007D6B` (flash
cannot be read by code running from the cartridge). That loop is RUNTIME: every byte of `0xD000-0xEFFF`
was read once there. Which code checks the checksum was not traced.

## Limits

Reads and compares only. We did not poke a value and watch the program react, so no row is marked
as confirmed by a write. The address was read at the right place for each claim, which is weaker.
