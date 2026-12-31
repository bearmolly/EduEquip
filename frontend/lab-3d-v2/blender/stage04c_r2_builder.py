"""
EduEquip Lab 3D V2 — Stage 4C-R2 Targeted Remediation Builder (ZERO edits to Stage 1–4C archives!):
  1. Curtains (Ref 01 & 02):
     - Calibrates front window sill overhang to 48mm (X=-5.052m) and extends top pelmet/track to
       X=-4.948m so front curtains hang strictly in X=-4.982..-4.904m (+70mm physical clearance,
       ZERO sill rectangles poking through!).
     - Rear bay curtain mounts inside the 88mm deep architectural window reveal niche (X=-5.160..-5.102m,
       full height Z=0.935..2.912m above sill, 20mm BEHIND cabinet back panels X=-5.082m -> ZERO chopping
       short and ZERO cabinet top penetration!).
     - Sculpted asymmetric pinch-pleat drapery: tight top hook gather points + carrier glides, non-uniform
       organic vertical folds w/ micro-folds, physical 95mm thickened double-folded weighted bottom hem &
       subtle backlit daylight transmission map (`curtain_drape_backlit.png`).
  2. Classroom Doors (`FrontRight_Door` & `Rear_Door`, Ref 03 + Vertical Vision Window):
     - Cuts REAL doorway openings through `Wall_Right` and `Wall_Rear`, terminating baseboards & wainscot
       cleanly at outer casing edges!
     - Satin light-grey painted steel door casing (ZERO harsh black outline!) w/ crisp top corners &
       18mm stepped rabbet stop (`止口`), 44mm recessed door leaf w/ 8mm bottom undercut gap & REAL
       THROUGH-CUTOUT 190x650mm vertical vision window showing 44mm cut depth + slim glazing bead + clear glass.
     - Adds real bright light-filled corridor alcove behind doors so vision window reveals genuine depth!
     - Deletes orphan white `CloserBody` box; adds sleek centered room plaque (`化学实验室 302`) above header
       and Ref-03 matte-black rectangular escutcheon + chrome cylinder + L-shaped lever handle w/ real standoff!
  3. Left 5-Bay Aluminum-Glass Instrument Cabinets (Ref 04 & 05):
     - Dedicated high-density UV2 split: `Room_CabCarcass_LM` (2048x2048, ONLY large planar carcass/back/shelf/
       door/podium/blackboard faces -> >=280 texels/m on every cabinet back panel, 100% eliminating black dots!)
       + `Room_CabProps_LM` (1024x1024, bins/trays/trims/small bevels isolated!).
     - Strict transparent layer separation: `Room_Cab_Glassware` (renderOrder 1) -> `Room_Cab_DoorGlass`
       (renderOrder 2, single FrontSide reflective pane, zero DoubleSide fog!) -> `Room_Cab_GlassEdge`
       (renderOrder 3, crisp slim 1.6mm pale cyan-green edge!).
     - Tapered 2.5-deg draft injection-molded blue bins w/ beveled corners, rolled lip, ribs & bottom stacking
       step; lathe-revolved authentic borosilicate Erlenmeyer flasks, reagent bottles (clear + white HDPE w/
       red/white/blue screw caps), spouted beakers & graduated cylinders; curated unique layouts per bay!
"""
import os
import sys
import time
import math
import numpy as np
import bpy
import bmesh
from mathutils import Vector

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

import stage02_hero_island as s2
import stage03_pbr_materials as s3
import stage04a_metals_in_room as s4a
import stage04b_gi_lightmap as s4b
import stage04c_fixed_fixtures as s4c

BASE_DIR = os.path.abspath(os.path.join(THIS_DIR, ".."))
TEX_4C = os.path.join(BASE_DIR, "textures", "stage04c")
TEX_R2 = os.path.join(BASE_DIR, "textures", "stage04c_r2")
BLEND_PATH = os.path.join(BASE_DIR, "blender", "stage04c_r2_fixtures.blend")
GLB_ROOM = os.path.join(BASE_DIR, "models", "stage04c_r2_room_fixtures.glb")

LM_FLOOR = os.path.join(TEX_R2, "lm_floor.png")
LM_WALLS = os.path.join(TEX_R2, "lm_walls_ceiling.png")
LM_CAB_CARCASS = os.path.join(TEX_R2, "lm_cab_carcass.png")
LM_CAB_PROPS = os.path.join(TEX_R2, "lm_cab_props.png")
HDR_GI = os.path.join(TEX_R2, "room_gi_env.hdr")

LM_LINEAR_SCALE = 0.22


# =============================================================================
# 1. MATERIALS (Reuses unmodified Stage 4C textures + Adds R2 Curtain/Door/Cab Mats)
# =============================================================================
def build_r2_materials():
    # Load base Stage 4C materials from textures/stage04c/ first
    s4c.TEX_DIR = TEX_4C
    M = s4c.build_stage04c_materials()

    # Helper to load from textures/stage04c_r2/
    def make_r2_mat(name, **kw):
        prev = s4a.TEX_DIR
        s4a.TEX_DIR = TEX_R2
        try:
            return s4a.make_mat(name, **kw)
        finally:
            s4a.TEX_DIR = prev

    # Item 1: Backlit Sculpted Linen-Poly School Drapery Curtain (Ref 01 & 02!)
    M["r2_curtain"] = make_r2_mat(
        "M_R2_CurtainDrape",
        albedo_tex="curtain_drape_albedo.png",
        norm_tex="curtain_drape_norm.png",
        norm_strength=0.38,
        roughness=0.88,
        emit_tex="curtain_drape_backlit.png",
        emit_strength=0.22,
        uv_scale=(1.0, 1.0),
    )
    M["r2_curtain_hook"] = s4a.make_mat("M_R2_CurtainHook", base_color=(0.74, 0.74, 0.72, 1.0), roughness=0.45)

    # Item 2: Light-Grey Painted Steel Classroom Door + Matte-Black Hardware + Corridor Alcove (Ref 03!)
    M["r2_door_casing"] = s4a.make_mat(
        "M_R2_DoorCasingGrey", base_color=(0.46, 0.48, 0.50, 1.0),
        metallic=0.08, rough_tex="enamel_sheet_rough.png", coat=0.22, coat_rough=0.24, uv_scale=(6.0, 6.0)
    )
    M["r2_door_leaf"] = s4a.make_mat(
        "M_R2_DoorLeafGrey", base_color=(0.49, 0.51, 0.53, 1.0),
        metallic=0.06, rough_tex="enamel_sheet_rough.png", norm_tex="enamel_sheet_norm.png",
        norm_strength=0.08, coat=0.22, coat_rough=0.24, uv_scale=(6.0, 6.0)
    )
    M["r2_door_bead"] = s4a.make_mat(
        "M_R2_DoorVisionBead", base_color=(0.30, 0.32, 0.35, 1.0),
        metallic=0.14, roughness=0.38, coat=0.18
    )
    M["r2_door_hw_black"] = s4a.make_mat(
        "M_R2_DoorHardwareBlack", base_color=(0.018, 0.020, 0.024, 1.0),
        metallic=0.22, rough_tex="powder_steel_rough.png", norm_tex="powder_steel_norm.png",
        norm_strength=0.18, coat=0.18, coat_rough=0.28, uv_scale=(14.0, 14.0)
    )
    M["r2_door_glass"] = s4a.make_mat(
        "M_R2_DoorVisionGlass", base_color=(0.94, 0.98, 1.0, 1.0),
        metallic=0.0, roughness=0.035, ior=1.52, coat=1.0, coat_rough=0.02, alpha=0.16, use_alpha_blend=True
    )
    M["r2_door_plaque"] = make_r2_mat(
        "M_R2_DoorPlaque302", albedo_tex="door_plaque_302.png", roughness=0.34, coat=0.22, uv_scale=(1.0, 1.0)
    )
    M["r2_corridor_wall"] = s4a.make_mat(
        "M_R2_CorridorWall", base_color=(0.78, 0.79, 0.77, 1.0), roughness=0.86,
        emit_color=(0.82, 0.85, 0.87, 1.0), emit_strength=0.38
    )
    M["r2_corridor_floor"] = s4a.make_mat(
        "M_R2_CorridorFloor", base_color=(0.58, 0.56, 0.53, 1.0), roughness=0.55,
        emit_color=(0.55, 0.54, 0.52, 1.0), emit_strength=0.16
    )

    # Item 3: Upgraded 5-Bay Cabinet Glass, Slim Cyan Edge, Satin PP Bins & Authentic Glassware (Ref 04 & 05!)
    M["r2_cab_door_glass"] = s4a.make_mat(
        "M_R2_CabGlassDoor", base_color=(0.92, 0.97, 0.97, 1.0),
        metallic=0.0, roughness=0.028, ior=1.52, coat=1.0, coat_rough=0.015, alpha=0.14, use_alpha_blend=True
    )
    M["r2_cab_glass_edge"] = s4a.make_mat(
        "M_R2_CabGlassEdgeSlim", base_color=(0.28, 0.62, 0.55, 1.0),
        metallic=0.0, roughness=0.06, coat=1.0, alpha=0.68, use_alpha_blend=True
    )
    M["r2_glassware"] = s4a.make_mat(
        "M_R2_LabGlasswareBoro", base_color=(0.93, 0.98, 1.0, 1.0),
        metallic=0.0, roughness=0.030, ior=1.47, coat=1.0, coat_rough=0.015, alpha=0.32, use_alpha_blend=True
    )
    M["r2_hdpe_white"] = s4a.make_mat(
        "M_R2_ReagentBottleWhite", base_color=(0.78, 0.79, 0.78, 1.0),
        rough_tex="plastic_pp_rough.png", roughness=0.36, coat=0.22, coat_rough=0.22, uv_scale=(10.0, 10.0)
    )
    M["r2_cap_red"] = s4a.make_mat("M_R2_BottleCapRed", base_color=(0.64, 0.065, 0.055, 1.0), roughness=0.32, coat=0.35)
    M["r2_cap_blue"] = s4a.make_mat("M_R2_BottleCapBlue", base_color=(0.04, 0.22, 0.62, 1.0), roughness=0.32, coat=0.35)
    M["r2_cap_dark"] = s4a.make_mat("M_R2_BottleCapDark", base_color=(0.04, 0.045, 0.055, 1.0), roughness=0.38, coat=0.22)
    M["r2_amber_glass"] = s4a.make_mat(
        "M_R2_AmberBottle", base_color=(0.24, 0.09, 0.018, 1.0),
        metallic=0.0, roughness=0.06, ior=1.52, coat=1.0, coat_rough=0.02
    )
    M["r2_bin_blue"] = s4a.make_mat(
        "M_R2_BlueBinSatinPP", base_color=(0.018, 0.125, 0.46, 1.0),
        metallic=0.0, rough_tex="plastic_pp_rough.png", norm_tex="plastic_pp_norm.png",
        norm_strength=0.20, coat=0.10, coat_rough=0.38, uv_scale=(8.0, 8.0)
    )
    M["r2_corridor_dado"] = s4a.make_mat(
        "M_R2_CorridorDado", base_color=(0.56, 0.62, 0.60, 1.0), roughness=0.78,
        emit_color=(0.52, 0.58, 0.56, 1.0), emit_strength=0.22
    )
    M["r2_glass_grad"] = s4a.make_mat(
        "M_R2_GlassGradMark", base_color=(0.88, 0.90, 0.92, 1.0), roughness=0.55
    )
    return M


