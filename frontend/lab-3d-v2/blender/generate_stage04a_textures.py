"""
EduEquip Lab 3D V2 — Stage 4A Physically Calibrated Metal, Coating & Real Classroom Texture Generator
Generates self-contained textures in `frontend/lab-3d-v2/textures/stage04a/`:
  1. Directional vertical brushed anodized aluminum (`alum_anodized_leg_rough/norm.png`)
  2. Industrial orange-peel powder-coated steel (`powder_steel_rough/norm.png`)
  3. Fine baked enamel sheet metal (`enamel_sheet_rough/norm.png`)
  4. Fine-brushed machined stainless steel (`stainless_fine_rough/norm.png`)
  5. Mirror-chrome micro-roughness (`chrome_polished_rough.png`)
  6. Classroom 600mm warm ceramic tiles, pleated cream curtains, blackboard & safety signboard
  7. Copies approved Stage 3 decals/glass-edge/wire-gauze/contact-AO into stage04a for full isolation.
"""
import os
import shutil
import struct
import zlib
import numpy as np

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.abspath(os.path.join(THIS_DIR, ".."))
S3_TEX = os.path.join(BASE_DIR, "textures", "stage03")
OUT_DIR = os.path.join(BASE_DIR, "textures", "stage04a")
os.makedirs(OUT_DIR, exist_ok=True)


def save_png(path, arr):
    arr = np.asarray(arr)
    if arr.ndim == 2:
        h, w = arr.shape
        color_type = 0
        raw = b"".join(b"\x00" + arr[y].astype(np.uint8).tobytes() for y in range(h))
    elif arr.shape[2] == 3:
        h, w, _ = arr.shape
        color_type = 2
        raw = b"".join(b"\x00" + arr[y].astype(np.uint8).tobytes() for y in range(h))
    elif arr.shape[2] == 4:
        h, w, _ = arr.shape
        color_type = 6
        raw = b"".join(b"\x00" + arr[y].astype(np.uint8).tobytes() for y in range(h))
    else:
        raise ValueError("Unsupported array shape")

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, color_type, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def tileable_noise(h, w, freq_y, freq_x, seed=0):
    rng = np.random.default_rng(seed)
    gy = np.linspace(0, freq_y, h, endpoint=False)
    gx = np.linspace(0, freq_x, w, endpoint=False)
    iy0 = np.floor(gy).astype(int) % freq_y
    ix0 = np.floor(gx).astype(int) % freq_x
    iy1 = (iy0 + 1) % freq_y
    ix1 = (ix0 + 1) % freq_x
    fy = (gy - np.floor(gy))[:, None]
    fx = (gx - np.floor(gx))[None, :]
    sy = fy * fy * (3.0 - 2.0 * fy)
    sx = fx * fx * (3.0 - 2.0 * fx)
    grid = rng.random((freq_y, freq_x))
    v00 = grid[iy0[:, None], ix0[None, :]]
    v10 = grid[iy0[:, None], ix1[None, :]]
    v01 = grid[iy1[:, None], ix0[None, :]]
    v11 = grid[iy1[:, None], ix1[None, :]]
    return (v00 * (1 - sx) + v10 * sx) * (1 - sy) + (v01 * (1 - sx) + v11 * sx) * sy


