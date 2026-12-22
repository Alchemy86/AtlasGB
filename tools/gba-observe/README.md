# `gba-observe`

Runs a Game Boy Advance cartridge headless on mGBA and reads memory, for atlases of GBA cartridges.

```
cmake -S mgba -B build -DBUILD_QT=OFF -DBUILD_SDL=OFF -DUSE_FFMPEG=OFF -DM_CORE_GB=OFF -DUSE_DEBUGGERS=ON
make -C build mgba
gcc -O2 -shared -fPIC -o build/libgbahost.so gbahost.c -Imgba/include -Ibuild/include -Lbuild -lmgba -Wl,-rpath,$PWD/build
GBAHOST_LIB=build/libgbahost.so python3 observe.py ROM.gba SAVE.sav --out report.json
```

`gbahost.c` is a flat C shim over mGBA's core API (open, step frames, keys, bus reads and writes,
pixels); `gbahost.py` is its ctypes wrapper. The host copies the ROM and the save to a temporary
directory, so nothing the cartridge does touches the originals. Nothing is drawn to a screen and
audio is never opened.

The ROM and save are the caller's own; none is distributed here.

## Tracing a scan

`gbatrace.c` is a second shim with the same open, frames and keys calls. It adds:
- single-stepping;
- hooks on the CPU's load and store functions, logging accesses to the e-Reader registers and one
  extra range;
- call edges, coverage, `host_queue_card` (mGBA's e-Reader card queue);
- sound read back from mGBA's buffers, to a file only.

`scanrun.py` drives six cards of our own through Read a Card, and `scanevidence.py` turns the log into
evidence tokens. `observe.py --trace-lib build/libgbatrace.so` runs both. Build:

```
cc -O2 -shared -fPIC -o build/libgbatrace.so gbatrace.c -Imgba/include -Ibuild/include -Lbuild -lmgba -Wl,-rpath,$PWD/build
```

mGBA's pixel buffer has alpha 0: set every fourth byte to `FF` before saving an image.

## Sprites from your own cartridge

`extract-sprites.py ROM.gba` uses the same library to draw every system sprite, extra sprite and
background of the e-Reader+ (Japan) through its own API, and writes them with contact sheets to the
gitignored `extracted/ereader-sprites/`. See the atlas page
[sprites and cartoons](../../atlases/ereader-plus-jp/docs/catalogue.md).
