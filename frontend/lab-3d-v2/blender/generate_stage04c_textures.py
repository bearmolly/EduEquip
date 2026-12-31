"""
EduEquip Lab 3D V2 — Stage 4C High-Resolution Texture & Outdoor Sunlit Campus Vista Generator
Creates self-contained `frontend/lab-3d-v2/textures/stage04c/` without modifying any prior stage files.
Chinese graphic textures (bin labels, Seewo lesson UI, safety poster, podium AV panel, lab manual)
are rendered at native HD via `render_stage04c_graphics.mjs` (Chrome HTML5 Canvas + Microsoft YaHei).
"""
import os
import shutil
import struct
import zlib
import numpy as np

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.abspath(os.path.join(THIS_DIR, ".."))
S4B_TEX = os.path.join(BASE_DIR, "textures", "stage04b")
OUT_DIR = os.path.join(BASE_DIR, "textures", "stage04c")
os.makedirs(OUT_DIR, exist_ok=True)


def save_png(path, arr):
    arr = np.asarray(arr, dtype=np.uint8)
    h, w = arr.shape[:2]
    color_type = 2 if (arr.ndim == 3 and arr.shape[2] == 3) else 6
    raw = b"".join(b"\x00" + arr[y].tobytes() for y in range(h))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, color_type, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def smooth_noise(h, w, fy, fx, seed=0):
    rng = np.random.default_rng(seed)
    gy = np.linspace(0, fy, h, endpoint=False)
    gx = np.linspace(0, fx, w, endpoint=False)
    iy0 = np.floor(gy).astype(int) % fy
    ix0 = np.floor(gx).astype(int) % fx
    iy1 = (iy0 + 1) % fy
    ix1 = (ix0 + 1) % fx
    fy_f = (gy - np.floor(gy))[:, None]
    fx_f = (gx - np.floor(gx))[None, :]
    sy = fy_f * fy_f * (3 - 2 * fy_f)
    sx = fx_f * fx_f * (3 - 2 * fx_f)
    g = rng.random((fy, fx))
    return (g[iy0[:, None], ix0[None, :]] * (1 - sx) + g[iy0[:, None], ix1[None, :]] * sx) * (1 - sy) + \
           (g[iy1[:, None], ix0[None, :]] * (1 - sx) + g[iy1[:, None], ix1[None, :]] * sx) * sy


def generate_blackboard_green_hd():
    """Authentic matte dark-emerald school chalkboard lacquer with subtle natural micro-grain & faint chalk wipe."""
    H, W = 512, 1024
    n1 = smooth_noise(H, W, 6, 12, seed=41)
    n2 = smooth_noise(H, W, 24, 48, seed=42)
    n3 = smooth_noise(H, W, 96, 192, seed=43)
    rng = np.random.default_rng(44)
    micro = rng.normal(0.0, 1.0, (H, W))
    # Subtle horizontal eraser wipe sheen in center writing zone
    y = np.linspace(0, 1, H)[:, None]
    x = np.linspace(0, 1, W)[None, :]
    wipe = np.exp(-((y - 0.52) ** 2) / 0.14) * (0.45 + 0.55 * n1) * (0.65 + 0.35 * n2)
    # Deep matte chalkboard green (#1f3b2d -> subtle tonal variation, never flat plastic)
    r = 28.0 + 11.0 * wipe + 4.5 * n3 + 1.8 * micro
    g = 56.0 + 14.0 * wipe + 6.0 * n3 + 2.2 * micro
    b = 43.0 + 11.5 * wipe + 4.5 * n3 + 1.8 * micro
    albedo = np.clip(np.stack([r, g, b], axis=-1), 16, 110)
    save_png(os.path.join(OUT_DIR, "blackboard_green_hd.png"), albedo)

    # Matching roughness map (0.72-0.84 satin-matte porcelain steel chalkboard!)
    rough = np.clip((0.76 + 0.06 * wipe + 0.04 * (n3 - 0.5)) * 255.0, 168, 224)
    save_png(os.path.join(OUT_DIR, "blackboard_green_rough.png"), np.stack([rough, rough, rough], axis=-1))