def height_to_normal(height, strength=1.5):
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    nx = -dx
    ny = -dy
    nz = np.ones_like(height)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([(nx * inv * 0.5 + 0.5), (ny * inv * 0.5 + 0.5), (nz * inv * 0.5 + 0.5)], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def main():
    # 1. Copy approved Stage 3 textures/decals so Stage 4A is 100% self-contained
    copy_list = [
        "glass_edge_optical.png",
        "wire_gauze_albedo.png", "wire_gauze_norm.png",
        "decal_fumex_label.png", "decal_vent_display.png",
        "contact_ao_round.png", "contact_ao_rect.png",
        "leather_seat_rough.png", "leather_seat_norm.png",
        "rubber_nylon_rough.png", "rubber_nylon_norm.png",
        "plastic_pp_rough.png", "plastic_pp_norm.png",
        "epoxy_sink_rough.png", "epoxy_sink_norm.png",
        "cast_iron_rough.png", "cast_iron_norm.png",
        "floor_tile_albedo.png", "floor_tile_rough.png", "floor_tile_norm.png",
    ]
    for fn in copy_list:
        src = os.path.join(S3_TEX, fn)
        dst = os.path.join(OUT_DIR, fn)
        if os.path.exists(src):
            shutil.copyfile(src, dst)

    # 2. Tier 1: Mirror Chrome micro-roughness (0.035 - 0.055)
    n1 = tileable_noise(512, 512, 16, 16, seed=101)
    n2 = tileable_noise(512, 512, 64, 64, seed=102)
    chrome_r = 0.035 + 0.020 * (0.6 * n1 + 0.4 * n2)
    save_png(os.path.join(OUT_DIR, "chrome_polished_rough.png"), np.clip(chrome_r * 255.0, 0, 255))

    # 3. Tier 2: Directional Vertical Brushed Anodized Aluminum (Table Extrusion Legs & Arm Tubes)
    # Crisp 512x512 tileable directional vertical brushing streaks (lean GLB size + sharp anisotropy!)
    H, W = 512, 512
    v_fine = tileable_noise(H, W, 6, 192, seed=201)
    v_mid  = tileable_noise(H, W, 4, 72,  seed=202)
    v_band = tileable_noise(H, W, 2, 20,  seed=203)
    micro  = tileable_noise(H, W, 96, 96, seed=204)
    alum_h = 0.48 * v_fine + 0.28 * v_mid + 0.14 * v_band + 0.10 * micro
    # Roughness strictly in 0.24 - 0.35 physical anodized satin aluminum range!
    alum_r = 0.24 + 0.11 * alum_h
    save_png(os.path.join(OUT_DIR, "alum_anodized_leg_rough.png"), np.clip(alum_r * 255.0, 0, 255))
    save_png(os.path.join(OUT_DIR, "alum_anodized_leg_norm.png"), height_to_normal(alum_h, strength=1.8))

    # 4. Tier 3: Fine-Brushed Machined Stainless Steel (0.16 - 0.26)
    s_fine = tileable_noise(512, 512, 16, 192, seed=301)
    s_mic  = tileable_noise(512, 512, 96, 96,  seed=302)
    st_h = 0.70 * s_fine + 0.30 * s_mic
    st_r = 0.16 + 0.10 * st_h
    save_png(os.path.join(OUT_DIR, "stainless_fine_rough.png"), np.clip(st_r * 255.0, 0, 255))
    save_png(os.path.join(OUT_DIR, "stainless_fine_norm.png"), height_to_normal(st_h, strength=1.4))

    # 5. Tier 4: Electrostatic Powder-Coated Steel (Fine industrial micro-pebble normal + 0.36 - 0.46 roughness)
    p1 = tileable_noise(512, 512, 128, 128, seed=401)
    p2 = tileable_noise(512, 512, 224, 224, seed=402)
    p3 = tileable_noise(512, 512, 48,  48,  seed=403)
    pow_h = 0.45 * p1 + 0.35 * p2 + 0.20 * p3
    pow_r = 0.36 + 0.10 * pow_h
    save_png(os.path.join(OUT_DIR, "powder_steel_rough.png"), np.clip(pow_r * 255.0, 0, 255))
    save_png(os.path.join(OUT_DIR, "powder_steel_norm.png"), height_to_normal(pow_h, strength=1.45))

    # 6. Tier 5: Fine Baked Enamel Sheet Metal (Smooth satin baked enamel, 0.26 - 0.34 roughness)
    e1 = tileable_noise(512, 512, 96,  96,  seed=501)
    e2 = tileable_noise(512, 512, 192, 192, seed=502)
    e3 = tileable_noise(512, 512, 24,  24,  seed=503)
    en_h = 0.45 * e1 + 0.35 * e2 + 0.20 * e3
    en_r = 0.26 + 0.08 * en_h
    save_png(os.path.join(OUT_DIR, "enamel_sheet_rough.png"), np.clip(en_r * 255.0, 0, 255))
    save_png(os.path.join(OUT_DIR, "enamel_sheet_norm.png"), height_to_normal(en_h, strength=0.85))

    # 7. Classroom Pleated Light-Cream Drapery Curtain (Ref 4 left wall curtains!)
    ch, cw = 512, 512
    x = np.linspace(0, 1, cw, endpoint=False)[None, :]
    y = np.linspace(0, 1, ch, endpoint=False)[:, None]
    pleat = 0.5 + 0.5 * np.sin(2.0 * np.pi * x * 10.0 + 0.25 * np.sin(2.0 * np.pi * y))
    weave = tileable_noise(ch, cw, 128, 128, seed=601)
    c_shade = 0.78 + 0.20 * pleat + 0.02 * (weave - 0.5)
    c_rgb = np.stack([
        np.clip(c_shade * 224.0, 0, 255),
        np.clip(c_shade * 214.0, 0, 255),
        np.clip(c_shade * 194.0, 0, 255),
    ], axis=-1).astype(np.uint8)
    save_png(os.path.join(OUT_DIR, "curtain_pleat_albedo.png"), c_rgb)
    save_png(os.path.join(OUT_DIR, "curtain_pleat_norm.png"), height_to_normal(0.85 * pleat + 0.15 * weave, strength=4.0))

    # 8. Classroom Matte Dark-Green Sliding Blackboard Texture (subtle chalk realism)
    bh, bw = 512, 1024
    dust = tileable_noise(bh, bw, 12, 24, seed=701) * 0.6 + tileable_noise(bh, bw, 48, 96, seed=702) * 0.4
    bb = np.zeros((bh, bw, 3), dtype=np.uint8)
    bb[:, :, 0] = np.clip(28 + dust * 16, 0, 255)
    bb[:, :, 1] = np.clip(58 + dust * 22, 0, 255)
    bb[:, :, 2] = np.clip(46 + dust * 18, 0, 255)
    save_png(os.path.join(OUT_DIR, "blackboard_albedo.png"), bb)

    # 9. Wall Safety Rules Chart (Ref 4 blue-header chemistry lab poster on left pillar!)
    ph, pw = 512, 384
    poster = np.full((ph, pw, 3), 242, dtype=np.uint8)
    # Border & royal-blue header banner
    poster[0:8, :] = [48, 92, 168]; poster[-8:, :] = [48, 92, 168]
    poster[:, 0:8] = [48, 92, 168]; poster[:, -8:] = [48, 92, 168]
    poster[14:76, 14:-14] = [36, 94, 186]
    poster[38:52, 60:-60] = [245, 248, 255]  # Title bar graphic
    # Clean simulated rule lines
    for ry in range(104, 464, 28):
        poster[ry:ry + 6, 36:50] = [36, 94, 186]
        line_end = pw - 42 - ((ry * 17) % 64)
        poster[ry + 1:ry + 5, 62:line_end] = [72, 82, 96]
    save_png(os.path.join(OUT_DIR, "safety_poster_albedo.png"), poster)

    print("Stage 4A textures generated successfully in:", OUT_DIR)


if __name__ == "__main__":
    main()
