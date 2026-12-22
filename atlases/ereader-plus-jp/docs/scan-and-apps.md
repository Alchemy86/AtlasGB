# The scan flow and the apps — Card e-Reader+ (Japan)

[← e-Reader+ JP](../README.md) · [areas](areas.md) · [memory](memory.md) · [bugs](bugs.md)

What we ran, what we read, and what is still unknown.

## The flow, as run

1. **Boot.** DISPCNT is `0x0080` (screen forced blank), then `0x0100` while loading, then the title
   (about 5 seconds in) with `0x1940`.
2. **Title.** Wordmark, copyright line, "push start".
3. **Menu.** START opens three entries: read a card, communication, start the game saved on the
   reader. A line under them shows the title of the app in flash, which is read from the save.
4. **Read a card.** A pops a banner saying it is waiting for a card, then the prompt telling you to
   pass the card slowly. Without a card nothing else happens.
5. **Start the saved game.** Pressing A on the third entry unpacks the app from the save to
   `0x02000000` and jumps to it. IE gains the serial interrupt (`0x0081`) and RCNT goes to `0xC000`:
   the app is a link client, here waiting for a GameCube that is not there.

The scan prompt strings are at `0x4DC5E4-0x4DC7DC`; the region-mismatch message is at `0x4DC7FC`.
This is a run-time observation of steps 1 to 5; the decode that follows a real swipe was **not run**
because no card was scanned.

## What a card scan does (not re-derived here)

Community documentation says a strip holds 28 blocks of 104 bytes, protected by Reed-Solomon over
GF(2^8) with 16 parity symbols, modulated through a 4-to-5-bit table, with a 12-byte header whose
region nibble must match the reader. The ROM does show the matching message. We did not find
GF(2^8) or modulation tables as plain byte tables, so the decode is done by code, by hardware or in
a packed form we did not identify; this is the main open item.

## The built-in animations

No `AnimBase`-style graphics were identified as card-swipe animations. What the image does contain
is a set of animation classes (`MapAnimBase`, `HopMapAnim`, `DropMapAnim1`, `SndAnimBase`,
`SndKeyAnim`, `TechAnim*`, `DamageAnim`, `SpStateAnim`) and the 8 KiB and 14 KiB tile sheets listed
in [graphics](graphics.md). The classes fit a card-game attack viewer; which sheets belong to
which animation was not traced.

## The apps

| thing | where | how it was established |
|---|---|---|
| four `vpk0` streams | `0x54E93E` (112 bytes unpacked), `0x656004` (4,967), `0x656A5B` (3,533), `0x657371` (10,331) | the leading fields of each header, read from the image; the sizes match the earlier teardown's decompression with the public packer |
| the saved app | save `0x10036`, unpacks to 28,780 bytes | `vpk0` header in the save |
| the entry of a saved app | `0x02000000` | **run time**: an ARM `ldr r1,[pc]; bx r1` stub, not `r0` as the first-pass teardown said |
| multiboot image | `0x4E6A8` | header only: title `POKE PICROSS`, valid header checksum |

**The four ROM `vpk0` blobs are probably Game Boy code**: they were observed to have Game Boy opcode
frequencies; that is a guess, unverified, and nothing here disassembles them.

**The hidden multiboot image.** A full header with a correct checksum sits at `0x4E6A8`, its entry a
branch, so it is a GBA program meant to be sent over the link cable to another Game Boy Advance. No
32-bit pointer in the ROM names it, either as `0x084E6A8` or as an offset, so the code that sends
it must compute its address. Its length is unknown: the stored bytes run on without a blank for at
least the 256 KiB a multiboot image may be, so we have not drawn its end. We did not run it.

## Unknown

- how the scan decode and error correction are done;
- what the two Game Boy link classes do on the wire;
- the layout inside any `vpk0` blob.
