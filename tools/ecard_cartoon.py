#!/usr/bin/env python3
"""Commands-only cartoon for the e-Reader+ JP: two ROM Pokemon on a ROM background, one chasing
the other with hops and a drop, ROM sounds. No art on the card: only e-Reader API calls with IDs.

usage: tools/ecard_cartoon.py OUT.bin [--runner ID] [--chaser ID] [--bg N] [--hop-sound N] [--drop-sound N] [--music N]
Defaults: Pikachu (22) chased by Jynx (153) on the grass field (1); IDs from the ROM's system tables.
"""
import argparse
import struct

X1, X2, T, H1, H2, PH = 0x0F00, 0x0F02, 0x0F04, 0x0F06, 0x0F08, 0x0F0A


class Asm:
    def __init__(self, org=0x0100):
        self.b, self.org, self.labels, self.fix = bytearray(), org, {}, []

    def pc(self):
        return self.org + len(self.b)

    def label(self, n):
        self.labels[n] = self.pc()

    def emit(self, *bs):
        self.b += bytes(bs)

    def w(self, v):
        self.b += struct.pack("<H", v & 0xFFFF)

    def ld_a(self, n): self.emit(0x3E, n)
    def ld_e(self, n): self.emit(0x1E, n)
    def ld_de(self, n): self.emit(0x11); self.w(n)
    def ld_bc(self, n): self.emit(0x01); self.w(n)
    def ld_hl(self, n): self.emit(0x21); self.w(n)
    def st_hl(self, a): self.emit(0x22); self.w(a)
    def ld_hl_m(self, a): self.emit(0x2A); self.w(a)
    def st_a(self, a): self.emit(0x32); self.w(a)
    def ld_a_m(self, a): self.emit(0x3A); self.w(a)
    def rst0(self, f): self.emit(0xC7, f)
    def rst8(self, f): self.emit(0xCF, f)
    def wait(self, n): self.ld_a(n); self.emit(0x76)

    def jr(self, cond, lab):
        op = {None: 0x18, "nz": 0x20, "z": 0x28, "nc": 0x30, "c": 0x38}[cond]
        self.emit(op, 0)
        self.fix.append((len(self.b) - 1, lab))

    def jp(self, lab):
        self.emit(0xC3, 0, 0)
        self.fix.append((len(self.b) - 2, lab, "abs"))

    def table(self, lab, data):
        self.label(lab)
        self.b += bytes(data)

    def ref(self, lab):
        self.fix.append((len(self.b), lab, "abs"))
        self.b += b"\0\0"

    def done(self):
        for f in self.fix:
            pos, lab = f[0], f[1]
            tgt = self.labels[lab]
            if len(f) == 3:
                struct.pack_into("<H", self.b, pos, tgt)
            else:
                d = tgt - (self.org + pos + 1)
                assert -128 <= d < 128, lab
                self.b[pos] = d & 0xFF
        return bytes(self.b)


def build(runner, chaser, bg, hop_sound, drop_sound, music, ground=104):
    a = Asm()
    a.emit(0xAF); a.rst0(0x19)
    a.ld_e(0); a.ld_a(bg); a.rst0(0x10)
    a.ld_a(0); a.ld_de(runner); a.rst0(0x30); a.st_hl(H1)
    a.ld_a(1); a.ld_de(chaser); a.rst0(0x30); a.st_hl(H2)
    a.ld_hl_m(H1); a.rst0(0x48); a.ld_hl_m(H1); a.rst0(0x46)
    a.ld_hl_m(H2); a.rst0(0x48); a.ld_hl_m(H2); a.rst0(0x46)
    if music:
        a.ld_hl(music); a.rst8(0x05)
    a.ld_a(0x10); a.rst0(0x00)
    a.label("start")
    a.ld_hl(0); a.st_hl(X1)
    a.emit(0xAF); a.st_a(T)
    a.label("loop")
    a.ld_hl_m(X1); a.emit(0x23, 0x23); a.st_hl(X1)
    a.ld_a_m(T); a.emit(0x3C); a.st_a(T)
    a.emit(0xE6, 0x0F)
    a.jr("nz", "nosnd")
    a.ld_hl(hop_sound); a.rst8(0x05)
    a.label("nosnd")
    a.ld_a_m(T); a.emit(0xE6, 0x0F, 0x5F, 0x16, 0x00)
    a.ld_hl(0); a.fix.append((len(a.b) - 2, "hop", "abs"))
    a.emit(0x19, 0x4E, 0x06, 0x00)
    a.ld_hl_m(X1); a.emit(0xEB)
    a.ld_hl_m(H1); a.rst0(0x32)
    a.ld_a_m(T); a.emit(0xE6, 0x0F, 0x5F, 0x16, 0x00)
    a.ld_hl(0); a.fix.append((len(a.b) - 2, "frm", "abs"))
    a.emit(0x19, 0x5E)
    a.ld_hl_m(H1); a.rst0(0x36)
    a.ld_a_m(T); a.emit(0xE6, 0x0F, 0x5F, 0x16, 0x00)
    a.ld_hl(0); a.fix.append((len(a.b) - 2, "frm", "abs"))
    a.emit(0x19, 0x5E)
    a.ld_hl_m(H2); a.rst0(0x36)
    a.ld_hl_m(X1); a.ld_de(0x10000 - 52); a.emit(0x19, 0xEB)
    a.ld_bc(ground)
    a.ld_hl_m(H2); a.rst0(0x32)
    a.wait(2)
    a.ld_a_m(X1); a.emit(0xFE, 200)
    a.jr("c", "loop2")
    a.ld_hl(ground); a.st_hl(PH)
    a.label("drop")
    a.ld_hl_m(PH); a.emit(0x23, 0x23, 0x23); a.st_hl(PH)
    a.emit(0x44, 0x4D)
    a.ld_hl_m(X1); a.emit(0xEB)
    a.ld_hl_m(H1); a.rst0(0x32)
    a.wait(2)
    a.ld_a_m(PH); a.emit(0xFE, 180)
    a.jr("c", "drop")
    a.ld_hl(drop_sound); a.rst8(0x05)
    a.wait(60)
    a.jp("start")
    a.label("loop2")
    a.jp("loop")
    hop = [0, 6, 11, 15, 18, 20, 21, 21, 20, 18, 15, 11, 6, 0, 0, 0]
    a.table("hop", [ground - h for h in hop])
    a.table("frm", [0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 1, 1, 1, 1])
    return a.done()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--runner", type=int, default=22)
    ap.add_argument("--chaser", type=int, default=153)
    ap.add_argument("--bg", type=int, default=1)
    ap.add_argument("--hop-sound", type=int, default=19)
    ap.add_argument("--drop-sound", type=int, default=10)
    ap.add_argument("--music", type=int, default=0)
    a = ap.parse_args()
    code = build(a.runner, a.chaser, a.bg, a.hop_sound, a.drop_sound, a.music)
    open(a.out, "wb").write(code)
    print(a.out, len(code), "bytes")


if __name__ == "__main__":
    main()