def generate_phenolic_top_maps():
    """Matte acid-resistant charcoal phenolic/epoxy teacher desk top (fine satin pebble grain)."""
    H, W = 512, 512
    n1 = smooth_noise(H, W, 16, 16, seed=51)
    n2 = smooth_noise(H, W, 64, 64, seed=52)
    rng = np.random.default_rng(53)
    fine = rng.normal(0.0, 1.0, (H, W))
    # Subtle micro roughness 0.30-0.40 (real satin lab bench top!)
    r = np.clip((0.34 + 0.04 * (n1 - 0.5) + 0.03 * (n2 - 0.5) + 0.015 * fine) * 255.0, 68, 118)
    save_png(os.path.join(OUT_DIR, "phenolic_top_rough.png"), np.stack([r, r, r], axis=-1))

    # Micro normal from height
    hmap = 0.45 * n2 + 0.35 * smooth_noise(H, W, 128, 128, seed=54) + 0.20 * (fine * 0.12)
    gx = (np.roll(hmap, -1, axis=1) - np.roll(hmap, 1, axis=1)) * 2.2
    gy = (np.roll(hmap, -1, axis=0) - np.roll(hmap, 1, axis=0)) * 2.2
    nz = np.ones_like(gx)
    norm = np.stack([-gx, -gy, nz], axis=-1)
    norm /= np.linalg.norm(norm, axis=-1, keepdims=True)
    n_u8 = np.clip((norm * 0.5 + 0.5) * 255.0, 0, 255)
    save_png(os.path.join(OUT_DIR, "phenolic_top_norm.png"), n_u8)


def generate_curtain_fabric_hd():
    """Woven cream-beige laboratory blackout-drape fabric with fine linen weave micro-normal."""
    H, W = 512, 512
    y = np.arange(H)[:, None]
    x = np.arange(W)[None, :]
    # Subtle woven warp/weft thread texture (clean & tactile at close range!)
    warp = 0.5 + 0.5 * np.sin(x * (2.0 * np.pi / 4.0))
    weft = 0.5 + 0.5 * np.sin(y * (2.0 * np.pi / 4.0))
    weave = 0.5 * warp + 0.5 * weft
    n_slub = smooth_noise(H, W, 32, 8, seed=61) * 0.5 + smooth_noise(H, W, 8, 40, seed=62) * 0.5
    # Warm natural school drape beige-cream (matches Ref 4 exact!)
    base_r = 210.0 + 10.0 * (weave - 0.5) + 9.0 * (n_slub - 0.5)
    base_g = 202.0 + 9.5 * (weave - 0.5) + 8.5 * (n_slub - 0.5)
    base_b = 184.0 + 8.5 * (weave - 0.5) + 8.0 * (n_slub - 0.5)
    save_png(os.path.join(OUT_DIR, "curtain_fabric_albedo.png"),
             np.clip(np.stack([base_r, base_g, base_b], axis=-1), 150, 240))

    hmap = 0.55 * weave + 0.45 * n_slub
    gx = (np.roll(hmap, -1, axis=1) - np.roll(hmap, 1, axis=1)) * 1.8
    gy = (np.roll(hmap, -1, axis=0) - np.roll(hmap, 1, axis=0)) * 1.8
    norm = np.stack([-gx, -gy, np.ones_like(gx)], axis=-1)
    norm /= np.linalg.norm(norm, axis=-1, keepdims=True)
    save_png(os.path.join(OUT_DIR, "curtain_fabric_norm.png"), np.clip((norm * 0.5 + 0.5) * 255.0, 0, 255))


