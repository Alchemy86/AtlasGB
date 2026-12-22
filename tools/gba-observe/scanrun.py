"""Scan cards we made ourselves on the e-Reader+ JP under libgbatrace, and collect what ran.

Used by observe.py. Every card here is built by tools/ecard.py from the payloads below,
which are our own few bytes of code; nothing is taken from a card or a cartridge.
"""

from __future__ import annotations

import ctypes as C
import os
import shutil
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import ecard  # noqa: E402
import ecard_cartoon  # noqa: E402

MARKER = 0x4B4F5750
GBA_MARKER = struct.pack("<6I", 0xE59F0008, 0xE59F1008, 0xE5801000, 0xEAFFFFFE, 0x0203F000, MARKER)
Z80_HALT_LOOP = bytes([0x3E, 0x5A, 0x32, 0x00, 0xC0, 0x3E, 0x01, 0x76, 0x18, 0xFB]) + bytes(22)
NES_LOOP = bytes([0xA9, 0x5A, 0x8D, 0x00, 0x03, 0x4C, 0x05, 0x80]) + bytes(24)
PICROSS_LAUNCH = struct.pack("<35I",
    0xE59F1058, 0xE3A00000, 0xE5C10000, 0xE59F1050, 0xE1C100B0, 0xE3E00000, 0xE1C100B2,
    0xE3A00012, 0xE129F000, 0xE59FD03C, 0xE3A0001F, 0xE129F000, 0xE59FD034, 0xE59F1034,
    0xE59F0034, 0xE5810000, 0xE59F0030, 0xE59F1030, 0xE59F2030, 0xE59F3030, 0xE59FC030,
    0xE1A0E00F, 0xE12FFF1C, 0xEAFFFFFE,
    0x0E00FFB0, 0x04000200, 0x03007FA0, 0x03007E00, 0x03007FFC, 0x0804E7AC,
    0x00000001, 0x00000001, 0x000002FD, 0x086AC5A8, 0x0803FCFD)

