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
