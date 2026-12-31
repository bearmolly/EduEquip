"""
EduEquip Lab 3D V2 — Stage 4C Firefly-Rejection + Edge-Preserving Bilateral Lightmap Denoiser
Denoises all 5 Stage 4C GI Lightmap atlases (`lm_floor`, `lm_walls_ceiling`, `lm_cabinets_front`,
`lm_room_context`, `lm_hero_static`) while keeping cabinet shelf shadows, wall corners, and contact
shadows razor-sharp.
"""
import os
import struct
import zlib
import numpy as np
import bpy

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.abspath(os.path.join(THIS_DIR, ".."))
TEX_DIR = os.path.join(BASE_DIR, "textures", "stage04c")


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
    return np.flipud(px)


def median3x3_masked(rgb, valid):
    stack = []
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            nb = np.roll(np.roll(rgb, dy, axis=0), dx, axis=1)
            nv = np.roll(np.roll(valid, dy, axis=0), dx, axis=1)
            stack.append(np.where(nv > 0.5, nb, rgb))
    arr = np.stack(stack, axis=0)
    med = np.median(arr, axis=0).astype(np.float32)
    return np.where(valid > 0.5, med, rgb)


def bilateral_separable_masked(rgb, valid, radius, sigma_s, sigma_r):
    inv2s = 1.0 / (2.0 * sigma_s * sigma_s)
    inv2r = 1.0 / (2.0 * sigma_r * sigma_r)
    cur = rgb.copy()
    for axis in (1, 0):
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
    if not os.path.isfile(path):
        print(f"SKIP missing: {fname}")
        return
    old_bytes = os.path.getsize(path)
    rgb = load_png_float(path)
    valid = (rgb.max(axis=2, keepdims=True) > 0.010).astype(np.float32)

    out = median3x3_masked(rgb, valid)
    out = median3x3_masked(out, valid)

    for radius, sigma_s, sigma_r in passes_cfg:
        out = bilateral_separable_masked(out, valid, radius, sigma_s, sigma_r)

    u8 = np.clip(out * 255.0 + 0.5, 0, 255).astype(np.uint8)
    save_png(path, u8)
    new_bytes = os.path.getsize(path)
    print(f"{fname}: {old_bytes/1024:.0f} KB -> {new_bytes/1024:.0f} KB")


def run_all():
    denoise_lightmap("lm_floor.png", [
        (3, 1.8, 0.075),
        (7, 4.0, 0.065),
        (12, 7.0, 0.055),
    ])
    denoise_lightmap("lm_walls_ceiling.png", [
        (4, 2.2, 0.11),
        (8, 4.5, 0.095),
        (14, 8.0, 0.085),
    ])
    # Dedicated high-density cabinets + podium + teaching wall: preserve tight shelf & door seam shadows!
    denoise_lightmap("lm_cabinets_front.png", [
        (3, 1.6, 0.085),
        (6, 3.2, 0.075),
        (10, 5.5, 0.065),
    ])
    denoise_lightmap("lm_room_context.png", [
        (3, 1.8, 0.11),
        (6, 3.5, 0.095),
    ])
    denoise_lightmap("lm_hero_static.png", [
        (4, 2.2, 0.12),
        (8, 4.5, 0.10),
        (12, 7.0, 0.09),
    ])


if __name__ == "__main__":
    run_all()
