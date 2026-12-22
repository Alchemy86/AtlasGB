#!/usr/bin/env python3
"""Write atlases/ereader-plus-jp/data/atlas.tsv from the extractor's output and the curated rows.

    tools/build-ereader-atlas.py ROWS.json

ROWS.json is `tools/extract-ereader.py`'s output. The `verify` column is written empty:
only `tools/apply-evidence.py` fills it.
"""

from __future__ import annotations

import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, "atlases", "ereader-plus-jp", "data", "atlas.tsv")
COLUMNS = ["region", "bank", "addr", "len", "symbol", "role", "sect", "group", "verify", "desc", "related"]
ROM = 0x08000000


def a8(v):
    return "$%08X" % v


def kib(n):
    return f"{n / 1024:g} KiB"


def tile_note(n):
    if n % 32:
        return ""
    t = n // 32
    return f" As 4bpp tiles that is {t} tiles; whether it is tiles or a map is shown by its referencing table."


def rows_rom(doc):
    out = []

    def add(bank, addr, ln, sym, sect, group, desc, role="entry", related=""):
        out.append(["ROM", bank, a8(ROM + addr), str(ln), sym, role, sect, group, "", desc, related])

    add("1", 0, 0xC0, "rom_header", "header", "rom-layout",
        "Cartridge header: title `%s`, game code `%s`, maker `%s`, entry is a branch at offset 0." % (doc["title"], doc["code"], doc["maker"]))
    blocks = doc["thumb"]
    runs = []
    for b in blocks:
        end = min(b["off"] + 0x10000, doc["data_end"])
        if b["off"] >= doc["data_end"]:
            kind = "blank"
        elif b["bl"] >= 100:
            kind = "code"
        else:
            kind = "data"
        if runs and runs[-1][0] == kind:
            runs[-1][2] = end if kind != "blank" else b["off"] + 0x10000
        else:
            runs.append([kind, b["off"], end if kind != "blank" else b["off"] + 0x10000])
    runs[0][1] = 0xC0
    n = {"code": 0, "data": 0}
    for kind, lo, hi in runs:
        if kind == "blank":
            continue
        n[kind] += 1
        sym = f"rom_{kind}_{lo:06X}"
        if kind == "code":
            d = ("A span of 64 KiB blocks each holding at least 100 Thumb `BL` pairs: code, almost all Thumb. "
                 "Classified by instruction-pair density, not by disassembly.")
        else:
            d = ("A span of 64 KiB blocks with fewer than 100 Thumb `BL` pairs: tables, text, compressed blobs and "
                 "embedded images. Classified by instruction-pair density, not by disassembly.")
        add("0", lo, hi - lo, sym, "area", "rom-layout", d)
    tail = doc["data_end"]
    out.append(["ROM", "0", a8(ROM + tail), str((1 << 23) - tail), "free:ROM:" + a8(ROM + tail), "free", "(blank)", "rom-layout", "",
                "The image is all `FF` from here to the end of the 8 MiB part.", ""])
    for v in doc["vpk0"]:
        ln = v["csize"] if v["csize"] else 10
        note = "" if v["csize"] else " Its leading size field is zero, so this row covers only the 10-byte header."
        add("1", v["off"], ln, f"vpk0_{v['off']:06X}", "vpk0", "apps",
            "A `vpk0` stream (Nintendo's LZ-plus-Huffman packer) that decompresses to %d bytes.%s" % (v["usize"], note))
    for z in doc["lz77"]:
        o, u, c = z["off"], z["usize"], z["csize"]
        add("1", o, c, f"lz_{o:06X}", "lz77", "graphics",
            f"A GBA BIOS LZ77 (type `0x10`) stream, {c} bytes packed, {u} bytes unpacked ({kib(u)}).{tile_note(u)}")
    for t in doc["lz77_tables"]:
        add("1", t["off"], 4 * len(t["targets"]), f"tbl_lz_{t['off']:06X}", "pointer table", "graphics",
            f"A run of {len(t['targets'])} consecutive 32-bit ROM pointers, each naming one of the LZ77 streams above.")
    mb = doc["multiboot"]
    add("1", mb["off"], 0xC0, "rom_multiboot_header", "multiboot", "apps",
        "A complete GBA header for a multiboot image: title `%s`, game code `%s`, header checksum correct, entry a branch. Nothing in the ROM points at it with a 32-bit pointer." % (mb["title"], mb["code"]))
    for name, lo, hi, grp, d in EXTRA:
        bank = {"rom_picross_records": "1", "rom_debug_strings": "3", "rom_rules_glossary": "4"}.get(name, "2")
        add(bank, lo, hi - lo, name, "region", grp, d)
    out = [r for r in out]
    return out


EXTRA = [
    ("rom_picross_text", 0x33E8E8, 0x33FCCC, "text",
     "Shift-JIS runs of a puzzle tutorial (about 80 runs in `0x330000-0x33FFFF`); the end is the next table at `0x33FCCC`."),
    ("rom_picross_records", 0x33FCCC, 0x33FCCC + 256 * 12, "dotcode",
     "A 256-entry table of 12-byte records (not an opcode dispatch table)."),
    ("rom_rtti_names", 0x5BBCC, 0x5CA7D, "code",
     "C++ run-time type information names left in the shipped image: 23 distinct class names, including the two link-window classes."),
    ("rom_debug_strings", 0x5C5E8, 0x5C5E8 + 20, "code",
     "Two developer test strings sitting just before the class names."),
    ("rom_ui_strings_scan", 0x4DC5E4, 0x4DC7DD, "text",
     "Menu, scan prompt, failure, retry and region-mismatch messages."),
    ("rom_rules_glossary", 0x4CC348, 0x4E0000, "text",
     "About 350 Shift-JIS runs of a card-game rules glossary."),
]


