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

## Save file (`SAVE`, file offsets)

| offset | what | status |
|---|---|---|
| `0x0D000`, `0x0E000` | two copies of the system block | static; `I`: the copies are identical |
| `0x10000`, `0x24E0` bytes | the saved app record | `I`: CRC checks out; the title appears on the menu at run time |
| `0x124E0`, 1,226 bytes | non-`FF` bytes after the app | `I`: present; origin not reproduced |

## Limits

Reads and compares only. We did not poke a value and watch the program react, so no row is marked
as confirmed by a write. The address was read at the right place for each claim, which is weaker.
