#!/usr/bin/env python3
"""Make and read Card e-Reader dot-code strips from your own data.

    tools/ecard.py make PAYLOAD -o CARD.raw [--bin CARD.bin] [--type gba|z80|nes]
                        [--region jp|us|jp+] [--title TEXT] [--packed]
    tools/ecard.py decode CARD.raw -o CARD.bin [--flip N]
    tools/ecard.py dots CARD.raw -o CARD.dots
    tools/ecard.py selftest

One long strip: 28 blocks of 104 bytes (2,912 bytes as a `.raw`), carrying a 12-byte card
header, a 33-byte title and up to 2,031 bytes of payload. The payload is stored as it is
(length word with bit 15 set, which the Japanese e-Reader+ unpacks with a plain copy) unless
`--packed` says PAYLOAD is already a `vpk0` stream. Everything here is the format only; no
bytes from any cartridge or card are in this file.
"""

from __future__ import annotations

import argparse
import struct
import sys

POLY = 0x187
FIRST_ROOT = 0x78
PARITY = 16
CODEWORD = 64
DATA = CODEWORD - PARITY
BLOCKS = 28
BLOCK = 0x68
CODEWORDS = 0x2C
STREAM = CODEWORDS * CODEWORD
RAW = BLOCKS * BLOCK
BIN = 0x81C
TITLE = 0x21

BLOCK_HEADER_LONG = bytes([0x00, 0x03, 0x00, 0x19, 0x40, 0x10, 0x00, 0x2C,
                           0x0E, 0x88, 0xED, 0x82, 0x50, 0x67, 0xFB, 0xD1,
                           0x43, 0xEE, 0x03, 0xC6, 0xC6, 0x2B, 0x2C, 0x93])
STRIP_HEADER_LONG = bytes([0x00, 0x30, 0x01, 0x02, 0x00, 0x01, 0x08, 0x10,
                           0x00, 0x00, 0x10, 0x12, 0x00, 0x00, 0x01, 0x00,
                           0x00, 0x00, 0x10, 0x9A, 0x99, 0x19, 0x00, 0x00,
                           0x00, 0x08, 0x4E, 0x49, 0x4E, 0x54, 0x45, 0x4E,
                           0x44, 0x4F, 0x00, 0x22, 0x00, 0x09, 0x00, 0x00,
                           0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x57])

MODULATE = [0x00, 0x01, 0x02, 0x12, 0x04, 0x05, 0x06, 0x16,
            0x08, 0x09, 0x0A, 0x14, 0x0C, 0x0D, 0x11, 0x10]
DEMODULATE = {v: i for i, v in enumerate(MODULATE)}

REGIONS = {"jp": 0, "us": 1, "jp+": 2}


def gf_tables():
    exp, log = [0] * 512, [0] * 256
    x = 1
    for i in range(255):
        exp[i] = x
        log[x] = i
        x <<= 1
        if x & 0x100:
            x ^= POLY
    for i in range(255, 512):
        exp[i] = exp[i - 255]
    return exp, log


EXP, LOG = gf_tables()


def gmul(a, b):
    return 0 if a == 0 or b == 0 else EXP[LOG[a] + LOG[b]]


def generator():
    g = [1]
    for i in range(PARITY):
        root = EXP[(FIRST_ROOT + i) % 255]
        out = [0] * (len(g) + 1)
        for j, c in enumerate(g):
            out[j] ^= c
            out[j + 1] ^= gmul(c, root)
        g = out
    return g


GEN = generator()


def rs_encode(msg: bytes) -> bytes:
    assert len(msg) == DATA
    rem = [0] * PARITY
    for b in msg:
        f = b ^ rem[0]
        rem = rem[1:] + [0]
        if f:
            for j in range(PARITY):
                rem[j] ^= gmul(GEN[j + 1], f)
    return bytes(msg) + bytes(r ^ 0xFF for r in rem)


def syndromes(cw):
    out = []
    for i in range(PARITY):
        root = EXP[(FIRST_ROOT + i) % 255]
        s = 0
        for c in cw:
            s = gmul(s, root) ^ c
        out.append(s)
    return out


