"""
EduEquip Lab 3D V2 — Stage 3 Physical-Scale PBR Texture Generator
Generates clean, tileable, millimeter-calibrated PBR maps (Albedo / Roughness / Normal)
for newly-built modern school chemistry laboratory surfaces into:
  frontend/lab-3d-v2/textures/stage03/

Uses pure numpy + zlib PNG encoding (zero external pip dependencies; runs natively in Blender Python).
"""
import os
import math
import zlib
import struct
import numpy as np

OUT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "textures", "stage03"))
os.makedirs(OUT_DIR, exist_ok=True)


def save_png(path, arr):
    """Save HxW (grayscale) or HxWx3 (RGB) or HxWx4 (RGBA) uint8 numpy array as valid PNG."""
    arr = np.ascontiguousarray(arr, dtype=np.uint8)
    if arr.ndim == 2:
        h, w = arr.shape
        color_type = 0
        raw = b"".join(b"\x00" + arr[y].tobytes() for y in range(h))
    elif arr.ndim == 3 and arr.shape[2] == 3:
        h, w, _ = arr.shape
        color_type = 2
        raw = b"".join(b"\x00" + arr[y].tobytes() for y in range(h))
    elif arr.ndim == 3 and arr.shape[2] == 4:
        h, w, _ = arr.shape
        color_type = 6
        raw = b"".join(b"\x00" + arr[y].tobytes() for y in range(h))
    else:
        raise ValueError(f"Unsupported shape {arr.shape}")

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, color_type, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def tileable_fbm(w, h, octaves=(4, 8, 16, 32), weights=(0.45, 0.30, 0.17, 0.08), seed=42, stretch_x=1.0, stretch_y=1.0):
    """Fast FFT-free periodic bilinear value noise fBM in [0, 1]."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    yy = np.linspace(0, 1, h, endpoint=False, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, w, endpoint=False, dtype=np.float32)[None, :]
    w_sum = 0.0
    for oct_n, wt in zip(octaves, weights):
        nx = max(2, int(round(oct_n * stretch_x)))
        ny = max(2, int(round(oct_n * stretch_y)))
        grid = rng.random((ny, nx), dtype=np.float32)
        fx = xx * nx
        fy = yy * ny
        x0 = np.floor(fx).astype(np.int32) % nx
        y0 = np.floor(fy).astype(np.int32) % ny
        x1 = (x0 + 1) % nx
        y1 = (y0 + 1) % ny
        tx = fx - np.floor(fx)
        ty = fy - np.floor(fy)
        # Smoothstep interpolation
        sx = tx * tx * (3.0 - 2.0 * tx)
        sy = ty * ty * (3.0 - 2.0 * ty)
        v00 = grid[y0, x0]
        v10 = grid[y0, x1]
        v01 = grid[y1, x0]
        v11 = grid[y1, x1]
        v0 = v00 * (1.0 - sx) + v10 * sx
        v1 = v01 * (1.0 - sx) + v11 * sx
        acc += (v0 * (1.0 - sy) + v1 * sy) * wt
        w_sum += wt
    acc /= max(w_sum, 1e-6)
    return np.clip(acc, 0.0, 1.0)


def height_to_normal(height_f, strength=1.0):
    """Converts periodic scalar height map [0,1] into OpenGL tangent-space RGB normal map."""
    dx = (np.roll(height_f, -1, axis=1) - np.roll(height_f, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(height_f, -1, axis=0) - np.roll(height_f, 1, axis=0)) * 0.5 * strength
    nx = -dx
    ny = -dy
    nz = np.ones_like(height_f)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([(nx * inv * 0.5 + 0.5), (ny * inv * 0.5 + 0.5), (nz * inv * 0.5 + 0.5)], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def save_rough(name, rough_f):
    save_png(os.path.join(OUT_DIR, name), np.clip(rough_f * 255.0, 0, 255).astype(np.uint8))


def generate_all():
    S = 512

    # 1. Anodized Brushed Aluminum (directional axial brushing along V/Y)
    h_alum = tileable_fbm(S, S, octaves=(6, 18, 56, 128), weights=(0.20, 0.25, 0.35, 0.20),
                          seed=101, stretch_x=2.8, stretch_y=0.14)
    save_rough("alum_brushed_rough.png", 0.22 + h_alum * 0.12)
    save_png(os.path.join(OUT_DIR, "alum_brushed_norm.png"), height_to_normal(h_alum, strength=0.85))

    # 2. Powder-Coat Metal (subtle industrial orange-peel dimples)
    h_pow = tileable_fbm(S, S, octaves=(12, 28, 64, 128), weights=(0.20, 0.35, 0.30, 0.15), seed=102)
    save_rough("powder_coat_rough.png", 0.26 + h_pow * 0.11)
    save_png(os.path.join(OUT_DIR, "powder_coat_norm.png"), height_to_normal(h_pow, strength=0.65))

    # 3. Cast-Iron Fine Sand-Coat / Hammertone (blue retort base & black tripod)
    h_cast = tileable_fbm(S, S, octaves=(16, 40, 96, 192), weights=(0.22, 0.30, 0.30, 0.18), seed=103)
    save_rough("cast_iron_rough.png", 0.35 + h_cast * 0.15)
    save_png(os.path.join(OUT_DIR, "cast_iron_norm.png"), height_to_normal(h_cast, strength=1.45))

    # 4. Machined Stainless Steel (subtle turned sheen)
    h_ss = tileable_fbm(S, S, octaves=(8, 24, 72, 160), weights=(0.22, 0.28, 0.30, 0.20),
                        seed=104, stretch_x=0.25, stretch_y=2.2)
    save_rough("stainless_rough.png", 0.16 + h_ss * 0.10)
    save_png(os.path.join(OUT_DIR, "stainless_norm.png"), height_to_normal(h_ss, strength=0.50))

    # 5. Mirror Chrome Micro-Polish (ultra-fine 0.05-0.09 variation)
    h_chr = tileable_fbm(S, S, octaves=(4, 12, 32), weights=(0.50, 0.35, 0.15), seed=105)
    save_rough("chrome_micro_rough.png", 0.055 + h_chr * 0.035)

    # 6. Injection-Molded PP / ABS White Plastic (subtle warm satin micro-grain)
    h_pp = tileable_fbm(S, S, octaves=(18, 48, 120), weights=(0.25, 0.45, 0.30), seed=106)
    save_rough("plastic_pp_rough.png", 0.27 + h_pp * 0.10)
    save_png(os.path.join(OUT_DIR, "plastic_pp_norm.png"), height_to_normal(h_pp, strength=0.42))

    # 7. Matte Textured Nylon / Rubber Bumper & Knurled Knobs
    h_rub = tileable_fbm(S, S, octaves=(24, 64, 160), weights=(0.20, 0.45, 0.35), seed=107)
    save_rough("rubber_nylon_rough.png", 0.62 + h_rub * 0.15)
    save_png(os.path.join(OUT_DIR, "rubber_nylon_norm.png"), height_to_normal(h_rub, strength=1.25))

    # 8. Matte Epoxy Composite Lab Sink (mineral-filled fine matte speckle)
    h_ep = tileable_fbm(S, S, octaves=(16, 48, 128, 220), weights=(0.20, 0.30, 0.30, 0.20), seed=108)
    save_rough("epoxy_sink_rough.png", 0.42 + h_ep * 0.13)
    save_png(os.path.join(OUT_DIR, "epoxy_sink_norm.png"), height_to_normal(h_ep, strength=0.90))

    # 9. Lab Stool Cushion Fine Pebble Leather / Vinyl
    h_lea = tileable_fbm(S, S, octaves=(28, 72, 144), weights=(0.35, 0.45, 0.20), seed=109)
    # Enhance pebble ridges cleanly
    peb = np.sin(h_lea * math.pi * 2.5) * 0.5 + 0.5
    save_rough("leather_seat_rough.png", 0.44 + peb * 0.14)
    save_png(os.path.join(OUT_DIR, "leather_seat_norm.png"), height_to_normal(peb, strength=1.15))

    # 10. Natural Light Beech Wood (test-tube rack)
    yy = np.linspace(0, 1, S, endpoint=False, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, S, endpoint=False, dtype=np.float32)[None, :]
    warp = tileable_fbm(S, S, octaves=(3, 6, 12), weights=(0.55, 0.30, 0.15), seed=110, stretch_x=0.35, stretch_y=1.8)
    rings = np.sin((yy * 14.0 + warp * 2.4) * 2.0 * math.pi) * 0.5 + 0.5
    pores = tileable_fbm(S, S, octaves=(24, 64, 160), weights=(0.20, 0.40, 0.40), seed=111, stretch_x=0.18, stretch_y=3.5)
    wood_t = np.clip(rings * 0.72 + pores * 0.28, 0.0, 1.0)
    # Warm light European beech palette (clean newly-built lab wood)
    r_c = 186 + wood_t * 36
    g_c = 148 + wood_t * 34
    b_c = 104 + wood_t * 28
    wood_rgb = np.stack([r_c, g_c, b_c], axis=-1).clip(0, 255).astype(np.uint8)
    save_png(os.path.join(OUT_DIR, "wood_beech_albedo.png"), wood_rgb)
    save_rough("wood_beech_rough.png", 0.48 + (1.0 - wood_t) * 0.14)
    save_png(os.path.join(OUT_DIR, "wood_beech_norm.png"), height_to_normal(pores * 0.7 + rings * 0.3, strength=1.0))

    # 11. REAL See-Through Alpha-Cutout Woven Steel Wire Gauze (512px, matching wiki_wire_gauze.jpg!)
    SW = 512
    u = np.linspace(0, 1, SW, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0, 1, SW, endpoint=False, dtype=np.float32)[:, None]
    freq = 28.0  # ~28 woven steel wires across 125mm (~4.4mm pitch -> crisp close-up weave!)
    # Periodic distance to nearest wire centerline in [0, 0.5]
    du = np.abs(((u * freq) % 1.0) - 0.5)
    dv = np.abs(((v * freq) % 1.0) - 0.5)
    wire_half = 0.21  # Wire takes ~42% of pitch -> 58% real open see-through holes!
    # Smooth cylindrical wire profile across each wire
    wx = np.clip(1.0 - (du / wire_half) ** 2, 0.0, 1.0)
    wy = np.clip(1.0 - (dv / wire_half) ** 2, 0.0, 1.0)
    # Over-under plain weave height modulation!
    cell_x = np.floor(u * freq).astype(np.int32)
    cell_y = np.floor(v * freq).astype(np.int32)
    parity = ((cell_x + cell_y) & 1).astype(np.float32)
    hx = np.sqrt(wx) * (0.72 + 0.28 * parity)
    hy = np.sqrt(wy) * (0.72 + 0.28 * (1.0 - parity))
    weave_h = np.maximum(hx, hy)
    wire_alpha = np.clip(np.maximum((wire_half + 0.03 - du) / 0.04, (wire_half + 0.03 - dv) / 0.04), 0.0, 1.0)
    # Folded galvanized steel perimeter hem (outer 4% border solid metal edge!)
    border_mask = ((u < 0.035) | (u > 0.965) | (v < 0.035) | (v > 0.965)).astype(np.float32)
    wire_alpha = np.maximum(wire_alpha, border_mask)
    weave_h = np.maximum(weave_h, border_mask * 0.65)
    shade = 78 + weave_h * 110
    wg_rgba = np.stack([shade, shade * 1.01, shade * 1.03, wire_alpha * 255.0], axis=-1).clip(0, 255).astype(np.uint8)
    save_png(os.path.join(OUT_DIR, "wire_gauze_albedo.png"), wg_rgba)
    save_png(os.path.join(OUT_DIR, "wire_gauze_norm.png"), height_to_normal(weave_h, strength=4.2))

    # 11b. Natural Non-Uniform Optical Tempered Glass Edge Gradient (deep ink-emerald near bottom/seam -> vivid emerald chamfer -> crisp bright top ridge!)
    SGE = 256
    gy = np.linspace(0, 1, SGE, dtype=np.float32)[:, None]  # 0=bottom near rubber reveal seam, 1=top polished bevel ridge
    gx = np.linspace(0, 1, SGE, dtype=np.float32)[None, :]
    subtle_var = tileable_fbm(SGE, SGE, octaves=(4, 12), weights=(0.65, 0.35), seed=215)
    # Non-uniform optical depth variation along edge (never a flat uniform painted green stripe!)
    er = (8  + 22 * (gy ** 1.3) + (subtle_var - 0.5) * 8)
    eg = (42 + 78 * (gy ** 1.1) + (subtle_var - 0.5) * 14)
    eb = (36 + 66 * (gy ** 1.1) + (subtle_var - 0.5) * 12)
    # Crisp bright internal refraction glint near upper 45-deg bevel facet (gy ~ 0.82-0.96)
    glint = np.exp(-((gy - 0.88) / 0.08) ** 2) * 52.0
    ge_rgb = np.stack([er + glint * 0.7, eg + glint, eb + glint * 0.95], axis=-1).clip(0, 255).astype(np.uint8)
    save_png(os.path.join(OUT_DIR, "glass_edge_optical.png"), ge_rgb)

    # 12. 600x600mm Clean Ceramic Lab Floor Tile (2x2 tiles per 1024px texture -> subtle tile-to-tile glaze variation!)
    SF = 1024
    base_stone = tileable_fbm(SF, SF, octaves=(6, 14, 36, 96), weights=(0.35, 0.30, 0.22, 0.13), seed=112)
    fine_glaze = tileable_fbm(SF, SF, octaves=(24, 64, 140), weights=(0.30, 0.40, 0.30), seed=113)
    # 2x2 grid grout masks (grout width ~2.5 mm on 600mm tile -> ~4 px per 512px tile!)
    g_u = (np.arange(SF) % 512)
    g_v = (np.arange(SF) % 512)
    grout_x = np.minimum(g_u, 512 - g_u)
    grout_y = np.minimum(g_v, 512 - g_v)
    grout_d = np.minimum(grout_x[None, :], grout_y[:, None]).astype(np.float32)
    grout_mask = np.clip((grout_d - 1.5) / 2.5, 0.0, 1.0)  # 0 in grout center, 1 on tile face

    # Slight clean per-tile tone variation (warm cream-grey like Ref 4)
    tile_id = ((np.arange(SF)[:, None] // 512) * 2 + (np.arange(SF)[None, :] // 512))
    tile_bias = np.choose(tile_id, [-3.0, +2.0, +1.5, -1.5]).astype(np.float32)

    # Warm sandy-beige clean newly-built lab tile matching Ref 4 (eliminates sterile cool-grey washout!)
    tr = (206 + (base_stone - 0.5) * 14 + tile_bias) * grout_mask + 142 * (1.0 - grout_mask)
    tg = (196 + (base_stone - 0.5) * 13 + tile_bias) * grout_mask + 135 * (1.0 - grout_mask)
    tb = (178 + (base_stone - 0.5) * 12 + tile_bias) * grout_mask + 122 * (1.0 - grout_mask)
    floor_rgb = np.stack([tr, tg, tb], axis=-1).clip(0, 255).astype(np.uint8)
    save_png(os.path.join(OUT_DIR, "floor_tile_albedo.png"), floor_rgb)

    floor_rough = (0.28 + fine_glaze * 0.10 + (base_stone - 0.5) * 0.05) * grout_mask + 0.86 * (1.0 - grout_mask)
    save_rough("floor_tile_rough.png", np.clip(floor_rough, 0.22, 0.90))
    floor_h = grout_mask * 0.85 + fine_glaze * 0.15
    save_png(os.path.join(OUT_DIR, "floor_tile_norm.png"), height_to_normal(floor_h, strength=2.6))

    # 13. Precision Soft Contact AO Maps (for glass tabletop apparatus & floor feet — ZERO floating!)
    SC = 256
    cyy, cxx = np.mgrid[-1:1:complex(0, SC), -1:1:complex(0, SC)]
    rr = np.sqrt(cxx * cxx + cyy * cyy)
    a_round = np.clip(np.exp(-3.6 * (rr ** 2)) * (1.0 - np.clip((rr - 0.72) / 0.28, 0.0, 1.0)), 0.0, 1.0)
    rgba_round = np.zeros((SC, SC, 4), dtype=np.uint8)
    rgba_round[:, :, 0] = 12
    rgba_round[:, :, 1] = 15
    rgba_round[:, :, 2] = 20
    rgba_round[:, :, 3] = np.clip(a_round * 255.0, 0, 255).astype(np.uint8)
    save_png(os.path.join(OUT_DIR, "contact_ao_round.png"), rgba_round)

    dx = np.maximum(np.abs(cxx) - 0.54, 0.0)
    dy = np.maximum(np.abs(cyy) - 0.60, 0.0)
    dr = np.sqrt(dx * dx + dy * dy)
    a_rect = np.clip(np.exp(-24.0 * (dr ** 2)) * (1.0 - np.clip((dr - 0.26) / 0.14, 0.0, 1.0)), 0.0, 1.0)
    rgba_rect = np.zeros((SC, SC, 4), dtype=np.uint8)
    rgba_rect[:, :, 0] = 10
    rgba_rect[:, :, 1] = 14
    rgba_rect[:, :, 2] = 20
    rgba_rect[:, :, 3] = np.clip(a_rect * 255.0, 0, 255).astype(np.uint8)
    save_png(os.path.join(OUT_DIR, "contact_ao_rect.png"), rgba_rect)

    print("GENERATED_PBR_MAPS_IN=" + OUT_DIR)


if __name__ == "__main__":
    generate_all()