def rows_runtime():
    return RUNTIME


def r(region, bank, addr, ln, sym, sect, group, desc, role="entry", related=""):
    return [region, bank, a8(addr), str(ln), sym, role, sect, group, "", desc, related]


RUNTIME = [
    r("IO", "-", 0x04000000, 2, "REG_DISPCNT", "hardware", "hardware", "Display control. Observed `0x0080` (forced blank) at boot, `0x0100` while loading, `0x1940` on the title and menu, `0x1F40` in the saved app."),
    r("IO", "-", 0x04000004, 2, "REG_DISPSTAT", "hardware", "hardware", "Display status. Observed `0x0009` on the menu: vblank interrupt enabled."),
    r("IO", "-", 0x04000008, 2, "REG_BG0CNT", "hardware", "hardware", "BG0 control. Menu `0x1701`; saved app `0x0600`."),
    r("IO", "-", 0x0400000A, 2, "REG_BG1CNT", "hardware", "hardware", "BG1 control. Menu `0x0000`; saved app `0x0E05`."),
    r("IO", "-", 0x0400000C, 2, "REG_BG2CNT", "hardware", "hardware", "BG2 control. Menu `0x0000`; saved app `0x160A`."),
    r("IO", "-", 0x0400000E, 2, "REG_BG3CNT", "hardware", "hardware", "BG3 control. Menu `0x1F0C`; saved app `0x1E0F`."),
    r("IO", "-", 0x04000050, 2, "REG_BLDCNT", "hardware", "hardware", "Blend control. Observed `0x00FF` on the menu."),
    r("IO", "-", 0x04000084, 2, "REG_SOUNDCNT_X", "hardware", "hardware", "Sound master enable. Observed `0x008B` on the menu."),
    r("IO", "-", 0x04000100, 2, "REG_TM0CNT_L", "hardware", "hardware", "Timer 0 counter. Observed running on the menu."),
    r("IO", "-", 0x040000D4, 4, "REG_DMA3SAD", "hardware", "hardware", "DMA 3 source."),
    r("IO", "-", 0x04000128, 2, "REG_SIOCNT", "hardware", "hardware", "Serial control. Observed `0x0000` on the menu and in the saved app while it waits."),
    r("IO", "-", 0x04000130, 2, "REG_KEYINPUT", "hardware", "hardware", "Key state, active low."),
    r("IO", "-", 0x04000134, 2, "REG_RCNT", "hardware", "hardware", "Serial mode. Observed `0x8000` on the menu and `0xC000` once the saved app runs (the link path)."),
    r("IO", "-", 0x04000200, 2, "REG_IE", "hardware", "hardware", "Interrupt enable. Observed `0x0001` (vblank) on the menu and `0x0081` (vblank and serial) in the saved app."),
    r("IO", "-", 0x04000204, 2, "REG_WAITCNT", "hardware", "hardware", "Wait states. Observed `0x4003` on the menu."),
    r("IO", "-", 0x04000208, 2, "REG_IME", "hardware", "hardware", "Interrupt master enable. Observed `0x0001`."),
    r("IWRAM", "-", 0x0300438A, 386, "iwram_irq_code", "iwram code", "code",
      "Interrupt-handler code in work RAM: these bytes are identical to the ROM bytes at offset `0x102` for 386 bytes; the interrupt vector points just inside it."),
    r("IWRAM", "-", 0x03006200, 896, "iwram_code_3dca8", "iwram code", "code",
      "896 bytes in work RAM identical to the ROM bytes at offset `0x3DCA8`: code copied into IWRAM at start-up."),
    r("IWRAM", "-", 0x03007FFC, 4, "iwram_irq_vector", "bios", "hardware",
      "The BIOS interrupt-vector word. Observed `0x0300438C` on the menu, a Thumb-free ARM entry inside `iwram_irq_code`."),
    r("EWRAM", "-", 0x02000000, 0x706C, "ewram_app_slot", "apps", "apps",
      "Where a saved app is unpacked and run. After Game Start the first words are an ARM `ldr r1,[pc]` then `bx r1` stub; before it the same bytes are the menu's own data. Length is the unpacked size of the saved app (static, from the save)."),
    r("SAVE", "-", 0xD000, 0x1000, "save_system_a", "save", "save", "First copy of the system block: magic `Card-E Reader 2001` then about 70 bytes of settings."),
    r("SAVE", "-", 0xE000, 0x1000, "save_system_b", "save", "save", "Second copy of the system block; byte-identical to the first in this image."),
    r("SAVE", "-", 0x10000, 0x24E0, "save_app_slot", "save", "save", "One saved app record: CRC, title, type word, size, then a `vpk0` stream. The CRC checks out. The title is shown on the menu at run time."),
    r("SAVE", "-", 0x124E0, 1226, "save_app_slot_tail", "save", "save", "Non-`FF` bytes after the end of the saved app: remains of an earlier, larger app in a sector the new write did not erase."),
]


def main():
    doc = json.load(open(sys.argv[1]))
    rows = rows_rom(doc) + rows_runtime()
    order = {"EWRAM": 0, "IWRAM": 1, "IO": 2, "ROM": 3, "SAVE": 4}
    rows.sort(key=lambda x: (order[x[0]], x[1], int(x[2][1:], 16), x[4]))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write("\t".join(COLUMNS) + "\n")
        for row in rows:
            fh.write("\t".join(row) + "\n")
    print(len(rows), "rows")


if __name__ == "__main__":
    main()
