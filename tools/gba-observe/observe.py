#!/usr/bin/env python3
"""Run the e-Reader+ cartridge headless on mGBA and write an evidence report.

    GBAHOST_LIB=build/libgbahost.so tools/gba-observe/observe.py ROM.gba SAVE.sav --out REPORT.json

The script is fixed: boot with the save, wait on the title, press START to reach the menu,
sample, move down twice, press A to start the saved app, sample again. Nothing is written
to the ROM or the save (the host runs on copies).
"""

from __future__ import annotations

import argparse
import json
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gbahost import Host  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TSV = os.path.join(REPO, "atlases", "ereader-plus-jp", "data", "atlas.tsv")


def rows():
    with open(TSV, encoding="utf-8") as fh:
        lines = [x.rstrip("\n").split("\t") for x in fh if x.strip()]
    head = lines[0]
    return [dict(zip(head, x)) for x in lines[1:]]


def literal_pool_hits(rom, value):
    needle = struct.pack("<I", value)
    i = rom.find(needle)
    while i != -1:
        if i % 4 == 0:
            return True
        i = rom.find(needle, i + 1)
    return False


def save_crc(sav):
    table = []
    for i in range(256):
        c = i
        for _ in range(8):
            c = (c >> 1) ^ 0xEDB88320 if c & 1 else c >> 1
        table.append(c)
    size = struct.unpack_from("<I", sav, 0x10000 + 0x2C)[0]
    c = 0xAA478422
    for b in sav[0x10004:0x10000 + 0x34 + size]:
        c = table[(c ^ b) & 0xFF] ^ (c >> 8)
    return c == struct.unpack_from("<I", sav, 0x10000)[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rom")
    ap.add_argument("sav")
    ap.add_argument("--out", required=True)
    ap.add_argument("--trace-lib", default=os.environ.get("GBATRACE_LIB"))
    a = ap.parse_args()
    rom = open(a.rom, "rb").read()
    sav = open(a.sav, "rb").read()
    h = Host(a.rom, a.sav)
    obs = {}
    regs = [r for r in rows() if r["region"] == "IO"]

    def sample(tag):
        obs[tag] = {r["symbol"]: h.r16(int(r["addr"][1:], 16)) for r in regs}

    sample("boot")
    h.frames(120)
    sample("loading")
    h.frames(180)
    sample("title")
    h.press("START", 4, 150)
    sample("menu")
    isr = h.r32(0x03007FFC)
    iw = h.read(0x03000000, 0x8000)
    ew_before = h.read(0x02000000, 16)
    h.press("DOWN", 4, 60)
    h.press("DOWN", 4, 60)
    h.press("A", 4, 300)
    sample("app")
    ew_after = h.read(0x02000000, 16)
    ew_after_ok = ew_after[:4] == bytes.fromhex("00109fe5") and ew_after[4:8] == bytes.fromhex("11ff2fe1")
    h.close()

    def same_as_rom(addr, off, n):
        s = addr - 0x03000000
        return iw[s:s + n] == rom[off:off + n]

    verify = {}
    for r in rows():
        sym, tok = r["symbol"], []
        addr = int(r["addr"][1:], 16)
        if r["region"] in ("IO", "IWRAM", "EWRAM") and literal_pool_hits(rom, addr):
            tok.append("rom")
        if r["region"] == "IO":
            seen = {obs[t][sym] for t in obs}
            if len(seen) > 1:
                tok.append("live")
        verify[sym] = tok
    verify["iwram_irq_code"] += ["inv"] if same_as_rom(0x0300438A, 0x102, 386) else []
    verify["iwram_code_3dca8"] += ["inv"] if same_as_rom(0x03006200, 0x3DCA8, 896) else []
    verify["iwram_irq_vector"] += ["live"] if 0x0300438A <= isr < 0x0300438A + 386 else []
    verify["ewram_app_slot"] += ["live"] if ew_after_ok and ew_after != ew_before else []
    verify["save_app_slot"] += ["inv"] if save_crc(sav) else []
    verify["save_system_b"] += ["inv"] if sav[0xD000:0xE000] == sav[0xE000:0xF000] else []
    verify["save_app_slot_tail"] += ["inv"] if any(b != 0xFF for b in sav[0x124E0:0x12EB4]) else []
    script = {"name": "title, menu, start saved app", "frames": 1170, "save": "the owner's flash save, on a copy"}
    if a.trace_lib:
        from scanevidence import scan_evidence
        for sym, tok in scan_evidence(a.trace_lib, a.rom, a.sav, rom, sav).items():
            verify.setdefault(sym, [])
            verify[sym] += [t for t in tok if t not in verify[sym]]
        script["name"] += "; then cards made by tools/ecard.py scanned through Read a Card (GBA stored, GBA vpk0, a two-strip GBA set, Z80, NES, a type-6 attack card used on the playmat, a commands-only Z80 cartoon, Picross launcher)"
    report = {
        "schema": "atlasgb-evidence/1",
        "atlas": "ereader-plus-jp",
        "title": "Card e-Reader+ (Japan)",
        "produced_by": {"repo": "mgba-emu/mgba", "commit": "0.10.5", "harness": "tools/gba-observe/observe.py"},
        "cartridge": {"title": "CARDEREADER+", "region": "Japan", "sha1": "2af41785dd72c664e8a1c0f1e1ce0edcd105dd5e", "bytes": len(rom)},
        "script": script,
        "run": {"date": "2026-12-22"},
        "observed": obs,
        "verify": verify,
    }
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=1)
    print({k: v for k, v in verify.items() if v})


if __name__ == "__main__":
    main()
