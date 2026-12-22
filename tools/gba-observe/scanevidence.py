"""Evidence tokens for the scan-path rows, from cards scanned by scanrun.py.

`live` on code means the address was called or the instruction ran in the overlay the row
belongs to; on a register, that the cartridge read or wrote it during the scan. `inv` means a
named comparison held (see the e-Reader atlas's method page).
"""

from __future__ import annotations

import struct

from scanrun import GBA_MARKER, OVERLAYS, PHASE, scan_runs

GF_POLY = 0x187
MOD = [0x00, 0x01, 0x02, 0x12, 0x04, 0x05, 0x06, 0x16, 0x08, 0x09, 0x0A, 0x14, 0x0C, 0x0D, 0x11, 0x10]


def gf_tables():
    exp, log = bytearray(256), bytearray(256)
    x = 1
    for i in range(255):
        exp[i] = x
        log[x] = i
        x <<= 1
        if x & 0x100:
            x ^= GF_POLY
    log[0] = 0xFF
    return bytes(exp), bytes(log)


def called(run, target, phase=None):
    return any(e[1] == target and (phase is None or e[2] == phase) for e in run["edges"])


def ran_at(run, lo, hi, phase=None):
    return any(lo <= (a[0] & ~1) < hi and (phase is None or a[3] == phase) for a in run["acc"])


def touched(run, lo, hi):
    return any(lo <= a[1] < hi for a in run["acc"])


def similar(a, b, share=0.99):
    return len(a) == len(b) and sum(x == y for x, y in zip(a, b)) >= share * len(a)


