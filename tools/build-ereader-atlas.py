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
        if o in NES_STREAMS:
            add("1", o, c, f"lz_{o:06X}", "lz77", "apps",
                f"A GBA BIOS LZ77 (type `0x10`) stream, {c} bytes packed, {u} bytes unpacked: part of the NES emulator module at `0x54FA24`, {NES_STREAMS[o]}. Not graphics.")
            continue
        add("1", o, c, f"lz_{o:06X}", "lz77", "graphics",
            f"A GBA BIOS LZ77 (type `0x10`) stream, {c} bytes packed, {u} bytes unpacked ({kib(u)}).{tile_note(u)}")
    for t in doc["lz77_tables"]:
        add("1", t["off"], 4 * len(t["targets"]), f"tbl_lz_{t['off']:06X}", "pointer table", "graphics",
            f"A run of {len(t['targets'])} consecutive 32-bit ROM pointers, each naming one of the LZ77 streams above.")
    mb = doc["multiboot"]
    add("1", mb["off"], 0xC0, "rom_multiboot_header", "multiboot", "apps",
        "The start-up block of a Pokemon Picross program linked into this cartridge: a GBA header (title `%s`, game code `%s`, header checksum correct), its crt0 and, from `0x4E7AC`, its interrupt dispatcher. Not a multiboot image: its crt0 calls Picross's own main at `0x0803FEC1`, and the e-Reader's code follows straight after at `0x4E8E4`." % (mb["title"], mb["code"]))
    for name, lo, hi, grp, d in EXTRA:
        bank = {"rom_picross_records": "1", "rom_debug_strings": "3", "rom_rules_glossary": "4"}.get(name, "2")
        add(bank, lo, hi - lo, name, "region", grp, d)
    out = [r for r in out]
    return out


NES_STREAMS = {
    0x54FA60: "module offset `+0x3C`, Thumb frame code unpacked to IWRAM `0x03004100` (the PPU and APU side)",
    0x550C88: "module offset `+0x1254`, data unpacked to VRAM `0x0600E000`",
    0x551464: "module offset `+0x1A30`, code unpacked to IWRAM `0x03002E9C`",
    0x5517FC: "module offset `+0x1DC8`, the ARM 6502 core and its tables, unpacked to IWRAM `0x03000000`",
    0x552BD8: "module offset `+0x31A0`, the loader the stub unpacks first",
    0x5533F4: "module offset `+0x39BC`, data unpacked to VRAM `0x06007400`",
}

