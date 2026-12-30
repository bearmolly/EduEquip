"""
EduEquip Lab 3D V2 — Stage 4B Firefly-Rejection + Edge-Preserving Bilateral Lightmap Denoiser
Removes Monte Carlo indirect GI fireflies & high-frequency grain from Cycles baked lightmaps
while preserving razor-sharp contact shadows, wall-corner gradients, and UV island boundaries.
"""
import os
import struct
import zlib
import numpy as np
import bpy

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.abspath(os.path.join(THIS_DIR, ".."))
TEX_DIR = os.path.join(BASE_DIR, "textures", "stage04b")


def save_png(path, arr):
    arr = np.asarray(arr, dtype=np.uint8)
    h, w, _ = arr.shape
    raw = b"".join(b"\x00" + arr[y].tobytes() for y in range(h))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def load_png_float(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size[0], img.size[1]
    px = np.array(img.pixels[:], dtype=np.float32).reshape((h, w, 4))[:, :, :3]
    bpy.data.images.remove(img)
    # Flip to top-down row order for standard numpy processing
    return np.flipud(px)


def median3x3_masked(rgb, valid):
    """3x3 channel-wise median inside valid UV islands -> kills 100% of Cycles firefly & dark specks!"""
    stack = []
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            nb = np.roll(np.roll(rgb, dy, axis=0), dx, axis=1)
            nv = np.roll(np.roll(valid, dy, axis=0), dx, axis=1)
            # Replace invalid border pixels with center pixel so UV edges never darken!
            stack.append(np.where(nv > 0.5, nb, rgb))
    arr = np.stack(stack, axis=0)
    med = np.median(arr, axis=0).astype(np.float32)
    return np.where(valid > 0.5, med, rgb)


def bilateral_separable_masked(rgb, valid, radius, sigma_s, sigma_r):
    """Fast 1D-H + 1D-V edge-preserving bilateral filter strictly confined to valid UV islands!"""
    inv2s = 1.0 / (2.0 * sigma_s * sigma_s)
    inv2r = 1.0 / (2.0 * sigma_r * sigma_r)
    cur = rgb.copy()
    for axis in (1, 0):  # Horizontal pass, then Vertical pass
        acc = np.zeros_like(cur)
        wsum = np.zeros((cur.shape[0], cur.shape[1], 1), dtype=np.float32)
        for d in range(-radius, radius + 1):
            ws = float(np.exp(-(d * d) * inv2s))
            nb = np.roll(cur, d, axis=axis)
            nv = np.roll(valid, d, axis=axis)
            diff = np.mean(np.abs(nb - cur), axis=2, keepdims=True)
            wr = np.exp(-(diff * diff) * inv2r) * ws * nv
            acc += nb * wr
            wsum += wr
        filt = acc / np.maximum(wsum, 1e-6)
        cur = np.where(valid > 0.5, filt, cur)
    return cur


def denoise_lightmap(fname, passes_cfg):
    path = os.path.join(TEX_DIR, fname)
    old_bytes = os.path.getsize(path)
    rgb = load_png_float(path)
    # Valid UV island mask (background padding is pure black 0.0)
    valid = (rgb.max(axis=2, keepdims=True) > 0.012).astype(np.float32)

    # 1. Firefly & salt-and-pepper rejection (2x 3x3 masked median)
    out = median3x3_masked(rgb, valid)
    out = median3x3_masked(out, valid)

    # 2. Multi-scale separable edge-preserving bilateral smoothing
    for radius, sigma_s, sigma_r in passes_cfg:
        out = bilateral_separable_masked(out, valid, radius, sigma_s, sigma_r)

    u8 = np.clip(out * 255.0 + 0.5, 0, 255).astype(np.uint8)
    save_png(path, u8)
    new_bytes = os.path.getsize(path)
    print(f"{fname}: {old_bytes/1024:.0f} KB -> {new_bytes/1024:.0f} KB")


def run_all():
    # Floor: preserve sharp 20-foot contact shadows (tight sigma_r=0.075 on small pass, wider on flat open tiles)
    denoise_lightmap("lm_floor.png", [
        (3, 1.8, 0.075),
        (7, 4.0, 0.065),
        (12, 7.0, 0.055),
    ])
    # Walls & ceiling: silky plaster & acoustic tile gradients, crisp LED & window edges!
    denoise_lightmap("lm_walls_ceiling.png", [
        (4, 2.2, 0.11),
        (8, 4.5, 0.095),
        (14, 8.0, 0.085),
    ])
    # Room context (placeholder desks, cabinets, curtains): clean smooth GI without cross-island bleeding!
    denoise_lightmap("lm_room_context.png", [
        (3, 1.8, 0.11),
        (6, 3.5, 0.095),
    ])
    # Hero static (sink cabinet baked enamel, powder steel aprons, aluminum legs, vent box): silky smooth!
    denoise_lightmap("lm_hero_static.png", [
        (4, 2.2, 0.12),
        (8, 4.5, 0.10),
        (12, 7.0, 0.09),
    ])


if __name__ == "__main__":
    run_all()