def scan_evidence(lib, rom_path, sav_path, rom, sav):
    out = scan_runs(lib, rom_path, sav_path, rom)
    g, z, n, p, t = out["gba"], out["z80"], out["nes"], out["picross"], out["attack"]
    snap = g["snap"]
    B, C = PHASE["B"], PHASE["C"]
    v = {}

    def add(sym, ok, tok):
        if ok:
            v.setdefault(sym, []).append(tok)

    add("ewram_scan_raw", snap.get("raw") == g["raw"], "inv")
    add("ewram_card_data", snap.get("card", b"")[0x2D:] == g["card"][0x2D:], "inv")
    add("ewram_app_slot", g["app"] == GBA_MARKER and g["ran"], "live")
    ovs = {"A": snap.get("ovA", b""), "B": snap.get("ovB", b""), "C": snap.get("ovC", b"")}
    for k, (lo, hi) in OVERLAYS.items():
        ok = bool(ovs[k]) and similar(ovs[k], rom[lo:lo + len(ovs[k])])
        add("iwram_overlay_" + k.lower(), ok, "inv")
        add("rom_overlay_" + k.lower(), ok, "inv")
    exp, log = gf_tables()
    gf = snap.get("gf", b"")
    add("iw_gf_exp", gf[:255] == exp[:255], "inv")
    add("iw_gf_log", gf[0x100:0x200] == log, "inv")
    polys = struct.unpack_from("<10I", rom, 0x6C74DC)
    add("iw_gf_polys", polys[7] == GF_POLY & 0xFF and gf[:255] == exp[:255], "inv")
    add("rom_gf_polys", polys[7] == GF_POLY & 0xFF and gf[:255] == exp[:255], "inv")
    table = rom[0x6C2F1C:0x6C2F1C + 0x400]
    demod_ok = all(table[MOD[b >> 4] << 5 | MOD[b & 15]] == b for b in range(256))
    copied = ovs["B"][0x6228:0x6628] == table
    add("rom_demod_table", demod_ok, "inv")
    add("iw_scan_demod_table", demod_ok and copied, "inv")
    add("iw_scan_gf32_table", ovs["B"][0x6668:0x6698] == rom[0x6C335C:0x6C338C], "inv")
    add("rom_gf32_tables", ovs["B"][0x6668:0x6698] == rom[0x6C335C:0x6C338C], "inv")
    add("iw_scan_reset_site", ran_at(g, 0x030002F4, 0x03000308, B), "live")
    add("iw_scan_dma_site", ran_at(g, 0x03000508, 0x0300050C, B), "live")
    add("iw_scan_lineflag_site", ran_at(g, 0x03000620, 0x03000648, B), "live")
    add("iw_scan_brightness_site", ran_at(g, 0x03001F1C, 0x03001F3C, B), "live")
    add("iw_scan_threshold_site", ran_at(g, 0x030022D8, 0x03002338, B), "live")
    add("iw_scan_camera_serial", ran_at(g, 0x03002C30, 0x03002FB0, B), "live")
    add("iw_scan_block", called(g, 0x0300418C, B), "live")
    add("iw_scan_demod_block", called(g, 0x030054D8, B), "live")
    for sym, addr in (("iw_rs_entry", 0x03000000), ("iw_rs_decode_strip", 0x03001A6C), ("iw_rs_helper", 0x03001EB4),
                      ("iw_rs_deinterleave", 0x03002AA8), ("iw_gf_init", 0x03002E40), ("iw_rs_root_table", 0x03002EFC),
                      ("iw_rs_codeword", 0x03002F7C), ("iw_gf_mul_exp", 0x0300375C), ("iw_rs_syndrome", 0x030037B4)):
        add(sym, called(g, addr, C), "live")
    for sym, lo, hi in (("ER_RESET", 0x0DFA0000, 0x0DFA0002), ("ER_SCANLINE", 0x0DFC0000, 0x0DFC0028),
                        ("ER_BLOCK_MAX", 0x0DFC0028, 0x0DFC0088), ("ER_DARKEST", 0x0DFC0088, 0x0DFC0089),
                        ("ER_THRESHOLDS", 0x0E00FF80, 0x0E00FFB0), ("ER_CTRL0", 0x0E00FFB0, 0x0E00FFB1),
                        ("ER_CTRL1", 0x0E00FFB1, 0x0E00FFB2), ("ER_LED", 0x0E00FFB2, 0x0E00FFB4)):
        add(sym, touched(g, lo, hi), "live")
    wrote = {(a[1], a[6] & 0xFF) for a in g["acc"] if a[2] == 0x18}
    add("save_cal_led", (0x0E00FFB2, sav[0xD048]) in wrote and (0x0E00FFB3, sav[0xD049]) in wrote, "live")
    for base in (0xD000, 0xE000):
        blk = bytearray(sav[base:base + 0x1000])
        stored = struct.unpack_from("<H", blk, 0x14)[0]
        blk[0x14:0x16] = b"\0\0"
        x = sum(struct.unpack("<2048H", blk))
        if (~(x + (x >> 16))) & 0xFFFF != stored:
            break
    else:
        v.setdefault("save_cal_checksum", []).append("inv")
    add("save_cal_magic", sav[0xD000:0xD012] == b"Card-E Reader 2001" and sav[0xE000:0xE012] == sav[0xD000:0xD012], "inv")
    for sym, addr in (("fn_load_overlay_c", 0x08009A65), ("fn_load_overlay_b", 0x08009A9D),
                      ("fn_load_overlay_a", 0x08009AD5), ("fn_load_overlay_a_reset", 0x08009B11),
                      ("fn_is_gba_payload", 0x08017D21), ("fn_unpack_gba", 0x08018EE9)):
        add(sym, any(called(r, addr) for r in (g, z, n, p, t)), "live")
    add("iw_z80_step", called(z, 0x030001A0), "live")
    add("iw_z80_op_halt", called(z, 0x030002DC), "live")
    add("iw_z80_optable", called(z, 0x030002DC), "live")
    add("rom_z80_optable", called(z, 0x030002DC), "live")
    add("site_z80_frame", any(e[0] == 0x08018DD3 for e in z["edges"]), "live")
    add("fn_unpack_other", called(z, 0x08018FC1) or called(n, 0x08018FC1), "live")
    add("iw_nes_optable", touched(n, 0x030000C8, 0x030004C8), "live")
    add("iw_nes_vectors", touched(n, 0x030000A8, 0x030000C8), "live")
    add("fn_launch_nes", called(n, 0x080280CD), "live")
    add("rom_nes_module", called(n, 0x0854FA24), "live")
    main = called(p, 0x0803FCFD)
    add("fn_picross_main", main, "live")
    add("rom_picross_code", main, "live")
    args = struct.unpack_from("<4H", p["globals"], 2)
    add("ewram_picross_args", args[:3] == (1, 1, 0x2FD), "live")
    add("rom_picross_text", touched(p, 0x0833E8E8, 0x0833FCCC), "live")
    add("rom_picross_records", touched(p, 0x0833FCCC, 0x083400CC), "live")
    k = out["vpk"]
    add("iw_vpk_unpack", k["ran"] and called(k, 0x03004980), "live")
    add("fn_vpk_unpack_veneer", k["ran"] and called(k, 0x0800537D), "live")
    add("fn_jump_app", called(g, 0x08039A01) and any(e[0] == 0x080544B1 and e[1] == 0x02000000 for e in g["edges"]), "live")
    add("fn_hal_unpack", called(t, 0x0802D199), "live")
    add("ewram_attack_data", t["ram"][:0x810] == t["dec"][:0x810], "inv")
    add("fn_attack_text", called(t, 0x08035499), "live")
    for sym, addr in (("fn_attack_resolve", 0x08037351), ("fn_attack_record", 0x08036BE1),
                      ("fn_techanim_ctor", 0x080377B5), ("fn_damageanim_ctor", 0x08037E5D),
                      ("fn_spstateanim_ctor", 0x08037A2D)):
        add(sym, called(t, addr), "live")
    c = out["cartoon"]
    for sym, addr in (("fn_api_rst0", 0x08022CE1), ("fn_api_rst8", 0x08022CB9), ("fn_sprite_lookup", 0x0801E435),
                      ("fn_create_system_sprite", 0x0801F9B5), ("fn_load_system_bg", 0x0801E88D),
                      ("fn_play_system_sound", 0x08017AD1)):
        add(sym, called(c, addr), "live")
    add("tbl_system_sprites", called(c, 0x0801E435) and called(c, 0x0801F9B5), "live")
    add("tbl_scenes", called(c, 0x0801E88D), "live")
    add("tbl_api_rst0", called(c, 0x08022CE1), "live")
    add("tbl_api_rst8", called(c, 0x08022CB9), "live")
    m = out["multi"]
    add("ewram_app_slot", m["ran"] and m["app"] == m["payload"], "inv")
    return v
