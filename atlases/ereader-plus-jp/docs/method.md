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