def rs_decode(word: bytes):
    cw = list(word[:DATA]) + [b ^ 0xFF for b in word[DATA:]]
    s = syndromes(cw)
    if not any(s):
        return bytes(cw[:DATA]), 0
    c, b, L, m, bb = [1], [1], 0, 1, 1
    for n in range(PARITY):
        d = s[n]
        for i in range(1, L + 1):
            d ^= gmul(c[i], s[n - i]) if i < len(c) else 0
        if d == 0:
            m += 1
            continue
        coef = gmul(d, EXP[255 - LOG[bb]])
        t = c[:]
        shifted = [0] * m + b
        c = c + [0] * max(0, len(shifted) - len(c))
        for i, v in enumerate(shifted):
            c[i] ^= gmul(coef, v)
        if 2 * L <= n:
            L, b, bb, m = n + 1 - L, t, d, 1
        else:
            m += 1
    n = len(cw)
    pos = []
    for p in range(n):
        xinv = EXP[(255 - (n - 1 - p)) % 255]
        v = 0
        for coef in reversed(c):
            v = gmul(v, xinv) ^ coef
        if v == 0:
            pos.append(p)
    if len(pos) != L:
        raise ValueError("uncorrectable codeword")
    omega = [0] * PARITY
    for i in range(PARITY):
        for j in range(min(i + 1, len(c))):
            omega[i] ^= gmul(c[j], s[i - j])
    for p in pos:
        k = n - 1 - p
        x = EXP[k]
        xinv = EXP[(255 - k) % 255]
        num = 0
        for coef in reversed(omega):
            num = gmul(num, xinv) ^ coef
        den = 0
        for i in range(1, len(c), 2):
            den ^= gmul(c[i], EXP[(LOG[xinv] * (i - 1)) % 255] if xinv else 0)
        mag = gmul(gmul(num, EXP[(255 - LOG[den]) % 255]), EXP[(LOG[x] * (1 - FIRST_ROOT)) % 255])
        cw[p] ^= mag
    if any(syndromes(cw)):
        raise ValueError("uncorrectable codeword")
    return bytes(cw[:DATA]), len(pos)


def strip_header(card: bytes) -> bytes:
    h = bytearray(STRIP_HEADER_LONG)
    x = 0
    for b in card[:12]:
        x ^= b
    h[0x2E] = x
    h[0x0D], h[0x0C], h[0x11], h[0x10] = card[0], card[1], card[2], card[3]
    h[0x26:0x2E] = card[4:12]
    h[0x12] = 0x10
    h[0x02] = 1
    s = 0
    for i in range(0x0C, BIN):
        s += card[i] if i & 1 else card[i] << 8
    s = (s & 0xFFFF) ^ 0xFFFF
    h[0x13], h[0x14] = s >> 8, s & 0xFF
    first = sum(h[:0x2F]) & 0xFF
    second = 0
    for i in range(1, CODEWORDS):
        x = 0
        for k in range(0x30):
            x ^= card[(i - 1) * 0x30 + k + 0x0C]
        second += x
    h[0x2F] = ((second + first) & 0xFF) ^ 0xFF
    return bytes(h)


def bin_to_raw(card: bytes) -> bytes:
    assert len(card) == BIN, "a long-strip bin is %d bytes" % BIN
    words = [rs_encode(strip_header(card))]
    for i in range(1, CODEWORDS):
        words.append(rs_encode(card[(i - 1) * 0x30 + 0x0C:i * 0x30 + 0x0C]))
    stream = bytearray(STREAM)
    for w, word in enumerate(words):
        for i, b in enumerate(word):
            stream[i * CODEWORDS + w] = b
    raw = bytearray(RAW)
    for blk in range(BLOCKS):
        for j in range(2):
            raw[blk * BLOCK + j] = BLOCK_HEADER_LONG[(blk * 2 + j) % len(BLOCK_HEADER_LONG)]
    p = 0
    i = 2
    end = RAW - 0x28
    while i < end:
        if i % BLOCK == 0:
            i += 2
            continue
        raw[i] = stream[p]
        p += 1
        i += 1
    for i in range(end, RAW):
        raw[i] = i & 0xFF
    return bytes(raw)


def raw_to_bin(raw: bytes):
    assert len(raw) == RAW
    stream = bytearray()
    i = 2
    end = RAW - 0x28
    while i < end:
        if i % BLOCK == 0:
            i += 2
            continue
        stream.append(raw[i])
        i += 1
    fixed = 0
    data = []
    for w in range(CODEWORDS):
        word = bytes(stream[i * CODEWORDS + w] for i in range(CODEWORD))
        msg, n = rs_decode(word)
        fixed += n
        data.append(msg)
    head = data[0]
    card = bytearray(BIN)
    card[0], card[1], card[2], card[3] = head[0x0D], head[0x0C], head[0x11], head[0x10]
    card[4:12] = head[0x26:0x2E]
    for i in range(1, CODEWORDS):
        card[(i - 1) * 0x30 + 0x0C:i * 0x30 + 0x0C] = data[i]
    if strip_header(card) != head:
        raise ValueError("strip header checksums do not match the data")
    return bytes(card), fixed