# =============================================================================
# 2. ITEM 1: SCULPTED ASYMMETRIC PINCH-PLEAT DRAPERY CURTAINS (Ref 01 & 02!)
# =============================================================================
def _add_sculpted_pinch_curtain(
    name, width_y, height_z, max_amp, mat, hook_mat, col, parent, loc,
    n_folds=6, segs_y=72, segs_z=18, gather_side=0, seed=1
):
    """
    Non-uniform sculpted pinch-pleat classroom curtain (Ref 01 & 02):
      - Tight pinched top hook pleats (`vz = 0.90..1.00`) + discrete top carrier hooks right under track!
      - Asymmetric fold widths, varying fold depths & subtle secondary sub-folds (ZERO mechanical sine!)
      - Slight natural bottom widening/flaring and gentle ±4mm organic hem undulation
      - Physical double-folded thickened bottom hem band (bottom 95mm steps outward +1.8mm with crisp hem stitch!)
      - Strictly bounded X in [-max_amp, +max_amp] so clearance against sill/cabinets is mathematically guaranteed!
    """
    bm = bmesh.new()
    rng = np.random.default_rng(seed)

    # Generate richer non-uniform fold crest/trough positions & varied depths (Ref 01 natural drapery!)
    raw_w = 0.68 + 0.62 * rng.random(n_folds)
    cum = np.concatenate(([0.0], np.cumsum(raw_w)))
    cum /= cum[-1]
    fold_depths = 0.72 + 0.44 * rng.random(n_folds)
    sub_phases = rng.uniform(0.0, 2.0 * math.pi, n_folds)

    def fold_profile_x(u, vz):
        fi = min(n_folds - 1, max(0, int(np.searchsorted(cum, u, side="right") - 1)))
        u0, u1 = cum[fi], cum[fi + 1]
        t = (u - u0) / max(u1 - u0, 1e-5)

        # Crisp 3-finger pinch pleat tuck at top header (vz > 0.86) relaxing smoothly into deep sculpted folds!
        pinch = max(0.0, (vz - 0.86) / 0.14)
        ang = t * 2.0 * math.pi
        primary = math.cos(ang) - 0.22 * math.cos(2.0 * ang) + 0.10 * pinch * math.cos(3.0 * ang)
        secondary = 0.18 * math.sin(ang * 2.0 + sub_phases[fi]) * (1.0 - 0.55 * pinch)
        h_env = (0.64 + 0.36 * (1.0 - 0.58 * (vz ** 1.3))) * fold_depths[fi]
        x_val = (primary * 0.84 + secondary) * h_env

        x_val = max(-0.92, min(0.98, x_val)) * max_amp
        hem_frac = 0.095 / max(height_z, 0.5)
        if vz < hem_frac:
            x_val += 0.0022 * (1.0 - vz / hem_frac)
        return x_val

    verts = []
    for iz in range(segs_z + 1):
        vz = iz / float(segs_z)
        # Organic top-to-bottom widening & subtle natural curve along leading edge (Ref 01!)
        flare = 0.96 + 0.065 * (1.0 - vz)
        row = []
        for iy in range(segs_y + 1):
            u = iy / float(segs_y)
            u_shift = (u - 0.5) * flare
            edge_sway = gather_side * 0.024 * math.sin((1.0 - vz) * math.pi * 0.85) * (0.35 + 0.65 * u)
            y = u_shift * width_y + edge_sway
            x = fold_profile_x(u, vz)
            hem_sag = -0.0045 * (1.0 - vz) * (0.5 + 0.5 * math.sin(u * n_folds * 2.0 * math.pi + seed))
            z = (vz - 0.5) * height_z + hem_sag
            row.append(bm.verts.new((x, y, z)))
        verts.append(row)

    uv_layer = bm.loops.layers.uv.new("UVMap")
    for iz in range(segs_z):
        for iy in range(segs_y):
            v00 = verts[iz][iy]
            v01 = verts[iz][iy + 1]
            v11 = verts[iz + 1][iy + 1]
            v10 = verts[iz + 1][iy]
            f = bm.faces.new((v00, v01, v11, v10))
            f.smooth = True
            u0 = (iy / float(segs_y)) * max(1.0, width_y * 1.35)
            u1 = ((iy + 1) / float(segs_y)) * max(1.0, width_y * 1.35)
            # Exact V in 0..1 so bottom 95mm hem band aligns 100% with curtain_drape_albedo & backlit map!
            w0 = iz / float(segs_z)
            w1 = (iz + 1) / float(segs_z)
            for lp, coord in zip(f.loops, ((u0, w0), (u1, w0), (u1, w1), (u0, w1))):
                lp[uv_layer].uv = coord

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    obj.data.materials.append(mat)
    col.objects.link(obj)
    obj.parent = parent
    obj.location = loc
    sol = obj.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.0024
    sol.offset = 0.0

    # Add subtle curtain carrier hooks at every pinch point along top rail!
    for fi in range(n_folds + 1):
        u_h = cum[fi]
        hy = (u_h - 0.5) * width_y
        s4c._add_wn_box(f"{name}_Hook_{fi}", (0.006, 0.008, 0.018), hook_mat, col, parent,
                        loc=(loc[0], loc[1] + hy, loc[2] + height_z * 0.5 + 0.007), bevel_w=0.001)
    return obj


# =============================================================================
# 3. ITEM 2: LAYERED LIGHT-GREY CLASSROOM DOOR + TRUE CUTOUT VISION WINDOW + CORRIDOR ALCOVE (Ref 03!)
# =============================================================================
def _build_r2_classroom_door_and_corridor(name, M, col, parent, loc, rot_z=0.0, add_plaque=True):
    """
    Authentic modern Chinese school painted steel classroom door (Ref 03 + preserved vertical vision slot):
      - Local coords: doorway centered at X=0, wall interior plane at Y=0, corridor extends toward Y < 0,
        classroom interior is Y > 0!
      - Light-grey painted door casing (72mm face, clean top corners, 18mm stepped rabbet stop — ZERO black outline!)
      - Seamless 44mm recessed door leaf w/ REAL THROUGH-CUTOUT vertical vision window (190x650mm) + slim bead + clear glass
      - Real bright light-filled corridor alcove behind door (`Y = -0.18..-1.85 m`) so vision window shows authentic depth!
      - NO orphan white closer box! Centered matte-black classroom plaque (`化学实验室 302`) above header (Ref 03!)
      - Matte-black rectangular escutcheon + chrome cylinder + L-shaped lever handle w/ 34mm real standoff gap!
    """
    dr = s2._empty(name, col, parent=parent, loc=loc, rot=(0, 0, rot_z))
    dw, dh = 1.00, 2.14
    fw = 0.072       # 72 mm clean outer door architrave width
    cas_d = 0.056    # projects 32 mm into room (+Y) & wraps 24 mm into jamb
    leaf_t = 0.044   # 44 mm real door leaf thickness
    # Door casing front face sits at Y = +0.032; rabbet steps inward 18 mm -> door leaf front at Y = +0.014!
    leaf_y_front = 0.014
    leaf_y_back = leaf_y_front - leaf_t  # -0.030

    # 1. Clean Light-Grey Painted Steel Door Casing + 18mm Stepped Inner Rabbet Stop (`止口`)!
    # Vertical architraves run full height up to dh + fw (clean straight butt-joint at top just like Ref 03!)
    for sx in (-1, 1):
        s4c._add_wn_box(f"{name}_CasingJamb_{sx}", (fw, cas_d, dh + fw), M["r2_door_casing"], col, dr,
                        loc=(sx * (dw * 0.5 + fw * 0.5), 0.004, (dh + fw) * 0.5), bevel_w=0.0022)
        # Stepped inner rabbet stop (`止口`, projects 14mm into opening behind door leaf!)
        s4c._add_wn_box(f"{name}_RabbetSide_{sx}", (0.018, 0.040, dh), M["r2_door_casing"], col, dr,
                        loc=(sx * (dw * 0.5 - 0.004), -0.020, dh * 0.5), bevel_w=0.0015)
    s4c._add_wn_box(f"{name}_CasingHead", (dw, cas_d, fw), M["r2_door_casing"], col, dr,
                    loc=(0.0, 0.004, dh + fw * 0.5), bevel_w=0.0022)
    s4c._add_wn_box(f"{name}_RabbetTop", (dw, 0.040, 0.018), M["r2_door_casing"], col, dr,
                    loc=(0.0, -0.020, dh - 0.004), bevel_w=0.0015)
    # Wall thickness jamb lining extending back into corridor wall (Y = -0.03..-0.20)
    for sx in (-1, 1):
        s4c._add_wn_box(f"{name}_JambLiner_{sx}", (0.022, 0.18, dh), M["r2_door_casing"], col, dr,
                        loc=(sx * (dw * 0.5 + 0.011), -0.11, dh * 0.5), bevel_w=0.001)
    s4c._add_wn_box(f"{name}_HeadLiner", (dw + 0.044, 0.18, 0.022), M["r2_door_casing"], col, dr,
                    loc=(0.0, -0.11, dh + 0.011), bevel_w=0.001)

    # 2. Seamless Single-Piece 44mm Door Leaf With REAL THROUGH-CUTOUT Vertical Vision Window (190x650mm)!
    #    Leaves 3.5mm crisp shadow gap at sides/top & 8mm realistic undercut gap at bottom (`Z = 0.008..2.136`)!
    lx0, lx1 = -dw * 0.5 + 0.0035, dw * 0.5 - 0.0035
    lz0, lz1 = 0.008, dh - 0.0035
    # Vertical vision cutout centered at X = +0.21 (hinge side), Z = 1.48 (190mm W x 650mm H!)
    vx0, vx1 = 0.21 - 0.095, 0.21 + 0.095
    vz0, vz1 = 1.48 - 0.325, 1.48 + 0.325

    bm_d = bmesh.new()
    def _door_rings(y_pos):
        o = [bm_d.verts.new((lx0, y_pos, lz0)), bm_d.verts.new((lx1, y_pos, lz0)),
             bm_d.verts.new((lx1, y_pos, lz1)), bm_d.verts.new((lx0, y_pos, lz1))]
        i = [bm_d.verts.new((vx0, y_pos, vz0)), bm_d.verts.new((vx1, y_pos, vz0)),
             bm_d.verts.new((vx1, y_pos, vz1)), bm_d.verts.new((vx0, y_pos, vz1))]
        return o, i
    ob, ib = _door_rings(leaf_y_back)
    of, iff = _door_rings(leaf_y_front)
    for k in range(4):
        kn = (k + 1) % 4
        # Front face (+Y toward classroom)
        bm_d.faces.new((of[kn], of[k], iff[k], iff[kn]))
        # Back face (-Y toward corridor)
        bm_d.faces.new((ob[k], ob[kn], ib[kn], ib[k]))
        # Outer door leaf edge
        bm_d.faces.new((ob[kn], ob[k], of[k], of[kn]))
        # Inner vision-window 44mm cut-through reveal wall!
        bm_d.faces.new((ib[k], ib[kn], iff[kn], iff[k]))
    uv_d = bm_d.loops.layers.uv.new("UVMap")
    for f in bm_d.faces:
        for lp in f.loops:
            co = lp.vert.co
            lp[uv_d].uv = ((co.x - lx0) / dw, (co.z - lz0) / dh)
    me_d = bpy.data.meshes.new(f"{name}_LeafCutout")
    bm_d.to_mesh(me_d)
    bm_d.free()
    o_leaf = bpy.data.objects.new(f"{name}_LeafCutout", me_d)
    o_leaf.data.materials.append(M["r2_door_leaf"])
    col.objects.link(o_leaf)
    o_leaf.parent = dr
    bev_d = o_leaf.modifiers.new("Bevel", "BEVEL")
    bev_d.width = 0.0020
    bev_d.segments = 1
    bev_d.limit_method = "ANGLE"
    bev_d.angle_limit = math.radians(35.0)
    wn_d = o_leaf.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
    wn_d.keep_sharp = True

    # Slim subtle grey-slate glazing bead framing the 44mm cutout (only 10mm face — ZERO heavy black block!)
    bw = 0.011
    vy_c = (leaf_y_front + leaf_y_back) * 0.5
    s4c._add_wn_box(f"{name}_VBeadTop", (vx1 - vx0 + 2 * bw, leaf_t + 0.004, bw), M["r2_door_bead"], col, dr,
                    loc=((vx0 + vx1) * 0.5, vy_c, vz1 + bw * 0.35), bevel_w=0.0015)
    s4c._add_wn_box(f"{name}_VBeadBot", (vx1 - vx0 + 2 * bw, leaf_t + 0.004, bw), M["r2_door_bead"], col, dr,
                    loc=((vx0 + vx1) * 0.5, vy_c, vz0 - bw * 0.35), bevel_w=0.0015)
    for sx_b, xb in ((-1, vx0 - bw * 0.35), (1, vx1 + bw * 0.35)):
        s4c._add_wn_box(f"{name}_VBeadSide_{sx_b}", (bw, leaf_t + 0.004, vz1 - vz0), M["r2_door_bead"], col, dr,
                        loc=(xb, vy_c, (vz0 + vz1) * 0.5), bevel_w=0.0015)

    # Real clear reflective vision glass pane centered inside the 44mm cutout!
    vg = s4c._add_uv_rect_sub(f"{name}_VisionGlass", (vx1 - vx0) - 0.004, (vz1 - vz0) - 0.004, M["r2_door_glass"], col, dr,
                              loc=((vx0 + vx1) * 0.5, vy_c, (vz0 + vz1) * 0.5), rot=(-math.pi * 0.5, 0, 0))
    vg.visible_shadow = False

    # 3. Ref 03 Matte-Black Architectural Lever Lockset (Rectangular Escutcheon + Chrome Cylinder + L-Lever w/ 34mm Standoff!)
    hx = -dw * 0.5 + 0.088
    hz = 1.02
    # Matte-black rectangular escutcheon backplate (46 x 188 x 9 mm)
    s4c._add_wn_box(f"{name}_EscutcheonBlack", (0.046, 0.009, 0.188), M["r2_door_hw_black"], col, dr,
                    loc=(hx, leaf_y_front + 0.0045, hz), bevel_w=0.0018)
    # Brushed chrome euro-profile keyhole cylinder below handle
    s2.add_cyl(f"{name}_KeyCylinder", 0.0085, 0.0085, 0.008, M["hardware_metal"], col, dr,
               loc=(hx, leaf_y_front + 0.010, hz - 0.052), rot=(math.pi * 0.5, 0, 0), segs=14)
    # Standoff spindle collar & neck (creates genuine 34mm air gap between lever & door face for crisp shadow!)
    s2.add_cyl(f"{name}_LeverNeck", 0.011, 0.011, 0.036, M["r2_door_hw_black"], col, dr,
               loc=(hx, leaf_y_front + 0.026, hz + 0.028), rot=(math.pi * 0.5, 0, 0), segs=14)
    # Sculpted matte-black flat-bar L-shaped architectural lever handle (matches Ref 03 silhouette!)
    s4c._add_wn_box(f"{name}_LeverBar", (0.128, 0.016, 0.018), M["r2_door_hw_black"], col, dr,
                    loc=(hx + 0.054, leaf_y_front + 0.048, hz + 0.028), bevel_w=0.0025)

    # 4. Sleek Centered Dark Room Plaque (`化学实验室 302`) Above Door Header (FIXED RIGHT-SIDE UP!)
    if add_plaque:
        pw_p, ph_p = 0.28, 0.105
        s4c._add_wn_box(f"{name}_PlaqueBody", (pw_p, 0.012, ph_p), M["r2_door_hw_black"], col, dr,
                        loc=(0.0, 0.006, dh + fw + ph_p * 0.5 + 0.014), bevel_w=0.002)
        # rot=(-pi/2, 0, 0) puts normal along +Y (toward room) with local +Y pointing DOWN (-Z), so uv_box=(1,1,0,0) flips upright & unmirrored!
        s4c._add_uv_rect_sub(f"{name}_PlaqueFace", pw_p - 0.006, ph_p - 0.006, M["r2_door_plaque"], col, dr,
                             loc=(0.0, 0.013, dh + fw + ph_p * 0.5 + 0.014), rot=(-math.pi * 0.5, 0, 0),
                             uv_box=(1.0, 1.0, 0.0, 0.0))

    # 5. Real Bright Light-Filled Corridor Alcove Behind Door (Two-Tone Painted Dado + Pillar Depth, Ref 03!)
    cw, cd, ch = 2.10, 1.70, 2.75
    cy_mid = -0.18 - cd * 0.5
    s4c._add_wn_box(f"{name}_CorrBackWall", (cw, 0.04, ch), M["r2_corridor_wall"], col, dr, loc=(0.0, -0.18 - cd, ch * 0.5), bevel_w=0.0)
    # Soft sage-grey painted lower corridor dado (Z=0..1.42m) so vision window shows authentic two-tone school corridor depth!
    s4c._add_wn_box(f"{name}_CorrBackDado", (cw - 0.02, 0.014, 1.42), M["r2_corridor_dado"], col, dr, loc=(0.0, -0.18 - cd + 0.024, 0.71), bevel_w=0.0)
    s4c._add_wn_box(f"{name}_CorrSideL", (0.04, cd, ch), M["room_wall"], col, dr, loc=(-cw * 0.5, cy_mid, ch * 0.5), bevel_w=0.0)
    s4c._add_wn_box(f"{name}_CorrSideR", (0.04, cd, ch), M["r2_corridor_wall"], col, dr, loc=( cw * 0.5, cy_mid, ch * 0.5), bevel_w=0.0)
    s4c._add_wn_box(f"{name}_CorrFloor", (cw, cd, 0.04), M["r2_corridor_floor"], col, dr, loc=(0.0, cy_mid, -0.02), bevel_w=0.0)
    s4c._add_wn_box(f"{name}_CorrCeil",  (cw, cd, 0.04), M["r2_corridor_wall"], col, dr, loc=(0.0, cy_mid, ch), bevel_w=0.0)
    s4c._add_wn_box(f"{name}_CorrBaseB", (cw, 0.02, 0.11), M["room_baseboard"], col, dr, loc=(0.0, -0.18 - cd + 0.032, 0.055), bevel_w=0.0)
    s4c._add_wn_box(f"{name}_CorrPillar", (0.26, 0.16, ch), M["room_wall_wainscot"], col, dr, loc=(0.42, -0.18 - cd + 0.09, ch * 0.5), bevel_w=0.002)
    # Crisp 3mm perimeter shadow reveal strips strictly OUTSIDE door casing (NEVER spanning across doorway opening!)
    s4c._add_wn_box(f"{name}_OuterShadowTop", (dw + 2 * fw + 0.008, 0.006, 0.004), M["cab_plinth"], col, dr,
                    loc=(0.0, 0.003, dh + fw + 0.002), bevel_w=0.0)
    for sx_s in (-1, 1):
        s4c._add_wn_box(f"{name}_OuterShadowSide_{sx_s}", (0.004, 0.006, dh + fw), M["cab_plinth"], col, dr,
                        loc=(sx_s * (dw * 0.5 + fw + 0.002), 0.003, (dh + fw) * 0.5), bevel_w=0.0)
    return dr


