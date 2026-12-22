import ctypes as C
import os
import shutil
import tempfile

KEYS = {"A": 1, "B": 2, "SELECT": 4, "START": 8, "RIGHT": 16, "LEFT": 32, "UP": 64, "DOWN": 128, "R": 256, "L": 512}

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.environ.get("GBAHOST_LIB", os.path.join(HERE, "build", "libgbahost.so"))


class Host:
    def __init__(self, rom, save=None):
        self.lib = C.CDLL(LIB)
        L = self.lib
        for n in ("host_read8", "host_read16", "host_read32", "host_frame", "host_width", "host_height"):
            getattr(L, n).restype = C.c_uint32
        self.dir = tempfile.mkdtemp(prefix="gbahost-", dir=os.environ.get("GBAHOST_TMP"))
        self.rom = os.path.join(self.dir, "game.gba")
        shutil.copyfile(rom, self.rom)
        if save:
            shutil.copyfile(save, os.path.join(self.dir, "game.sav"))
        r = L.host_open(self.rom.encode())
        if r:
            raise RuntimeError("open failed %d" % r)

    def frames(self, n):
        self.lib.host_frames(n)

    def hold(self, keys, n):
        mask = 0
        for k in keys:
            mask |= KEYS[k]
        self.lib.host_keys(mask)
        self.frames(n)
        self.lib.host_keys(0)

    def press(self, key, hold=4, wait=20):
        self.hold([key], hold)
        self.frames(wait)

    def r8(self, a):
        return self.lib.host_read8(a)

    def r16(self, a):
        return self.lib.host_read16(a)

    def r32(self, a):
        return self.lib.host_read32(a)

    def w8(self, a, v):
        self.lib.host_write8(a, v)

    def w16(self, a, v):
        self.lib.host_write16(a, v)

    def w32(self, a, v):
        self.lib.host_write32(a, v)

    def read(self, a, n):
        b = (C.c_uint8 * n)()
        self.lib.host_read(a, b, n)
        return bytes(b)

    def frame(self):
        return self.lib.host_frame()

    def close(self):
        self.lib.host_close()
        shutil.rmtree(self.dir, ignore_errors=True)


def write_png(path, width, height, rgba):
    import struct
    import zlib

    raw = bytearray()
    for y in range(height):
        raw.append(0)
        row = rgba[y * width * 4:(y + 1) * width * 4]
        for x in range(width):
            p = row[x * 4:x * 4 + 4]
            raw += bytes((p[0], p[1], p[2]))

    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw))) + chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)


def shot(host, path):
    w, h = host.lib.host_width(), host.lib.host_height()
    buf = (C.c_uint8 * (w * h * 4))()
    host.lib.host_pixels(buf)
    write_png(path, w, h, bytes(buf))