def card_bin(payload: bytes, kind="gba", region="jp+", title="", packed=False) -> bytes:
    if kind == "gba":
        if packed:
            body = struct.pack("<I", len(payload)) + b"\0\0" + payload
        else:
            body = struct.pack("<I", len(payload) | 0x8000) + b"\0\0" + payload
    else:
        n = len(payload) | (0 if packed else 0x8000)
        body = struct.pack("<H", n) + payload
    room = BIN - 0x0C - TITLE
    if len(body) > room:
        raise ValueError("payload needs %d bytes; one strip holds %d" % (len(body), room))
    head = bytearray([0x50 + REGIONS[region], 0xE0, 0, 0, 0, 0, 0, 0x02, 0, 0, 0, 0])
    size = len(body) * 2
    head[4] = (1 << 5) + 2
    head[5] = (1 >> 3) | (size & 0xFF)
    head[6] = size >> 8
    flags = 0
    if region != "jp":
        flags |= 0x02
    if kind == "nes":
        flags |= 0x04
    head[8] = flags if region != "jp" else 0
    t = title.encode("shift_jis" if region != "us" else "ascii")[:TITLE - 1] if title else b""
    card = bytearray(BIN)
    card[:0x0C] = head
    card[0x0C:0x0C + len(t)] = t
    card[0x0C + TITLE:0x0C + TITLE + len(body)] = body
    return bytes(card)


def modulate(raw: bytes):
    out = []
    for b in raw:
        out.append(MODULATE[b >> 4])
        out.append(MODULATE[b & 15])
    return out


def demodulate(symbols):
    return bytes((DEMODULATE[symbols[i]] << 4) | DEMODULATE[symbols[i + 1]] for i in range(0, len(symbols), 2))


def selftest():
    import random
    rnd = random.Random(1)
    payload = bytes(rnd.randrange(256) for _ in range(600))
    card = card_bin(payload, "gba", "jp+", "TEST")
    raw = bin_to_raw(card)
    assert len(raw) == RAW
    back, fixed = raw_to_bin(raw)
    assert back == card and fixed == 0
    hurt = bytearray(raw)
    for blk in range(BLOCKS):
        for _ in range(3):
            hurt[blk * BLOCK + 2 + rnd.randrange(BLOCK - 2)] ^= 1 + rnd.randrange(255)
    back, fixed = raw_to_bin(bytes(hurt))
    assert back == card and fixed > 0, fixed
    assert demodulate(modulate(raw)) == raw
    assert set(modulate(raw)) <= set(MODULATE)
    print("ecard selftest: ok (round trip, %d corrected symbols, modulation)" % fixed)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make")
    m.add_argument("payload")
    m.add_argument("-o", required=True)
    m.add_argument("--bin")
    m.add_argument("--type", default="gba", choices=["gba", "z80", "nes"])
    m.add_argument("--region", default="jp+", choices=sorted(REGIONS))
    m.add_argument("--title", default="")
    m.add_argument("--packed", action="store_true")
    d = sub.add_parser("decode")
    d.add_argument("raw")
    d.add_argument("-o", required=True)
    s = sub.add_parser("dots")
    s.add_argument("raw")
    s.add_argument("-o", required=True)
    sub.add_parser("selftest")
    a = ap.parse_args(argv)
    if a.cmd == "selftest":
        selftest()
        return
    if a.cmd == "make":
        payload = open(a.payload, "rb").read()
        card = card_bin(payload, a.type, a.region, a.title, a.packed)
        raw = bin_to_raw(card)
        open(a.o, "wb").write(raw)
        if a.bin:
            open(a.bin, "wb").write(card)
        print("%s: payload %d bytes, card %d bytes, strip %d bytes" % (a.o, len(payload), len(card), len(raw)))
    elif a.cmd == "decode":
        card, fixed = raw_to_bin(open(a.raw, "rb").read())
        open(a.o, "wb").write(card)
        print("%s: %d bytes, %d symbols corrected" % (a.o, len(card), fixed))
    elif a.cmd == "dots":
        sym = modulate(open(a.raw, "rb").read())
        open(a.o, "wb").write(bytes(sym))
        print("%s: %d five-bit symbols" % (a.o, len(sym)))


if __name__ == "__main__":
    main()