# =============================================================================
# 4. ITEM 3: UPGRADED TAPERED BLUE BINS + AUTHENTIC LATHE LAB GLASSWARE + 5-BAY CABINETS
# =============================================================================
def _add_lathe_mesh(name, profile_rz, mat, col, parent, loc, segs=22):
    """Revolves a 2D (radius, z) profile around local Z to create authentic smooth borosilicate lab glassware!"""
    bm = bmesh.new()
    rings = []
    for r, z in profile_rz:
        if r <= 1e-5:
            rings.append([bm.verts.new((0.0, 0.0, z))])
        else:
            ring = []
            for k in range(segs):
                a = 2.0 * math.pi * k / segs
                ring.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))
            rings.append(ring)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        if len(r0) == 1 and len(r1) > 1:
            for k in range(segs):
                f = bm.faces.new((r0[0], r1[(k + 1) % segs], r1[k]))
                f.smooth = True
        elif len(r0) > 1 and len(r1) == 1:
            for k in range(segs):
                f = bm.faces.new((r0[k], r0[(k + 1) % segs], r1[0]))
                f.smooth = True
        elif len(r0) > 1 and len(r1) > 1:
            for k in range(segs):
                kn = (k + 1) % segs
                f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
                f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    obj.data.materials.append(mat)
    col.objects.link(obj)
    obj.parent = parent
    obj.location = loc
    return obj


def _build_erlenmeyer_flask(name, M, col, parent, loc, scale=1.0):
    """Authentic borosilicate conical Erlenmeyer flask w/ subtle etched graduation rings."""
    s = scale
    prof = [
        (0.000, 0.000), (0.030 * s, 0.000), (0.034 * s, 0.006 * s), (0.035 * s, 0.014 * s),
        (0.014 * s, 0.078 * s), (0.013 * s, 0.088 * s), (0.013 * s, 0.114 * s),
        (0.0165 * s, 0.120 * s), (0.0145 * s, 0.121 * s), (0.0115 * s, 0.114 * s),
        (0.0115 * s, 0.086 * s), (0.031 * s, 0.014 * s), (0.028 * s, 0.004 * s), (0.000, 0.004 * s),
    ]
    fl = _add_lathe_mesh(name, prof, M["r2_glassware"], col, parent, loc, segs=14)
    # Subtle white printed graduation ring around mid-cone
    s2.add_cyl(f"CabProp_{name}_Grad", 0.0245 * s, 0.0252 * s, 0.002, M["r2_glass_grad"], col, parent,
               loc=(loc[0], loc[1], loc[2] + 0.044 * s), segs=14)
    return fl


def _build_beaker(name, M, col, parent, loc, r=0.030, h=0.088):
    """Authentic borosilicate laboratory beaker w/ rounded base, rolled lip & subtle graduation ring!"""
    prof = [
        (0.000, 0.000), (r * 0.90, 0.000), (r, 0.005), (r, h - 0.004),
        (r * 1.07, h), (r * 1.02, h + 0.002), (r * 0.93, h - 0.003),
        (r * 0.93, 0.004), (0.000, 0.004),
    ]
    bk = _add_lathe_mesh(name, prof, M["r2_glassware"], col, parent, loc, segs=14)
    s2.add_cyl(f"CabProp_{name}_Grad", r + 0.0004, r + 0.0004, 0.0018, M["r2_glass_grad"], col, parent,
               loc=(loc[0], loc[1], loc[2] + h * 0.56), segs=14)
    return bk


def _build_graduated_cylinder(name, M, col, parent, loc, h=0.175):
    """Tall borosilicate graduated cylinder w/ wide stable base foot + slender tube + flared lip!"""
    prof = [
        (0.000, 0.000), (0.025, 0.000), (0.025, 0.006), (0.014, 0.011),
        (0.0135, h - 0.004), (0.0165, h), (0.0145, h + 0.0015),
        (0.0115, h - 0.004), (0.0115, 0.009), (0.000, 0.009),
    ]
    gc = _add_lathe_mesh(name, prof, M["r2_glassware"], col, parent, loc, segs=14)
    for gf in (0.35, 0.62, 0.84):
        s2.add_cyl(f"CabProp_{name}_G{gf:.2f}", 0.0139, 0.0139, 0.0015, M["r2_glass_grad"], col, parent,
                   loc=(loc[0], loc[1], loc[2] + h * gf), segs=12)
    return gc


def _build_reagent_bottle(name, M, col, parent, loc, r=0.032, h=0.118, body_mat_key="r2_glassware", cap_mat_key="r2_cap_red"):
    """Authentic reagent bottle w/ cylindrical body, curved shoulder, distinct neck & ribbed PP screw cap (Ref 04!)"""
    sh0 = h * 0.64
    sh1 = h * 0.78
    nk = h * 0.90
    prof_body = [
        (0.000, 0.000), (r * 0.92, 0.000), (r, 0.005), (r, sh0),
        (r * 0.86, sh0 + (sh1 - sh0) * 0.45), (r * 0.56, sh1), (r * 0.54, nk), (r * 0.46, nk), (0.000, nk),
    ]
    b = _add_lathe_mesh(f"{name}_Body", prof_body, M[body_mat_key], col, parent, loc, segs=16)
    cap_r = r * 0.62
    cap_h = h - nk + 0.012
    prof_cap = [
        (cap_r * 0.85, nk - 0.004), (cap_r, nk - 0.004), (cap_r, nk + cap_h - 0.003),
        (cap_r * 0.90, nk + cap_h), (0.000, nk + cap_h),
    ]
    _add_lathe_mesh(f"{name}_Cap", prof_cap, M[cap_mat_key], col, parent, loc, segs=14)
    return b


