#!/usr/bin/env python3
"""Build our own tiny e-Reader GBA payloads: an animation and a mini game.

usage: tools/ecard_demos.py OUTDIR   (needs keystone-engine; writes anim.bin, game.bin)
Then: tools/ecard.py make OUTDIR/anim.bin --vpk -o anim.raw
All art, sound and code here are ours. The payloads run at 0x02000000 from a scanned card.
"""
import os
import struct
import sys

import keystone

BALL = [
    "......2222......",
    "....22333322....",
    "...2333333332...",
    "..233333333332..",
    ".23333333333332.",
    ".23333333333332.",
    "2333333333333332",
    "2222222442222222",
    "2111111441111112",
    "2111111111111112",
    ".21111111111112.",
    ".21111111111112.",
    "..211111111112..",
    "...2111111112...",
    "....22111122....",
    "......2222......",
]
SQUASH = [
    "................",
    "................",
    "................",
    "................",
    "....22222222....",
    "..223333333322..",
    ".23333333333332.",
    "2333333333333332",
    "2222222442222222",
    "2111111441111112",
    "2111111111111112",
    "2111111111111112",
    ".21111111111112.",
    "..221111111122..",
    "....22222222....",
    "................",
]
PADDLE = ["22222222222222222222222222222222", "25555555555555555555555555555552",
          "25555555555555555555555555555552", "22222222222222222222222222222222"] + ["." * 32] * 4
BALL8 = ["..2222..", ".233332.", "23333332", "22244222", "21144112", "21111112", ".211112.", "..2222.."]
DOT = ["..55....", ".5555...", "555555..", ".5555...", "..55....", "........", "........", "........"]
PAL = [0x0000, 0x7FFF, 0x0000, 0x001F, 0x4A52, 0x03E0, 0x7C00, 0x7FE0,
       0, 0, 0, 0, 0, 0, 0, 0]


