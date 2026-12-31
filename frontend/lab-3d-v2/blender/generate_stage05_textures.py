"""
EduEquip Lab 3D V2 — Stage 5 Photorealistic Curtain Texture Generator
Generates organic vertical-slub warm-cream school drapery textures for Stage 5:
  - `curtain_s5_albedo.png` (1024x1024): fine organic linen weave (ZERO horizontal moire),
    subtle warm cream-ivory body, distinctly darker double-folded 95mm bottom hem & top pinch header,
    delicate twin-needle hem stitch seam.
  - `curtain_s5_backlit.png` (1024x1024): physical translucency transmission mask — bright warm
    single-layer daylight body vs opaque darker 95mm double-folded bottom hem & 70mm pleated header,
    so backlit curtains glow luminously in the body while hems stay richly shaded (Ref 01 & 02!).
  - `curtain_s5_norm.png` (1024x1024): subtle micro-weave linen normal map (fine vertical slub only).
Run with Blender's Python or standard Python + numpy (writes PNG via pure stdlib zlib/struct).
"""
import os
import struct
import zlib
import numpy as np

OUT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "textures", "stage05"))
os.makedirs(OUT_DIR, exist_ok=True)


def save_png_rgb(path, arr_f32):
    """Save (H, W, 3) float32 [0..1] RGB image to 8-bit PNG without PIL."""
    arr = np.clip(np.round(arr_f32 * 255.0), 0, 255).astype(np.uint8)
    h, w, _ = arr.shape
    raw = b"".join(b"\x00" + arr[y].tobytes() for y in range(h))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def main():
    W, H = 1024, 1024
    rng = np.random.default_rng(501)

    # Organic vertical linen warp slubs (ZERO periodic horizontal weft stripes -> zero moire!)
    u = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]  # v=0 top in image -> v=1 bottom in image (flipY=False UV: v=0 bottom!)

    # Wait: in Blender UV0 of _add_sculpted_pinch_curtain: vz=0 is BOTTOM hem, vz=1 is TOP header!
    # In PNG row 0 is top of image (v_uv = 1.0), row H-1 is bottom of image (v_uv = 0.0)!
    # Let's define v_uv = 1.0 at row 0 (top header) and v_uv = 0.0 at row H-1 (bottom hem)!
    v_uv = np.linspace(1.0, 0.0, H, dtype=np.float32)[:, None]

    # Multi-scale smooth vertical slub variation
    warp_lo = np.interp(np.linspace(0, 96, W), np.arange(97), rng.normal(0.0, 1.0, 97)).astype(np.float32)[None, :]
    warp_hi = np.interp(np.linspace(0, 320, W), np.arange(321), rng.normal(0.0, 1.0, 321)).astype(np.float32)[None, :]
    micro = rng.normal(0.0, 1.0, (H, W)).astype(np.float32)
    # Gently blur micro vertically so linen reads soft woven, not TV static
    micro = (np.roll(micro, -1, axis=0) + 2.0 * micro + np.roll(micro, 1, axis=0)) * 0.25

    slub = warp_lo * 0.016 + warp_hi * 0.012 + micro * 0.008

    # Double-folded weighted bottom hem: bottom 95mm / 2226mm = 0.043 of curtain height!
    # Plus subtle darker pleated heading tape at top 65mm = 0.030 of height (Ref 01 & 02!)
    hem_mask = 1.0 / (1.0 + np.exp((v_uv - 0.046) * 260.0))
    header_mask = 1.0 / (1.0 + np.exp((0.968 - v_uv) * 260.0))

    # Crisp subtle twin-needle stitch line at top of bottom hem (v_uv = 0.046)
    stitch_band = np.exp(-((v_uv - 0.0465) / 0.0014) ** 2)
    dash = (np.sin(u * 2.0 * np.pi * 190.0) > 0.0).astype(np.float32)
    stitch = stitch_band * (0.35 + 0.65 * dash)

    # Warm cream-ivory school curtain albedo (Ref 01 & 02: bright warm cream body, deeper warm tan-beige double hem!)
    base_r = 0.875 + slub
    base_g = 0.842 + slub * 0.96
    base_b = 0.758 + slub * 0.88

    # Double-folded hem & header darken slightly in reflected albedo (even more in backlit transmission!)
    hem_shade = 1.0 - hem_mask * 0.145 - header_mask * 0.085 - stitch * 0.095
    albedo = np.stack([
        base_r * hem_shade,
        base_g * (hem_shade - hem_mask * 0.012),
        base_b * (hem_shade - hem_mask * 0.030),
    ], axis=-1)
    save_png_rgb(os.path.join(OUT_DIR, "curtain_s5_albedo.png"), albedo)

    # Backlit translucency map: single-layer fabric glows warmly (0.85..0.95), double-folded 95mm hem & top header
    # block most backlight (0.16..0.24), creating the iconic photographic backlit hem band in Ref 01 & 02!
    trans = 0.90 - hem_mask * 0.70 - header_mask * 0.58 - stitch * 0.18 + slub * 0.8
    # Gentle natural vertical daylight gradient (brightest across window pane middle, slightly softer at extreme bottom/top)
    win_glow = 0.82 + 0.18 * np.sin(np.clip((v_uv - 0.05) / 0.90, 0.0, 1.0) * np.pi)
    trans = np.clip(trans * win_glow, 0.10, 1.0)
    backlit = np.stack([trans * 1.00, trans * 0.965, trans * 0.880], axis=-1)
    save_png_rgb(os.path.join(OUT_DIR, "curtain_s5_backlit.png"), backlit)

    # Fine linen normal map (subtle vertical yarn relief + hem seam step)
    height = slub * 1.4 + hem_mask * 0.06 - stitch * 0.04
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 4.5
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 4.5
    nz = np.ones_like(gx)
    inv_l = 1.0 / np.sqrt(gx * gx + gy * gy + nz * nz)
    norm = np.stack([(-gx * inv_l) * 0.5 + 0.5, (-gy * inv_l) * 0.5 + 0.5, (nz * inv_l) * 0.5 + 0.5], axis=-1)
    save_png_rgb(os.path.join(OUT_DIR, "curtain_s5_norm.png"), norm)

    print("Generated Stage 5 curtain textures in:", OUT_DIR)


if __name__ == "__main__":
    main()
