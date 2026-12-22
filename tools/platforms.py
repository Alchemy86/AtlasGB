"""The address spaces an atlas can be about, one entry per `platform` in `meta.json`.

An atlas names its platform; every tool reads the regions, the storage set and the
completeness rule from here instead of keeping its own copy. A platform that is not
listed is a change to this file, not to a tool.
"""

from __future__ import annotations

GAME_BOY = {
    "regions": {
        "VRAM": (0x8000, 0x9FFF),
        "SRAM": (0xA000, 0xBFFF),
        "WRAM0": (0xC000, 0xDFFF),
        "HRAM": (0xFF80, 0xFFFE),
        "ROM0": (0x0000, 0x3FFF),
        "ROMX": (0x4000, 0x7FFF),
    },
    "complete": ("WRAM0", "HRAM"),
    "storage": ("VRAM", "SRAM", "WRAM0", "HRAM"),
    "rom": ("ROM0", "ROMX"),
    "addr_digits": 4,
    "pages": "generated",
}

GAME_BOY_ADVANCE = {
    "regions": {
        "EWRAM": (0x02000000, 0x0203FFFF),
        "IWRAM": (0x03000000, 0x03007FFF),
        "IO": (0x04000000, 0x040003FE),
        "PALETTE": (0x05000000, 0x050003FF),
        "GVRAM": (0x06000000, 0x06017FFF),
        "OAM": (0x07000000, 0x070003FF),
        "ROM": (0x08000000, 0x09FFFFFF),
        "CARTIO": (0x0DF80000, 0x0E00FFFF),
        "SAVE": (0x00000000, 0x0001FFFF),
    },
    "complete": (),
    "storage": ("EWRAM", "IWRAM", "IO", "CARTIO", "PALETTE", "GVRAM", "OAM", "SAVE"),
    "rom": ("ROM",),
    "addr_digits": 8,
    "pages": "handwritten",
}

PLATFORMS = {"Game Boy": GAME_BOY, "Game Boy Advance": GAME_BOY_ADVANCE}


def of(atlas) -> dict:
    name = atlas.meta.get("platform", "Game Boy")
    if name not in PLATFORMS:
        raise SystemExit(f"{atlas.id}: platform {name!r} is not in tools/platforms.py")
    return PLATFORMS[name]


def all_regions() -> list[str]:
    seen: list[str] = []
    for p in PLATFORMS.values():
        for r in p["regions"]:
            if r not in seen:
                seen.append(r)
    return seen