def generate_campus_vista_hd():
    """
    HIGH-CLARITY sunlit modern Chinese middle-school campus vista (`2048x1024`) outside left windows:
      - Crisp clear blue sky + sculpted natural sunlit cumulus clouds (ZERO whiteout fog!)
      - Sharp sunlit midground 4-story modern school academic buildings (warm terracotta/sandstone brick,
        clean off-white plaster piers, crisp concrete floor slab ledges w/ under-shadows, sharp dark-frame
        window rows with sky reflections & interior curtains)
      - Detailed layered foreground sunlit campus broadleaf trees (warm sunlit chartreuse leaf clusters,
        rich emerald foliage midtones, shaded olive undersides & dark branch hints)
    """
    H, W = 1024, 2048
    y = np.linspace(0.0, 1.0, H)[:, None]  # 0 top -> 1 bottom
    x = np.linspace(0.0, 1.0, W)[None, :]

    # 1. Clear bright sunlit blue sky + sculpted clouds (well below clip!)
    t_sky = np.clip(y / 0.58, 0.0, 1.0)
    sky_r = 92.0 + 114.0 * (t_sky ** 0.85)
    sky_g = 152.0 + 78.0 * (t_sky ** 0.85)
    sky_b = 224.0 + 24.0 * (t_sky ** 0.90)

    c1 = smooth_noise(H, W, 5, 9, seed=101)
    c2 = smooth_noise(H, W, 14, 26, seed=102)
    c3 = smooth_noise(H, W, 36, 68, seed=103)
    cloud_raw = 0.56 * c1 + 0.30 * c2 + 0.14 * c3
    cloud_band = np.clip((0.46 - y) / 0.20, 0.0, 1.0) * np.clip((y - 0.02) / 0.10, 0.0, 1.0)
    cloud_alpha = np.clip((cloud_raw - 0.50) * 3.8, 0.0, 0.92) * cloud_band
    # Sunlit top edge vs cool-blue underside of clouds
    cloud_shade = np.clip(0.84 + 0.24 * (c2 - np.roll(c2, 12, axis=0)) * 3.0, 0.72, 1.0)
    cr = 244.0 * cloud_shade
    cg = 246.0 * cloud_shade
    cb = 248.0 * (0.94 + 0.06 * cloud_shade)
    img = np.stack([
        sky_r * (1.0 - cloud_alpha) + cr * cloud_alpha,
        sky_g * (1.0 - cloud_alpha) + cg * cloud_alpha,
        sky_b * (1.0 - cloud_alpha) + cb * cloud_alpha,
    ], axis=-1)

    # 2. Distant low campus skyline / trees silhouette (horizon depth, y = 0.34..0.60)
    dist_n = smooth_noise(H, W, 8, 22, seed=105)
    dist_top = 0.44 + 0.045 * np.sin(x * np.pi * 6.0 + 0.8) + 0.03 * (dist_n - 0.5)
    dist_mask = y >= dist_top
    dist_col = np.array([154.0, 174.0, 192.0])[None, None, :]
    img = np.where(dist_mask[:, :, None], img * 0.45 + dist_col * 0.55, img)

    # 3. Sharp Midground Sunlit Modern Academic Building Complex (2 Wings + Central Stair Tower!)
    def paint_building(img_arr, x0, x1, y_top, y_bot, n_floors, n_bays, wall_rgb, brick_rgb, accent_rgb):
        bm = (x >= x0) & (x <= x1) & (y >= y_top) & (y <= y_bot)
        if not bm.any():
            return img_arr
        u = np.clip((x - x0) / max(x1 - x0, 1e-5), 0.0, 1.0)
        v = np.clip((y - y_top) / max(y_bot - y_top, 1e-5), 0.0, 1.0)

        # Subtle sunlit plaster/brick micro texture + directional sunlight gradient (warmer on left/top)
        btex = smooth_noise(H, W, 48, 96, seed=111) * 0.6 + smooth_noise(H, W, 140, 280, seed=112) * 0.4
        sun_grad = 1.04 - 0.14 * v - 0.06 * u
        fr = (wall_rgb[0] + 10.0 * (btex - 0.5)) * sun_grad
        fg = (wall_rgb[1] + 9.0 * (btex - 0.5)) * sun_grad
        fb = (wall_rgb[2] + 8.0 * (btex - 0.5)) * sun_grad

        # Brick cladding bands between window columns + warm spandrel panels
        bay_f = (u * n_bays) % 1.0
        flr_f = (v * n_floors) % 1.0
        is_brick_pier = (bay_f < 0.16) | (bay_f > 0.84)
        is_spandrel = (flr_f < 0.22) | (flr_f > 0.82)

        fr = np.where(is_brick_pier, (brick_rgb[0] + 12.0 * (btex - 0.5)) * sun_grad, fr)
        fg = np.where(is_brick_pier, (brick_rgb[1] + 10.0 * (btex - 0.5)) * sun_grad, fg)
        fb = np.where(is_brick_pier, (brick_rgb[2] + 8.0 * (btex - 0.5)) * sun_grad, fb)

        # Crisp overhanging concrete floor slab ledges + dark underside cast shadow!
        is_slab = (flr_f >= 0.02) & (flr_f <= 0.10)
        is_slab_shadow = (flr_f > 0.10) & (flr_f <= 0.17)
        fr = np.where(is_slab, 224.0 * sun_grad, np.where(is_slab_shadow, fr * 0.64, fr))
        fg = np.where(is_slab, 222.0 * sun_grad, np.where(is_slab_shadow, fg * 0.65, fg))
        fb = np.where(is_slab, 218.0 * sun_grad, np.where(is_slab_shadow, fb * 0.68, fb))

        # Rooftop parapet cornice & dark shadow line
        is_roof = v < 0.045
        is_roof_trim = (v >= 0.045) & (v < 0.068)
        fr = np.where(is_roof, accent_rgb[0], np.where(is_roof_trim, 88.0, fr))
        fg = np.where(is_roof, accent_rgb[1], np.where(is_roof_trim, 92.0, fg))
        fb = np.where(is_roof, accent_rgb[2], np.where(is_roof_trim, 98.0, fb))

        # Crisp dark aluminum classroom windows with realistic sky reflection + mullions + interior blinds!
        in_win = (~is_brick_pier) & (~is_spandrel) & (v > 0.08) & (v < 0.96)
        # Window perimeter frame & central vertical/horizontal mullions
        win_u = np.clip((bay_f - 0.16) / 0.68, 0.0, 1.0)
        win_v = np.clip((flr_f - 0.22) / 0.60, 0.0, 1.0)
        is_mull = (
            (win_u < 0.05) | (win_u > 0.95) | (np.abs(win_u - 0.34) < 0.025) | (np.abs(win_u - 0.66) < 0.025) |
            (win_v < 0.07) | (win_v > 0.93) | (np.abs(win_v - 0.28) < 0.032)
        )
        # Realistic dark glazed classroom glass reflecting blue sky at top & darker interior below!
        refl_sky = np.clip(1.0 - win_v * 1.15, 0.0, 1.0)
        # Subtle bay-to-bay interior curtain/room luminance variation
        bay_idx = np.floor(u * n_bays).astype(int) + np.floor(v * n_floors).astype(int) * 13
        has_blind = ((bay_idx * 37) % 5 == 0) & (win_v < 0.55)
        gl_r = np.where(has_blind, 165.0, 48.0 + 68.0 * refl_sky)
        gl_g = np.where(has_blind, 174.0, 66.0 + 82.0 * refl_sky)
        gl_b = np.where(has_blind, 180.0, 86.0 + 96.0 * refl_sky)

        fr = np.where(in_win, np.where(is_mull, 44.0, gl_r), fr)
        fg = np.where(in_win, np.where(is_mull, 48.0, gl_g), fg)
        fb = np.where(in_win, np.where(is_mull, 54.0, gl_b), fb)

        bldg = np.stack([fr, fg, fb], axis=-1)
        # Very light 10% aerial perspective so building stays razor-sharp & sunlit!
        bldg = bldg * 0.90 + np.array([175.0, 198.0, 224.0])[None, None, :] * 0.10
        return np.where(bm[:, :, None], bldg, img_arr)

    # Left & Right main sunlit 4-story teaching building wings (warm cream-grey + terracotta brick piers)
    img = paint_building(img, 0.03, 0.44, 0.30, 0.86, 4, 9,
                         wall_rgb=(218, 212, 202), brick_rgb=(188, 134, 106), accent_rgb=(156, 98, 76))
    img = paint_building(img, 0.52, 0.97, 0.28, 0.86, 4, 10,
                         wall_rgb=(214, 216, 218), brick_rgb=(182, 132, 104), accent_rgb=(148, 96, 76))
    # Central recessed glass atrium / stair tower bridging the two wings!
    img = paint_building(img, 0.42, 0.54, 0.23, 0.86, 5, 3,
                         wall_rgb=(196, 202, 210), brick_rgb=(162, 170, 180), accent_rgb=(122, 130, 140))

    # 4. Crisp Sunlit Layered Foreground Campus Trees (Camphor / Plane Trees with Leaf Clusters & Branches!)
    # Draw multiple overlapping sunlit tree crowns across the courtyard foreground (y = 0.46..1.00)
    rng = np.random.default_rng(202)
    leaf_hi = smooth_noise(H, W, 64, 128, seed=210)
    leaf_md = smooth_noise(H, W, 140, 280, seed=211)
    leaf_fn = smooth_noise(H, W, 260, 520, seed=212)
    foliage_detail = 0.42 * leaf_hi + 0.38 * leaf_md + 0.20 * leaf_fn

    # Two depth layers of trees: midground olive-green courtyard canopy + foreground rich sunlit green crowns!
    tree_layers = [
        # (centers [(cx, cy, rx, ry)], sun_col, mid_col, shd_col, trunk_col)
        (
            [(0.08, 0.72, 0.11, 0.18), (0.24, 0.69, 0.12, 0.20), (0.45, 0.74, 0.10, 0.16),
             (0.66, 0.68, 0.13, 0.21), (0.86, 0.71, 0.12, 0.19)],
            np.array([138.0, 174.0, 96.0]), np.array([78.0, 120.0, 62.0]), np.array([42.0, 74.0, 38.0]),
            np.array([88.0, 76.0, 66.0]),
        ),
        (
            [(0.02, 0.80, 0.10, 0.20), (0.16, 0.79, 0.11, 0.21), (0.35, 0.81, 0.13, 0.20),
             (0.56, 0.79, 0.12, 0.22), (0.76, 0.80, 0.11, 0.20), (0.94, 0.78, 0.12, 0.22)],
            np.array([154.0, 192.0, 86.0]), np.array([74.0, 126.0, 52.0]), np.array([32.0, 64.0, 28.0]),
            np.array([72.0, 58.0, 48.0]),
        ),
    ]
    for crowns, c_sun, c_mid, c_shd, c_trunk in tree_layers:
        # Subtle dark trunks descending below crowns
        for cx, cy, rx, ry in crowns:
            tw = 0.0085
            trunk_m = (np.abs(x - cx + 0.006 * np.sin(y * 22.0)) < tw) & (y > cy + ry * 0.2)
            img = np.where(trunk_m[:, :, None], c_trunk[None, None, :], img)
        # Layered leafy crown clusters with organic serrated edges!
        crown_field = np.zeros((H, W), dtype=np.float32)
        sun_field = np.zeros((H, W), dtype=np.float32)
        for cx, cy, rx, ry in crowns:
            # 5 overlapping sub-lobes per tree for genuine organic tree crown silhouette
            for dx, dy, s in ((0.0, 0.0, 1.0), (-0.48, 0.18, 0.72), (0.48, 0.16, 0.74),
                              (-0.24, -0.34, 0.68), (0.28, -0.30, 0.66)):
                nx = (x - (cx + dx * rx)) / (rx * s)
                ny = (y - (cy + dy * ry)) / (ry * s)
                d2 = nx * nx + ny * ny
                lobe = np.clip(1.0 - d2 + 0.36 * (foliage_detail - 0.48), 0.0, 1.0)
                # Upper-left sunlit directional shading on each crown lobe!
                lit = np.clip(0.58 - 0.55 * ny - 0.30 * nx + 0.55 * (foliage_detail - 0.5), 0.0, 1.0)
                better = lobe > crown_field
                crown_field = np.where(better, lobe, crown_field)
                sun_field = np.where(better, lit, sun_field)
        # Sharp crisp foliage silhouette with tiny sunlit sky pinholes near crown rim!
        leaf_mask = np.clip((crown_field - 0.18) * 14.0, 0.0, 1.0)[:, :, None]
        # 3-stop botanical shading: deep shadow -> emerald mid -> sunlit top-left leaf highlights
        t1 = np.clip(sun_field * 2.0, 0.0, 1.0)[:, :, None]
        t2 = np.clip((sun_field - 0.5) * 2.0, 0.0, 1.0)[:, :, None]
        col = c_shd[None, None, :] * (1.0 - t1) + c_mid[None, None, :] * t1
        col = col * (1.0 - t2) + c_sun[None, None, :] * t2
        # Micro crisp individual leaf sparkle
        sparkle = (leaf_fn > 0.74).astype(np.float32)[:, :, None] * (sun_field[:, :, None] > 0.52)
        col = col + sparkle * np.array([26.0, 32.0, 14.0])[None, None, :]
        img = img * (1.0 - leaf_mask) + col * leaf_mask

    # Lower courtyard hedge fill at bottom 8% so no abrupt cut at bottom sill
    hedge_m = y > 0.90
    hedge_col = np.stack([
        42.0 + 28.0 * foliage_detail,
        74.0 + 38.0 * foliage_detail,
        36.0 + 20.0 * foliage_detail,
    ], axis=-1)
    img = np.where(hedge_m[:, :, None], img * 0.35 + hedge_col * 0.65, img)

    save_png(os.path.join(OUT_DIR, "campus_vista_hd.png"), np.clip(img, 0, 255))


def main():
    # Copy all Stage 4B base PBR maps (excluding baked lightmaps, AO, HDRI, old vista/poster)
    skip = {
        "lm_floor.png", "lm_walls_ceiling.png", "lm_room_context.png",
        "lm_hero_static.png", "ao_hero_detail.png", "room_gi_env.hdr",
        "campus_vista_albedo.png", "safety_poster_albedo.png", "blackboard_albedo.png",
    }
    for fn in os.listdir(S4B_TEX):
        if fn in skip:
            continue
        src = os.path.join(S4B_TEX, fn)
        dst = os.path.join(OUT_DIR, fn)
        if os.path.isfile(src):
            shutil.copyfile(src, dst)

    generate_blackboard_green_hd()
    generate_phenolic_top_maps()
    generate_curtain_fabric_hd()
    print("Stage 4C procedural HD textures ready in:", OUT_DIR)


if __name__ == "__main__":
    main()
