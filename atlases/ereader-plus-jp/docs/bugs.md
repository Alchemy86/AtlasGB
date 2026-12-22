# Bugs and oddities — Card e-Reader+ (Japan)

[← e-Reader+ JP](../README.md) · [memory](memory.md) · [scan flow and apps](scan-and-apps.md)

Each entry says what class of evidence stands behind it. **No cartridge crash or logic bug has been
reproduced end to end yet**; the real ones below are one factual error in our own earlier notes and
leftovers that are present in the image.

| # | finding | evidence class | status |
|---|---|---|---|
| 1 | The first-pass teardown said a saved app's entry stub is `ldr r0; bx r0`. It is `ldr r1,[pc]` then `bx r1`. | run time: first eight bytes of EWRAM after Game Start | real, corrected here |
| 2 | 1,226 bytes of an earlier, larger app remain after the end of the saved app (`0x124E0-0x12EB3`), inside the same flash sector the new app starts in. Flash only clears whole sectors, so either the write did not erase the tail or the sector was written twice. | save file | observed, **not reproduced**: no write was run |
| 3 | Developer test strings `Kingler` and `Thumb Sample` at `0x5C5E8` and `0x5C5F0`, just before the class-name block. | image | present in shipped ROM |
| 4 | A complete multiboot image with a valid header at `0x4E6A8`, named by no pointer. | image | present; whether anything reaches it is unproven |
| 5 | Class names (`ERoot`, `MakeFontBase`, `AGBComWin`, ...) kept in a shipped build: 23 names. | image | present |
| 6 | The saved-app type word is `0x0602`, not one of the three the community lists. | save file | unexplained |

## Reproducing 1

```
GBAHOST_LIB=tools/gba-observe/build/libgbahost.so tools/gba-observe/observe.py ROM SAVE --out report.json
```

then read the first eight bytes at `0x02000000` after the script's last step; the report's
`ewram_app_slot` row passes only if they are `00 10 9F E5 11 FF 2F E1`.

## Reproducing 2

Inspect the save: sector `0x12000` holds non-`FF` bytes up to `0x12EB3` while the app ends at
`0x124E0`. To make it a confirmed bug, write a second app from a card to the same slot and see
whether the tail is cleared; that needs a scan and was not run.
