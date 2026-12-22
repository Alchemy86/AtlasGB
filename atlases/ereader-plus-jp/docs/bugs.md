# Bugs and oddities — Card e-Reader+ (Japan)

[← e-Reader+ JP](../README.md) · [memory](memory.md) · [scan flow and apps](scan-and-apps.md) · [hidden Picross](picross.md)

Each entry says what class of evidence stands behind it. **No cartridge crash or logic bug in
normal use has been reproduced end to end.** What is here is our own corrections, leftovers in the
image, and behaviour that is surprising rather than wrong.

| # | finding | evidence class | status |
|---|---|---|---|
| 1 | The first-pass teardown said a saved app's entry stub is `ldr r0; bx r0`. It is `ldr r1,[pc]` then `bx r1`. | run time: first eight bytes of EWRAM after Game Start | real, corrected here |
| 2 | 1,226 bytes of an earlier, larger app remain after the end of the saved app (`0x124E0-0x12EB3`), inside the same flash sector the new app starts in. Flash only clears whole sectors, so either the write did not erase the tail or the sector was written twice. | save file | observed, **not reproduced**: no write was run |
| 3 | Developer test strings `Kingler` and `Thumb Sample` at `0x5C5E8` and `0x5C5F0`, just before the class-name block. | image | present in shipped ROM |
| 4 | A whole Pokémon Picross program (`0x3FCFC-0x4E8E3`) ships in the image, and nothing calls it. Our first slice called its start-up block a multiboot image; that was wrong. | ROM, and run time (never executed in normal use; starts from a card) | real; see [hidden Picross](picross.md) |
| 5 | Picross's interrupt dispatcher halts the CPU on any cartridge interrupt ("cartridge pulled"). The e-Reader leaves its scanner interrupt pending, so jumping straight to Picross freezes it. | run time: `IE 0x2000`, `IF 0x2001`, PC spinning at `0x0300009C` | real; the launcher card works around it |
| 6 | Class names (`ERoot`, `MakeFontBase`, `AGBComWin`, ...) kept in a shipped build: 23 names. | image | present |
| 7 | The saved-app type word is `0x0602`, not one of the three the community lists. Only bit 3 of its low byte is ever tested (`0x08018998`, clear: not NES); nothing compares the whole word. | save file; ROM | explained as far as the code uses it; the high byte's meaning is unknown |
| 14 | `0x080399E0`, called after a GBA payload is unpacked, is a bare `bx lr`; the real jump is `0x08039A00`. Our own second-slice notes named `0x080399E0` as the launcher. | ROM; RUNTIME (jump edge) | our error, corrected |
| 15 | Six of the "graphics" LZ77 streams are the NES emulator's code and data. | ROM+tool (US comparison) | our error, corrected in the rows |
| 8 | The demodulation table maps 735 of its 1,024 10-bit codes to bytes, not just the 256 valid ones: a misread symbol pair still yields a byte, and the Reed-Solomon step is left to catch it. | ROM (table at `0x6C2F1C`) | by design, probably |
| 9 | The GF(2^8) log table is built by searching the antilog table for each of 256 values (65,536 compares) on every scan. | ROM (`0x03002E40`) | slow, harmless |
| 10 | The block thresholds are recomputed from the live image, not copied from the calibration block as GBATEK describes. | run time: written values differ from the save's boundaries | behaviour, not a bug |
| 11 | The Z80 interpreter has no cycle count and stops only at `HALT` or `OUT (n),A`. A card program that loops without either would never return to the e-Reader. | ROM (`0x030001A0`) | inferred, not run |
| 12 | The NES emulator treats CLD and SED as NOP. | run time: opcode table read from IWRAM | matches the console's 2A03, which has no decimal mode |
| 13 | Picross started with the arguments its own entry uses ends in GAME OVER at once, its timer at 0:00:00. Only the tutorial is playable. | run time | the normal time limit's source is unknown |

## Reproducing 1

```
GBAHOST_LIB=tools/gba-observe/build/libgbahost.so tools/gba-observe/observe.py ROM SAVE --out report.json
```

then read the first eight bytes at `0x02000000` after the script's last step; the report's
`ewram_app_slot` row passes only if they are `00 10 9F E5 11 FF 2F E1`.

## Reproducing 2

Inspect the save: sector `0x12000` holds non-`FF` bytes up to `0x12EB3` while the app ends at
`0x124E0`. To make it a confirmed bug, write a second app from a card to the same slot and see
whether the tail is cleared; that needs a scan and was not run.

## Reproducing 4 and 5

Make the launcher card ([hidden Picross](picross.md)). Then make a second card holding only
`ldr r0,[pc]; bx r0; .word 0x0804E768`: 12 bytes. Scan the second card and the screen goes black, the
PC spinning at `0x0300009C`. Scan the launcher and the tutorial runs.
