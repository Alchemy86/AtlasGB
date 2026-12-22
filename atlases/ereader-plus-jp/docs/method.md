# Method — Card e-Reader+ (Japan)

[← e-Reader+ JP](../README.md) · [memory](memory.md)

The established way, for this repository: an atlas row's `verify` is written only by
`tools/apply-evidence.py` from a report a run produced
([verification](../../../docs/verification.md)). For this cartridge:

1. [`tools/extract-ereader.py`](../../../tools/extract-ereader.py) reads the local ROM (never
   committed), checks its SHA-1 and writes offsets and sizes only.
2. [`tools/build-ereader-atlas.py`](../../../tools/build-ereader-atlas.py) writes
   `data/atlas.tsv` from that and the measured rows.
3. [`tools/gba-observe/observe.py`](../../../tools/gba-observe/README.md) runs the cartridge on
   mGBA 0.10.5 through a small C host and writes the evidence report.
4. `tools/apply-evidence.py` lands it; `make check` is what CI runs.

The emulator is mGBA, the one AgentGB already uses as a foreign host. AgentGB reaches it through
the libretro core, which exposes only EWRAM for a GBA game, and the core was not installable here,
so this atlas links mGBA's own library instead ([`tools/gba-observe`](../../../tools/gba-observe/README.md)).
It runs with no window and produces no sound.

## The scan run (second slice)

`observe.py --trace-lib LIB` adds a second script. **LIB** is
[`gbatrace.c`](../../../tools/gba-observe/gbatrace.c), built like `gbahost.c` against the same mGBA
build. The script does the following:

1. It builds cards with [`tools/ecard.py`](../../../tools/ecard.py) from our own payloads in
   [`scanrun.py`](../../../tools/gba-observe/scanrun.py):
   - a GBA marker program, stored and packed with our `vpk0` packer;
   - a two-strip GBA set;
   - a Z80 `HALT` loop;
   - a 6502 loop;
   - a type-6 attack card (HAL LZ, with effect records), used on the playmat;
   - a commands-only Z80 cartoon (ROM sprites, background and sounds);
   - the Picross launcher.
2. It hands each card to mGBA's e-Reader card queue (mGBA renders the dots).
3. It walks the menu to Read a Card and steps the CPU one instruction at a time until the card's
   program runs.

`gbatrace.c` wraps the CPU's load and store functions to log every access to the e-Reader registers
(and to one extra watched range per run) with the instruction that made it. It also logs call edges,
and tags everything with which overlay was in IWRAM at that moment.
[`scanevidence.py`](../../../tools/gba-observe/scanevidence.py) turns that into tokens:

- `live` on code: the address was called, or the instruction ran, in its own overlay.
- `live` on a register: the cartridge read or wrote it during the scan.
- `inv`: a named comparison held. These are:
  - each overlay in IWRAM matches its ROM image, at least 99% of its bytes;
  - the GF tables equal ones built from `0x187`;
  - the demodulation table decodes all 256 codes;
  - the strip at `0x0200805C` equals the card;
  - a type-6 card's unpacked data at `0x02023898` equals ours;
  - the calibration checksum and identifier hold.

```
cc -O2 -shared -fPIC -o build/libgbatrace.so gbatrace.c -Imgba/include -Ibuild/include -Lbuild -lmgba -Wl,-rpath,$PWD/build
GBAHOST_LIB=build/libgbahost.so tools/gba-observe/observe.py ROM SAVE --trace-lib build/libgbatrace.so --out report.json
tools/apply-evidence.py report.json --atlas ereader-plus-jp
```

The run takes about two seconds. **A note for anyone capturing frames:** mGBA's pixel buffer leaves
the alpha byte at 0. Set it to `FF` before writing a PNG, or every sprite looks white. This made our own
first Picross stills look broken.
