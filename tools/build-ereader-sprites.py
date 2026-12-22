#!/usr/bin/env python3
"""Write atlases/ereader-plus-jp/data/sprites.tsv: the e-Reader+ JP sprite and background catalogue,
with the US e-Reader's offsets beside it.

    tools/build-ereader-sprites.py JP.gba US.gba [NAMES.tsv]

Offsets, sizes, frame counts and formats only, plus whether the US art is byte-identical; no ROM
bytes are written. Both images are checked by SHA-1 first. NAMES.tsv (id, name) is optional; the names
in the committed file were read off sprites drawn at run time.
"""

from __future__ import annotations

import hashlib
import os
import struct
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, "atlases", "ereader-plus-jp", "data", "sprites.tsv")
JP_SHA1 = "2af41785dd72c664e8a1c0f1e1ce0edcd105dd5e"
US_SHA1_PREFIX = "4b7005e8"
JP = {"system": 0x34A600, "extra": 0x44484C, "scenes": 0x3B2BFC}
US = {"system": 0x3B6700, "extra": 0x565CE4, "scenes": 0x4D9AB4}
COLUMNS = ["table", "id", "jp_offset", "bytes", "w_tiles", "h_tiles", "frames", "w_px", "h_px", "format",
           "name", "us_offset", "us_match", "evidence"]


def system(rom, base):
    out = {}
    for i in range(214):
        off, w, h, f, _, pw, ph = struct.unpack_from("<IBBBBBB", rom, base + 12 * i)
        if off:
            out[i] = (base + off, w, h, f, pw, ph, w * h * f * 32 + 30)
    return out


def extra(rom, dirr, base):
    out = {}
    n = 0
    while True:
        off, w, h, f, _ = struct.unpack_from("<IBBBB", rom, dirr + 8 * n)
        if n and (off <= out[n - 1][0] - base or off > 0x300000):
            break
        out[n] = (base + off, w, h, f, w * h * f * 32 + 30)
        n += 1
    return out


def main():
    jp = open(sys.argv[1], "rb").read()
    us = open(sys.argv[2], "rb").read()
    if hashlib.sha1(jp).hexdigest() != JP_SHA1:
        raise SystemExit("not the documented JP e-Reader+ image")
    if not hashlib.sha1(us).hexdigest().startswith(US_SHA1_PREFIX):
        raise SystemExit("not the documented US e-Reader image")
    names = {}
    if len(sys.argv) > 3:
        for line in open(sys.argv[3], encoding="utf-8"):
            k, v = line.rstrip("\n").split("\t")
            names[int(k)] = v
    rows = []
    js, us_s = system(jp, JP["system"]), system(us, US["system"])
    for i in sorted(set(js) | set(us_s)):
        if i in js:
            o, w, h, f, pw, ph, n = js[i]
            uo = us_s.get(i)
            match = ("same" if us[uo[0]:uo[0] + uo[6]] == jp[o:o + n] else "differs") if uo else "jp-only"
            rows.append(["system", i, "0x%06X" % o, n, w, h, f, pw, ph, "4bpp frames + 15 colours",
                         names.get(i, ""), "0x%06X" % uo[0] if uo else "", match, "RUNTIME"])
        else:
            o, w, h, f, pw, ph, n = us_s[i]
            rows.append(["system", i, "", n, w, h, f, pw, ph, "4bpp frames + 15 colours", "",
                         "0x%06X" % o, "us-only", "ROM+tool"])
    je, ue = extra(jp, JP["extra"], JP["system"]), extra(us, US["extra"], US["system"])
    for n in sorted(je):
        if n == 0:
            continue
        o, w, h, f, size = je[n]
        found = us.find(jp[o:o + size]) if size > 64 else -1
        rows.append(["extra", 0x1000 | n, "0x%06X" % o, size, w, h, f, w * 8, h * 8, "4bpp frames + 15 colours",
                     "", "0x%06X" % found if found >= 0 else "", "same" if found >= 0 else "not found", "RUNTIME"])
    for n in range(1, 102):
        t, m, p, _ = struct.unpack_from("<4H", jp, JP["scenes"] + 8 * n)
        ut, um, up, _ = struct.unpack_from("<4H", us, US["scenes"] + 8 * n)
        rows.append(["background", n, "0x%06X" % (JP["scenes"] + 8 * n), 8, "", "", "", 240, 160,
                     "scene: tileset %d, map %d, palette %d" % (t, m, p), "", "0x%06X" % (US["scenes"] + 8 * n),
                     "same numbers" if (t, m, p) == (ut, um, up) else "differs", "RUNTIME"])
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write("\t".join(COLUMNS) + "\n")
        for r in rows:
            fh.write("\t".join(str(x) for x in r) + "\n")
    print(len(rows), "rows ->", os.path.relpath(OUT, REPO))


if __name__ == "__main__":
    main()
