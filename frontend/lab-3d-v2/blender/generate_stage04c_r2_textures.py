"""
EduEquip Lab 3D V2 — Stage 4C-R2 Dedicated Texture Generator
Generates ONLY new Stage 4C-R2 curtain drapery maps (woven albedo w/ 95mm double-folded bottom hem,
authentic backlit transmission map matching Ref 01/02, woven fabric micro-normal) into
`frontend/lab-3d-v2/textures/stage04c_r2/` without duplicating unmodified Stage 4C textures!
"""
import os
import struct
import zlib
import numpy as np

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.abspath(os.path.join(THIS_DIR, ".."))
OUT_DIR = os.path.join(BASE_DIR, "textures", "stage04c_r2")
os.makedirs(OUT_DIR, exist_ok=True)


def save_png(path, arr):
    arr = np.asarray(arr, dtype=np.uint8)
    h, w = arr.shape[:2]
    color_type = 2 if (arr.ndim == 3 and arr.shape[2] == 3) else 6
    raw = b"".join(b"\x00" + arr[y].tobytes() for y in range(h))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, color_type, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 7)) + chunk(b"IEND", b"")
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


def generate_curtain_drape_maps():
    """
    UV-V spans 0.0 (bottom hem) -> 1.0 (top pinch-pleat header).
    Note: PNG row 0 is V=1.0 (top), row H-1 is V=0.0 (bottom)!
    Matches Ref 01 & Ref 02:
      - Warm natural cream-beige woven linen-poly school drapery
      - Distinct ~95 mm double-folded weighted bottom hem band (v = 0.0..0.052) with subtle sewn stitch line
        and noticeably denser/darker backlit silhouette!
      - Top 55 mm header reinforcement tape (v = 0.94..1.00) with subtle hook-pleat darkening
    """
    H, W = 1024, 512
    v = np.linspace(1.0, 0.0, H)[:, None]  # row 0 = top (V=1), row H-1 = bottom (V=0)
    x = np.arange(W)[None, :]
    y = np.arange(H)[:, None]

    # Fine organic vertical linen-poly slub texture (ZERO periodic horizontal weft banding/moire!)
    rng = np.random.default_rng(75)
    fine_grain = rng.normal(0.0, 1.0, (H, W))
    v_weave = smooth_noise(H, W, 16, 128, seed=71) * 0.55 + smooth_noise(H, W, 96, 32, seed=72) * 0.45
    slub = 0.72 * v_weave + 0.28 * np.clip(0.5 + fine_grain * 0.14, 0.0, 1.0)

    # Double-folded weighted bottom hem (v <= 0.048 -> ~95mm on 2.0-2.2m curtain!)
    in_hem = v <= 0.048
    hem_stitch = np.abs(v - 0.048) < 0.0020
    in_header = v >= 0.942

    # Base cream-beige drapery albedo (richer tactile warmth, crisp 95mm double-layer hem contrast!)
    r = 218.0 + 9.0 * (slub - 0.5)
    g = 208.0 + 8.5 * (slub - 0.5)
    b = 186.0 + 7.5 * (slub - 0.5)

    r = np.where(in_hem, r - 21.0, r)
    g = np.where(in_hem, g - 22.0, g)
    b = np.where(in_hem, b - 24.0, b)
    r = np.where(hem_stitch, r - 15.0, r)
    g = np.where(hem_stitch, g - 15.0, g)
    b = np.where(hem_stitch, b - 15.0, b)
    r = np.where(in_header, r - 12.0, r)
    g = np.where(in_header, g - 13.0, g)
    b = np.where(in_header, b - 14.0, b)

    albedo = np.clip(np.stack([r, g, b], axis=-1), 125, 240)
    save_png(os.path.join(OUT_DIR, "curtain_drape_albedo.png"), albedo)

    # Backlit soft daylight transmission map (Ref 02!):
    # Warm gentle glow in single-layer window-facing zone (v = 0.055..0.92), noticeably darker in 95mm double hem & header!
    window_zone = np.clip((v - 0.050) / 0.055, 0.0, 1.0) * np.clip((0.945 - v) / 0.075, 0.0, 1.0)
    glow = (0.10 + 0.78 * window_zone * (0.76 + 0.24 * np.sin(v * np.pi))) * (0.92 + 0.08 * slub)
    glow = np.where(in_hem, 0.10, glow)
    glow = np.where(in_header, 0.14, glow)
    br = np.clip(glow * 246.0, 0, 255)
    bg = np.clip(glow * 236.0, 0, 255)
    bb = np.clip(glow * 212.0, 0, 255)
    save_png(os.path.join(OUT_DIR, "curtain_drape_backlit.png"), np.stack([br, bg, bb], axis=-1))

    # Micro organic woven normal map (512x512, zero horizontal moire!)
    Hn, Wn = 512, 512
    hn = smooth_noise(Hn, Wn, 32, 128, seed=73) * 0.60 + smooth_noise(Hn, Wn, 128, 32, seed=74) * 0.40
    gx = (np.roll(hn, -1, axis=1) - np.roll(hn, 1, axis=1)) * 1.6
    gy = (np.roll(hn, -1, axis=0) - np.roll(hn, 1, axis=0)) * 1.2
    nrm = np.stack([-gx, -gy, np.ones_like(gx)], axis=-1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    save_png(os.path.join(OUT_DIR, "curtain_drape_norm.png"), np.clip((nrm * 0.5 + 0.5) * 255.0, 0, 255))


if __name__ == "__main__":
    generate_curtain_drape_maps()
    print("Stage 4C-R2 curtain drapery maps ready in:", OUT_DIR)