def tiles(rows, w, h):
    out = bytearray()
    for ty in range(h // 8):
        for tx in range(w // 8):
            for y in range(8):
                v = 0
                for x in range(8):
                    c = rows[ty * 8 + y][tx * 8 + x]
                    v |= (0 if c == "." else int(c)) << (4 * x)
                out += struct.pack("<I", v)
    return bytes(out)


def words(data):
    data = data + bytes(-len(data) % 4)
    return "\n".join(".word 0x%08X" % w for w in struct.unpack("<%dI" % (len(data) // 4), data))


COMMON = """
    b main
beep: ldr r1, =0xF780
    strh r1, [r12, #0x62]
    orr r0, r0, #0x8000
    strh r0, [r12, #0x64]
    bx lr
main:
    mov r12, #0x04000000
    mov r0, #0
    str r0, [r12, #0x208]
    mov r0, #0x80
    strh r0, [r12, #0x84]
    ldr r0, =0x1177
    strh r0, [r12, #0x80]
    mov r0, #2
    strh r0, [r12, #0x82]
    adr r1, pal
    ldr r2, =0x05000200
    mov r3, #8
cpal: ldr r0, [r1], #4
    str r0, [r2], #4
    subs r3, r3, #1
    bne cpal
    ldr r0, =0x2D6B
    mov r2, #0x05000000
    strh r0, [r2]
    adr r1, art
    ldr r2, =0x06010000
    mov r3, #ARTWORDS
cart: ldr r0, [r1], #4
    str r0, [r2], #4
    subs r3, r3, #1
    bne cart
    mov r2, #0x07000000
    mov r0, #0x200
    mov r3, #128
hide: strh r0, [r2], #8
    subs r3, r3, #1
    bne hide
    mov r0, #0
    strh r0, [r12, #0x50]
    strh r0, [r12, #0x4C]
    ldr r0, =0x1040
    strh r0, [r12]
"""

VSYNC = """
vs1: ldrh r0, [r12, #6]
    cmp r0, #160
    bne vs1
"""
VEND = """
vs2: ldrh r0, [r12, #6]
    cmp r0, #160
    beq vs2
"""

ANIM = COMMON + """
    mov r4, #0x1400
    mov r5, #0x0A00
    mov r6, #0x180
    mov r7, #0
loop:""" + VSYNC + """
    add r7, r7, #0x20
    add r4, r4, r6
    add r5, r5, r7
    cmp r4, #0xE000
    blt nx1
    rsb r6, r6, #0
    mov r4, #0xE000
    mov r0, #0x600
    bl beep
nx1:
    cmp r4, #0
    bge nx2
    rsb r6, r6, #0
    mov r4, #0
    mov r0, #0x600
    bl beep
nx2:
    mov r8, #0
    cmp r5, #0x9000
    blt draw
    mov r5, #0x9000
    mvn r7, #0x4F0
    mov r8, #4
    mov r0, #0x700
    bl beep
draw:
    mov r2, #0x07000000
    mov r0, r5, lsr #8
    strh r0, [r2]
    mov r0, r4, lsr #8
    orr r0, r0, #0x4000
    strh r0, [r2, #2]
    strh r8, [r2, #4]
""" + VEND + """
    b loop
"""

GAME = COMMON + """
    mov r4, #104
    mov r5, #100
    mov r6, #0
    mov r7, #0x100
    mov r8, #0
    ldr r9, =0x1234567
loop:""" + VSYNC + """
    add r1, r12, #0x100
    ldrh r0, [r1, #0x30]
    tst r0, #0x10
    addeq r4, r4, #3
    tst r0, #0x20
    subeq r4, r4, #3
    cmp r4, #0
    movlt r4, #0
    cmp r4, #208
    movgt r4, #208
    add r6, r6, r7
    cmp r6, #0x8800
    blt draw
    add r0, r5, #8
    cmp r0, r4
    ble miss
    add r0, r4, #32
    cmp r5, r0
    bge miss
    add r8, r8, #1
    cmp r8, #28
    movgt r8, #28
    add r7, r7, #0x18
    mov r0, #0x780
    bl beep
    b again
miss:
    mov r8, #0
    mov r7, #0x100
    mov r0, #0x200
    bl beep
again:
    mov r6, #0
    ldr r0, =1103515245
    mul r1, r9, r0
    ldr r0, =12345
    add r9, r1, r0
    mov r0, r9, lsr #24
    mov r1, #232
    mul r5, r0, r1
    mov r5, r5, lsr #8
draw:
    mov r2, #0x07000000
    mov r0, r6, lsr #8
    strh r0, [r2]
    strh r5, [r2, #2]
    mov r0, #8
    strh r0, [r2, #4]
    mov r0, #0x4000
    orr r0, r0, #144
    strh r0, [r2, #8]
    orr r0, r4, #0x4000
    strh r0, [r2, #10]
    mov r0, #12
    strh r0, [r2, #12]
    add r2, r2, #16
    mov r3, #0
score:
    cmp r3, r8
    movge r0, #0x200
    movlt r0, #2
    strh r0, [r2]
    mov r0, r3, lsl #3
    add r0, r0, #4
    strh r0, [r2, #2]
    mov r0, #16
    strh r0, [r2, #4]
    add r2, r2, #8
    add r3, r3, #1
    cmp r3, #28
    blt score
""" + VEND + """
    b loop
"""


def build(src, art):
    ks = keystone.Ks(keystone.KS_ARCH_ARM, keystone.KS_MODE_ARM)
    src = src.replace("ARTWORDS", str(len(art) // 4))
    full = src + "\n.ltorg\npal:\n" + words(b"".join(struct.pack("<H", c) for c in PAL)) + "\nart:\n" + words(art) + "\n"
    enc, _ = ks.asm(full, 0x02000000)
    return bytes(enc)


def main(out):
    os.makedirs(out, exist_ok=True)
    anim_art = tiles(BALL, 16, 16) + tiles(SQUASH, 16, 16)
    game_art = (tiles(BALL, 16, 16) + tiles(SQUASH, 16, 16) + tiles(BALL8, 8, 8)
                + bytes(96) + tiles(PADDLE, 32, 8) + tiles(DOT, 8, 8))
    for name, src, art in (("anim", ANIM, anim_art), ("game", GAME, game_art)):
        code = build(src, art)
        open(os.path.join(out, name + ".bin"), "wb").write(code)
        print(name, len(code), "bytes")


main(sys.argv[1])