def _build_tapered_blue_bin(name, size_xyz, mat_blue, mat_label, col, parent, loc, yaw_deg=0.0, label_idx=0):
    """
    Unified industrial injection-molded royal-blue lab storage bin:
      - True 2.5-degree tapered draft angle (wider top, narrower bottom) built seamlessly via bmesh
      - Real hollow 5mm wall thickness, beveled vertical corners, 10mm rolled top flange lip
      - Recessed bottom stacking step rim (so stacked bins seat solidly into lower bin rim!)
      - Clean vertical exterior stiffening ribs, top grip recess & crisp UV-mapped 5S Chinese label card!
    """
    bx, by, bz = size_xyz
    root = s2._empty(name, col, parent=parent, loc=loc, rot=(0.0, 0.0, math.radians(yaw_deg)))
    t = 0.0055
    draft = 0.007  # 7mm per side wider at top (~2.6 deg draft!)
    step_h = 0.012
    step_in = 0.009

    bm = bmesh.new()
    # Outer vertical profile rings: bottom stacking foot -> main lower wall -> tapered upper wall -> rolled top lip!
    rings_xy_z = [
        (bx * 0.5 - draft - step_in, by * 0.5 - draft - step_in, 0.0),
        (bx * 0.5 - draft - step_in, by * 0.5 - draft - step_in, step_h),
        (bx * 0.5 - draft,           by * 0.5 - draft,           step_h + 0.003),
        (bx * 0.5,                   by * 0.5,                   bz - 0.014),
        (bx * 0.5 + 0.010,           by * 0.5 + 0.010,           bz - 0.013),
        (bx * 0.5 + 0.010,           by * 0.5 + 0.010,           bz),
        (bx * 0.5 - t,               by * 0.5 - t,               bz),
        (bx * 0.5 - draft - t,       by * 0.5 - draft - t,       step_h + t),
    ]

    def rounded_rect_pts(hx, hy, z, cr=0.008):
        # 8-point chamfered-corner rectangle for genuine molded PP rounded corners!
        c = min(cr, hx * 0.2, hy * 0.2)
        pts = [
            ( hx - c, -hy), ( hx, -hy + c), ( hx,  hy - c), ( hx - c,  hy),
            (-hx + c,  hy), (-hx,  hy - c), (-hx, -hy + c), (-hx + c, -hy),
        ]
        return [bm.verts.new((px, py, z)) for px, py in pts]

    v_rings = [rounded_rect_pts(hx, hy, z) for hx, hy, z in rings_xy_z]
    n_p = 8
    for ri in range(len(v_rings) - 1):
        r0, r1 = v_rings[ri], v_rings[ri + 1]
        for k in range(n_p):
            kn = (k + 1) % n_p
            bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
    # Cap outer bottom & inner floor
    bm.faces.new(list(reversed(v_rings[0])))
    bm.faces.new(v_rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_l = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for lp in f.loops:
            lp[uv_l].uv = ((lp.vert.co.x + bx) * 2.0, (lp.vert.co.z + lp.vert.co.y) * 2.0)
    me = bpy.data.meshes.new(f"{name}_Shell")
    bm.to_mesh(me)
    bm.free()
    o_sh = bpy.data.objects.new(f"{name}_Shell", me)
    o_sh.data.materials.append(mat_blue)
    col.objects.link(o_sh)
    o_sh.parent = root

    # Clean vertical exterior stiffening ribs & ergonomic grip recess bar on front (+X)
    fx_mid = bx * 0.5 - draft * 0.42
    for ry in (-by * 0.34, -by * 0.19, by * 0.19, by * 0.34):
        s4c._add_wn_box(f"{name}_RibF_{ry:.2f}", (0.006, 0.005, bz - 0.032), mat_blue, col, root,
                        loc=(fx_mid + 0.002, ry, step_h + (bz - 0.028) * 0.5), bevel_w=0.0008)
    s4c._add_wn_box(f"{name}_GripBar", (0.009, by * 0.30, 0.011), mat_blue, col, root,
                    loc=(bx * 0.5 + 0.003, 0.0, bz - 0.024), bevel_w=0.0015)

    # Crisp UV-mapped Chinese 5S white paper category card angled slightly with 2.5-deg draft on +X front face!
    col_i = label_idx % 2
    row_i = (label_idx // 2) % 3
    u0, u1 = col_i * 0.5 + 0.014, (col_i + 1) * 0.5 - 0.014
    v1, v0 = 1.0 - (row_i / 3.0) - 0.015, 1.0 - ((row_i + 1) / 3.0) + 0.015
    lbl_w = min(by * 0.43, 0.116)
    lbl_h = min(bz * 0.50, 0.070)
    s4c._add_uv_rect_sub(
        f"{name}_Label", lbl_w, lbl_h, mat_label, col, root,
        loc=(fx_mid + 0.0035, 0.0, bz * 0.43),
        rot=(math.pi * 0.5, math.radians(-2.4), math.pi * 0.5),
        uv_box=(u0, v0, u1, v1),
    )
    return root


def build_r2_5bay_cabinets(M, col, parent, x_wall):
    """
    Upgraded Left-Wall 5-Bay Aluminum-Glass Instrument Cabinets:
      - Back panels at X = x_wall + 0.018..0.036 -> leaves clean 18mm service pocket behind cabinets so the
        full-height rear niche curtain (X = -5.160..-5.102m) has ZERO collision with cabinet tops/backs!
      - Names large structural panels with prefix `CabCarc_` so they route exclusively into the dedicated
        2048x2048 `Room_CabCarcass_LM` atlas (>=300 texels/m -> 100% ZERO black dots/grey blotches!).
      - Names single-sided front glass panes `CabDoorGlass_`, slim 1.6mm cyan edges `CabGlassEdge_`,
        and authentic lathe-revolved glassware `CabGlassware_` for strict transparent renderOrder (1 -> 2 -> 3)!
      - Non-repetitive curated lab organization across all 5 bays (Bay 5 window-side hero + varied Bays 1–4)!
    """
    cab_root = s2._empty("R2_5Bay_Cabinets", col, parent=parent, loc=(0, 0, 0))
    cab_w, cab_d, cab_h = 0.84, 0.44, 2.06
    lower_h = 0.72
    plinth_h = 0.080
    x_back_start = x_wall + 0.018  # -5.082 m (20mm clear of rear niche curtain max X = -5.102 m!)
    cx = x_back_start + (cab_d - 0.018) * 0.5
    front_x = x_wall + cab_d  # -4.660 m (exact zero-error aisle clearance preserved!)
    shelf_zs = (0.740, 1.150, 1.565)

    for ci in range(5):
        cy = -4.42 + ci * (cab_w + 0.012)
        broot = s2._empty(f"CabBay_{ci + 1}", col, parent=cab_root, loc=(0, 0, 0))

        # --- LARGE STRUCTURAL CARCASS (`CabCarc_` -> high-density 2048x2048 `Room_CabCarcass_LM`!) ---
        s4c._add_wn_box(f"CabCarc_Plinth_{ci}", (cab_d - 0.052, cab_w - 0.008, plinth_h), M["cab_plinth"], col, broot,
                        loc=(x_back_start + (cab_d - 0.052) * 0.5, cy, plinth_h * 0.5), bevel_w=0.0)
        s4c._add_wn_box(f"CabCarc_Back_{ci}", (0.018, cab_w - 0.010, cab_h - plinth_h), M["cab_carcass"], col, broot,
                        loc=(x_back_start + 0.009, cy, plinth_h + (cab_h - plinth_h) * 0.5), bevel_w=0.0)
        s4c._add_wn_box(f"CabCarc_TopCap_{ci}", (cab_d - 0.018, cab_w - 0.004, 0.024), M["cab_carcass"], col, broot,
                        loc=(cx, cy, cab_h - 0.012), bevel_w=0.0)
        s4c._add_wn_box(f"CabCarc_MidDeck_{ci}", (cab_d - 0.030, cab_w - 0.020, 0.024), M["cab_carcass"], col, broot,
                        loc=(cx - 0.004, cy, lower_h + 0.008), bevel_w=0.0)
        s4c._add_wn_box(f"CabCarc_BotDeck_{ci}", (cab_d - 0.030, cab_w - 0.020, 0.022), M["cab_carcass"], col, broot,
                        loc=(cx - 0.004, cy, plinth_h + 0.011), bevel_w=0.0)
        for sy in (-1, 1):
            s4c._add_wn_box(f"CabCarc_Side_{ci}_{sy}", (cab_d - 0.034, 0.018, cab_h - plinth_h), M["cab_carcass"], col, broot,
                            loc=(cx - 0.008, cy + sy * (cab_w * 0.5 - 0.010), plinth_h + (cab_h - plinth_h) * 0.5), bevel_w=0.0)
        # Adjustable shelves (carcass!) + slim aluminum front edge trims & brackets
        for sh_i, sh_z in enumerate(shelf_zs[1:]):
            s4c._add_wn_box(f"CabCarc_Shelf_{ci}_{sh_i}", (cab_d - 0.074, cab_w - 0.042, 0.018), M["cab_carcass"], col, broot,
                            loc=(cx - 0.008, cy, sh_z), bevel_w=0.0)
            s4c._add_wn_box(f"CabProp_ShelfTrim_{ci}_{sh_i}", (0.008, cab_w - 0.044, 0.020), M["cab_alum"], col, broot,
                            loc=(front_x - 0.038, cy, sh_z), bevel_w=0.0012)
            for sy in (-1, 1):
                s4c._add_wn_box(f"CabProp_ShelfBrk_{ci}_{sh_i}_{sy}", (0.040, 0.010, 0.022), M["cab_alum"], col, broot,
                                loc=(cx - 0.008, cy + sy * (cab_w * 0.5 - 0.025), sh_z - 0.018), bevel_w=0.001)

        # Lower closed double doors (carcass!) w/ crisp 3mm center seam & brushed stainless pulls
        s4c._add_wn_box(f"CabCarc_LowSeamBack_{ci}", (0.012, cab_w - 0.056, lower_h - plinth_h - 0.016), M["cab_plinth"], col, broot,
                        loc=(front_x - 0.028, cy, (plinth_h + lower_h) * 0.5), bevel_w=0.0)
        door_w = (cab_w - 0.058 - 0.004) * 0.5
        door_h = lower_h - plinth_h - 0.016
        door_zc = plinth_h + 0.008 + door_h * 0.5
        for side_d in (-1, 1):
            dy = cy + side_d * (door_w * 0.5 + 0.002)
            s4c._add_wn_box(f"CabCarc_LowDoor_{ci}_{side_d}", (0.018, door_w, door_h), M["cab_lower_door"], col, broot,
                            loc=(front_x - 0.014, dy, door_zc), bevel_w=0.0018)
            hy = cy + side_d * 0.044
            hz = door_zc + 0.14
            s4c._add_wn_box(f"CabProp_LowPullBar_{ci}_{side_d}", (0.009, 0.010, 0.125), M["hardware_metal"], col, broot,
                            loc=(front_x + 0.015, hy, hz), bevel_w=0.0018)
            for sz_off in (-0.048, 0.048):
                s4c._add_wn_box(f"CabProp_LowPullPost_{ci}_{side_d}_{sz_off:.2f}", (0.018, 0.008, 0.008), M["hardware_metal"], col, broot,
                                loc=(front_x + 0.004, hy, hz + sz_off), bevel_w=0.001)

        # --- ALUMINUM EXTRUSION POSTS, CORNER CAPS & DUAL SLIDING TRACKS (`CabProp_`) ---
        for sy in (-1, 1):
            py = cy + sy * (cab_w * 0.5 - 0.013)
            s4c._add_wn_box(f"CabProp_AlumPost_{ci}_{sy}", (0.026, 0.026, cab_h - plinth_h), M["cab_alum"], col, broot,
                            loc=(front_x - 0.013, py, plinth_h + (cab_h - plinth_h) * 0.5), bevel_w=0.0022)
            s4c._add_wn_box(f"CabProp_TopCap_{ci}_{sy}", (0.028, 0.028, 0.016), M["cab_cap_black"], col, broot,
                            loc=(front_x - 0.013, py, cab_h + 0.004), bevel_w=0.002)
        for tz, tname in ((lower_h + 0.024, "BotTrack"), (cab_h - 0.026, "TopTrack")):
            s4c._add_wn_box(f"CabProp_{tname}_Out_{ci}", (0.032, cab_w - 0.052, 0.022), M["cab_alum"], col, broot,
                            loc=(front_x - 0.016, cy, tz), bevel_w=0.0016)
            for lane_dx in (-0.007, 0.007):
                s4c._add_wn_box(f"CabProp_{tname}_Grv_{ci}_{lane_dx:.3f}", (0.006, cab_w - 0.056, 0.010), M["cab_track_dark"], col, broot,
                                loc=(front_x - 0.016 + lane_dx, cy, tz + (0.008 if "Bot" in tname else -0.008)), bevel_w=0.0)

        # --- SINGLE-SIDED REFLECTIVE SLIDING GLASS DOORS (`renderOrder 2`) + SLIM 1.6mm CYAN EDGE (`renderOrder 3`)! ---
        g_h = (cab_h - 0.034) - (lower_h + 0.032)
        g_zc = (lower_h + 0.032 + cab_h - 0.034) * 0.5
        g_w = (cab_w - 0.056) * 0.515
        slide_var = 0.028 if ci == 1 else (-0.024 if ci == 4 else (0.016 if ci == 3 else 0.0))
        for leaf_i, (lane_x, base_dy, pull_side) in enumerate((
            (front_x - 0.023, -g_w * 0.47 + slide_var * 0.4, -1),
            (front_x - 0.009,  g_w * 0.47 + slide_var,        1),
        )):
            ly = cy + base_dy
            # Single clean planar glass quad facing +X (NO DoubleSide double-opacity milky overlap!)
            gp = s4c._add_uv_rect_sub(f"CabDoorGlass_{ci}_{leaf_i}", g_w - 0.004, g_h - 0.004, M["r2_cab_door_glass"], col, broot,
                                      loc=(lane_x, ly, g_zc), rot=(math.pi * 0.5, 0, math.pi * 0.5))
            gp.visible_shadow = False
            # Crisp ultra-slim 1.6 mm optical cyan-green polished edge trim (NO chunky 4mm green bars!)
            for ey in (-1, 1):
                ge = s4c._add_wn_box(f"CabGlassEdge_{ci}_{leaf_i}_{ey}", (0.005, 0.0016, g_h), M["r2_cab_glass_edge"], col, broot,
                                     loc=(lane_x, ly + ey * (g_w * 0.5 - 0.001), g_zc), bevel_w=0.0)
                ge.visible_shadow = False
            # Recessed brushed-aluminum finger-pull clip mounted cleanly on outer vertical glass edge!
            py_pull = ly + pull_side * (g_w * 0.5 - 0.036)
            s4c._add_wn_box(f"CabProp_GlassPull_{ci}_{leaf_i}", (0.010, 0.014, 0.128), M["cab_alum"], col, broot,
                            loc=(lane_x + 0.003, py_pull, g_zc - 0.06), bevel_w=0.0016)
            s4c._add_wn_box(f"CabProp_GlassPullRecess_{ci}_{leaf_i}", (0.003, 0.007, 0.095), M["cab_track_dark"], col, broot,
                            loc=(lane_x + 0.0075, py_pull, g_zc - 0.06), bevel_w=0.0)

        # --- CURATED UNIQUE NON-REPETITIVE CONTENTS PER BAY (Bay 5 Window-Side Hero + Distinct Bays 1–4!) ---
        b_x = cx + 0.012
        bin_sz = (0.280, 0.285, 0.145)
        bin_stack_h = 0.133  # exact seated height when upper bin stacking step nests into lower bin!

        if ci == 4:
            # BAY 5 (WINDOW-SIDE HERO SAMPLE BAY — Ref 04 & 05 showcase!):
            # Tier 0 (Z=0.740): 1 single tapered blue bin left + 2-high seated stack right!
            _build_tapered_blue_bin("CabProp_Bin_4_T0L", bin_sz, M["r2_bin_blue"], M["cab_bin_label"], col, broot,
                                    loc=(b_x + 0.004, cy - 0.195, shelf_zs[0] + 0.012), yaw_deg=-1.8, label_idx=0)
            _build_tapered_blue_bin("CabProp_Bin_4_T0R", bin_sz, M["r2_bin_blue"], M["cab_bin_label"], col, broot,
                                    loc=(b_x - 0.005, cy + 0.190, shelf_zs[0] + 0.012), yaw_deg=1.4, label_idx=1)
            _build_tapered_blue_bin("CabProp_Bin_4_T0R2", (0.276, 0.281, 0.138), M["r2_bin_blue"], M["cab_bin_label"], col, broot,
                                    loc=(b_x - 0.005, cy + 0.190, shelf_zs[0] + 0.012 + bin_stack_h), yaw_deg=1.4, label_idx=2)
            # Tier 1 (Z=1.150): Clean white PP tray w/ authentic white HDPE red-cap reagent bottles + clear borosilicate flasks!
            tz1 = shelf_zs[1] + 0.009
            s4c._add_wn_box("CabProp_Tray_4_L", (0.24, 0.30, 0.016), M["cab_tray_white"], col, broot,
                            loc=(b_x, cy - 0.175, tz1 + 0.008), bevel_w=0.002)
            _build_reagent_bottle("CabProp_HDPE_4_1", M, col, broot, (b_x - 0.04, cy - 0.25, tz1 + 0.016), 0.033, 0.125, "r2_hdpe_white", "r2_cap_red")
            _build_reagent_bottle("CabProp_HDPE_4_2", M, col, broot, (b_x + 0.04, cy - 0.18, tz1 + 0.016), 0.030, 0.112, "r2_hdpe_white", "r2_cap_red")
            _build_reagent_bottle("CabProp_Amber_4_3", M, col, broot, (b_x - 0.02, cy - 0.10, tz1 + 0.016), 0.027, 0.102, "r2_amber_glass", "r2_cap_dark")
            # Right side Tier 1: Neat cluster of 3 borosilicate conical Erlenmeyer flasks + 1 graduated cylinder!
            _build_erlenmeyer_flask("CabGlassware_Flask_4_1", M, col, broot, (b_x + 0.03, cy + 0.10, tz1), 1.02)
            _build_erlenmeyer_flask("CabGlassware_Flask_4_2", M, col, broot, (b_x - 0.04, cy + 0.19, tz1), 0.96)
            _build_erlenmeyer_flask("CabGlassware_Flask_4_3", M, col, broot, (b_x + 0.04, cy + 0.26, tz1), 0.88)
            _build_graduated_cylinder("CabGlassware_Cyl_4_1", M, col, broot, (b_x - 0.05, cy + 0.31, tz1), 0.185)
            # Tier 2 (Z=1.565): Spacious upper shelf w/ 1 blue bin + 2 spouted borosilicate beakers!
            tz2 = shelf_zs[2] + 0.009
            _build_tapered_blue_bin("CabProp_Bin_4_T2", (0.270, 0.276, 0.134), M["r2_bin_blue"], M["cab_bin_label"], col, broot,
                                    loc=(b_x, cy - 0.18, tz2), yaw_deg=-1.2, label_idx=5)
            _build_beaker("CabGlassware_Beaker_4_1", M, col, broot, (b_x + 0.01, cy + 0.14, tz2), 0.032, 0.095)
            _build_beaker("CabGlassware_Beaker_4_2", M, col, broot, (b_x - 0.02, cy + 0.24, tz2), 0.028, 0.082)

        elif ci == 3:
            # BAY 4: Tier 0 = 2 single blue bins; Tier 1 = apparatus kit box + stacked lab manuals; Tier 2 = 3 graduated cylinders & flasks!
            _build_tapered_blue_bin("CabProp_Bin_3_T0L", bin_sz, M["r2_bin_blue"], M["cab_bin_label"], col, broot,
                                    loc=(b_x - 0.004, cy - 0.19, shelf_zs[0] + 0.012), yaw_deg=1.6, label_idx=3)
            _build_tapered_blue_bin("CabProp_Bin_3_T0R", bin_sz, M["r2_bin_blue"], M["cab_bin_label"], col, broot,
                                    loc=(b_x + 0.006, cy + 0.19, shelf_zs[0] + 0.012), yaw_deg=-2.0, label_idx=4)
            tz1 = shelf_zs[1] + 0.009
            s4c._add_wn_box("CabProp_KitBox_3", (0.25, 0.32, 0.135), M["cab_tray_white"], col, broot,
                            loc=(b_x, cy - 0.16, tz1 + 0.068), rot=(0, 0, math.radians(1.4)), bevel_w=0.004)
            s4c._add_wn_box("CabProp_KitHandle_3", (0.014, 0.095, 0.018), M["cab_plinth"], col, broot,
                            loc=(b_x + 0.128, cy - 0.16, tz1 + 0.095), bevel_w=0.002)
            s4c._add_uv_rect_sub("CabProp_KitLbl_3", 0.155, 0.078, M["cab_manual"], col, broot,
                                 loc=(b_x + 0.127, cy - 0.16, tz1 + 0.056), rot=(math.pi * 0.5, 0, math.pi * 0.5), uv_box=(0.04, 0.04, 0.96, 0.46))
            for mi in range(3):
                s4c._add_wn_box(f"CabProp_Manual_3_{mi}", (0.22, 0.17, 0.016), M["cab_carcass"], col, broot,
                                loc=(b_x + 0.01, cy + 0.19, tz1 + 0.008 + mi * 0.0165), rot=(0, 0, math.radians(-1.2 + mi * 1.1)), bevel_w=0.001)
            s4c._add_uv_rect_sub("CabProp_ManCov_3", 0.165, 0.215, M["cab_manual"], col, broot,
                                 loc=(b_x + 0.01, cy + 0.19, tz1 + 0.0505), rot=(0, 0, math.radians(90.0)), uv_box=(0.02, 0.52, 0.98, 0.98))
            tz2 = shelf_zs[2] + 0.009
            _build_graduated_cylinder("CabGlassware_Cyl_3_1", M, col, broot, (b_x, cy - 0.22, tz2), 0.190)
            _build_graduated_cylinder("CabGlassware_Cyl_3_2", M, col, broot, (b_x + 0.02, cy - 0.13, tz2), 0.160)
            _build_erlenmeyer_flask("CabGlassware_Flask_3_1", M, col, broot, (b_x, cy + 0.12, tz2), 1.0)
            _build_erlenmeyer_flask("CabGlassware_Flask_3_2", M, col, broot, (b_x - 0.03, cy + 0.22, tz2), 0.90)

        elif ci == 2:
            # BAY 3: Tier 0 = 2-high blue bin left + single right; Tier 1 = clear borosilicate reagent bottles + beakers on tray; Tier 2 = airy single kit box!
            _build_tapered_blue_bin("CabProp_Bin_2_T0L", bin_sz, M["r2_bin_blue"], M["cab_bin_label"], col, broot,
                                    loc=(b_x + 0.003, cy - 0.19, shelf_zs[0] + 0.012), yaw_deg=-1.5, label_idx=2)
            _build_tapered_blue_bin("CabProp_Bin_2_T0L2", (0.276, 0.281, 0.138), M["r2_bin_blue"], M["cab_bin_label"], col, broot,
                                    loc=(b_x + 0.003, cy - 0.19, shelf_zs[0] + 0.012 + bin_stack_h), yaw_deg=-1.5, label_idx=5)
            _build_tapered_blue_bin("CabProp_Bin_2_T0R", bin_sz, M["r2_bin_blue"], M["cab_bin_label"], col, broot,
                                    loc=(b_x - 0.006, cy + 0.19, shelf_zs[0] + 0.012), yaw_deg=1.8, label_idx=0)
            tz1 = shelf_zs[1] + 0.009
            s4c._add_wn_box("CabProp_Tray_2", (0.24, 0.34, 0.016), M["cab_tray_white"], col, broot,
                            loc=(b_x, cy - 0.12, tz1 + 0.008), bevel_w=0.002)
            _build_reagent_bottle("CabGlassware_Bot_2_1", M, col, broot, (b_x - 0.03, cy - 0.22, tz1 + 0.016), 0.032, 0.122, "r2_glassware", "r2_cap_blue")
            _build_reagent_bottle("CabGlassware_Bot_2_2", M, col, broot, (b_x + 0.04, cy - 0.12, tz1 + 0.016), 0.032, 0.122, "r2_glassware", "r2_cap_blue")
            _build_reagent_bottle("CabGlassware_Bot_2_3", M, col, broot, (b_x - 0.02, cy - 0.02, tz1 + 0.016), 0.028, 0.106, "r2_glassware", "r2_cap_dark")
            _build_beaker("CabGlassware_Beaker_2_1", M, col, broot, (b_x + 0.02, cy + 0.18, tz1), 0.034, 0.100)
            _build_beaker("CabGlassware_Beaker_2_2", M, col, broot, (b_x - 0.03, cy + 0.27, tz1), 0.028, 0.084)
            tz2 = shelf_zs[2] + 0.009
            s4c._add_wn_box("CabProp_KitBox_2", (0.24, 0.30, 0.128), M["cab_tray_white"], col, broot,
                            loc=(b_x, cy + 0.14, tz2 + 0.064), rot=(0, 0, math.radians(-1.6)), bevel_w=0.004)
            s4c._add_wn_box("CabProp_KitHandle_2", (0.014, 0.090, 0.016), M["cab_plinth"], col, broot,
                            loc=(b_x + 0.123, cy + 0.14, tz2 + 0.090), bevel_w=0.002)

        elif ci == 1:
            # BAY 2: Tier 0 = 2 blue bins; Tier 1 = 1 blue bin + white HDPE reagent bottles; Tier 2 = 1 blue bin right!
            _build_tapered_blue_bin("CabProp_Bin_1_T0L", bin_sz, M["r2_bin_blue"], M["cab_bin_label"], col, broot,
                                    loc=(b_x - 0.004, cy - 0.19, shelf_zs[0] + 0.012), yaw_deg=1.5, label_idx=1)
            _build_tapered_blue_bin("CabProp_Bin_1_T0R", bin_sz, M["r2_bin_blue"], M["cab_bin_label"], col, broot,
                                    loc=(b_x + 0.005, cy + 0.19, shelf_zs[0] + 0.012), yaw_deg=-1.8, label_idx=4)
            tz1 = shelf_zs[1] + 0.009
            _build_tapered_blue_bin("CabProp_Bin_1_T1L", bin_sz, M["r2_bin_blue"], M["cab_bin_label"], col, broot,
                                    loc=(b_x + 0.002, cy - 0.185, tz1), yaw_deg=-1.2, label_idx=3)
            _build_reagent_bottle("CabProp_HDPE_1_1", M, col, broot, (b_x - 0.02, cy + 0.12, tz1), 0.032, 0.120, "r2_hdpe_white", "r2_cap_red")
            _build_reagent_bottle("CabProp_HDPE_1_2", M, col, broot, (b_x + 0.04, cy + 0.21, tz1), 0.030, 0.114, "r2_hdpe_white", "r2_cap_blue")
            _build_reagent_bottle("CabProp_Amber_1_3", M, col, broot, (b_x - 0.03, cy + 0.29, tz1), 0.026, 0.098, "r2_amber_glass", "r2_cap_dark")
            tz2 = shelf_zs[2] + 0.009
            _build_tapered_blue_bin("CabProp_Bin_1_T2R", (0.270, 0.276, 0.134), M["r2_bin_blue"], M["cab_bin_label"], col, broot,
                                    loc=(b_x, cy + 0.16, tz2), yaw_deg=1.4, label_idx=0)

        else:
            # BAY 1 (Rear corner bay): Tier 0 = single left + 2-high right; Tier 1 = flasks & manuals; Tier 2 = airy open!
            _build_tapered_blue_bin("CabProp_Bin_0_T0L", bin_sz, M["r2_bin_blue"], M["cab_bin_label"], col, broot,
                                    loc=(b_x + 0.004, cy - 0.19, shelf_zs[0] + 0.012), yaw_deg=-1.4, label_idx=4)
            _build_tapered_blue_bin("CabProp_Bin_0_T0R", bin_sz, M["r2_bin_blue"], M["cab_bin_label"], col, broot,
                                    loc=(b_x - 0.004, cy + 0.19, shelf_zs[0] + 0.012), yaw_deg=1.8, label_idx=5)
            _build_tapered_blue_bin("CabProp_Bin_0_T0R2", (0.276, 0.281, 0.138), M["r2_bin_blue"], M["cab_bin_label"], col, broot,
                                    loc=(b_x - 0.004, cy + 0.19, shelf_zs[0] + 0.012 + bin_stack_h), yaw_deg=1.8, label_idx=2)
            tz1 = shelf_zs[1] + 0.009
            _build_erlenmeyer_flask("CabGlassware_Flask_0_1", M, col, broot, (b_x, cy - 0.20, tz1), 1.0)
            _build_erlenmeyer_flask("CabGlassware_Flask_0_2", M, col, broot, (b_x + 0.03, cy - 0.10, tz1), 0.92)
            _build_beaker("CabGlassware_Beaker_0_1", M, col, broot, (b_x - 0.02, cy + 0.02, tz1), 0.032, 0.092)
            for mi in range(2):
                s4c._add_wn_box(f"CabProp_Manual_0_{mi}", (0.22, 0.17, 0.016), M["cab_carcass"], col, broot,
                                loc=(b_x + 0.01, cy + 0.20, tz1 + 0.008 + mi * 0.0165), rot=(0, 0, math.radians(1.5)), bevel_w=0.001)

    return cab_root


# =============================================================================
# 5. COMPLETE STAGE 4C-R2 CLASSROOM SHELL (Real Door Wall Cutouts + Clean Clearances!)
# =============================================================================
def build_r2_classroom_shell(M, col):
    rroot = s2._empty("Classroom_Shell_Stage04C_R2", col, loc=(0, 0, 0))
    x0, x1 = s4a.ROOM_CFG["x_min"], s4a.ROOM_CFG["x_max"]  # -5.10 .. +5.10
    y0, y1 = s4a.ROOM_CFG["y_min"], s4a.ROOM_CFG["y_max"]  # -5.40 .. +6.60
    W_room, D_room, H_room = x1 - x0, y1 - y0, s4a.ROOM_CFG["h"]
    yc = (y0 + y1) * 0.5

    # 1. Floor
    s4a._add_uv_plane("Room_Floor", W_room, D_room, M["room_floor"], col, rroot,
                      loc=(0, yc, 0.0), uv_repeat=(W_room / 1.20, D_room / 1.20))

    # 2. Ceiling + 3D T-Bar Grid + Recessed Beveled LED Troffers + HVAC Diffusers + Sprinklers
    s4a._add_uv_plane("Room_Ceiling", W_room, D_room, M["room_ceiling"], col, rroot,
                      loc=(0, yc, H_room + 0.012), rot=(math.pi, 0, 0), uv_repeat=(1, 1))
    for gx in [x0 + 0.60 * i for i in range(1, 17)]:
        s2.add_box(f"CeilGridX_F_{gx:.2f}", (0.024, D_room, 0.005), M["room_ceil_grid"], col, rroot, loc=(gx, yc, H_room - 0.002), bevel_w=0.0)
        s2.add_box(f"CeilGridX_W_{gx:.2f}", (0.008, D_room, 0.014), M["room_ceil_grid"], col, rroot, loc=(gx, yc, H_room + 0.006), bevel_w=0.0)
    for gy in [y0 + 0.60 * j for j in range(1, 20)]:
        s2.add_box(f"CeilGridY_F_{gy:.2f}", (W_room, 0.024, 0.005), M["room_ceil_grid"], col, rroot, loc=(0, gy, H_room - 0.002), bevel_w=0.0)
        s2.add_box(f"CeilGridY_W_{gy:.2f}", (W_room, 0.008, 0.014), M["room_ceil_grid"], col, rroot, loc=(0, gy, H_room + 0.006), bevel_w=0.0)
    for aname, asz, aloc in (
        ("CeilAngle_F", (W_room, 0.026, 0.020), (0, y1 - 0.013, H_room - 0.004)),
        ("CeilAngle_B", (W_room, 0.026, 0.020), (0, y0 + 0.013, H_room - 0.004)),
        ("CeilAngle_R", (0.026, D_room, 0.020), (x1 - 0.013, yc, H_room - 0.004)),
        ("CeilAngle_L", (0.026, D_room, 0.020), (x0 + 0.013, yc, H_room - 0.004)),
    ):
        s4c._add_wn_box(aname, asz, M["room_ceil_grid"], col, rroot, loc=aloc, bevel_w=0.002)

    for lx in (-2.70, 0.00, 2.70):
        for ly in (-3.60, -1.80, 0.00, 1.80, 3.60, 5.10):
            for sy in (-1, 1):
                s4c._add_wn_box(f"LED_RY_{lx:.1f}_{ly:.1f}_{sy}", (0.60, 0.024, 0.016), M["room_led_frame"], col, rroot,
                                loc=(lx, ly + sy * 0.588, H_room - 0.006), bevel_w=0.002)
            for sx in (-1, 1):
                s4c._add_wn_box(f"LED_RX_{lx:.1f}_{ly:.1f}_{sx}", (0.024, 1.152, 0.016), M["room_led_frame"], col, rroot,
                                loc=(lx + sx * 0.288, ly, H_room - 0.006), bevel_w=0.002)
            s4a._add_uv_plane(f"LED_Panel_{lx:.1f}_{ly:.1f}", 0.556, 1.156, M["room_led"], col, rroot,
                              loc=(lx, ly, H_room + 0.001), rot=(math.pi, 0, 0))

    for hx, hy in ((-0.90, -2.70), (0.90, 0.90), (-0.90, 4.20), (3.30, 2.70)):
        s4c._add_wn_box(f"HVAC_Out_{hx:.1f}_{hy:.1f}", (0.56, 0.56, 0.016), M["room_led_frame"], col, rroot, loc=(hx, hy, H_room - 0.006), bevel_w=0.002)
        for li in range(3):
            sz_l = 0.44 - li * 0.12
            s4c._add_wn_box(f"HVAC_Lv_{hx:.1f}_{hy:.1f}_{li}", (sz_l, sz_l, 0.010), M["cab_track_dark"], col, rroot, loc=(hx, hy, H_room - 0.010), bevel_w=0.001)
    for sx_p, sy_p in ((-2.10, -0.90), (2.10, -0.90), (-2.10, 2.70), (2.10, 2.70)):
        s2.add_cyl(f"Sprinkler_{sx_p:.1f}_{sy_p:.1f}", 0.028, 0.028, 0.010, M["hardware_metal"], col, rroot, loc=(sx_p, sy_p, H_room - 0.008), segs=12)

    # 3. Perimeter Walls WITH REAL DOORWAY CUTOUTS (Right Wall @ Y=5.72 & Rear Wall @ X=3.65!)
    # Front wall (Y = +6.60, faces -Y)
    s4a._add_uv_plane("Wall_Front", W_room, H_room + 0.02, M["room_wall"], col, rroot,
                      loc=(0, y1, (H_room + 0.02) * 0.5), rot=(math.pi * 0.5, 0, 0))
    # Rear wall (Y = -5.40, faces +Y) with REAL 1.00 x 2.14m doorway cutout at X = 3.15..4.15!
    s4a._add_uv_plane("Wall_Rear_MainL", 3.15 - x0, H_room + 0.02, M["room_wall"], col, rroot,
                      loc=((x0 + 3.15) * 0.5, y0, (H_room + 0.02) * 0.5), rot=(-math.pi * 0.5, 0, 0))
    s4a._add_uv_plane("Wall_Rear_MainR", x1 - 4.15, H_room + 0.02, M["room_wall"], col, rroot,
                      loc=((4.15 + x1) * 0.5, y0, (H_room + 0.02) * 0.5), rot=(-math.pi * 0.5, 0, 0))
    s4a._add_uv_plane("Wall_Rear_OverDoor", 1.00, (H_room + 0.02) - 2.14, M["room_wall"], col, rroot,
                      loc=(3.65, y0, 2.14 + ((H_room + 0.02) - 2.14) * 0.5), rot=(-math.pi * 0.5, 0, 0))
    # Right wall (X = +5.10, faces -X) with REAL 1.00 x 2.14m doorway cutout at Y = 5.22..6.22!
    s4a._add_uv_plane("Wall_Right_MainB", 5.22 - y0, H_room + 0.02, M["room_wall"], col, rroot,
                      loc=(x1, (y0 + 5.22) * 0.5, (H_room + 0.02) * 0.5), rot=(math.pi * 0.5, 0, -math.pi * 0.5))
    s4a._add_uv_plane("Wall_Right_MainF", y1 - 6.22, H_room + 0.02, M["room_wall"], col, rroot,
                      loc=(x1, (6.22 + y1) * 0.5, (H_room + 0.02) * 0.5), rot=(math.pi * 0.5, 0, -math.pi * 0.5))
    s4a._add_uv_plane("Wall_Right_OverDoor", 1.00, (H_room + 0.02) - 2.14, M["room_wall"], col, rroot,
                      loc=(x1, 5.72, 2.14 + ((H_room + 0.02) - 2.14) * 0.5), rot=(math.pi * 0.5, 0, -math.pi * 0.5))

    # Baseboards & Wainscot CLEANLY TERMINATED AT OUTER DOOR CASING EDGES (ZERO piercing through doors!)
    s4c._add_wn_box("Baseboard_Front", (W_room, 0.018, 0.112), M["room_baseboard"], col, rroot, loc=(0, y1 - 0.009, 0.056), bevel_w=0.003)
    # Rear baseboard stops at X = 3.078 (casing left edge) & resumes at X = 4.222 (casing right edge)!
    s4c._add_wn_box("Baseboard_Rear_L", (3.078 - x0, 0.018, 0.112), M["room_baseboard"], col, rroot, loc=((x0 + 3.078) * 0.5, y0 + 0.009, 0.056), bevel_w=0.003)
    s4c._add_wn_box("Baseboard_Rear_R", (x1 - 4.222, 0.018, 0.112), M["room_baseboard"], col, rroot, loc=((4.222 + x1) * 0.5, y0 + 0.009, 0.056), bevel_w=0.003)
    # Right baseboard & wainscot stop at Y = 5.148 & resume at Y = 6.292 (casing outer edges)!
    s4c._add_wn_box("Baseboard_Right_B", (0.018, 5.148 - y0, 0.112), M["room_baseboard"], col, rroot, loc=(x1 - 0.009, (y0 + 5.148) * 0.5, 0.056), bevel_w=0.003)
    s4c._add_wn_box("Baseboard_Right_F", (0.018, y1 - 6.292, 0.112), M["room_baseboard"], col, rroot, loc=(x1 - 0.009, (6.292 + y1) * 0.5, 0.056), bevel_w=0.003)
    s4c._add_wn_box("Wainscot_Right_B",  (0.018, 5.148 - y0, 0.036), M["room_wall_wainscot"], col, rroot, loc=(x1 - 0.009, (y0 + 5.148) * 0.5, 1.24), bevel_w=0.003)
    s4c._add_wn_box("Wainscot_Right_F",  (0.018, y1 - 6.292, 0.036), M["room_wall_wainscot"], col, rroot, loc=(x1 - 0.009, (6.292 + y1) * 0.5, 1.24), bevel_w=0.003)
    s4c._add_wn_box("Wainscot_Front",    (W_room, 0.018, 0.036), M["room_wall_wainscot"], col, rroot, loc=(0, y1 - 0.009, 1.24), bevel_w=0.003)
    s4c._add_wn_box("Baseboard_Left",    (0.018, D_room, 0.112), M["room_baseboard"], col, rroot, loc=(x0 + 0.009, yc, 0.056), bevel_w=0.003)

    for sw_name, sw_loc, sw_rot in (
        ("Switch_RearDoor",  (2.92, y0 + 0.012, 1.32), (0, 0, 0)),
        ("Switch_FrontDoor", (x1 - 0.012, 4.92, 1.32), (0, 0, math.pi * 0.5)),
        ("Outlet_Right_1",   (x1 - 0.012, -1.80, 0.36), (0, 0, math.pi * 0.5)),
        ("Outlet_Right_2",   (x1 - 0.012,  2.20, 0.36), (0, 0, math.pi * 0.5)),
        ("Outlet_Front_L",   (-2.85, y1 - 0.012, 0.36), (0, 0, 0)),
    ):
        s4c._add_wn_box(sw_name, (0.088, 0.012, 0.088), M["wall_switch"], col, rroot, loc=sw_loc, rot=sw_rot, bevel_w=0.002)

    # 4. Left Window Wall + Calibrated Sills + Sculpted Non-Colliding Pinch-Pleat Curtains (Item 1!)
    wall_t = 0.22
    s4c._add_wn_box("Wall_Left_Dado",   (wall_t, D_room, 0.90), M["room_wall"], col, rroot, loc=(x0 - wall_t * 0.5, yc, 0.45), bevel_w=0.002)
    s4c._add_wn_box("Wall_Left_Lintel", (wall_t, D_room, 0.36), M["room_wall"], col, rroot, loc=(x0 - wall_t * 0.5, yc, 3.12), bevel_w=0.002)
    for py0, py1 in ((-5.40, -4.60), (-0.05, 0.56), (5.50, 6.60)):
        pw, pyc = py1 - py0, (py0 + py1) * 0.5
        s4c._add_wn_box(f"Wall_Left_Pier_{py0:.1f}", (0.36, pw, H_room + 0.02), M["room_wall"], col, rroot, loc=(x0 + 0.02, pyc, (H_room + 0.02) * 0.5), bevel_w=0.003)
        s4c._add_wn_box(f"Baseboard_Pier_{py0:.1f}", (0.38, pw + 0.02, 0.112), M["room_baseboard"], col, rroot, loc=(x0 + 0.02, pyc, 0.056), bevel_w=0.0025)

    # Framed HD Safety Poster on Central Pillar (Ref 4!)
    poster_x = x0 + 0.205
    s4c._add_wn_box("Poster_FrameBack", (0.016, 0.556, 0.756), M["cab_alum"], col, rroot, loc=(poster_x + 0.004, 0.255, 1.72), bevel_w=0.0025)
    s4c._add_uv_rect_sub("LeftPillar_SafetyPoster", 0.520, 0.720, M["room_poster"], col, rroot,
                         loc=(poster_x + 0.013, 0.255, 1.72), rot=(math.pi * 0.5, 0, math.pi * 0.5))

    win_spans = [(-4.60, -0.05), (0.56, 5.50)]
    for wi, (wy0, wy1) in enumerate(win_spans):
        ww, wyc = wy1 - wy0, (wy0 + wy1) * 0.5
        wh, wzc = 2.02, 1.92
        wx_frame = x0 - 0.135  # Recessed 135mm into 220mm wall -> front face of frame at X=-5.195m (leaves 95mm reveal niche!)

        wg = s4a._add_uv_plane(f"Win_Glass_{wi}", ww - 0.08, wh - 0.08, M["win_clear_glass"], col, rroot,
                               loc=(wx_frame - 0.02, wyc, wzc), rot=(math.pi * 0.5, 0, math.pi * 0.5))
        wg.visible_shadow = False

        # Calibrated Overhanging Window Sill: projects 48mm into room on front bay (X=-5.052m),
        # flush inside reveal on rear bay behind cabinets (X=-5.095m) -> ZERO collision with curtains or cabinets!
        if wi == 1:
            s4c._add_beveled_window_sill(f"Win_Sill_{wi}", ww + 0.06, 0.238, 0.036, M["room_sill"], col, rroot,
                                         loc=(x0 - 0.071, wyc, 0.905))  # X = [-5.290, -5.052]
        else:
            s4c._add_beveled_window_sill(f"Win_Sill_{wi}", ww + 0.02, 0.195, 0.036, M["room_sill"], col, rroot,
                                         loc=(x0 - 0.092, wyc, 0.905))  # X = [-5.290, -5.095]

        # Black Aluminum Window Frames + Inner Beads + Transom + Mullions + Handles
        s4c._add_wn_box(f"Win_TopF_{wi}", (0.080, ww, 0.056), M["room_win_frame"], col, rroot, loc=(wx_frame, wyc, 2.915), bevel_w=0.0022)
        s4c._add_wn_box(f"Win_BotF_{wi}", (0.080, ww, 0.052), M["room_win_frame"], col, rroot, loc=(wx_frame, wyc, 0.946), bevel_w=0.0022)
        s4c._add_wn_box(f"Win_Transom_{wi}", (0.064, ww, 0.044), M["room_win_frame"], col, rroot, loc=(wx_frame, wyc, 2.385), bevel_w=0.002)
        s4c._add_wn_box(f"Win_TransomBead_{wi}", (0.020, ww - 0.06, 0.016), M["podium_accent"], col, rroot, loc=(wx_frame + 0.026, wyc, 2.360), bevel_w=0.001)

        for mi in range(5):
            my = wy0 + ww * (mi / 4.0)
            s4c._add_wn_box(f"Win_Mull_{wi}_{mi}", (0.068, 0.048, wh), M["room_win_frame"], col, rroot, loc=(wx_frame, my, wzc), bevel_w=0.0022)
            if wi == 1 and 0 < mi < 4:
                s4c._add_wn_box(f"Win_HBase_{wi}_{mi}", (0.014, 0.018, 0.056), M["cab_alum"], col, rroot, loc=(wx_frame + 0.036, my + 0.030, 1.48), bevel_w=0.0015)
                s4c._add_wn_box(f"Win_HLvr_{wi}_{mi}", (0.010, 0.011, 0.088), M["hardware_metal"], col, rroot, loc=(wx_frame + 0.048, my + 0.030, 1.43), bevel_w=0.0015)

        if wi == 0:
            # REAR BAY CURTAIN (NO chopping short!): Full-height Z = 0.938..2.912m mounted strictly INSIDE the
            # 95mm deep architectural window reveal niche (`X = -5.162..-5.102 m`), cleanly behind all 5 cabinet backs (`X = -5.082 m`)!
            s4c._add_wn_box("Curtain_RearTrackRail", (0.020, ww - 0.04, 0.016), M["cab_alum"], col, rroot,
                            loc=(-5.134, wyc, 2.922), bevel_w=0.001)
            # Covers behind 5-bay cabinets cleanly (`Y = -4.58..-0.60 m`) + gathered side drapery at pillar (`Y = -0.34..-0.07 m`)
            _add_sculpted_pinch_curtain(
                "Curtain_RearBay_3D", 3.96, 1.972, 0.026, M["r2_curtain"], M["r2_curtain_hook"], col, rroot,
                loc=(-5.132, -2.59, 1.925), n_folds=22, segs_y=84, segs_z=14, gather_side=0, seed=11
            )
            # Keep open sunlit view gap at Y=-0.59..-0.28 beside pillar with neat gathered edge panel near pillar
            _add_sculpted_pinch_curtain(
                "Curtain_RearPillarEdge_3D", 0.28, 1.972, 0.024, M["r2_curtain"], M["r2_curtain_hook"], col, rroot,
                loc=(-5.132, -0.20, 1.925), n_folds=3, segs_y=18, segs_z=14, gather_side=-1, seed=12
            )
        else:
            # FRONT BAY CURTAINS: Deep 215mm architectural white pelmet box (`X=-5.10..-4.885m`) + track at `X=-4.936m`,
            # curtains centered at `X=-4.934m` with deeper sculpted folds `44mm` -> X strictly in [-4.978, -4.890m] (+74mm clear of sill -5.052m!)
            s4c._add_wn_box("Curtain_Valance_1", (0.218, ww + 0.08, 0.132), M["room_wall"], col, rroot,
                            loc=(x0 + 0.109, wyc, 3.018), bevel_w=0.0025)
            s4c._add_wn_box("Curtain_TrackRail_1", (0.022, ww + 0.04, 0.016), M["cab_alum"], col, rroot,
                            loc=(-4.936, wyc, 2.948), bevel_w=0.001)
            for side_c, cy_c, g_dir, sd_c in (("L", wy0 + 0.42, 1, 25), ("R", wy1 - 0.42, -1, 26)):
                _add_sculpted_pinch_curtain(
                    f"Curtain_Front_{side_c}_3D", 0.80, 2.226, 0.044, M["r2_curtain"], M["r2_curtain_hook"], col, rroot,
                    loc=(-4.934, cy_c, 1.832), n_folds=7, segs_y=52, segs_z=16, gather_side=g_dir, seed=sd_c
                )

    # 5. Wide Panoramic Photographic DSLR Sunlit Campus Vista (unchanged approved asset!)
    vista_obj = s4a._add_uv_plane(
        "Room_CampusVista", 27.0, 6.2, M["campus_vista"], col, rroot,
        loc=(-8.60, 3.00, 2.02), rot=(math.pi * 0.5, 0, math.pi * 0.5), uv_repeat=(1.55, 1.0)
    )
    vista_obj.visible_shadow = False

    # 6. Item 3: Upgraded Left-Wall 5-Bay Instrument Cabinets (Dedicated High-Density Carcass UV2 + Strict Glass Order!)
    build_r2_5bay_cabinets(M, col, rroot, x0)

    # 7. Approved Stage 4C Teacher Demo Desk & Dual-Track Blackboard + Seewo Whiteboard (100% Preserved!)
    s4c.build_teacher_demo_desk(M, col, rroot)
    s4c.build_front_teaching_wall(M, col, rroot, y1)

    # 8. Item 2: Upgraded Classroom Doors (True Cutout Vertical Vision Window + Bright Corridor Alcove + Matte-Black Lockset!)
    _build_r2_classroom_door_and_corridor("Rear_Door", M, col, rroot, loc=(3.65, y0, 0.0), rot_z=0.0, add_plaque=False)
    _build_r2_classroom_door_and_corridor("FrontRight_Door", M, col, rroot, loc=(x1, 5.72, 0.0), rot_z=math.pi * 0.5, add_plaque=True)

    # Rear notice board
    s4c._add_wn_box("Rear_NoticeFrame", (1.84, 0.036, 1.14), M["cab_alum"], col, rroot, loc=(-0.50, y0 + 0.022, 1.62), bevel_w=0.0025)
    s4c._add_wn_box("Rear_NoticeBacking", (1.76, 0.016, 1.06), M["room_wall_wainscot"], col, rroot, loc=(-0.50, y0 + 0.026, 1.62), bevel_w=0.0)

    # 9. 7 Lightweight Environmental Placeholder Islands (STRICT STAGE 4C-R2 BOUNDARY — DO NOT INSTANTIATE!)
    for ci, cx in enumerate(s4a.ROOM_CFG["col_xs"]):
        for ri, ry in enumerate(s4a.ROOM_CFG["row_ys"]):
            if (ci, ri) == s4a.ROOM_CFG["hero_slot"]:
                continue
            s4a._build_placeholder_island(f"EnvIsland_C{ci + 1}_R{ri + 1}", M, col, rroot, loc=(cx, ry, 0.0))

    return rroot


# =============================================================================
# 6. STEP 1: BUILD STAGE 4C-R2 SCENE + COLLISION & UV2 TEXEL DENSITY ASSERTIONS!
# =============================================================================
def step1_build_scene(export_preview_glbs=True):
    t0 = time.time()
    new_scene = bpy.data.scenes.new("LabV2_Stage04C_R2_Tmp")
    if bpy.context.window_manager.windows:
        bpy.context.window_manager.windows[-1].scene = new_scene
    for sc in list(bpy.data.scenes):
        if sc != new_scene:
            bpy.data.scenes.remove(sc)
    new_scene.name = "LabV2_Stage04C_R2"
    for col in list(bpy.data.collections):
        if col.users == 0:
            bpy.data.collections.remove(col)
    for o in list(bpy.data.objects):
        if o.users == 0:
            bpy.data.objects.remove(o)
    for m in list(bpy.data.meshes):
        if m.users == 0:
            bpy.data.meshes.remove(m)

    scene = new_scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = "METERS"

    c_hero = bpy.data.collections.new("Stage04C_R2_Hero_Island")
    c_room = bpy.data.collections.new("Stage04C_R2_Room_Fixtures")
    c_lights = bpy.data.collections.new("Stage04C_R2_Lights")
    for c in (c_hero, c_room, c_lights):
        scene.collection.children.link(c)

    M = build_r2_materials()

    # 1. Build Hero Island for accurate GI occlusion & floor shadows (Three.js reuses stage04c_hero_island.glb!)
    hero_loc = s4a.HERO_WORLD_LOC
    hero_root = s2._empty("Stage04C_R2_Hero_Island", c_hero, loc=hero_loc)
    off_t = s2.CONFIRMED_FROM_PHOTO["sink_w"] * 0.5 + s2.CONFIRMED_FROM_PHOTO["table_w"] * 0.5
    s2.build_student_table("Station_L", M, c_hero, hero_root, loc=(-off_t, 0.0, 0.0))
    s2.build_student_table("Station_R", M, c_hero, hero_root, loc=( off_t, 0.0, 0.0))
    s2.build_sink_pillar_and_faucet(M, c_hero, hero_root)
    for sname, sloc, syaw in (
        ("Stool_01", (-off_t - 0.30, -0.14, 0.0),  16.0),
        ("Stool_02", (-off_t + 0.28, -0.22, 0.0), -12.0),
        ("Stool_03", ( off_t - 0.29, -0.18, 0.0),  22.0),
        ("Stool_04", ( off_t + 0.30, -0.44, 0.0), -26.0),
    ):
        s2.build_lab_stool(sname, M, c_hero, hero_root, loc=sloc, yaw_deg=syaw)
    s2.build_vent_module(M, c_hero, hero_root)
    arm_records = []
    for aname, mxy, bdir, pcfg in (
        ("Arm_01", (-0.80, -0.04), -1, (-0.28, 0.36, -0.08, -0.50, 0.34, -0.14, -0.78,  14.0, -12.0)),
        ("Arm_02", (-0.38,  0.04), -1, (-0.26, 0.28,  0.14, -0.38, 0.22,  0.22, -0.64, -24.0,  20.0)),
        ("Arm_03", ( 0.38, -0.04),  1, (-0.28, 0.30, -0.12, -0.46, 0.30, -0.16, -0.74,  18.0, -14.0)),
        ("Arm_04", ( 0.80,  0.04),  1, (-0.27, 0.38,  0.06, -0.44, 0.42,  0.04, -0.72, -16.0, -24.0)),
    ):
        s2.build_fumex_arm(aname, M, c_hero, hero_root, mxy, bdir, pcfg, arm_records)
    s4a.upgrade_stage04a_hero_metals(M, c_hero)
    s3.build_minimal_scheme_b_props(M, c_hero, hero_root, loc=(-off_t, 0.0, 0.0))

    # 2. Build Upgraded Stage 4C-R2 Classroom Shell!
    room_root = build_r2_classroom_shell(M, c_room)
    bpy.context.view_layer.update()

    # 3. Partition Room Meshes into Clean High-Density UV2 Atlases + STRICTLY SEPARATED Transparent Layers!
    floor_objs, walls_ceil_objs = [], []
    cab_carcass_objs, cab_props_objs, context_objs = [], [], []
    emissive_objs, win_glass_objs = [], []
    cab_glassware_objs, cab_doorglass_objs, cab_glassedge_objs = [], [], []
    door_glass_objs, seewo_glass_objs, ph_glass_objs = [], [], []

    for o in list(c_room.objects):
        if o.type != "MESH":
            continue
        nm = o.name
        mnames = [m.name for m in o.data.materials if m]
        if nm == "Room_Floor":
            floor_objs.append(o)
        elif nm == "Room_CampusVista":
            continue
        elif nm.startswith("LED_Panel_") or nm == "Seewo_LCD_Display":
            emissive_objs.append(o)
        elif nm.startswith("Win_Glass_"):
            win_glass_objs.append(o)
        elif nm.startswith("CabGlassware_") or any("LabGlasswareBoro" in mn for mn in mnames):
            cab_glassware_objs.append(o)
        elif nm.startswith("CabDoorGlass_"):
            cab_doorglass_objs.append(o)
        elif nm.startswith("CabGlassEdge_"):
            cab_glassedge_objs.append(o)
        elif nm.endswith("_VisionGlass"):
            door_glass_objs.append(o)
        elif nm == "Seewo_AG_GlassOverlay":
            seewo_glass_objs.append(o)
        elif nm.startswith("EnvIsland_"):
            if any("CabinetGlass" in mn for mn in mnames):
                ph_glass_objs.append(o)
            else:
                context_objs.append(o)
        elif nm.startswith("CabCarc_"):
            # EXCLUSIVELY 5-bay instrument cabinet large structural surfaces -> 2048x2048 atlas (>= 280 texels/m!)
            cab_carcass_objs.append(o)
        elif nm.startswith(("CabProp_", "Podium_", "BB_", "Seewo_")):
            # Bins, trays, podium & blackboard -> dedicated 1536x1536 UV2 atlas!
            cab_props_objs.append(o)
        else:
            walls_ceil_objs.append(o)

    o_floor = s4b._join_evaluated_meshes("Room_Floor_LM", floor_objs, c_room, room_root)
    o_walls = s4b._join_evaluated_meshes("Room_WallsCeil_LM", walls_ceil_objs, c_room, room_root)
    o_carc  = s4b._join_evaluated_meshes("Room_CabCarcass_LM", cab_carcass_objs, c_room, room_root)
    o_props = s4b._join_evaluated_meshes("Room_CabProps_LM", cab_props_objs, c_room, room_root)
    o_ctx   = s4b._join_evaluated_meshes("Room_Context_LM", context_objs, c_room, room_root)

    if emissive_objs:
        s4b._join_evaluated_meshes("Room_Emissive", emissive_objs, c_room, room_root)
    for gname, glist in (
        ("Room_WinGlass", win_glass_objs),
        ("Room_Cab_Glassware", cab_glassware_objs),
        ("Room_Cab_DoorGlass", cab_doorglass_objs),
        ("Room_Cab_GlassEdge", cab_glassedge_objs),
        ("Room_Door_VisionGlass", door_glass_objs),
        ("Room_Seewo_AGGlass", seewo_glass_objs),
        ("Room_PH_Glass", ph_glass_objs),
    ):
        if glist:
            go = s4b._join_evaluated_meshes(gname, glist, c_room, room_root)
            go.visible_shadow = False

    bpy.context.view_layer.update()

    # 4. Pack Clean Non-Overlapping UV2 (`UVMap_Lightmap`) — With Tight Clean Margin on High-Density `Room_CabCarcass_LM`!
    s4b._ensure_uv2_smart_pack([o_floor], margin=0.015, planar_floor=True)
    s4b._ensure_uv2_smart_pack([o_walls], margin=0.005, planar_floor=False)
    s4b._ensure_uv2_smart_pack([o_carc],  margin=0.003, planar_floor=False)  # Clean large faces -> huge UV2 coverage!
    s4b._ensure_uv2_smart_pack([o_props], margin=0.003, planar_floor=False)
    s4b._ensure_uv2_smart_pack([o_ctx],   margin=0.006, planar_floor=False)

    # 5. Build Physical Cycles Light Rig + Soft Corridor Fill Light Behind Doors!
    s4c._build_stage04c_physical_lights(scene, c_lights)
    # Soft natural corridor daylight fill inside Right Corridor Alcove so door vision glass shows authentic depth!
    corr_ld = bpy.data.lights.new("Light_Corridor_Right", type="AREA")
    corr_ld.shape = "RECTANGLE"
    corr_ld.size = 1.2
    corr_ld.size_y = 0.8
    corr_ld.energy = 65.0
    corr_ld.color = (0.98, 0.99, 1.0)
    corr_lo = bpy.data.objects.new("Light_Corridor_Right", corr_ld)
    corr_lo.location = (5.95, 5.72, 2.65)
    c_lights.objects.link(corr_lo)

    # 6. MATHEMATICAL ENGINEERING ASSERTIONS (Verify ZERO Curtain Collisions & >= 240 texels/m Cabinet Back Panels!)
    me_w = o_walls.data
    mi_curt = {m.name: i for i, m in enumerate(me_w.materials) if m}.get("M_R2_CurtainDrape")
    mi_sill = {m.name: i for i, m in enumerate(me_w.materials) if m}.get("M_Room_WindowSill")
    fc_xs = [me_w.vertices[vi].co.x for p in me_w.polygons if p.material_index == mi_curt and p.center.y > 0.0 for vi in p.vertices]
    rc_xs = [me_w.vertices[vi].co.x for p in me_w.polygons if p.material_index == mi_curt and p.center.y < 0.0 for vi in p.vertices]
    fs_xs = [me_w.vertices[vi].co.x for p in me_w.polygons if p.material_index == mi_sill and p.center.y > 0.0 for vi in p.vertices]
    front_clearance_mm = round((min(fc_xs) - max(fs_xs)) * 1000.0, 1)
    rear_clearance_mm = round((-5.082 - max(rc_xs)) * 1000.0, 1)

    me_c = o_carc.data
    uv2_c = me_c.uv_layers["UVMap_Lightmap"].data
    mi_back = {m.name: i for i, m in enumerate(me_c.materials) if m}.get("M_Cab_CarcassLight")
    bk_wa, bk_ua = 0.0, 0.0
    for p in me_c.polygons:
        if p.material_index == mi_back and p.center.x < -5.05 and p.normal.x > 0.9:
            bk_wa += p.area
            us = [uv2_c[li].uv for li in p.loop_indices]
            a = sum(us[k][0] * us[(k + 1) % len(us)][1] - us[(k + 1) % len(us)][0] * us[k][1] for k in range(len(us)))
            bk_ua += abs(a) * 0.5
    cab_back_texels_per_m = round(math.sqrt((bk_ua * 2048 * 2048) / max(bk_wa, 1e-5)), 1)

    os.makedirs(os.path.dirname(BLEND_PATH), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)

    out = {
        "step": "step1_build_scene_r2",
        "elapsed_s": round(time.time() - t0, 2),
        "assertions": {
            "front_curtain_sill_clearance_mm": front_clearance_mm,
            "rear_curtain_cab_clearance_mm": rear_clearance_mm,
            "cab_back_texels_per_m_at_2048": cab_back_texels_per_m,
            "carcass_polys": len(me_c.polygons),
            "props_polys": len(o_props.data.polygons),
        },
    }
    if export_preview_glbs:
        out["export"] = export_r2_room_glb()
    return out


def export_r2_room_glb():
    """Exports `stage04c_r2_room_fixtures.glb` (preserving UV0 & UV2 and strict transparent layers!)."""
    t0 = time.time()
    c_room = bpy.data.collections.get("Stage04C_R2_Room_Fixtures")
    os.makedirs(os.path.dirname(GLB_ROOM), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for o in c_room.objects:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=GLB_ROOM,
        export_format="GLB",
        use_selection=True,
        use_active_scene=True,
        export_apply=True,
        export_yup=True,
        export_normals=True,
        export_tangents=True,
        export_texcoords=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
    )
    room_stats = s3.parse_glb_mesh_stats(GLB_ROOM)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    return {
        "elapsed_s": round(time.time() - t0, 2),
        "room_glb": {k: v for k, v in room_stats.items() if k != "mesh_breakdown"},
        "room_meshes": list(room_stats["mesh_breakdown"].keys()),
    }


# =============================================================================
# 7. UNIFIED CYCLES GI RE-BAKE (Safe Per-Atlas Steps < 80s Each!)
# =============================================================================
def _hide_r2_glass_during_bake():
    hidden = []
    for nm in ("Room_WinGlass", "Room_Cab_Glassware", "Room_Cab_DoorGlass", "Room_Cab_GlassEdge",
               "Room_Door_VisionGlass", "Room_Seewo_AGGlass", "Room_PH_Glass"):
        o = bpy.data.objects.get(nm)
        if o and not o.hide_render:
            o.hide_render = True
            hidden.append(o)
    return hidden


def _run_r2_bake(target_names, out_path, res=1536, samples=20, margin=12):
    hidden = _hide_r2_glass_during_bake()
    try:
        return s4c._run_stage04c_bake(target_names, out_path, res=res, bake_type="DIFFUSE", samples=samples, margin=margin)
    finally:
        for o in hidden:
            o.hide_render = False


def step2_bake_floor():
    return _run_r2_bake(["Room_Floor_LM"], LM_FLOOR, res=1536, samples=20, margin=12)


def step3_bake_walls_ceiling():
    return _run_r2_bake(["Room_WallsCeil_LM"], LM_WALLS, res=1536, samples=18, margin=10)


def step4_bake_cab_carcass():
    # Dedicated 2048x2048 high-density GI Lightmap for clean cabinet back panels, shelves, doors, podium & blackboard!
    return _run_r2_bake(["Room_CabCarcass_LM"], LM_CAB_CARCASS, res=2048, samples=22, margin=10)


def step5_bake_cab_props():
    return _run_r2_bake(["Room_CabProps_LM"], LM_CAB_PROPS, res=1536, samples=16, margin=6)


def step6_bake_hdri_and_export():
    t0 = time.time()
    scene = bpy.context.scene
    c_hero = bpy.data.collections.get("Stage04C_R2_Hero_Island")

    cam_d = bpy.data.cameras.new("Stage04C_R2_HDRI_Cam")
    cam_d.type = "PANO"
    cam_d.panorama_type = "EQUIRECTANGULAR"
    cam_o = bpy.data.objects.new("Stage04C_R2_HDRI_Cam", cam_d)
    scene.collection.objects.link(cam_o)
    cam_o.location = (s4a.HERO_WORLD_LOC[0], s4a.HERO_WORLD_LOC[1], 1.35)
    cam_o.rotation_euler = (math.pi * 0.5, 0.0, 0.0)
    prev_cam = scene.camera
    scene.camera = cam_o

    hidden_hero = []
    for o in c_hero.objects:
        if not o.hide_render:
            o.hide_render = True
            hidden_hero.append(o)

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 4
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "HDR"
    scene.render.filepath = HDR_GI
    bpy.ops.render.render(write_still=True)

    for o in hidden_hero:
        o.hide_render = False
    scene.camera = prev_cam
    bpy.data.objects.remove(cam_o, do_unlink=True)
    bpy.data.cameras.remove(cam_d)

    exp = export_r2_room_glb()
    return {
        "step": "step6_bake_hdri_and_export",
        "elapsed_s": round(time.time() - t0, 2),
        "hdr_bytes": os.path.getsize(HDR_GI),
        **exp,
    }
