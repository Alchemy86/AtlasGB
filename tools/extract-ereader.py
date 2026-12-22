#!/usr/bin/env python3
"""Derive the ROM-side rows of the Card e-Reader+ (Japan) atlas from a cartridge image.

    tools/extract-ereader.py ROM.gba [--sav SAVE] --out ROWS.json

Nothing is fetched and no ROM byte is written anywhere: the output is offsets, sizes and
kinds only. The ROM's SHA-1 is checked first so another dump cannot supply addresses.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import struct
import sys

SHA1 = "2af41785dd72c664e8a1c0f1e1ce0edcd105dd5e"
BASE = 0x08000000


def lz77_size(d, o, limit=1 << 20):
    if d[o] != 0x10:
        return None
    n = d[o + 1] | d[o + 2] << 8 | d[o + 3] << 16
    if n < 64 or n > limit:
        return None
    i, out, end = o + 4, 0, len(d)
    while out < n:
        if i >= end:
            return None
        flags = d[i]
        i += 1
        for b in range(8):
            if out >= n:
                break
            if flags & (0x80 >> b):
                if i + 1 >= end:
                    return None
                a, c = d[i], d[i + 1]
                i += 2
                if ((a & 15) << 8 | c) + 1 > out:
                    return None
                out += (a >> 4) + 3
            else:
                if i >= end:
                    return None
                i += 1
                out += 1
    return n, i - o


def lz77_find(d):
    hits, o = [], 0
    while o < len(d) - 4:
        if d[o] == 0x10 and o % 4 == 0:
            r = lz77_size(d, o)
            if r and r[1] >= 16:
                hits.append((o, r[0], r[1]))
                o += (r[1] + 3) & ~3
                continue
        o += 4 if d[o] == 0x10 else 1
    return hits


def pointer_tables(d, targets, minrun=2):
    want = {BASE + t for t in targets}
    hit = {}
    for i in range(0, len(d) - 3, 4):
        v = struct.unpack_from("<I", d, i)[0]
        if v in want:
            hit[i] = v - BASE
    runs = []
    for i in sorted(hit):
        if runs and i == runs[-1][0] + 4 * len(runs[-1][1]):
            runs[-1][1].append(hit[i])
        else:
            runs.append((i, [hit[i]]))
    return [(o, ts) for o, ts in runs if len(ts) >= minrun]


def free_tail(d):
    i = len(d)
    while i > 0 and d[i - 1] == 0xFF:
        i -= 1
    return i


def thumb_density(d, block=0x10000):
    out = []
    for o in range(0, len(d), block):
        b = d[o:o + block]
        push = sum(1 for i in range(0, len(b) - 1, 2) if b[i + 1] == 0xB5)
        bl = sum(1 for i in range(0, len(b) - 3, 2) if (b[i + 1] & 0xF8) == 0xF0 and (b[i + 3] & 0xF8) == 0xF8)
        out.append((o, push, bl))
    return out


def strings_sjis(d, lo, hi, minlen=6):
    pat = re.compile(rb"(?:[\x81-\x9f\xe0-\xef][\x40-\x7e\x80-\xfc]|[\x20-\x7e]){%d,}" % minlen)
    return [(m.start(), len(m.group())) for m in pat.finditer(d[lo:hi])]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rom")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    d = open(a.rom, "rb").read()
    if hashlib.sha1(d).hexdigest() != SHA1:
        sys.exit("ROM sha1 is not the e-Reader+ (Japan) image this atlas covers")
    doc = {"sha1": SHA1, "size": len(d)}
    doc["title"] = d[0xA0:0xAC].decode("ascii")
    doc["code"] = d[0xAC:0xB0].decode("ascii")
    doc["maker"] = d[0xB0:0xB2].decode("ascii")
    doc["data_end"] = free_tail(d)
    doc["vpk0"] = []
    for m in re.finditer(b"vpk0", d):
        o = m.start() - 2
        doc["vpk0"].append({"off": o, "csize": struct.unpack_from("<H", d, o)[0],
                            "usize": int.from_bytes(d[o + 6:o + 10], "big")})
    doc["lz77"] = [{"off": o, "usize": n, "csize": c} for o, n, c in lz77_find(d)]
    doc["lz77_tables"] = [{"off": o, "targets": ts} for o, ts in pointer_tables(d, [x["off"] for x in doc["lz77"]])]
    doc["multiboot"] = {"off": 0x4E6A8, "title": d[0x4E6A8 + 0xA0:0x4E6A8 + 0xAC].decode("ascii", "replace"),
                        "code": d[0x4E6A8 + 0xAC:0x4E6A8 + 0xB0].decode("ascii", "replace")}
    doc["thumb"] = [{"off": o, "push": p, "bl": b} for o, p, b in thumb_density(d)]
    json.dump(doc, open(a.out, "w"), indent=1)
    print("lz77", len(doc["lz77"]), "tables", len(doc["lz77_tables"]), "vpk0", len(doc["vpk0"]))


if __name__ == "__main__":
    main()
