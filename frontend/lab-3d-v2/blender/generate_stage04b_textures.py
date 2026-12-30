"""
EduEquip Lab 3D V2 — Stage 4B Texture Preparation + Realistic Outdoor Campus Vista Generator
Prepares self-contained `frontend/lab-3d-v2/textures/stage04b/` without modifying any Stage 4A/3/2/1 files.
"""
import os
import shutil
import struct
import zlib
import numpy as np

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.abspath(os.path.join(THIS_DIR, ".."))
S4A_TEX = os.path.join(BASE_DIR, "textures", "stage04a")
OUT_DIR = os.path.join(BASE_DIR, "textures", "stage04b")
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


def generate_campus_vista():
    """
    Soft-focus bright daytime school campus view outside left lab windows (Ref 3 inspired!):
      - Upper 50%: luminous airy sky gradient (soft azure zenith -> bright warm daylight horizon + soft clouds)
      - Middle band: distant sunlit modern school academic building (light warm-grey facade + subtle glazed bays)
      - Lower 32%: sunlit layered campus tree canopy (soft warm-green foliage silhouettes bathed in afternoon haze)
    """
    H, W = 512, 1024
    y = np.linspace(0.0, 1.0, H)[:, None]  # 0 top -> 1 bottom
    x = np.linspace(0.0, 1.0, W)[None, :]

    # 1. Airy daylight sky + soft cloud wisps
    cloud = smooth_noise(H, W, 6, 10, seed=11) * 0.6 + smooth_noise(H, W, 14, 24, seed=12) * 0.4
    t_sky = np.clip(y / 0.56, 0.0, 1.0)
    sky_r = 186.0 + 64.0 * (t_sky ** 0.75) + 18.0 * cloud * (1.0 - t_sky * 0.5)
    sky_g = 212.0 + 40.0 * (t_sky ** 0.80) + 14.0 * cloud * (1.0 - t_sky * 0.5)
    sky_b = 242.0 + 12.0 * (t_sky ** 0.85) + 8.0 * cloud * (1.0 - t_sky * 0.5)
    img = np.stack([sky_r, sky_g, sky_b], axis=-1)

    # 2. Distant sunlit modern school building facade across campus courtyard (y = 0.42..0.82)
    bldg_top = np.where((x > 0.08) & (x < 0.92), 0.44, 0.52)
    bldg_top = np.where((x > 0.34) & (x < 0.68), 0.39, bldg_top)
    bldg_mask = (y >= bldg_top) & (y <= 0.88)

    # Warm-cool sunlit architectural facade with subtle horizontal floor slabs & glazed window rows
    facade_r = 210.0 - 16.0 * ((y - 0.40) / 0.48)
    facade_g = 214.0 - 16.0 * ((y - 0.40) / 0.48)
    facade_b = 218.0 - 14.0 * ((y - 0.40) / 0.48)
    # Architectural window bands & vertical mullions (hazy daylight distance)
    win_row = (np.sin(y * np.pi * 16.0) > 0.15) & (y > bldg_top + 0.03) & (y < 0.78)
    win_col = (np.sin(x * np.pi * 38.0) > -0.55)
    win_bay = win_row & win_col
    facade_r = np.where(win_bay, 162.0, facade_r)
    facade_g = np.where(win_bay, 180.0, facade_g)
    facade_b = np.where(win_bay, 198.0, facade_b)
    bldg_rgb = np.stack([facade_r, facade_g, facade_b], axis=-1)
    # Blend with atmospheric daylight haze (35% sky aerial perspective)
    bldg_rgb = bldg_rgb * 0.68 + img * 0.32
    img = np.where(bldg_mask[:, :, None], bldg_rgb, img)

    # 3. Layered sunlit campus tree canopy along bottom third (soft natural green silhouettes)
    n_canopy = smooth_noise(H, W, 8, 18, seed=21) * 0.65 + smooth_noise(H, W, 24, 48, seed=22) * 0.35
    tree_line = 0.66 + 0.11 * np.sin(x * np.pi * 5.0 + 0.6) + 0.09 * (n_canopy - 0.5)
    tree_mask = y > tree_line
    foliage_tex = smooth_noise(H, W, 32, 64, seed=23) * 0.6 + smooth_noise(H, W, 72, 128, seed=24) * 0.4
    depth_f = np.clip((y - tree_line) / 0.32, 0.0, 1.0)
    tr_r = 128.0 + 48.0 * foliage_tex - 36.0 * depth_f
    tr_g = 164.0 + 46.0 * foliage_tex - 34.0 * depth_f
    tr_b = 114.0 + 36.0 * foliage_tex - 26.0 * depth_f
    tree_rgb = np.stack([tr_r, tr_g, tr_b], axis=-1)
    # Soft backlit atmospheric bloom on canopy edge
    edge_soft = np.clip((y - tree_line) / 0.025, 0.0, 1.0)[:, :, None]
    tree_rgb = tree_rgb * 0.76 + np.array([228.0, 236.0, 232.0]) * 0.24
    img = img * (1.0 - edge_soft) + tree_rgb * edge_soft

    # Gentle optical defocus blur (simulates natural depth-of-field outside window!)
    for _ in range(3):
        img = (
            img * 4.0
            + (np.roll(img, 1, 0) + np.roll(img, -1, 0) + np.roll(img, 1, 1) + np.roll(img, -1, 1)) * 2.0
            + (np.roll(np.roll(img, 1, 0), 1, 1) + np.roll(np.roll(img, 1, 0), -1, 1)
               + np.roll(np.roll(img, -1, 0), 1, 1) + np.roll(np.roll(img, -1, 0), -1, 1))
        ) / 16.0

    save_png(os.path.join(OUT_DIR, "campus_vista_albedo.png"), np.clip(img, 0, 255))


def main():
    # Copy all self-contained Stage 4A PBR maps into Stage 4B (excluding old ao_underdesk / room_env)
    for fn in os.listdir(S4A_TEX):
        if fn in ("ao_underdesk.png", "room_env.hdr"):
            continue
        src = os.path.join(S4A_TEX, fn)
        dst = os.path.join(OUT_DIR, fn)
        if os.path.isfile(src):
            shutil.copyfile(src, dst)
    generate_campus_vista()
    print("Stage 4B base textures + campus_vista_albedo.png ready in:", OUT_DIR)


if __name__ == "__main__":
    main()