def attack_data():
    dec = bytearray(0x1100)
    text = "テスト".encode("shift_jis") + b"\0"
    dec[9:9 + len(text)] = text
    pal = [0x0000, 0x7FFF, 0x001F, 0x03E0, 0x7C00, 0x03FF, 0x7C1F, 0x7FE0,
           0x4210, 0x2108, 0x0010, 0x0200, 0x4000, 0x0210, 0x4010, 0x4200]
    dec[0xDA:0xFA] = b"".join(struct.pack("<H", c) for c in pal)
    for t in range(125):
        for y in range(8):
            row = 0
            for x in range(8):
                row |= (((x // 2 + y // 2 + t % 8) % 15) + 1) << (4 * x)
            dec[0xFA + t * 32 + y * 4:0xFA + t * 32 + y * 4 + 4] = struct.pack("<I", row)
    weights = bytes([0, 0, 0, 100] + [0] * 20)
    for off in (0x77A, 0x7A3, 0x7BF, 0x7E8):
        dec[off:off + 4] = bytes([1, 1, 100, 2])
        dec[off + 4:off + 28] = weights
    for off in (0x796, 0x7DB):
        dec[off] = 3
        dec[off + 1:off + 13] = bytes([0, 0, 100] + [0] * 9)
    return bytes(dec)


OVERLAYS = {"A": (0x6B6774, 0x6BCCF4), "B": (0x6BCCF4, 0x6C3390), "C": (0x6C3390, 0x6C7550)}
PHASE = {"menu": 1, "prompt": 2, "A": 11, "B": 12, "C": 13, "other": 10}
FRAME = 280896 // 4


class Run:
    def __init__(self, lib, rom_path, sav_path, rom):
        self.L = C.CDLL(lib)
        for n in ("host_pc", "host_read16", "host_read32", "host_reg"):
            getattr(self.L, n).restype = C.c_uint32
        self.rom = rom
        self.dir = tempfile.mkdtemp(prefix="gbatrace-", dir=os.environ.get("GBAHOST_TMP"))
        shutil.copyfile(rom_path, self.dir + "/g.gba")
        shutil.copyfile(sav_path, self.dir + "/g.sav")
        assert self.L.host_open((self.dir + "/g.gba").encode()) == 0
        self.L.host_hook()
        self.heads = {k: rom[a:a + 32] for k, (a, b) in OVERLAYS.items()}
        self.snap = {}

    def read(self, a, n):
        b = (C.c_uint8 * n)()
        self.L.host_read(a, b, n)
        return bytes(b)

    def overlay(self):
        head = self.read(0x03000000, 32)
        for k, h in self.heads.items():
            if head == h:
                return k
        return "other"

    def steps(self, n, snaps=None):
        left = n
        while left > 0:
            k = self.overlay()
            self.L.host_phase(PHASE[k])
            self.L.host_steps(min(4096, left))
            left -= 4096
            for name, (when, addr, size) in (snaps or {}).items():
                if when == k and not (name in ("ovB", "ovC") and name in self.snap):
                    self.snap[name] = self.read(addr, size)

    def press(self, key, wait, step=False):
        self.L.host_keys(key)
        (self.steps(FRAME * 4) if step else self.L.host_frames(4))
        self.L.host_keys(0)
        (self.steps(FRAME * wait) if step else self.L.host_frames(wait))

    def to_prompt(self):
        self.L.host_phase(1)
        self.L.host_frames(300)
        self.press(8, 150)
        self.press(1, 200, step=True)

    def scan(self, card_path, frames, snaps=None, until=None):
        self.L.host_queue_card(card_path.encode())
        for _ in range(frames):
            self.steps(FRAME, snaps)
            if until and until(self):
                return True
        return False

    def dump(self):
        path = self.dir + "/trace.txt"
        self.L.host_dump(path.encode())
        acc, edges = [], []
        for line in open(path):
            p = line.split()
            if p[0] == "acc":
                acc.append((int(p[1], 16), int(p[2], 16), int(p[3], 16), int(p[4]), int(p[5]), int(p[6]), int(p[8], 16)))
            elif p[0] == "edge":
                edges.append((int(p[1], 16), int(p[2], 16), int(p[3]), int(p[4])))
        return acc, edges

    def close(self):
        self.L.host_close()
        shutil.rmtree(self.dir, ignore_errors=True)


def make_card(path, payload, kind):
    card = ecard.card_bin(payload, kind, "jp+", "")
    raw = ecard.bin_to_raw(card)
    open(path, "wb").write(raw)
    return card, raw


def scan_runs(lib, rom_path, sav_path, rom):
    work = tempfile.mkdtemp(prefix="cards-", dir=os.environ.get("GBAHOST_TMP"))
    out = {}
    try:
        card, raw = make_card(work + "/gba.raw", GBA_MARKER, "gba")
        r = Run(lib, rom_path, sav_path, rom)
        r.to_prompt()
        snaps = {"raw": ("B", 0x0200805C, len(raw)), "gf": ("C", 0x03000A6C, 0x200),
                 "ovA": ("A", 0x03000000, 0x4354),
                 "ovB": ("B", 0x03000000, 0x669C), "ovC": ("C", 0x03000000, 0x0A6C),
                 "card": ("A", 0x020279EF, 0x81C)}
        ran = r.scan(work + "/gba.raw", 600, snaps, lambda s: s.L.host_read32(0x0203F000) == MARKER)
        acc, edges = r.dump()
        out["gba"] = {"ran": ran, "acc": acc, "edges": edges, "snap": dict(r.snap), "card": card, "raw": raw,
                      "app": r.read(0x02000000, len(GBA_MARKER))}
        r.close()

        open(work + "/vpk.raw", "wb").write(ecard.bin_to_raw(ecard.card_bin(ecard.vpk_pack(GBA_MARKER), "gba", "jp+", "", True)))
        r = Run(lib, rom_path, sav_path, rom)
        r.to_prompt()
        ran = r.scan(work + "/vpk.raw", 600, None, lambda s: s.L.host_read32(0x0203F000) == MARKER)
        acc, edges = r.dump()
        out["vpk"] = {"ran": ran, "acc": acc, "edges": edges}
        r.close()

        make_card(work + "/z80.raw", Z80_HALT_LOOP, "z80")
        r = Run(lib, rom_path, sav_path, rom)
        r.to_prompt()
        r.scan(work + "/z80.raw", 450)
        acc, edges = r.dump()
        out["z80"] = {"acc": acc, "edges": edges}
        r.close()

        make_card(work + "/nes.raw", NES_LOOP, "nes")
        r = Run(lib, rom_path, sav_path, rom)
        r.L.host_watch_extra(0x030000A8, 0x030004C8)
        r.to_prompt()
        r.scan(work + "/nes.raw", 450)
        acc, edges = r.dump()
        out["nes"] = {"acc": acc, "edges": edges, "table": r.read(0x030000A8, 0x420)}
        r.close()

        dec = attack_data()
        open(work + "/attack.raw", "wb").write(ecard.bin_to_raw(ecard.card_data(ecard.hal_pack(dec), 6)))
        r = Run(lib, rom_path, sav_path, rom)
        r.to_prompt()
        r.scan(work + "/attack.raw", 300)
        for _ in range(3):
            r.press(1, 150, step=True)
        acc, edges = r.dump()
        out["attack"] = {"acc": acc, "edges": edges, "dec": dec, "ram": r.read(0x02023898, len(dec))}
        r.close()

        long_payload = GBA_MARKER + bytes((i * 7 + 3) & 0xFF for i in range(3000))
        r = Run(lib, rom_path, sav_path, rom)
        r.to_prompt()
        for i, card in enumerate(ecard.card_bins(long_payload, "gba", "jp+", "")):
            open(work + "/multi%d.raw" % i, "wb").write(ecard.bin_to_raw(card))
            r.L.host_queue_card((work + "/multi%d.raw" % i).encode())
        ran = False
        for _ in range(1500):
            r.L.host_frames(1)
            if r.L.host_read32(0x0203F000) == MARKER:
                ran = True
                break
        out["multi"] = {"ran": ran, "app": r.read(0x02000000, len(long_payload)), "payload": long_payload}
        r.close()

        open(work + "/cartoon.raw", "wb").write(ecard.bin_to_raw(ecard.card_bin(
            ecard_cartoon.build(22, 153, 1, 19, 10, 0), "z80", "jp+", "")))
        r = Run(lib, rom_path, sav_path, rom)
        r.to_prompt()
        r.scan(work + "/cartoon.raw", 600)
        acc, edges = r.dump()
        out["cartoon"] = {"acc": acc, "edges": edges, "oam": r.read(0x07000000, 0x400)}
        r.close()

        make_card(work + "/picross.raw", PICROSS_LAUNCH, "gba")
        r = Run(lib, rom_path, sav_path, rom)
        r.L.host_watch_extra(0x0833E8E8, 0x08340000)
        r.to_prompt()
        r.scan(work + "/picross.raw", 700)
        acc, edges = r.dump()
        out["picross"] = {"acc": acc, "edges": edges, "globals": r.read(0x02000F60, 10),
                          "ie": r.L.host_read16(0x04000200), "dispcnt": r.L.host_read16(0x04000000)}
        r.close()
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return out
