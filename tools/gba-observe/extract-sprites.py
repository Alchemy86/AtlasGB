#!/usr/bin/env python3
"""Get the sprites and backgrounds out of your own e-Reader+ (Japan) cartridge dump.

    tools/gba-observe/extract-sprites.py ROM.gba [--save SAVE.sav] [--lib build/libgbatrace.so]
                                         [--out extracted/ereader-sprites] [--only pokemon|extra|backgrounds]

Everything is drawn by the cartridge itself: for each ID a tiny commands-only card (made by
tools/ecard.py) is scanned on mGBA through libgbatrace. It loads a plain system background, creates the
system sprite and sets a frame. The sprite is then cut out by differencing against the background
alone. Output (pokemon/ID-fN.png, extra/ID.png, backgrounds/N.png, sheet-*.png, catalog.tsv) goes
to a folder that .gitignore keeps out of the repository: the pictures are the cartridge's, and only
your own dump should produce them.

Only the Japanese e-Reader+ (game code PSAJ) is supported; its tables are the ones in
atlases/ereader-plus-jp/data/sprites.tsv.
"""

from __future__ import annotations

import argparse
import ctypes as C
import os
import shutil
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))
import ecard  # noqa: E402

SYSTEM, SYSTEM_SLOTS = 0x34A600, 214
EXTRA, EXTRA_COUNT = 0x44484C, 321
BACKGROUNDS = 101
PLAIN_BG = 100


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("rom")
    ap.add_argument("--save")
    ap.add_argument("--lib", default=os.path.join(HERE, "build", "libgbatrace.so"))
    ap.add_argument("--out", default=os.path.join(REPO, "extracted", "ereader-sprites"))
    ap.add_argument("--only", choices=["pokemon", "extra", "backgrounds"])
    a = ap.parse_args()
    try:
        from PIL import Image, ImageChops, ImageDraw
    except ImportError:
        raise SystemExit("needs Pillow: pip install pillow")
    rom = open(a.rom, "rb").read()
    if rom[0xAC:0xB0] != b"PSAJ":
        raise SystemExit("this is not the Japanese e-Reader+ (PSAJ); its tables are not known here")
    L = C.CDLL(a.lib)
    work = tempfile.mkdtemp(prefix="sprites-")
    os.makedirs(a.out, exist_ok=True)

    def shot(prog):
        shutil.copyfile(a.rom, work + "/g.gba")
        if a.save:
            shutil.copyfile(a.save, work + "/g.sav")
        open(work + "/c.raw", "wb").write(ecard.bin_to_raw(ecard.card_bin(prog, "z80", "jp+", "")))
        if L.host_open((work + "/g.gba").encode()):
            raise SystemExit("mGBA could not open the ROM")

        def press(k, w):
            L.host_keys(k)
            L.host_frames(4)
            L.host_keys(0)
            L.host_frames(w)
        L.host_frames(300)
        press(8, 150)
        press(1, 200)
        L.host_queue_card((work + "/c.raw").encode())
        L.host_frames(200)
        w, h = 240, 160
        buf = (C.c_uint8 * (w * h * 4))()
        L.host_pixels(buf)
        b = bytearray(buf)
        b[3::4] = b"\xff" * (w * h)
        L.host_close()
        return Image.frombytes("RGBA", (w, h), bytes(b)).convert("RGB")

    def prog(bg, sprite=None, frame=0):
        p = bytearray([0xAF, 0xC7, 0x19, 0x1E, 0x03, 0x3E, bg, 0xC7, 0x10])
        if sprite is not None:
            p += bytes([0x3E, 0x00, 0x11, sprite & 255, sprite >> 8, 0xC7, 0x30, 0x22, 0x00, 0x0F,
                        0x11, 88, 0, 0x01, 48, 0, 0xC7, 0x32, 0xC7, 0x46,
                        0x2A, 0x00, 0x0F, 0x1E, frame, 0xC7, 0x36])
        p += bytes([0x3E, 0x10, 0xC7, 0x00, 0x3E, 0x3C, 0x76, 0x18, 0xFB])
        return bytes(p)

    def cut(img, ref):
        mask = ImageChops.difference(img, ref).convert("L").point(lambda v: 255 if v > 8 else 0)
        box = mask.getbbox()
        if not box:
            return None
        rgba = img.convert("RGBA")
        rgba.putalpha(mask)
        return rgba.crop(box)

    def sheet(items, path, cell, cols):
        rows = max(1, (len(items) + cols - 1) // cols)
        s = Image.new("RGB", (cols * cell, rows * (cell + 12)), (48, 48, 56))
        d = ImageDraw.Draw(s)
        for k, (label, im) in enumerate(items):
            x, y = (k % cols) * cell, (k // cols) * (cell + 12)
            if im is not None:
                t = im.copy()
                t.thumbnail((cell - 4, cell - 4), Image.NEAREST)
                s.paste(t, (x + (cell - t.width) // 2, y + (cell - t.height) // 2), t if t.mode == "RGBA" else None)
            d.text((x + 2, y + cell), label, fill=(255, 230, 120))
        s.save(path)

    rows = []
    ref = shot(prog(PLAIN_BG))
    if a.only in (None, "pokemon"):
        os.makedirs(os.path.join(a.out, "pokemon"), exist_ok=True)
        items = []
        for i in range(SYSTEM_SLOTS):
            off, w, h, f, _, pw, ph = struct.unpack_from("<IBBBBBB", rom, SYSTEM + 12 * i)
            if not off:
                continue
            first = None
            for fr in range(f):
                im = cut(shot(prog(PLAIN_BG, i, fr)), ref)
                if im is not None:
                    im.save(os.path.join(a.out, "pokemon", "%03d-f%d.png" % (i, fr)))
                    first = first or im
            items.append((str(i), first))
            rows.append(("system", i, "0x%06X" % (SYSTEM + off), w, h, f, pw, ph))
            print("pokemon", i, flush=True)
        sheet(items, os.path.join(a.out, "sheet-pokemon.png"), 80, 10)
    if a.only in (None, "extra"):
        os.makedirs(os.path.join(a.out, "extra"), exist_ok=True)
        items = []
        for n in range(1, EXTRA_COUNT):
            off, w, h, f, _ = struct.unpack_from("<IBBBB", rom, EXTRA + 8 * n)
            im = cut(shot(prog(PLAIN_BG, 0x1000 | n, 0)), ref)
            if im is not None:
                im.save(os.path.join(a.out, "extra", "%03d.png" % n))
            items.append((str(n), im))
            rows.append(("extra", 0x1000 | n, "0x%06X" % (SYSTEM + off), w, h, f, "", ""))
            print("extra", n, flush=True)
        sheet(items, os.path.join(a.out, "sheet-extra.png"), 64, 16)
    if a.only in (None, "backgrounds"):
        os.makedirs(os.path.join(a.out, "backgrounds"), exist_ok=True)
        items = []
        for n in range(1, BACKGROUNDS + 1):
            im = shot(prog(n))
            im.save(os.path.join(a.out, "backgrounds", "%03d.png" % n))
            items.append((str(n), im))
            print("background", n, flush=True)
        sheet(items, os.path.join(a.out, "sheet-backgrounds.png"), 120, 8)
    with open(os.path.join(a.out, "catalog.tsv"), "w") as fh:
        fh.write("table\tid\trom_offset\tw_tiles\th_tiles\tframes\tw_px\th_px\n")
        for r in rows:
            fh.write("\t".join(str(x) for x in r) + "\n")
    shutil.rmtree(work, ignore_errors=True)
    print("wrote", a.out)


if __name__ == "__main__":
    main()
