#!/usr/bin/env python3
"""Make and read Card e-Reader dot-code strips from your own data.

    tools/ecard.py make PAYLOAD -o CARD.raw [--bin CARD.bin] [--type gba|z80|nes]
                        [--region jp|us|jp+] [--title TEXT] [--packed]
    tools/ecard.py decode CARD.raw -o CARD.bin [--flip N]
    tools/ecard.py dots CARD.raw -o CARD.png [--scale 4] | -o CARD.pdf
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


def card_bins(payload: bytes, kind="gba", region="jp+", title="", packed=False):
    """One or more strip bins for a payload; a set holds up to 12 strips (8 on the original Japanese reader)."""
    if kind == "gba":
        body = struct.pack("<I", len(payload) | (0 if packed else 0x8000)) + b"\0\0" + payload
    else:
        body = struct.pack("<H", len(payload) | (0 if packed else 0x8000)) + payload
    room = BIN - 0x0C - TITLE
    count = max(1, -(-len(body) // room))
    if count > (8 if region == "jp" else 12):
        raise ValueError("payload needs %d strips; a set holds %d" % (count, 8 if region == "jp" else 12))
    size = len(body) * 2
    flags = (0x02 if region != "jp" else 0) | (0x04 if kind == "nes" else 0)
    t = title.encode("shift_jis" if region != "us" else "ascii")[:TITLE - 1] if title else b""
    cards = []
    for i in range(count):
        head = bytearray([0x50 + REGIONS[region], 0xE0, 0, 0, ((count << 5) & 0xFF) + 2 * (i + 1),
                          (count >> 3) | (size & 0xFF), size >> 8, 0x02, flags if region != "jp" else 0, 0, 0, 0])
        card = bytearray(BIN)
        card[:0x0C] = head
        card[0x0C:0x0C + len(t)] = t
        chunk = body[i * room:(i + 1) * room]
        card[0x0C + TITLE:0x0C + TITLE + len(chunk)] = chunk
        cards.append(bytes(card))
    return cards


def card_bin(payload: bytes, kind="gba", region="jp+", title="", packed=False) -> bytes:
    cards = card_bins(payload, kind, region, title, packed)
    if len(cards) > 1:
        raise ValueError("payload needs %d strips; one strip holds %d bytes" % (len(cards), BIN - 0x0C - TITLE - 6))
    return cards[0]

def hal_unpack(src: bytes) -> bytes:
    out = bytearray()
    i = 0
    while src[i] != 0xFF:
        b = src[i]
        i += 1
        cmd, n = b >> 5, (b & 31) + 1
        if cmd == 7:
            cmd = (b >> 2) & 7
            n = ((b & 3) << 8 | src[i]) + 1
            i += 1
        if cmd == 0:
            out += src[i:i + n]
            i += n
        elif cmd == 1:
            out += bytes([src[i]]) * n
            i += 1
        elif cmd == 2:
            out += bytes(src[i:i + 2] * n)
            i += 2
        elif cmd == 3:
            out += bytes((src[i] + k) & 0xFF for k in range(n))
            i += 1
        elif cmd in (4, 5, 6):
            at = src[i] << 8 | src[i + 1]
            i += 2
            for k in range(n):
                v = out[at - k if cmd == 6 else at + k]
                out.append(int(format(v, "08b")[::-1], 2) if cmd == 5 else v)
        else:
            raise ValueError("bad HAL command at %d" % (i - 1))
    return bytes(out)


def hal_command(cmd, n, args=b""):
    n -= 1
    if n < 32:
        return bytes([cmd << 5 | n]) + args
    return bytes([0xE0 | cmd << 2 | n >> 8, n & 0xFF]) + args


def hal_pack(data: bytes) -> bytes:
    out = bytearray()
    lit = bytearray()
    seen = {}
    i = 0
    n = len(data)

    def flush():
        while lit:
            chunk = lit[:1024]
            out.extend(hal_command(0, len(chunk), bytes(chunk)))
            del lit[:1024]

    while i < n:
        best = (0, None)
        run = 1
        while i + run < n and run < 1024 and data[i + run] == data[i]:
            run += 1
        if run >= 3:
            best = (run, hal_command(1, run, bytes([data[i]])))
        inc = 1
        while i + inc < n and inc < 1024 and data[i + inc] == (data[i] + inc) & 0xFF:
            inc += 1
        if inc >= 3 and inc > best[0]:
            best = (inc, hal_command(3, inc, bytes([data[i]])))
        if i + 1 < n:
            w = 2
            while i + w < n and w < 2048 and data[i + w] == data[i + (w & 1)]:
                w += 1
            w &= ~1
            if w >= 6 and w > best[0]:
                best = (w, hal_command(2, w // 2, bytes(data[i:i + 2])))
        if i + 3 <= n:
            for start in reversed(seen.get(data[i:i + 3], [])[-64:]):
                m = 0
                while i + m < n and m < 1024 and data[start + m] == data[i + m]:
                    m += 1
                if m >= 4 and m > best[0]:
                    best = (m, hal_command(4, m, bytes([start >> 8, start & 0xFF])))
        step = 1 if best[1] is None else best[0]
        for k in range(i, min(i + step, n - 2)):
            if k <= 0xFFFF:
                seen.setdefault(data[k:k + 3], []).append(k)
        if best[1] is None:
            lit.append(data[i])
            i += 1
            continue
        flush()
        out.extend(best[1])
        i += best[0]
    flush()
    out.append(0xFF)
    return bytes(out)


class Bits:
    def __init__(self, data=b""):
        self.data, self.pos, self.out, self.acc, self.n = data, 0, bytearray(), 0, 0

    def read(self, count):
        v = 0
        for _ in range(count):
            byte = self.data[self.pos >> 3]
            v = v << 1 | (byte >> (7 - (self.pos & 7))) & 1
            self.pos += 1
        return v

    def write(self, value, count):
        for i in range(count - 1, -1, -1):
            self.acc = self.acc << 1 | (value >> i) & 1
            self.n += 1
            if self.n == 8:
                self.out.append(self.acc)
                self.acc = self.n = 0

    def bytes(self):
        out = bytearray(self.out)
        if self.n:
            out.append(self.acc << (8 - self.n))
        while len(out) % 4:
            out.append(0)
        return bytes(out)


def vpk_tree(bits):
    stack = []
    while True:
        if bits.read(1) == 0:
            stack.append(bits.read(8))
        else:
            if len(stack) <= 1:
                return stack[0] if stack else None
            right = stack.pop()
            stack[-1] = (stack[-1], right)


def vpk_value(tree, bits):
    if tree is None:
        return 0
    while isinstance(tree, tuple):
        tree = tree[bits.read(1)]
    return bits.read(tree)


def vpk_unpack(src: bytes) -> bytes:
    if src[:4] != b"vpk0":
        raise ValueError("not a vpk0 stream")
    bits = Bits(src)
    bits.pos = 32
    size, method = bits.read(32), bits.read(8)
    moves, sizes = vpk_tree(bits), vpk_tree(bits)
    out = bytearray()
    while len(out) < size:
        if bits.read(1) == 0:
            out.append(bits.read(8))
            continue
        move = vpk_value(moves, bits)
        if method == 1:
            if move < 3:
                move = move + 1 + vpk_value(moves, bits) * 4 - 8
            else:
                move = move * 4 - 8
        n = vpk_value(sizes, bits)
        while n > 0 and len(out) < size:
            out.append(out[-move])
            n -= 1
    return bytes(out)


def vpk_pack(data: bytes) -> bytes:
    best = None
    for mb in range(4, 17):
        for sb in range(2, 11):
            enc = _vpk_pack(data, mb, sb)
            if best is None or len(enc) < len(best):
                best = enc
    return best


def _vpk_pack(data, move_bits, size_bits):
    bits = Bits()
    for c in b"vpk0":
        bits.write(c, 8)
    bits.write(len(data), 32)
    bits.write(0, 8)
    for width in (move_bits, size_bits):
        bits.write(0, 1)
        bits.write(width, 8)
        bits.write(1, 1)
    far, long_ = (1 << move_bits) - 1, (1 << size_bits) - 1
    seen = {}
    i, n = 0, len(data)
    cost = 1 + move_bits + size_bits
    while i < n:
        m, dist = 0, 0
        if i + 3 <= n:
            for start in reversed(seen.get(data[i:i + 3], [])[-32:]):
                if i - start > far:
                    break
                k = 0
                while i + k < n and k < long_ and data[start + k] == data[i + k]:
                    k += 1
                if k > m:
                    m, dist = k, i - start
        step = m if m * 9 > cost else 1
        for k in range(i, min(i + step, n - 2)):
            seen.setdefault(data[k:k + 3], []).append(k)
        if m * 9 > cost:
            bits.write(1, 1)
            bits.write(dist, move_bits)
            bits.write(m, size_bits)
            i += m
        else:
            bits.write(0, 1)
            bits.write(data[i], 8)
            i += 1
    return bits.bytes()


def card_data(blob: bytes, card_type: int, region="jp+") -> bytes:
    if len(blob) > BIN - 0x0C:
        raise ValueError("data needs %d bytes; one strip holds %d" % (len(blob), BIN - 0x0C))
    head = bytearray([0x50 + REGIONS[region], card_type << 4, 0, 0, 0, 0, 0, 0x02, 0, 0, 0, 0])
    size = len(blob) * 2
    head[4] = (1 << 5) + 2
    head[5] = size & 0xFF
    head[6] = size >> 8
    head[8] = 0x02 if region != "jp" else 0
    card = bytearray(BIN)
    card[:0x0C] = head
    card[0x0C:0x0C + len(blob)] = blob
    return bytes(card)


DOTS_W, DOTS_H = BLOCKS * 35 + 9, 44


def address_bars(first, count):
    out = {}
    a0, a1 = 0, 0x3FF
    for i in range(1, first + count + 1):
        base = 0x769
        a0 = a1
        a1 = a0 ^ ((i & -i) * base)
        mask, bits = 0x1FFF, 0x651
        while bits > 0:
            if i & mask == 0:
                if bits & 1:
                    a1 ^= base
                base <<= 1
            mask >>= 1
            bits >>= 1
        out[i - 1] = a0
        out[i] = a1
    return out


def dot_grid(raw: bytes):
    """The strip as printed: a DOTS_W x DOTS_H grid of booleans, one per dot at 300 dpi."""
    assert len(raw) == RAW
    grid = [[False] * DOTS_W for _ in range(DOTS_H)]

    def dot(x, y):
        grid[y][x] = True

    first = raw[BLOCK + 1]
    bars = address_bars(first, BLOCKS + 1)
    for j in range(BLOCKS + 1):
        for y0 in (2, 37):
            x0 = j * 35 + 2
            for i in range(1, 4):
                for k in range(1, 4):
                    dot(x0, y0 + k)
                    dot(x0 + 4, y0 + k)
                    dot(x0 + i, y0 + k)
                    dot(x0 + i, y0)
                    dot(x0 + i, y0 + 4)
    for j in range(BLOCKS):
        for side, addr in ((j, bars[j + first]), (j + 1, bars[j + first + 1])):
            dot(side * 35 + 4, 9)
            for i in range(16):
                if addr >> i & 1:
                    dot(side * 35 + 4, 33 - i)
        for i in range(6):
            for y in (4, 39):
                dot(j * 35 + 10 + i * 2, y)
                dot(j * 35 + 23 + i * 2, y)
        bits = []
        for b in raw[j * BLOCK:(j + 1) * BLOCK]:
            for sym in (MODULATE[b >> 4], MODULATE[b & 15]):
                bits += [sym >> s & 1 for s in range(4, -1, -1)]
        it = iter(bits)
        for y in range(3):
            for k in range(26):
                if next(it):
                    dot(j * 35 + 9 + k, y + 6)
        for y in range(26):
            for k in range(34):
                if next(it):
                    dot(j * 35 + 5 + k, y + 9)
        for y in range(3):
            for k in range(26):
                if next(it):
                    dot(j * 35 + 9 + k, y + 35)
    return grid


def dots_png(raw: bytes, scale=4) -> bytes:
    """A 1-bit PNG of the strip; scale 1 is 300 dpi, 4 is 1200 dpi (each dot a filled square)."""
    import zlib
    grid = dot_grid(raw)
    w, h = DOTS_W * scale, DOTS_H * scale
    rows = bytearray()
    for line in grid:
        bits = [1 - int(v) for v in line for _ in range(scale)]
        packed = bytearray(b"\0")
        for i in range(0, w, 8):
            byte = 0
            for k in range(8):
                byte = byte << 1 | (bits[i + k] if i + k < w else 1)
            packed.append(byte)
        rows += bytes(packed) * scale

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    dpm = int(300 * scale / 0.0254)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 1, 0, 0, 0, 0))
            + chunk(b"pHYs", struct.pack(">IIB", dpm, dpm, 1)) + chunk(b"IDAT", zlib.compress(bytes(rows), 9))
            + chunk(b"IEND", b""))


def dots_pdf(raws, title="e-Reader strips") -> bytes:
    """A4 PDF with each strip at its true size (dots at 300 dpi, 989 dots = 83.7 mm wide)."""
    import zlib
    objs = []
    page_w, page_h = 595.28, 841.89
    images, draws = [], []
    for n, raw in enumerate(raws):
        grid = dot_grid(raw)
        data = bytearray()
        for line in grid:
            byte, k = 0, 0
            for v in line:
                byte = byte << 1 | (0 if v else 1)
                k += 1
                if k == 8:
                    data.append(byte)
                    byte, k = 0, 0
            if k:
                data.append(byte << (8 - k) | ((1 << (8 - k)) - 1))
        images.append(zlib.compress(bytes(data), 9))
        w_pt, h_pt = DOTS_W * 72 / 300, DOTS_H * 72 / 300
        x = (page_w - w_pt) / 2
        y = page_h - 72 - n * (h_pt + 36) - h_pt
        draws.append("q %.3f 0 0 %.3f %.3f %.3f cm /I%d Do Q" % (w_pt, h_pt, x, y, n))
    content = "\n".join(draws).encode()
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objs.append(b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>")
    xobjs = " ".join("/I%d %d 0 R" % (n, 5 + n) for n in range(len(images)))
    objs.append(("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %.2f %.2f] /Contents 4 0 R "
                 "/Resources << /XObject << %s >> >> >>" % (page_w, page_h, xobjs)).encode())
    objs.append(b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream")
    for img in images:
        objs.append(b"<< /Type /XObject /Subtype /Image /Width %d /Height %d /ColorSpace /DeviceGray "
                    b"/BitsPerComponent 1 /Filter /FlateDecode /Interpolate false /Length %d >>\nstream\n"
                    % (DOTS_W, DOTS_H, len(img)) + img + b"\nendstream")
    out = bytearray(b"%PDF-1.4\n")
    offs = []
    for i, o in enumerate(objs):
        offs.append(len(out))
        out += b"%d 0 obj\n" % (i + 1) + o + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for o in offs:
        out += b"%010d 00000 n \n" % o
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
    return bytes(out)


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
    grid = dot_grid(raw)
    assert len(grid) == DOTS_H and len(grid[0]) == DOTS_W and grid[4][2 + 1] and dots_pdf([raw]).startswith(b"%PDF")
    for sample in (bytes(range(256)) * 3, b"\0" * 2000, payload, bytes([1, 2]) * 700 + payload[:100]):
        assert hal_unpack(hal_pack(sample)) == sample
        assert vpk_unpack(vpk_pack(sample)) == sample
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
    m.add_argument("--vpk", action="store_true")
    d = sub.add_parser("decode")
    d.add_argument("raw")
    d.add_argument("-o", required=True)
    s = sub.add_parser("dots")
    s.add_argument("raw")
    s.add_argument("-o", required=True)
    s.add_argument("--scale", type=int, default=4)
    sub.add_parser("selftest")
    a = ap.parse_args(argv)
    if a.cmd == "selftest":
        selftest()
        return
    if a.cmd == "make":
        payload = open(a.payload, "rb").read()
        if a.vpk:
            payload = vpk_pack(payload)
        cards = card_bins(payload, a.type, a.region, a.title, a.packed or a.vpk)
        for i, card in enumerate(cards):
            name = a.o if len(cards) == 1 else a.o.replace(".raw", "") + "-%02d.raw" % (i + 1)
            raw = bin_to_raw(card)
            open(name, "wb").write(raw)
            if a.bin:
                open(a.bin if len(cards) == 1 else a.bin.replace(".bin", "") + "-%02d.bin" % (i + 1), "wb").write(card)
            print("%s: payload %d bytes, strip %d of %d, %d bytes" % (name, len(payload), i + 1, len(cards), len(raw)))
    elif a.cmd == "decode":
        card, fixed = raw_to_bin(open(a.raw, "rb").read())
        open(a.o, "wb").write(card)
        print("%s: %d bytes, %d symbols corrected" % (a.o, len(card), fixed))
    elif a.cmd == "dots":
        raw = open(a.raw, "rb").read()
        if a.o.endswith(".pdf"):
            open(a.o, "wb").write(dots_pdf([raw]))
            print("%s: A4, strip %.1f x %.1f mm at 300 dpi" % (a.o, DOTS_W * 25.4 / 300, DOTS_H * 25.4 / 300))
        else:
            open(a.o, "wb").write(dots_png(raw, a.scale))
            print("%s: %d x %d dots, %d dpi" % (a.o, DOTS_W, DOTS_H, 300 * a.scale))


if __name__ == "__main__":
    main()
