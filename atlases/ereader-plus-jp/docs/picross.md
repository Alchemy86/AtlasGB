# Hidden Pokémon Picross — Card e-Reader+ (Japan)

[← e-Reader+ JP](../README.md) · [scan flow and apps](scan-and-apps.md) · [make your own card](make-your-own-card.md) · [bugs](bugs.md)

The cartridge carries a complete Pokémon Picross program that nothing in the e-Reader starts. A
card can start it. This page shows how we know that, and how to start it yourself.

Evidence classes, as on the other pages: **ROM** is read from the image, **ROM+tool** is derived by
one of our scripts, **RUNTIME** was observed on mGBA 0.10.5 running the cartridge headless, and
**COMMUNITY** comes from outside sources.

## What is in the image

| what | where | evidence |
|---|---|---|
| Picross code | ROM `0x3FCFC` up to `0x4E6A8`. Main is at `0x3FCFC`; the start of the region before it is not pinned down | ROM, plus RUNTIME: called when launched from a card ([`rom_picross_code`](../data/atlas.tsv)) |
| its start-up block | `0x4E6A8`: GBA header (title `POKE PICROSS`, code `ACNJ`), crt0 at `0x4E768`, interrupt dispatcher at `0x4E7AC` | ROM |
| its entry | `0x0803FEC0` calls main with `(1, 0, 0x2FD, 0x086AC5A8)`; the crt0's literal `0x0803FEC1` is the only pointer to it | ROM |
| tutorial script | `0x33E8E8-0x33FCCB`, Shift-JIS, used by about 40 functions at `0x4BD24-0x4E254` | ROM, plus RUNTIME: read while the tutorial runs |
| record table | `0x33FCCC`: 256 pointers to 12-byte records from `0x340280` | ROM, plus RUNTIME: read |
| start arguments | EWRAM `0x02000F62` mode, `+4` tutorial flag, `+6` a number shown in digits, `+8` puzzle-data pointer | RUNTIME: hold the values our card passed |

**Nothing in the e-Reader reaches it.** Across boot, the menu, both communication screens and four
card scans, not one byte of `0x3F800-0x4F000` ran (RUNTIME, coverage). No pointer or `BL` from the
e-Reader's own code targets Picross main (ROM). The bytes straight after its start-up block, from
`0x4E8E4`, are e-Reader code that is called 47 times from elsewhere. That is why the first slice read
the header as a stand-alone multiboot image. It is not one.

## Why a plain jump does not work

A 12-byte card that only jumps to the start-up block (`ldr r0,=0x0804E768; bx r0`) ends on a black
screen. The run shows why (RUNTIME):

1. While the scanner was in use, the e-Reader left the cartridge interrupt enabled and pending (`IE`
   `0x2000`, `IF` `0x2001`).
2. Picross's interrupt dispatcher (copied from `0x4E7AC`) treats a cartridge interrupt as "cartridge
   pulled". It stops the CPU and spins on `bne .` at IWRAM `0x0300009C`.

So the launcher must first silence the e-Reader:

1. Write 0 to `0x0E00FFB0` (scanner control: LED and cartridge-interrupt enable off).
2. Write 0 to `IE` and acknowledge every bit of `IF`.

## The launcher card (RUNTIME)

140 bytes of our own ARM, stored uncompressed on one long strip. It does the following:

1. Silences the e-Reader as above.
2. Sets the IRQ stack to `0x03007FA0` and the system stack to `0x03007E00`, as the stub's crt0 does.
3. Points the BIOS interrupt vector `0x03007FFC` at Picross's dispatcher `0x0804E7AC`.
4. Calls main `0x0803FCFD` (Thumb) with `(1, 1, 0x2FD, 0x086AC5A8)`.

| main's arguments | what runs |
|---|---|
| `(1, 0, 0x2FD, data)`: what the stub itself passes | "already cleared, play again?", then "use a hint?", then GAME OVER at once with the timer at 0:00:00 |
| `(1, 1, 0x2FD, data)` | the tutorial: 20:00 timer, the clue and fill lessons, four puzzles switched with L and R. At its end it returns and the e-Reader resets to its credits and menu |
| `(0, 0, 0x2FD, data)` | the puzzle with the hint question; also GAME OVER at 0:00:00 |

Where a normal game gets its time limit is **not known**. It is probably in puzzle data that a caller
which never shipped would have passed.

## Run it yourself

The launcher is our own code. It is built from `tools/gba-observe/scanrun.py`'s `PICROSS_LAUNCH`
words and made into a strip by [`tools/ecard.py`](../../../tools/ecard.py):

```
python3 -c "import sys; sys.path[:0]=['tools/gba-observe','tools']; import scanrun; open('picross.bin','wb').write(scanrun.PICROSS_LAUNCH)"
python3 tools/ecard.py make picross.bin -o picross.raw        # 140-byte payload, 2,912-byte strip
```

Then scan `picross.raw` in mGBA with the e-Reader+ ROM in the slot (mGBA 0.10: *Scan e-Reader
dotcodes*), or headless with `tools/gba-observe/scanrun.py`. The run that checks the launch is part of
`observe.py --trace-lib` ([method](method.md)).