EXTRA = [
    ("rom_picross_text", 0x33E8E8, 0x33FCCC, "text",
     "The hidden Pokemon Picross program's tutorial script, Shift-JIS; referenced by about 40 functions at `0x4BD24-0x4E254`. The rest of `0x330000-0x33E8E7` is not text."),
    ("rom_picross_records", 0x33FCCC, 0x33FCCC + 256 * 4, "dotcode",
     "256 pointers, each to the next 12-byte record from `0x340280`; read by Pokemon Picross code at `0x42FF4-0x4B96C`. Not an opcode dispatch table."),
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
    return RUNTIME + SLICE2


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


def rom(bank, off, ln, sym, sect, group, desc):
    return ["ROM", bank, a8(ROM + off), str(ln), sym, "entry", sect, group, "", desc, ""]


SLICE2 = [
    r("EWRAM", "-", 0x02024104, 5, "ewram_attack_rolls", "cards", "dotcode",
      "Five rolls of 1-100, drawn by `0x08037350` each time an attack is used; an attack card's records name them as roll 1-5."),
    r("EWRAM", "-", 0x0200805C, 0xB60, "ewram_scan_raw", "scan", "dotcode",
      "Where the scanner overlay leaves one demodulated strip: 2,912 bytes, byte-identical to the strip's `.raw` form (28 blocks of 104 bytes, before error correction)."),
    r("EWRAM", "-", 0x020279EF, 0x81C, "ewram_card_data", "scan", "dotcode",
      "The corrected card data after the Reed-Solomon overlay: the card's 12-byte header, title and payload, 2,076 bytes for one long strip. The launcher reads the payload length and the `vpk` magic from here."),
    r("EWRAM", "1", 0x02000F60, 10, "ewram_picross_args", "picross", "apps",
      "Pokemon Picross's start arguments, written by its main at `0x0803FCFC`: `+2` mode, `+4` tutorial flag, `+6` a number shown in its digits, `+8` a pointer to its puzzle data."),
    r("IWRAM", "1", 0x03000000, 0x6580, "iwram_overlay_a", "overlay", "code",
      "Overlay A, the menu overlay, copied from ROM `0x6B6774`: the Z80 interpreter and the `vpk0` decompressor. Loaded by `0x08009AD4` and `0x08009B10`."),
    r("IWRAM", "1", 0x03000000, 0x669C, "iwram_overlay_b", "overlay", "code",
      "Overlay B, the scanner, copied from ROM `0x6BCCF4` by `0x08009A9C` when Read a Card is chosen: camera set-up, scanline DMA, dot reading and demodulation."),
    r("IWRAM", "1", 0x03000000, 0x41C0, "iwram_overlay_c", "overlay", "code",
      "Overlay C, the error corrector, copied from ROM `0x6C3390` by `0x08009A64` after a strip is read: GF(2^8) tables, Reed-Solomon decode, deinterleave."),
    r("IWRAM", "3", 0x030001A0, 0x10C, "iw_z80_step", "z80", "code",
      "Z80 interpreter step, called once a frame from `0x08018DD0`: fetches an opcode at the Z80 PC, dispatches through the table at `0x03003A04`, unrolled four times, until a frame-wait count is set."),
    r("IWRAM", "3", 0x030002AC, 0x30, "iw_z80_op_out", "z80", "code",
      "Handler for opcode `0xD3` (`OUT (n),A`): stores the immediate as the frames to wait."),
    r("IWRAM", "3", 0x030002DC, 0x1C, "iw_z80_op_halt", "z80", "code",
      "Handler for opcode `0x76` (`HALT`): stores register A as the frames to wait, which ends the step."),
    r("IWRAM", "3", 0x03003A04, 0x400, "iw_z80_optable", "z80", "code",
      "The Z80 opcode table: 256 handler addresses (ROM `0x6BA178`). 24 opcodes share one 'not implemented' handler: the CB, DD, ED and FD prefixes, EX AF,AF', EXX, DAA, DI, EI, IN, the parity-flag jumps, calls and returns, CALL P, CALL M and six RSTs. RST 0 and RST 8 go to system calls in ROM."),
    r("IWRAM", "3", 0x03004980, 2, "iw_vpk_unpack", "vpk", "code",
      "The `vpk0` decompressor's entry, reached through the veneer at `0x0800537C`."),
    r("IWRAM", "4", 0x030002F4, 4, "iw_scan_reset_site", "scan", "code",
      "Reads and writes the e-Reader reset register `0x0DFA0000` when the camera is powered up."),
    r("IWRAM", "4", 0x03000508, 4, "iw_scan_dma_site", "scan", "code",
      "Starts the scanline DMA from `0x0DFC0000` (20 halfwords a line)."),
    r("IWRAM", "4", 0x03000620, 0x28, "iw_scan_lineflag_site", "scan", "code",
      "Polls and clears the scanline flag, bit 1 of `0x0E00FFB1`."),
    r("IWRAM", "4", 0x03001F1C, 0x20, "iw_scan_brightness_site", "scan", "code",
      "Reads the darkest-pixel value `0x0DFC0088` and the 48 per-block maxima `0x0DFC0028-0x0DFC0087`."),
    r("IWRAM", "4", 0x030022D8, 0x60, "iw_scan_threshold_site", "scan", "code",
      "Writes the 48 block thresholds `0x0E00FF80-0x0E00FFAF` and the LED duration `0x0E00FFB2-B3`. The thresholds are recomputed from the live maxima, not copied from the calibration block."),
    r("IWRAM", "4", 0x03002C30, 0x380, "iw_scan_camera_serial", "scan", "code",
      "Bit-banged serial to the camera through `0x0E00FFB0` bits 0-2."),
    r("IWRAM", "4", 0x0300418C, 2, "iw_scan_block", "scan", "code",
      "Per-block reader: called once for each of the 28 blocks; calls `0x030042AC`, then hands the block's 5-bit symbol pairs to `0x030054D8`."),
    r("IWRAM", "4", 0x030054D8, 0x30, "iw_scan_demod_block", "scan", "code",
      "Demodulates one block: for 104 bytes, a 10-bit pair of 5-bit symbols indexes the table at `0x03006228`."),
    r("IWRAM", "4", 0x03006228, 0x400, "iw_scan_demod_table", "scan", "dotcode",
      "The 10-bit to 8-bit demodulation table (ROM `0x6C2F1C`): index `mod[hi] << 5 | mod[lo]` gives the byte for every one of the 256 codes; 735 of 1,024 entries are non-zero, so it also maps codes that are not valid."),
    r("IWRAM", "4", 0x03006668, 0x30, "iw_scan_gf32_table", "scan", "dotcode",
      "Two 24-byte GF(32) multiply tables (ROM `0x6C335C`) for the block address bars."),
    r("IWRAM", "5", 0x03000000, 2, "iw_rs_entry", "rs", "code",
      "Overlay C's entry, reached through the veneer at `0x080544C8`."),
    r("IWRAM", "5", 0x03000250, 0x81C, "iw_rs_out", "rs", "dotcode",
      "Corrected card data, before it is copied to `0x020279EF`."),
    r("IWRAM", "5", 0x03000A6C, 0x100, "iw_gf_exp", "rs", "dotcode",
      "GF(2^8) antilog table, built at run time by `0x03002E40` from polynomial `0x187`."),
    r("IWRAM", "5", 0x03000B6C, 0x100, "iw_gf_log", "rs", "dotcode",
      "GF(2^8) log table, built by a 256 x 256 search over the antilog table; entry 0 is `0xFF`."),
    r("IWRAM", "5", 0x03001A6C, 0x448, "iw_rs_decode_strip", "rs", "code",
      "Decodes a strip: builds the tables, decodes the 24-byte block header and the 45 codewords, deinterleaves."),
    r("IWRAM", "5", 0x03001EB4, 2, "iw_rs_helper", "rs", "code",
      "A helper the decoder calls 2,822 times for one strip, its second argument 4 on the first call."),
    r("IWRAM", "5", 0x03002AA8, 2, "iw_rs_deinterleave", "rs", "code",
      "Fetches one byte of a codeword from the interleaved stream; called 2,817 times for one strip."),
    r("IWRAM", "5", 0x03002E40, 0xBC, "iw_gf_init", "rs", "code",
      "Builds the GF(2^m) antilog and log tables; m = 8 here, its polynomial taken from the table at `0x0300414C`."),
    r("IWRAM", "5", 0x03002EFC, 0x80, "iw_rs_root_table", "rs", "code",
      "Fills a table of root exponents `(0x78 + i) * j`: the code's first consecutive root is alpha^120."),
    r("IWRAM", "5", 0x03002F7C, 2, "iw_rs_codeword", "rs", "code",
      "Decodes one codeword (48 data and 16 parity bytes); called 45 times for one long strip."),
    r("IWRAM", "5", 0x0300375C, 0x58, "iw_gf_mul_exp", "rs", "code",
      "Multiplies an exponent by a count modulo 255, with `0xFF` standing for zero."),
    r("IWRAM", "5", 0x030037B4, 2, "iw_rs_syndrome", "rs", "code",
      "Evaluates one codeword's syndromes; called once per codeword."),
    r("IWRAM", "5", 0x0300414C, 0x28, "iw_gf_polys", "rs", "dotcode",
      "Primitive polynomials for GF(2^1) to GF(2^10), top bit dropped (ROM `0x6C74DC`); entry 8 is `0x87`, the code's `0x187`."),
    r("IWRAM", "6", 0x030000A8, 0x20, "iw_nes_vectors", "nes", "code",
      "Eight handler addresses in front of the 6502 opcode table, written when an NES card runs."),
    r("IWRAM", "6", 0x030000C8, 0x400, "iw_nes_optable", "nes", "code",
      "The 6502 opcode table of the NES emulator: 256 handler addresses. Every undocumented opcode, and NOP, CLD and SED, share one handler: the emulator has no decimal mode. Handlers are threaded ARM: a cycle count in the top byte of `r4`, the next opcode dispatched while it stays negative."),
    ["CARTIO", "-", "$0DF80000", "2", "ER_UNUSED", "entry", "scanner", "hardware", "", "e-Reader register of no known use (GBATEK). Not touched in our scan.", ""],
    ["CARTIO", "-", "$0DFA0000", "2", "ER_RESET", "entry", "scanner", "hardware", "", "e-Reader reset register; read and written at camera power-up from `0x030002F4`.", ""],
    ["CARTIO", "-", "$0DFC0000", "40", "ER_SCANLINE", "entry", "scanner", "hardware", "", "One scanline, 320 pixels at 1 bit each; read by DMA started at `0x03000508`.", ""],
    ["CARTIO", "-", "$0DFC0028", "96", "ER_BLOCK_MAX", "entry", "scanner", "hardware", "", "Brightest pixel of each of the 48 8x6 blocks; read at `0x03001F38`.", ""],
    ["CARTIO", "-", "$0DFC0088", "1", "ER_DARKEST", "entry", "scanner", "hardware", "", "Darkest pixel of the image; read at `0x03001F1C`.", ""],
    ["CARTIO", "-", "$0E00FF80", "48", "ER_THRESHOLDS", "entry", "scanner", "hardware", "", "Per-block black/white thresholds; written at `0x030022D8`.", ""],
    ["CARTIO", "-", "$0E00FFB0", "1", "ER_CTRL0", "entry", "scanner", "hardware", "", "Control 0: camera serial lines, LED and cartridge-interrupt enable, start scan, clock, camera power.", ""],
    ["CARTIO", "-", "$0E00FFB1", "1", "ER_CTRL1", "entry", "scanner", "hardware", "", "Control 1: bit 1 is the scanline-ready flag, cleared by writing 0.", ""],
    ["CARTIO", "-", "$0E00FFB2", "2", "ER_LED", "entry", "scanner", "hardware", "", "LED on-time. Written with the calibration block's value at `+0x48`.", ""],
    r("SAVE", "1", 0xD000, 0x12, "save_cal_magic", "calibration", "save", "The calibration block's identifier string."),
    r("SAVE", "1", 0xD014, 2, "save_cal_checksum", "calibration", "save",
      "Block checksum: NOT(x + x/0x10000) over every other halfword of the 4 KiB sector (GBATEK's rule); it holds for both copies."),
    r("SAVE", "1", 0xD016, 0x30, "save_cal_boundaries", "calibration", "save", "48 per-block brightness boundaries."),
    r("SAVE", "1", 0xD046, 1, "save_cal_vscroll", "calibration", "save", "Camera vertical start."),
    r("SAVE", "1", 0xD047, 1, "save_cal_brightness", "calibration", "save", "Camera brightness and contrast."),
    r("SAVE", "1", 0xD048, 2, "save_cal_led", "calibration", "save", "LED on-time; the scanner overlay writes exactly this value to `0x0E00FFB2`."),
    r("SAVE", "1", 0xD04C, 2, "save_cal_adjust", "calibration", "save", "Signed adjustment for the block boundaries."),
    r("SAVE", "1", 0xD052, 1, "save_cal_camera", "calibration", "save", "Camera type; 1 in this save."),
    rom("5", 0x03FCFC, 0x4E6A8 - 0x3FCFC, "rom_picross_code", "picross", "apps",
        "The hidden Pokemon Picross program: its main at `0x3FCFC` and code up to its start-up block at `0x4E6A8`. No e-Reader code calls into it; a card can."),
    rom("5", 0x54FA24, 0x20, "rom_nes_module", "nes", "apps",
        "The NES emulator's loader: position-independent ARM that unpacks the emulator with the BIOS LZ77 call into IWRAM and runs it. Entered from `0x0802810C`."),
    rom("5", 0x6B6774, 0x6580, "rom_overlay_a", "overlay", "code", "Overlay A's image, loaded to `0x03000000`."),
    rom("5", 0x6BCCF4, 0x669C, "rom_overlay_b", "overlay", "code", "Overlay B's image (the scanner), loaded to `0x03000000`."),
    rom("5", 0x6C3390, 0x41C0, "rom_overlay_c", "overlay", "code", "Overlay C's image (error correction), loaded to `0x03000000`."),
    r("EWRAM", "-", 0x02023898, 0x810, "ewram_attack_data", "cards", "dotcode",
      "Where a type 6/7 card's data is unpacked (HAL LZ, `0x0802D198`): selector at `+0`, mode `+1`, ROM palette index `+2`, a count `+3`, Shift-JIS text from `+9`, a 16-colour palette at `+0xDA`, 125 4bpp tiles from `+0xFA`. From `+0x810` on the same block is the screen's own workspace."),
    rom("6", 0x009A64, 0x38, "fn_load_overlay_c", "overlay", "code", "Copies overlay C to IWRAM with interrupts held off, then the decoder is entered."),
    rom("6", 0x009A9C, 0x38, "fn_load_overlay_b", "overlay", "code", "Copies overlay B (the scanner) to IWRAM."),
    rom("6", 0x009AD4, 0x3C, "fn_load_overlay_a", "overlay", "code", "Copies overlay A to IWRAM."),
    rom("6", 0x009B10, 0x40, "fn_load_overlay_a_reset", "overlay", "code", "Copies overlay A and re-initialises after a scan."),
    rom("6", 0x00537C, 0x10, "fn_vpk_unpack_veneer", "vpk", "code", "Calls the IWRAM decompressor at `0x03004980`."),
    rom("6", 0x018998, 0x40, "fn_saved_app_route", "apps", "code",
        "Routes a saved app: bit 3 of the record's type byte (`+0x28`) set means NES, launched at `+0x34` by `0x080280CC`; otherwise the GBA/Z80 dispatcher `0x080186A8`. The saved `0x0602` has the bit clear."),
    rom("6", 0x017AD0, 0x34, "fn_play_system_sound", "api", "code",
        "Plays system sound n (the API's `RST 8 05h`, HL = n). Numbers 1-6 and 10-20 make sound; 13 is a tune."),
    rom("6", 0x017D20, 0x70, "fn_is_gba_payload", "apps", "code",
        "Decides whether a card's payload is a GBA program: the header's length field must equal the payload length plus 2, plus 4 more when four zero bytes follow it."),
    rom("6", 0x01E434, 0x70, "fn_sprite_lookup", "api", "code",
        "Finds a system sprite: ID below `0x1000` indexes `0x34A600` (12-byte records), `0x1000`-`0x1FFF` the directory at `0x44484C`; an empty slot returns 0."),
    rom("6", 0x01E88C, 0x130, "fn_load_system_bg", "api", "code",
        "Loads system background A onto BG layer E (the API's `RST 0 10h`): scene table `0x3B2BFC`, then tiles, map and palette."),
    rom("6", 0x01F9B4, 0x90, "fn_create_system_sprite", "api", "code",
        "`RST 0 30h`: creates a sprite from system ID DE with palette slot A (60 slots); the handle comes back in HL."),
    rom("6", 0x018DD0, 4, "site_z80_frame", "z80", "code", "Calls the Z80 interpreter step once per frame."),
    rom("6", 0x018EE8, 0x5C, "fn_unpack_gba", "apps", "code",
        "Unpacks a GBA payload to `0x02000000`: length bit 15 set means a stored copy; otherwise it checks for `vpk` and decompresses."),
    rom("6", 0x018FC0, 2, "fn_unpack_other", "apps", "code", "The same unpacking for Z80 and NES payloads."),
    rom("6", 0x022CB8, 0x24, "fn_api_rst8", "api", "code", "Dispatches `RST 8`: reads the byte after it at the Z80 PC and calls `0x084DF75C[n]`."),
    rom("6", 0x022CE0, 0x24, "fn_api_rst0", "api", "code", "Dispatches `RST 0`: reads the byte after it and calls `0x084DF37C[n]`."),
    rom("6", 0x02D198, 0x234, "fn_hal_unpack", "cards", "code",
        "HAL Laboratory's LZ unpacker: command byte, top 3 bits the command (copy, byte fill, word fill, counting fill, copy from output, bit-reversed copy, backwards copy), low 5 bits the length; 7 is the long form; `0xFF` ends. Used for type 6/7 card data and as `0x08018EE8`'s fallback."),
    rom("6", 0x0280CC, 0x58, "fn_launch_nes", "nes", "code", "Unpacks an NES payload to `0x02000000`, moves the stack and enters the NES module at `0x0854FA24`."),
    rom("6", 0x035498, 0x94, "fn_attack_text", "cards", "code",
        "Draws a type 6/7 card's text from its data `+9`: 2-byte Shift-JIS, 17 to a line, `0x0A` new line, 12-pixel font, until a 0 byte."),
    rom("6", 0x036BE0, 0xCC, "fn_attack_record", "cards", "code",
        "Runs one attack-card effect record: a condition (roll number, low, high) and an outcome (roll number, 24 cumulative weights). If the roll is in range it plays a TechAnim; the outcome index k picks the damage animation (k x 10)."),
    rom("6", 0x037350, 0x12C, "fn_attack_resolve", "cards", "code",
        "\"Use this attack\" on the playmat: draws five rolls 1-100 into EWRAM `0x02024104`, then runs the card's records at `+0x77A`, `+0x7A3`, `+0x7BF`, `+0x7E8` and the special-state weights at `+0x797`/`+0x7DC` (SpStateAnim)."),
    rom("6", 0x0377B4, 0x1F0, "fn_techanim_ctor", "cards", "code",
        "TechAnim's constructor (vtable `0x086B6584`): its index picks a ROM animation script pair and palette."),
    rom("6", 0x037A2C, 2, "fn_spstateanim_ctor", "cards", "code", "SpStateAnim's constructor (vtable `0x086B6574`): the special-state animations."),
    rom("6", 0x037CEC, 2, "fn_techdropanim_ctor", "cards", "code", "TechDropAnim's constructor (vtable `0x086B6564`)."),
    rom("6", 0x037E5C, 2, "fn_damageanim_ctor", "cards", "code", "DamageAnim's constructor (vtable `0x086B6554`): the damage-number bursts."),
    rom("6", 0x0399E4, 0x1C, "fn_jump_app_twin", "apps", "code",
        "Same body as `0x08039A00`: points `0x030075FC` at `0x08039901` and jumps to `0x02000000`."),
    rom("6", 0x039A00, 0x1C, "fn_jump_app", "apps", "code",
        "Starts an unpacked GBA program: stores `0x08039901` at IWRAM `0x030075FC`, then `bx` to `0x02000000` through the veneer `0x080544B0`. Called from `0x08018358`. (`0x080399E0` before it is a bare `bx lr`.)"),
    rom("6", 0x03FCFC, 0x1C4, "fn_picross_main", "picross", "apps", "Pokemon Picross's main: takes mode, tutorial flag, a number and a puzzle-data pointer."),
    rom("6", 0x03FEC0, 0x1C, "fn_picross_agbmain", "picross", "apps", "The stub's entry into Picross: calls main with `(1, 0, 0x2FD, 0x086AC5A8)`."),
    rom("6", 0x34A600, 214 * 12, "tbl_system_sprites", "api", "graphics",
        "System sprite table for `CreateSystemSprite` IDs 0-213: 12-byte records (offset from this table, width and height in tiles, frame count, width and height in pixels); 58 in use, all Pokemon with 3-4 walk frames. The art follows: raw 4bpp tiles per frame, then 15 palette colours."),
    rom("6", 0x3B2BFC, 102 * 8, "tbl_scenes", "api", "graphics",
        "System backgrounds 0-101 for `LoadSystemBackground`: tileset, map and palette numbers into the directories at `0x3B2F2C`, `0x407D24` and `0x407054`."),
    rom("6", 0x44484C, 321 * 8, "tbl_extra_sprites", "api", "graphics",
        "Second sprite directory, IDs `0x1000`-`0x1140`: effects, clouds, faces, and mini-game words (START, GO!, GAME OVER, ...). 8-byte records: offset from `0x34A600`, width, height, frames."),
    rom("6", 0x4DF37C, 0x3E0, "tbl_api_rst0", "api", "code",
        "The Z80 API: handler addresses for `RST 0` followed by a function byte (backgrounds, sprites, palettes, waits). Functions `F8h`-`FFh` read past its end into the `RST 8` table, so they alias `RST 8 00h-07h`."),
    rom("6", 0x4DF75C, 57 * 4, "tbl_api_rst8", "api", "code",
        "The Z80 API's `RST 8` table: 57 handlers (exit, sound, timers, joypad)."),
    rom("6", 0x655FF0, 0x18, "rom_builtin_z80_table", "z80", "apps", "Six pointers to built-in Z80 programs, two of them empty, chosen by the launcher at `0x08018124`."),
    rom("6", 0x657321, 0x50, "rom_builtin_z80_stored", "z80", "apps", "A built-in Z80 program stored uncompressed: its length word has bit 15 set."),
    rom("6", 0x6BA178, 0x400, "rom_z80_optable", "z80", "code", "The Z80 opcode table inside overlay A's image."),
    rom("6", 0x6C2F1C, 0x400, "rom_demod_table", "scan", "dotcode", "The 10-bit to 8-bit demodulation table inside overlay B's image."),
    rom("6", 0x6C335C, 0x30, "rom_gf32_tables", "scan", "dotcode", "Address-bar GF(32) multiply tables inside overlay B's image."),
    rom("6", 0x6C74DC, 0x28, "rom_gf_polys", "rs", "dotcode", "Primitive polynomials for GF(2^1)-GF(2^10) inside overlay C's image."),
]


def main():
    doc = json.load(open(sys.argv[1]))
    rows = rows_rom(doc) + rows_runtime()
    order = {"EWRAM": 0, "IWRAM": 1, "IO": 2, "CARTIO": 3, "ROM": 4, "SAVE": 5}
    rows.sort(key=lambda x: (order[x[0]], x[1], int(x[2][1:], 16), x[4]))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write("\t".join(COLUMNS) + "\n")
        for row in rows:
            fh.write("\t".join(row) + "\n")
    print(len(rows), "rows")


if __name__ == "__main__":
    main()
