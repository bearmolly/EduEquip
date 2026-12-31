"""
EduEquip Lab 3D V2 — Stage 4C-R2 Firefly-Rejection + Edge-Preserving Bilateral Lightmap Denoiser
Denoises all Stage 4C-R2 re-baked atlases (`lm_floor.png`, `lm_walls_ceiling.png`,
`lm_cab_carcass.png` [2048x2048 dedicated high-density cabinet/podium/blackboard carcass],
`lm_cab_props.png` [1024x1024 bins/trays/trims]).
"""
import os
import sys

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

import denoise_stage04c_lightmaps as dn4c

BASE_DIR = os.path.abspath(os.path.join(THIS_DIR, ".."))
TEX_DIR = os.path.join(BASE_DIR, "textures", "stage04c_r2")


def run_all():
    prev_dir = dn4c.TEX_DIR
    dn4c.TEX_DIR = TEX_DIR
    try:
        dn4c.denoise_lightmap("lm_floor.png", [
            (3, 1.8, 0.075),
            (7, 4.0, 0.065),
            (12, 7.0, 0.055),
        ])
        dn4c.denoise_lightmap("lm_walls_ceiling.png", [
            (4, 2.2, 0.11),
            (8, 4.5, 0.095),
            (14, 8.0, 0.085),
        ])
        # High-density 2048x2048 cabinet carcass: porcelain-smooth back panels & crisp shelf shadows!
        dn4c.denoise_lightmap("lm_cab_carcass.png", [
            (3, 1.8, 0.11),
            (8, 4.5, 0.10),
            (16, 9.0, 0.095),
        ])
        dn4c.denoise_lightmap("lm_cab_props.png", [
            (3, 1.6, 0.095),
            (6, 3.2, 0.085),
        ])
    finally:
        dn4c.TEX_DIR = prev_dir


if __name__ == "__main__":
    run_all()
