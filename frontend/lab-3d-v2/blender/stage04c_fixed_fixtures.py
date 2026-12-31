"""
EduEquip Lab 3D V2 — Stage 4C:
  1. Left-Wall 5-Bay Aluminum-Glass Instrument Cabinets (industrial extruded posts w/ bevels,
     upper/lower double sliding tracks, 5 mm thick beveled glass sliding doors w/ cyan edge &
     metal pulls, adjustable shelves, closed lower double doors w/ 3 mm seams & recessed dark plinth,
     hollow injection-molded royal-blue bins w/ rolled flange/ribs/grip/readable Chinese 5S labels,
     and clean restrained lab trays/empty glassware/kit boxes/lab manuals).
  2. Teacher Demo Desk (360-deg complete: thick charcoal phenolic top + splash curb, integrated
     small black demo sink + mini gooseneck faucet, recessed AV/power control box + cable grommet,
     partitioned double doors + 3 drawers w/ 3 mm seams & brushed pulls + recessed black toe-kick,
     plus authentic rear teacher legroom bay & rear drawers).
  3. Front Teaching Wall: Dual-track aluminum sliding green blackboard (staggered front panels,
     matte chalk-wiped green lacquer, beveled full-width chalk tray w/ eraser & chalk sticks) +
     Seewo-style 86-inch interactive whiteboard (slim dark brushed bezel, 68 mm depth & wall mount,
     pen tray w/ styluses, speaker bar, crisp chemistry lesson UI, anti-glare glass overlay).
  4. 360-deg Classroom Architecture & Photographic Sunlit Campus Vista: deep window reveals,
     black aluminum frames w/ glazing beads & handles, beveled overhanging sills, top curtain
     valance track boxes + 3D multi-frequency pleated curtains, 2 detailed doors w/ casing/vision
     lite/lever handles/undercut gap, recessed 3D 600x600 mm T-bar ceiling grid + beveled aluminum
     LED troffers, continuous beveled baseboards, framed HD safety poster, switches/outlets/HVAC
     diffusers, and photographic DSLR sunlit Chinese middle school campus courtyard vista.
  5. Calibrated Ref-3 Directional Left-Window Physical Light Rig & 5 Dedicated UV2 Lightmap Atlases
     (including dedicated 2048x2048 `lm_cabinets_front.png` for crisp close-up shelf & podium GI!).

STRICT ARCHIVE PROTECTION:
  - ZERO modifications to V1 or Stage 1 / 2 / 3 / 4A / 4B files!
  - Preserves approved Stage 3 12mm planar reflection glass, Scheme B minimal props & Stage 4A 5-tier metals.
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

BASE_DIR = os.path.abspath(os.path.join(THIS_DIR, ".."))
TEX_DIR = os.path.join(BASE_DIR, "textures", "stage04c")
BLEND_PATH = os.path.join(BASE_DIR, "blender", "stage04c_fixed_fixtures.blend")
GLB_HERO = os.path.join(BASE_DIR, "models", "stage04c_hero_island.glb")
GLB_ROOM = os.path.join(BASE_DIR, "models", "stage04c_room_fixtures.glb")

LM_FLOOR = os.path.join(TEX_DIR, "lm_floor.png")
LM_WALLS = os.path.join(TEX_DIR, "lm_walls_ceiling.png")
LM_CAB_FRONT = os.path.join(TEX_DIR, "lm_cabinets_front.png")
LM_CONTEXT = os.path.join(TEX_DIR, "lm_room_context.png")
LM_HERO = os.path.join(TEX_DIR, "lm_hero_static.png")
AO_HERO = os.path.join(TEX_DIR, "ao_hero_detail.png")
HDR_GI = os.path.join(TEX_DIR, "room_gi_env.hdr")

LM_LINEAR_SCALE = 0.22


# =============================================================================
# GEOMETRY HELPERS (Clean Beveled Boxes, Sub-UV Quads, 3D Pleated Curtains, Bins)
# =============================================================================
def _add_wn_box(name, size, mat, col, parent, loc=(0, 0, 0), rot=(0, 0, 0), bevel_w=0.0025):
    """Creates a clean beveled box with WeightedNormal so flat faces stay 100% crisp."""
    obj = s2.add_box(name, size, mat, col, parent, loc=loc, rot=rot, bevel_w=bevel_w, bevel_segs=1)
    if bevel_w > 0.0:
        wn = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
        wn.keep_sharp = True
    return obj


def _add_uv_rect_sub(name, w, h, mat, col, parent, loc=(0, 0, 0), rot=(0, 0, 0), uv_box=(0.0, 0.0, 1.0, 1.0)):
    """Creates a planar quad with exact sub-rectangle UV coordinates (u0, v0, u1, v1)."""
    bm = bmesh.new()
    hw, hh = w * 0.5, h * 0.5
    v0 = bm.verts.new((-hw, -hh, 0.0))
    v1 = bm.verts.new(( hw, -hh, 0.0))
    v2 = bm.verts.new(( hw,  hh, 0.0))
    v3 = bm.verts.new((-hw,  hh, 0.0))
    f = bm.faces.new((v0, v1, v2, v3))
    uv = bm.loops.layers.uv.new("UVMap")
    u0, v_0, u1, v_1 = uv_box
    for lp, coord in zip(f.loops, ((u0, v_0), (u1, v_0), (u1, v_1), (u0, v_1))):
        lp[uv].uv = coord
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    obj.data.materials.append(mat)
    col.objects.link(obj)
    obj.parent = parent
    obj.location = loc
    obj.rotation_euler = rot
    return obj


def _add_beveled_window_sill(name, length_y, depth_x, thick_z, mat, col, parent, loc):
    return _add_wn_box(name, (depth_x, length_y, thick_z), mat, col, parent, loc=loc, bevel_w=0.004)


def _add_3d_pleated_curtain(name, width_y, height_z, depth_amp, mat, col, parent, loc, segs_y=44, segs_z=10, seed=0):
    """
    Genuine 3D multi-frequency pleated drapery mesh (local Y = curtain width, local Z = height,
    local X = pleat wave projection into room), with natural pinched top header & soft hem fullness!
    """
    bm = bmesh.new()
    verts = []
    # Natural pleat wave count (~1 pleat per 14 cm of width!)
    n_pleats = max(4.0, round(width_y / 0.145))
    for iz in range(segs_z + 1):
        vz = iz / float(segs_z)  # 0 bottom -> 1 top
        z = (vz - 0.5) * height_z
        # Slightly fuller gentle drape near bottom hem, crisper pinch near top track
        amp = depth_amp * (0.72 + 0.38 * (1.0 - vz))
        row = []
        for iy in range(segs_y + 1):
            vy = iy / float(segs_y)
            y = (vy - 0.5) * width_y
            phase = vy * n_pleats * 2.0 * math.pi + seed * 1.13
            # Multi-frequency harmonic pleating (primary fold + natural asymmetric secondary ripple!)
            x = (
                amp * math.sin(phase)
                + amp * 0.24 * math.sin(phase * 2.0 + 0.65 + vz * 0.5)
                + amp * 0.12 * math.cos(vy * 5.0 * math.pi + seed) * (1.0 - vz)
            )
            row.append(bm.verts.new((x, y, z)))
        verts.append(row)

    uv_layer = bm.loops.layers.uv.new("UVMap")
    uv_rep_y = max(1.0, width_y * 1.6)
    uv_rep_z = max(1.0, height_z * 1.4)
    for iz in range(segs_z):
        for iy in range(segs_y):
            v00 = verts[iz][iy]
            v01 = verts[iz][iy + 1]
            v11 = verts[iz + 1][iy + 1]
            v10 = verts[iz + 1][iy]
            # Face normal points toward +X (into classroom!)
            f = bm.faces.new((v00, v01, v11, v10))
            f.smooth = True
            u0 = (iy / float(segs_y)) * uv_rep_y
            u1 = ((iy + 1) / float(segs_y)) * uv_rep_y
            w0 = (iz / float(segs_z)) * uv_rep_z
            w1 = ((iz + 1) / float(segs_z)) * uv_rep_z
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
    # Add realistic 2.5 mm fabric thickness so side edge never looks paper-thin!
    sol = obj.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.0028
    sol.offset = 0.0
    return obj


def _build_detailed_blue_bin(name, size_xyz, mat_blue, mat_label, col, parent, loc, yaw_deg=0.0, label_idx=0):
    """
    Industrial injection-molded royal-blue lab storage bin (`周转箱/零件盒`, Ref 4 accurate!):
      - Hollow 5 mm wall thickness (open-top box, never a solid cube!)
      - Wide rolled reinforced top flange lip (+11 mm overhang)
      - Front & side vertical exterior stiffening ribs
      - Recessed curved front hand-grip pocket
      - Crisp UV-mapped Chinese 5S white paper category card on +X front face!
    """
    bx, by, bz = size_xyz  # X = depth into cabinet (faces +X), Y = width along cabinet, Z = height
    root = s2._empty(name, col, parent=parent, loc=loc, rot=(0.0, 0.0, math.radians(yaw_deg)))
    t = 0.0055

    # Bottom floor & 4 hollow walls (open top!)
    _add_wn_box(f"{name}_Bot", (bx, by, t), mat_blue, col, root, loc=(0, 0, t * 0.5), bevel_w=0.001)
    _add_wn_box(f"{name}_Front", (t, by, bz), mat_blue, col, root, loc=( bx * 0.5 - t * 0.5, 0, bz * 0.5), bevel_w=0.0012)
    _add_wn_box(f"{name}_Back",  (t, by, bz), mat_blue, col, root, loc=(-bx * 0.5 + t * 0.5, 0, bz * 0.5), bevel_w=0.0012)
    _add_wn_box(f"{name}_SideL", (bx - 2 * t, t, bz), mat_blue, col, root, loc=(0, -by * 0.5 + t * 0.5, bz * 0.5), bevel_w=0.0012)
    _add_wn_box(f"{name}_SideR", (bx - 2 * t, t, bz), mat_blue, col, root, loc=(0,  by * 0.5 - t * 0.5, bz * 0.5), bevel_w=0.0012)

    # Wide rolled reinforced top flange lip (4 perimeter rim bars projecting 10 mm outward!)
    lip = 0.010
    lh = 0.013
    _add_wn_box(f"{name}_LipF", (lip + t, by + 2 * lip, lh), mat_blue, col, root,
                loc=( bx * 0.5 + lip * 0.5 - t * 0.5, 0, bz - lh * 0.5), bevel_w=0.002)
    _add_wn_box(f"{name}_LipB", (lip + t, by + 2 * lip, lh), mat_blue, col, root,
                loc=(-bx * 0.5 - lip * 0.5 + t * 0.5, 0, bz - lh * 0.5), bevel_w=0.002)
    _add_wn_box(f"{name}_LipL", (bx, lip + t, lh), mat_blue, col, root,
                loc=(0, -by * 0.5 - lip * 0.5 + t * 0.5, bz - lh * 0.5), bevel_w=0.002)
    _add_wn_box(f"{name}_LipR", (bx, lip + t, lh), mat_blue, col, root,
                loc=(0,  by * 0.5 + lip * 0.5 - t * 0.5, bz - lh * 0.5), bevel_w=0.002)

    # Exterior vertical stiffening ribs on front (+X) & sides!
    for ry in (-by * 0.36, -by * 0.19, by * 0.19, by * 0.36):
        _add_wn_box(f"{name}_RibF_{ry:.2f}", (0.006, 0.006, bz - lh - 0.006), mat_blue, col, root,
                    loc=(bx * 0.5 + 0.0025, ry, (bz - lh) * 0.5), bevel_w=0.0008)
    for rx in (-bx * 0.25, 0.0, bx * 0.25):
        for sy in (-1, 1):
            _add_wn_box(f"{name}_RibS_{rx:.2f}_{sy}", (0.006, 0.005, bz - lh - 0.008), mat_blue, col, root,
                        loc=(rx, sy * (by * 0.5 + 0.002), (bz - lh) * 0.5), bevel_w=0.0008)

    # Ergonomic front top hand-grip recess bar (distinct shadow pocket!)
    _add_wn_box(f"{name}_GripBar", (0.009, by * 0.32, 0.012), mat_blue, col, root,
                loc=(bx * 0.5 + 0.004, 0.0, bz - 0.025), bevel_w=0.0018)

    # Crisp UV-mapped Chinese 5S white paper category card on +X front face (2x3 atlas!)
    col_i = label_idx % 2
    row_i = (label_idx // 2) % 3
    # Remember Blender V=1 is top of PNG, V=0 is bottom of PNG!
    u0 = col_i * 0.5 + 0.014
    u1 = (col_i + 1) * 0.5 - 0.014
    v1 = 1.0 - (row_i / 3.0) - 0.015
    v0 = 1.0 - ((row_i + 1) / 3.0) + 0.015
    lbl_w = min(by * 0.44, 0.118)
    lbl_h = min(bz * 0.52, 0.072)
    # Place card cleanly centered below grip bar on +X face (quad local +Z faces +X -> rot=(pi/2, 0, pi/2)!)
    _add_uv_rect_sub(
        f"{name}_Label", lbl_w, lbl_h, mat_label, col, root,
        loc=(bx * 0.5 + 0.0018, 0.0, bz * 0.41),
        rot=(math.pi * 0.5, 0.0, math.pi * 0.5),
        uv_box=(u0, v0, u1, v1),
    )
    return root


# =============================================================================
# 1. STAGE 4C MATERIALS (Extends Stage 4B Approved Materials + Crisp New Fixture Maps!)
# =============================================================================
def build_stage04c_materials():
    s4a.TEX_DIR = TEX_DIR
    s4a._IMG_CACHE.clear()
    _orig_load = s4a.load_img
    _alias = {
        "blackboard_albedo.png": "blackboard_green_hd.png",
        "safety_poster_albedo.png": "safety_poster_hd.png",
    }
    def _s4c_load(fname, colorspace="Non-Color"):
        return _orig_load(_alias.get(fname, fname), colorspace)
    s4a.load_img = _s4c_load
    try:
        M = s4a.build_stage04a_materials()
    finally:
        s4a.load_img = _orig_load

    # Refined Architectural & Outdoor Campus Vista (Photographic DSLR courtyard!)
    M["campus_vista"] = s4a.make_mat(
        "M_Room_CampusVista", albedo_tex="campus_vista_hd.jpg",
        roughness=0.95, emit_tex="campus_vista_hd.jpg", emit_strength=1.42, uv_scale=(1.0, 1.0)
    )
    M["win_clear_glass"] = s4a.make_mat(
        "M_Room_WindowClearGlass", base_color=(0.94, 0.98, 1.0, 1.0),
        roughness=0.035, alpha=0.07, use_alpha_blend=True
    )
    M["room_led"] = s4a.make_mat(
        "M_Room_LED_Panel", base_color=(1.0, 0.98, 0.94, 1.0),
        roughness=0.14, emit_color=(1.0, 0.975, 0.935, 1.0), emit_strength=10.5
    )
    M["room_led_frame"] = s4a.make_mat(
        "M_Room_LED_AlumFrame", base_color=(0.64, 0.66, 0.69, 1.0),
        metallic=0.82, roughness=0.28
    )
    M["room_curtain"] = s4a.make_mat(
        "M_Room_Curtain", albedo_tex="curtain_fabric_albedo.png",
        norm_tex="curtain_fabric_norm.png", norm_strength=0.42, roughness=0.88, uv_scale=(1.0, 1.0)
    )
    M["room_sill"] = s4a.make_mat(
        "M_Room_WindowSill", base_color=(0.62, 0.63, 0.62, 1.0),
        roughness=0.38, coat=0.18, coat_rough=0.22
    )
    M["room_poster"] = s4a.make_mat(
        "M_Room_SafetyPoster", albedo_tex="safety_poster_hd.png", roughness=0.30, coat=0.28
    )

    # Refined Left 5-Bay Aluminum-Glass Instrument Cabinets
    M["cab_alum"] = s4a.make_mat(
        "M_Cab_AlumExtrusion", base_color=(0.56, 0.585, 0.615, 1.0),
        metallic=0.86, rough_tex="alum_anodized_leg_rough.png", norm_tex="alum_anodized_leg_norm.png",
        norm_strength=0.24, uv_scale=(3.0, 3.0)
    )
    M["cab_track_dark"] = s4a.make_mat(
        "M_Cab_TrackGroove", base_color=(0.14, 0.16, 0.18, 1.0), metallic=0.65, roughness=0.42
    )
    M["cab_cap_black"] = s4a.make_mat(
        "M_Cab_CornerCap", base_color=(0.025, 0.028, 0.034, 1.0), roughness=0.48
    )
    M["cab_carcass"] = s4a.make_mat(
        "M_Cab_CarcassLight", base_color=(0.68, 0.70, 0.71, 1.0),
        metallic=0.05, rough_tex="enamel_sheet_rough.png", norm_tex="enamel_sheet_norm.png",
        norm_strength=0.10, coat=0.16, coat_rough=0.24, uv_scale=(8.0, 8.0)
    )
    M["cab_lower_door"] = s4a.make_mat(
        "M_Cab_LowerDoor", base_color=(0.58, 0.605, 0.63, 1.0),
        metallic=0.06, rough_tex="enamel_sheet_rough.png", norm_tex="enamel_sheet_norm.png",
        norm_strength=0.10, coat=0.24, coat_rough=0.18, uv_scale=(8.0, 8.0)
    )
    M["cab_plinth"] = s4a.make_mat(
        "M_Cab_DarkPlinth", base_color=(0.030, 0.034, 0.042, 1.0), roughness=0.58
    )
    M["cab_glass_pane"] = s4a.make_mat(
        "M_Cab_GlassPane", base_color=(0.88, 0.96, 0.95, 1.0),
        metallic=0.0, roughness=0.035, ior=1.52, coat=0.95, coat_rough=0.02,
        alpha=0.18, use_alpha_blend=True
    )
    M["cab_glass_edge"] = s4a.make_mat(
        "M_Cab_GlassEdgeGreen", base_color=(0.24, 0.56, 0.50, 1.0),
        metallic=0.0, roughness=0.08, coat=0.90, coat_rough=0.04, alpha=0.72, use_alpha_blend=True
    )
    M["cab_bin_blue"] = s4a.make_mat(
        "M_Cab_BlueBin_PP", base_color=(0.022, 0.135, 0.50, 1.0),
        metallic=0.0, rough_tex="plastic_pp_rough.png", norm_tex="plastic_pp_norm.png",
        norm_strength=0.28, coat=0.20, coat_rough=0.26, uv_scale=(8.0, 8.0)
    )
    M["cab_bin_label"] = s4a.make_mat(
        "M_Cab_BinLabel5S", albedo_tex="bin_labels_atlas.png", roughness=0.62
    )
    M["cab_tray_white"] = s4a.make_mat(
        "M_Cab_TrayPP", base_color=(0.74, 0.75, 0.76, 1.0),
        rough_tex="plastic_pp_rough.png", roughness=0.42, coat=0.12, uv_scale=(8.0, 8.0)
    )
    M["cab_manual"] = s4a.make_mat(
        "M_Cab_LabManual", albedo_tex="lab_manual_cover.png", roughness=0.52
    )
    M["cab_bottle_glass"] = s4a.make_mat(
        "M_Cab_EmptyBottleGlass", base_color=(0.90, 0.96, 0.97, 1.0),
        metallic=0.0, roughness=0.04, ior=1.47, coat=0.95, alpha=0.34, use_alpha_blend=True
    )

    # Refined Teacher Demo Desk & Front Teaching Wall (Blackboard + Seewo!)
    M["podium_top"] = s4a.make_mat(
        "M_Podium_PhenolicBlack", base_color=(0.018, 0.021, 0.026, 1.0),
        metallic=0.04, rough_tex="phenolic_top_rough.png", norm_tex="phenolic_top_norm.png",
        norm_strength=0.22, coat=0.18, coat_rough=0.24, uv_scale=(6.0, 3.0)
    )
    M["podium_body"] = s4a.make_mat(
        "M_Podium_CabinetLight", base_color=(0.64, 0.66, 0.68, 1.0),
        metallic=0.07, rough_tex="enamel_sheet_rough.png", norm_tex="enamel_sheet_norm.png",
        norm_strength=0.12, coat=0.26, coat_rough=0.18, uv_scale=(8.0, 8.0)
    )
    M["podium_accent"] = s4a.make_mat(
        "M_Podium_CharcoalTrim", base_color=(0.055, 0.065, 0.080, 1.0),
        metallic=0.10, rough_tex="powder_steel_rough.png", norm_tex="powder_steel_norm.png",
        norm_strength=0.18, coat=0.16, coat_rough=0.28, uv_scale=(10.0, 10.0)
    )
    M["podium_ctrl"] = s4a.make_mat(
        "M_Podium_AVControl", albedo_tex="podium_control_panel.png",
        roughness=0.28, emit_tex="podium_control_panel.png", emit_strength=0.12
    )
    M["bb_green"] = s4a.make_mat(
        "M_Blackboard_GreenHD", albedo_tex="blackboard_green_hd.png",
        rough_tex="blackboard_green_rough.png", roughness=0.78, uv_scale=(1.0, 1.0)
    )
    M["bb_frame"] = s4a.make_mat(
        "M_Blackboard_AlumFrame", base_color=(0.50, 0.525, 0.555, 1.0),
        metallic=0.84, rough_tex="alum_anodized_leg_rough.png", norm_tex="alum_anodized_leg_norm.png",
        norm_strength=0.22, uv_scale=(4.0, 2.0)
    )
    M["seewo_bezel"] = s4a.make_mat(
        "M_Seewo_DarkBezel", base_color=(0.045, 0.052, 0.062, 1.0),
        metallic=0.76, rough_tex="alum_anodized_leg_rough.png", norm_tex="alum_anodized_leg_norm.png",
        norm_strength=0.18, uv_scale=(6.0, 6.0)
    )
    M["seewo_screen"] = s4a.make_mat(
        "M_Seewo_LessonScreen", albedo_tex="seewo_lesson_screen.png",
        roughness=0.22, emit_tex="seewo_lesson_screen.png", emit_strength=0.52
    )
    M["seewo_ag_glass"] = s4a.make_mat(
        "M_Seewo_AG_Glass", base_color=(0.94, 0.98, 1.0, 1.0),
        metallic=0.0, roughness=0.065, ior=1.52, coat=1.0, coat_rough=0.04,
        alpha=0.11, use_alpha_blend=True
    )
    M["chalk_white"] = s4a.make_mat("M_Chalk_White", base_color=(0.86, 0.86, 0.84, 1.0), roughness=0.92)
    M["eraser_wood"] = s4a.make_mat("M_Eraser_Wood", base_color=(0.46, 0.30, 0.16, 1.0), roughness=0.62)
    M["door_leaf"] = s4a.make_mat(
        "M_Room_DoorLeaf", base_color=(0.34, 0.38, 0.42, 1.0),
        metallic=0.06, rough_tex="enamel_sheet_rough.png", coat=0.20, coat_rough=0.26, uv_scale=(6.0, 6.0)
    )
    M["wall_switch"] = s4a.make_mat("M_Room_SwitchPlate", base_color=(0.78, 0.79, 0.79, 1.0), roughness=0.30, coat=0.30)
    return M


# =============================================================================
# 2. TARGET 1: REFINED LEFT-WALL 5-BAY ALUMINUM-GLASS INSTRUMENT CABINETS
# =============================================================================
def build_refined_5bay_cabinets(M, col, parent, x_wall):
    """
    5-bay aluminum-glass instrument cabinets along X = -5.10..-4.66 (Ref 4 exact layout & structure):
      - Recessed dark plinth (Z=0..0.08m), lower closed double doors (Z=0.08..0.72m) w/ 3mm seam & pulls
      - Upper 3-tier open glass display (Z=0.72..2.06m) w/ beveled anodized aluminum corner posts,
        dual upper/lower sliding tracks, real 5mm thick beveled cyan-edge glass doors w/ stagger & pulls
      - Hollow injection-molded blue bins w/ rolled flange, ribs, hand-grip & crisp Chinese 5S labels
      - Restrained neat trays w/ empty wide-mouth glass bottles, apparatus boxes & lab manuals!
    """
    cab_root = s2._empty("Refined_5Bay_Cabinets", col, parent=parent, loc=(0, 0, 0))
    cab_w, cab_d, cab_h = 0.84, 0.44, 2.06
    lower_h = 0.72
    plinth_h = 0.080
    cx = x_wall + cab_d * 0.5
    front_x = x_wall + cab_d

    # Curated restrained contents per bay/shelf (no mechanical copying, zero clutter!)
    # Shelf Z levels inside upper display: z0 = 0.740 (deck), z1 = 1.150, z2 = 1.565
    shelf_zs = (0.740, 1.150, 1.565)

    for ci in range(5):
        cy = -4.42 + ci * (cab_w + 0.012)
        broot = s2._empty(f"CabBay_{ci + 1}", col, parent=cab_root, loc=(0, 0, 0))

        # 1. Recessed dark moisture-proof plinth (Z=0..0.08m, inset 34mm from front!)
        _add_wn_box(f"Cab_Plinth_{ci}", (cab_d - 0.034, cab_w - 0.008, plinth_h), M["cab_plinth"], col, broot,
                    loc=(x_wall + (cab_d - 0.034) * 0.5, cy, plinth_h * 0.5), bevel_w=0.002)

        # 2. Hollow carcass (solid back panel, side panels, top cap, middle divider deck @ Z=0.72m)
        _add_wn_box(f"Cab_Back_{ci}", (0.018, cab_w - 0.010, cab_h - plinth_h), M["cab_carcass"], col, broot,
                    loc=(x_wall + 0.009, cy, plinth_h + (cab_h - plinth_h) * 0.5), bevel_w=0.001)
        _add_wn_box(f"Cab_TopCap_{ci}", (cab_d, cab_w - 0.004, 0.024), M["cab_carcass"], col, broot,
                    loc=(cx, cy, cab_h - 0.012), bevel_w=0.002)
        _add_wn_box(f"Cab_MidDeck_{ci}", (cab_d - 0.012, cab_w - 0.020, 0.024), M["cab_carcass"], col, broot,
                    loc=(cx - 0.004, cy, lower_h + 0.008), bevel_w=0.002)
        _add_wn_box(f"Cab_BotDeck_{ci}", (cab_d - 0.012, cab_w - 0.020, 0.022), M["cab_carcass"], col, broot,
                    loc=(cx - 0.004, cy, plinth_h + 0.011), bevel_w=0.0015)
        for sy in (-1, 1):
            _add_wn_box(f"Cab_Side_{ci}_{sy}", (cab_d - 0.018, 0.018, cab_h - plinth_h), M["cab_carcass"], col, broot,
                        loc=(cx - 0.009, cy + sy * (cab_w * 0.5 - 0.010), plinth_h + (cab_h - plinth_h) * 0.5), bevel_w=0.0015)

        # 3. Extruded Anodized Aluminum Vertical Corner Posts + Black Nylon Top Corner Caps (Ref 4!)
        for sy in (-1, 1):
            py = cy + sy * (cab_w * 0.5 - 0.013)
            _add_wn_box(f"Cab_AlumPost_{ci}_{sy}", (0.026, 0.026, cab_h - plinth_h), M["cab_alum"], col, broot,
                        loc=(front_x - 0.013, py, plinth_h + (cab_h - plinth_h) * 0.5), bevel_w=0.0025)
            _add_wn_box(f"Cab_TopCornerCap_{ci}_{sy}", (0.028, 0.028, 0.018), M["cab_cap_black"], col, broot,
                        loc=(front_x - 0.013, py, cab_h + 0.005), bevel_w=0.002)

        # 4. Lower Closed Double Cabinet Doors (Z=0.088..0.706) w/ Crisp 3mm Center Seam & Brushed Pulls!
        # Dark recessed interior shadow backing behind 3mm seams
        _add_wn_box(f"Cab_LowerSeamBack_{ci}", (0.012, cab_w - 0.056, lower_h - plinth_h - 0.016), M["cab_plinth"], col, broot,
                    loc=(front_x - 0.028, cy, (plinth_h + lower_h) * 0.5), bevel_w=0.0)
        door_w = (cab_w - 0.058 - 0.004) * 0.5  # Leaves crisp 3-4 mm center & perimeter shadow gap!
        door_h = lower_h - plinth_h - 0.016
        door_zc = plinth_h + 0.008 + door_h * 0.5
        for side_d in (-1, 1):
            dy = cy + side_d * (door_w * 0.5 + 0.002)
            _add_wn_box(f"Cab_LowDoor_{ci}_{side_d}", (0.018, door_w, door_h), M["cab_lower_door"], col, broot,
                        loc=(front_x - 0.014, dy, door_zc), bevel_w=0.002)
            # Brushed stainless vertical pull handle (bar + 2 standoffs)
            hy = cy + side_d * 0.044
            hz = door_zc + 0.14
            _add_wn_box(f"Cab_LowPullBar_{ci}_{side_d}", (0.009, 0.010, 0.125), M["hardware_metal"], col, broot,
                        loc=(front_x + 0.015, hy, hz), bevel_w=0.0018)
            for sz_off in (-0.048, 0.048):
                _add_wn_box(f"Cab_LowPullPost_{ci}_{side_d}_{sz_off:.2f}", (0.018, 0.008, 0.008), M["hardware_metal"], col, broot,
                            loc=(front_x + 0.004, hy, hz + sz_off), bevel_w=0.001)

        # 5. Upper & Lower Extruded Aluminum Double Sliding Tracks + Recessed Dark Track Channels!
        for tz, tname in ((lower_h + 0.024, "BotTrack"), (cab_h - 0.026, "TopTrack")):
            _add_wn_box(f"Cab_{tname}_Outer_{ci}", (0.032, cab_w - 0.052, 0.022), M["cab_alum"], col, broot,
                        loc=(front_x - 0.016, cy, tz), bevel_w=0.0018)
            for lane_dx in (-0.007, 0.007):
                _add_wn_box(f"Cab_{tname}_Groove_{ci}_{lane_dx:.3f}", (0.006, cab_w - 0.056, 0.010), M["cab_track_dark"], col, broot,
                            loc=(front_x - 0.016 + lane_dx, cy, tz + (0.008 if "Bot" in tname else -0.008)), bevel_w=0.0)

        # 6. Adjustable Interior Display Shelves (Z=1.150, 1.565) w/ Aluminum Front Edge Trim & Brackets!
        for sh_i, sh_z in enumerate(shelf_zs[1:]):
            _add_wn_box(f"Cab_Shelf_{ci}_{sh_i}", (cab_d - 0.058, cab_w - 0.042, 0.018), M["cab_carcass"], col, broot,
                        loc=(cx - 0.008, cy, sh_z), bevel_w=0.0015)
            _add_wn_box(f"Cab_ShelfTrim_{ci}_{sh_i}", (0.008, cab_w - 0.044, 0.020), M["cab_alum"], col, broot,
                        loc=(front_x - 0.038, cy, sh_z), bevel_w=0.0012)
            for sy in (-1, 1):
                _add_wn_box(f"Cab_ShelfBrk_{ci}_{sh_i}_{sy}", (0.042, 0.010, 0.024), M["cab_alum"], col, broot,
                            loc=(cx - 0.008, cy + sy * (cab_w * 0.5 - 0.025), sh_z - 0.018), bevel_w=0.001)

        # 7. Real 5 mm Thick Staggered Tempered Glass Sliding Doors (2 overlapping leaves w/ cyan edge & aluminum pull!)
        g_h = (cab_h - 0.034) - (lower_h + 0.032)  # ~1.274 m
        g_zc = (lower_h + 0.032 + cab_h - 0.034) * 0.5
        g_w = (cab_w - 0.056) * 0.515  # Slight realistic overlap at center
        # Subtle natural sliding variation across bays (Bay 2 & 4 slightly ajar by 2-4 cm!)
        slide_var = 0.032 if ci == 1 else (-0.024 if ci == 3 else 0.0)
        for leaf_i, (lane_x, base_dy, pull_side) in enumerate((
            (front_x - 0.023, -g_w * 0.47 + slide_var * 0.5, -1),
            (front_x - 0.009,  g_w * 0.47 + slide_var,        1),
        )):
            ly = cy + base_dy
            # Clear tempered glass pane (thin 5 mm box with cyan edge strips!)
            _add_wn_box(f"Cab_GlassDoorPane_{ci}_{leaf_i}", (0.005, g_w - 0.006, g_h - 0.006), M["cab_glass_pane"], col, broot,
                        loc=(lane_x, ly, g_zc), bevel_w=0.0)
            # Crisp 5 mm optical cyan-green polished glass perimeter edges (vertical meeting edges catch light!)
            for ey in (-1, 1):
                _add_wn_box(f"Cab_GlassEdgeV_{ci}_{leaf_i}_{ey}", (0.0055, 0.004, g_h), M["cab_glass_edge"], col, broot,
                            loc=(lane_x, ly + ey * (g_w * 0.5 - 0.002), g_zc), bevel_w=0.0006)
            # Extruded anodized aluminum recessed vertical grip pull on outer stile!
            py_pull = ly + pull_side * (g_w * 0.5 - 0.042)
            _add_wn_box(f"Cab_GlassPull_{ci}_{leaf_i}", (0.011, 0.014, 0.135), M["cab_alum"], col, broot,
                        loc=(lane_x + 0.004, py_pull, g_zc - 0.08), bevel_w=0.0018)

        # 8. Curated Restrained Interior Contents: Detailed Labeled Blue Bins + Clean Trays/Empty Glassware/Boxes!
        # Lower display tier (Z=0.740): iconic Ref 4 royal-blue labeled bins (some stacked 2-high!)
        bin_sz = (0.285, 0.290, 0.145)
        b_x = cx + 0.005
        # Left bin on tier 0
        _build_detailed_blue_bin(
            f"Cab_Bin_{ci}_T0_L", bin_sz, M["cab_bin_blue"], M["cab_bin_label"], col, broot,
            loc=(b_x + (ci % 2) * 0.008, cy - 0.195, shelf_zs[0] + 0.012),
            yaw_deg=(-2.2 if ci % 2 == 0 else 1.8), label_idx=(ci * 2) % 6
        )
        # Right bin on tier 0 (stacked 2-high on bays 0, 2, 4 — authentic Ref 4 rhythm!)
        _build_detailed_blue_bin(
            f"Cab_Bin_{ci}_T0_R", bin_sz, M["cab_bin_blue"], M["cab_bin_label"], col, broot,
            loc=(b_x - 0.006, cy + 0.190, shelf_zs[0] + 0.012),
            yaw_deg=(1.5 if ci % 2 == 0 else -2.0), label_idx=(ci * 2 + 1) % 6
        )
        if ci in (0, 2, 4):
            _build_detailed_blue_bin(
                f"Cab_Bin_{ci}_T0_RTop", (0.275, 0.282, 0.135), M["cab_bin_blue"], M["cab_bin_label"], col, broot,
                loc=(b_x - 0.003, cy + 0.188, shelf_zs[0] + 0.012 + 0.144),
                yaw_deg=(-1.4), label_idx=(ci + 3) % 6
            )

        # Middle display tier (Z=1.150): alternating 1 blue bin + clean white lab tray w/ empty reagent bottles/beakers!
        if ci in (0, 1, 3):
            _build_detailed_blue_bin(
                f"Cab_Bin_{ci}_T1", bin_sz, M["cab_bin_blue"], M["cab_bin_label"], col, broot,
                loc=(b_x + 0.004, cy - 0.185, shelf_zs[1] + 0.009),
                yaw_deg=(2.1 if ci == 1 else -1.5), label_idx=(ci + 2) % 6
            )
            # Clean white PP lab tray holding 3 neat EMPTY borosilicate wide-mouth bottles/beakers!
            ty = cy + 0.185
            tz = shelf_zs[1] + 0.009
            _add_wn_box(f"Cab_Tray_{ci}", (0.24, 0.28, 0.018), M["cab_tray_white"], col, broot,
                        loc=(b_x, ty, tz + 0.009), bevel_w=0.002)
            for bi, (bdx, bdy, br, bh) in enumerate((
                (-0.045, -0.065, 0.032, 0.105), (0.045, 0.000, 0.034, 0.118), (-0.040, 0.072, 0.028, 0.092)
            )):
                s2.add_cyl(f"Cab_BottleBody_{ci}_{bi}", br, br, bh, M["cab_bottle_glass"], col, broot,
                           loc=(b_x + bdx, ty + bdy, tz + 0.018 + bh * 0.5), segs=16)
                s2.add_cyl(f"Cab_BottleCap_{ci}_{bi}", br * 0.62, br * 0.62, 0.022, M["cab_tray_white"], col, broot,
                           loc=(b_x + bdx, ty + bdy, tz + 0.018 + bh + 0.011), segs=14)
        else:
            # Bays 2 & 4 middle tier: neat standard grouped apparatus kit box + stacked lab manuals!
            kz = shelf_zs[1] + 0.009
            _add_wn_box(f"Cab_KitBox_{ci}", (0.25, 0.32, 0.135), M["cab_tray_white"], col, broot,
                        loc=(b_x, cy - 0.16, kz + 0.068), rot=(0, 0, math.radians(1.6)), bevel_w=0.004)
            _add_wn_box(f"Cab_KitHandle_{ci}", (0.014, 0.095, 0.018), M["cab_plinth"], col, broot,
                        loc=(b_x + 0.128, cy - 0.16, kz + 0.095), bevel_w=0.002)
            # Crisp Chinese kit box label (lower half of lab_manual_cover.png -> v = 0.02..0.48)
            _add_uv_rect_sub(
                f"Cab_KitLabel_{ci}", 0.155, 0.078, M["cab_manual"], col, broot,
                loc=(b_x + 0.127, cy - 0.16, kz + 0.056), rot=(math.pi * 0.5, 0, math.pi * 0.5),
                uv_box=(0.04, 0.04, 0.96, 0.46)
            )
            # 3 neat stacked 《化学实验活动手册》 manuals on right side!
            for mi in range(3):
                _add_wn_box(f"Cab_Manual_{ci}_{mi}", (0.22, 0.17, 0.016), M["cab_carcass"], col, broot,
                            loc=(b_x + 0.01, cy + 0.19, kz + 0.008 + mi * 0.0165),
                            rot=(0, 0, math.radians(-1.5 + mi * 1.2)), bevel_w=0.001)
            # Top manual cover decal (upper half of lab_manual_cover.png -> v = 0.52..0.98)
            _add_uv_rect_sub(
                f"Cab_ManualCover_{ci}", 0.165, 0.215, M["cab_manual"], col, broot,
                loc=(b_x + 0.01, cy + 0.19, kz + 0.0505), rot=(0, 0, math.radians(90.0)),
                uv_box=(0.02, 0.52, 0.98, 0.98)
            )

        # Upper display tier (Z=1.565): sparse & clean (1 blue bin on bays 1 & 3, empty clean beaker tray on bay 2!)
        if ci in (1, 3):
            _build_detailed_blue_bin(
                f"Cab_Bin_{ci}_T2", (0.270, 0.275, 0.132), M["cab_bin_blue"], M["cab_bin_label"], col, broot,
                loc=(b_x, cy + (0.14 if ci == 1 else -0.14), shelf_zs[2] + 0.009),
                yaw_deg=(-1.8), label_idx=(ci + 4) % 6
            )
        elif ci == 2:
            tz2 = shelf_zs[2] + 0.009
            _add_wn_box("Cab_TopTray_2", (0.23, 0.30, 0.016), M["cab_tray_white"], col, broot,
                        loc=(b_x, cy, tz2 + 0.008), bevel_w=0.002)
            for bi, bdy in enumerate((-0.075, 0.0, 0.075)):
                s2.add_cyl(f"Cab_TopBeaker_{bi}", 0.030, 0.030, 0.088, M["cab_bottle_glass"], col, broot,
                           loc=(b_x, cy + bdy, tz2 + 0.016 + 0.044), segs=16)

    return cab_root


# =============================================================================
# 3. TARGET 2A: CHINESE MIDDLE-SCHOOL CHEMISTRY TEACHER DEMO DESK (360° COMPLETE!)
# =============================================================================
def build_teacher_demo_desk(M, col, parent):
    """
    Authentic Chinese middle-school chemistry teacher demonstration podium (`Y = +4.79 m`, 360° complete):
      - 2.46m W x 0.80m D x 0.86m H
      - 28mm thick beveled matte charcoal phenolic/epoxy top + rear/left splash curb
      - Integrated left-side small black epoxy demo sink (380x300mm) w/ stainless drain & mini gooseneck faucet
      - Recessed AV / 220V power / multimedia control box + circular cable grommet on right-center
      - Front (-Y): recessed black toe-kick plinth, left under-sink double doors (3mm seams & brushed pulls),
        center dark charcoal louvered modesty panel w/ brushed trim, right 3-drawer bank w/ 3mm gaps & pulls
      - Rear (+Y, 360° complete!): teacher kneehole legroom bay + keyboard shelf + rear side cabinet & drawers!
    """
    p_root = s2._empty("Teacher_Demo_Desk", col, parent=parent, loc=(0.0, 4.79, 0.0))
    W, D, H = 2.46, 0.80, 0.860
    top_t = 0.028
    plinth_h = 0.085
    body_h = H - top_t - plinth_h  # 0.747 m
    body_zc = plinth_h + body_h * 0.5
    body_w = W - 0.06  # 2.40 m
    body_d = D - 0.06  # 0.74 m

    # 1. Seamless Single-Piece Beveled Charcoal Phenolic Tabletop with True Open Cutout for Demo Sink!
    sink_cx, sink_cy = -0.84, 0.02
    sw, sd = 0.38, 0.30
    top_z0, top_z1 = H - top_t, H
    bm_top = bmesh.new()
    # 4 outer corners (x0..x1, y0..y1) & 4 inner sink-cutout corners (ix0..ix1, iy0..iy1)
    ox0, ox1 = -W * 0.5, W * 0.5
    oy0, oy1 = -D * 0.5, D * 0.5
    ix0, ix1 = sink_cx - sw * 0.5, sink_cx + sw * 0.5
    iy0, iy1 = sink_cy - sd * 0.5, sink_cy + sd * 0.5
    # Build 4 seamless welded quads on top & bottom (no internal seam bevels!) + outer & inner walls!
    def _ring_verts(z):
        o = [bm_top.verts.new((ox0, oy0, z)), bm_top.verts.new((ox1, oy0, z)),
             bm_top.verts.new((ox1, oy1, z)), bm_top.verts.new((ox0, oy1, z))]
        i = [bm_top.verts.new((ix0, iy0, z)), bm_top.verts.new((ix1, iy0, z)),
             bm_top.verts.new((ix1, iy1, z)), bm_top.verts.new((ix0, iy1, z))]
        return o, i
    ob, ib = _ring_verts(top_z0)
    ot, it = _ring_verts(top_z1)
    for k in range(4):
        kn = (k + 1) % 4
        # Top seamless face (CCW -> +Z)
        bm_top.faces.new((ot[k], ot[kn], it[kn], it[k]))
        # Bottom face (CW -> -Z)
        bm_top.faces.new((ob[kn], ob[k], ib[k], ib[kn]))
        # Outer rim wall
        bm_top.faces.new((ob[k], ob[kn], ot[kn], ot[k]))
        # Inner sink-cutout wall
        bm_top.faces.new((ib[kn], ib[k], it[k], it[kn]))
    uv_t = bm_top.loops.layers.uv.new("UVMap")
    for f in bm_top.faces:
        for lp in f.loops:
            co = lp.vert.co
            lp[uv_t].uv = ((co.x - ox0) / W, (co.y - oy0) / D)
    me_top = bpy.data.meshes.new("Podium_Top_Seamless")
    bm_top.to_mesh(me_top)
    bm_top.free()
    o_top = bpy.data.objects.new("Podium_Top_Seamless", me_top)
    o_top.data.materials.append(M["podium_top"])
    col.objects.link(o_top)
    o_top.parent = p_root
    bev = o_top.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.0028
    bev.segments = 1
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(30.0)
    wn_t = o_top.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
    wn_t.keep_sharp = True

    # Protective rear & left splash curb cleanly along demo sink corner
    _add_wn_box("Podium_SplashCurb_L", (0.018, D - 0.02, 0.044), M["podium_top"], col, p_root,
                loc=(-W * 0.5 + 0.009, 0.0, H + 0.022), bevel_w=0.0025)

    # 2. Integrated OPEN Recessed Black Epoxy Demo Sink Bowl + 4-Strip Flange Rim + Stainless Drain + Smooth Chrome Gooseneck!
    bowl_d = 0.185
    rim_w = 0.022
    # 4 separate perimeter flange strips leaving the 380x300mm sink opening 100% OPEN!
    _add_wn_box("Podium_SinkRim_F", (sw + 2 * rim_w, rim_w, 0.007), M["sink_epoxy"], col, p_root,
                loc=(sink_cx, sink_cy - sd * 0.5 - rim_w * 0.5, H + 0.003), bevel_w=0.0018)
    _add_wn_box("Podium_SinkRim_B", (sw + 2 * rim_w, rim_w, 0.007), M["sink_epoxy"], col, p_root,
                loc=(sink_cx, sink_cy + sd * 0.5 + rim_w * 0.5, H + 0.003), bevel_w=0.0018)
    _add_wn_box("Podium_SinkRim_L", (rim_w, sd, 0.007), M["sink_epoxy"], col, p_root,
                loc=(sink_cx - sw * 0.5 - rim_w * 0.5, sink_cy, H + 0.003), bevel_w=0.0018)
    _add_wn_box("Podium_SinkRim_R", (rim_w, sd, 0.007), M["sink_epoxy"], col, p_root,
                loc=(sink_cx + sw * 0.5 + rim_w * 0.5, sink_cy, H + 0.003), bevel_w=0.0018)
    # Hollow bowl bottom + 4 inner walls (open top!)
    _add_wn_box("Podium_SinkBot", (sw + 0.01, sd + 0.01, 0.014), M["sink_epoxy"], col, p_root,
                loc=(sink_cx, sink_cy, H - bowl_d), bevel_w=0.0015)
    for sx in (-1, 1):
        _add_wn_box(f"Podium_SinkWallX_{sx}", (0.014, sd + 0.01, bowl_d), M["sink_epoxy"], col, p_root,
                    loc=(sink_cx + sx * (sw * 0.5 + 0.005), sink_cy, H - bowl_d * 0.5), bevel_w=0.001)
    for sy in (-1, 1):
        _add_wn_box(f"Podium_SinkWallY_{sy}", (sw + 0.01, 0.014, bowl_d), M["sink_epoxy"], col, p_root,
                    loc=(sink_cx, sink_cy + sy * (sd * 0.5 + 0.005), H - bowl_d * 0.5), bevel_w=0.001)
    # Stainless sink drain strainer ring & center grid clearly visible inside open bowl!
    s2.add_cyl("Podium_SinkDrainOuter", 0.036, 0.036, 0.005, M["hardware_metal"], col, p_root,
               loc=(sink_cx, sink_cy, H - bowl_d + 0.009), segs=24)
    s2.add_cyl("Podium_SinkDrainDark", 0.022, 0.022, 0.006, M["cab_plinth"], col, p_root,
               loc=(sink_cx, sink_cy, H - bowl_d + 0.0095), segs=20)
    # Smooth Continuous Swept Chrome Gooseneck Demo Faucet (Zero Segmented Beads!)
    f_x, f_y = sink_cx, sink_cy + sd * 0.5 + 0.062
    s2.add_cyl("Podium_FaucetBase", 0.024, 0.026, 0.020, M["chrome"], col, p_root, loc=(f_x, f_y, H + 0.010), segs=24)
    s2.add_cyl("Podium_FaucetCollar", 0.015, 0.018, 0.042, M["chrome"], col, p_root, loc=(f_x, f_y, H + 0.040), segs=24)
    # Build smooth 1-piece swept tubular gooseneck spout via bmesh!
    path_pts = []
    for k in range(5):
        path_pts.append(Vector((f_x, f_y, H + 0.056 + k * 0.028)))
    r_arc = 0.072
    zc_arc = H + 0.168
    for k in range(1, 21):
        ang = math.pi * (k / 20.0)
        py_a = f_y - r_arc * (1.0 - math.cos(ang))
        pz_a = zc_arc + r_arc * math.sin(ang)
        path_pts.append(Vector((f_x, py_a, pz_a)))
    path_pts.append(Vector((f_x, f_y - 2.0 * r_arc, zc_arc - 0.018)))
    bm_g = bmesh.new()
    n_rad = 18
    r_tube = 0.0085
    rings = []
    for idx, p in enumerate(path_pts):
        if idx == 0:
            t_vec = (path_pts[1] - path_pts[0]).normalized()
        elif idx == len(path_pts) - 1:
            t_vec = (path_pts[-1] - path_pts[-2]).normalized()
        else:
            t_vec = (path_pts[idx + 1] - path_pts[idx - 1]).normalized()
        u_vec = Vector((1.0, 0.0, 0.0))
        v_vec = t_vec.cross(u_vec).normalized()
        ring = []
        for ri in range(n_rad):
            th = (2.0 * math.pi * ri) / n_rad
            co = p + (u_vec * math.cos(th) + v_vec * math.sin(th)) * r_tube
            ring.append(bm_g.verts.new(co))
        rings.append(ring)
    for idx in range(len(rings) - 1):
        r0, r1 = rings[idx], rings[idx + 1]
        for ri in range(n_rad):
            rn = (ri + 1) % n_rad
            f = bm_g.faces.new((r0[ri], r0[rn], r1[rn], r1[ri]))
            f.smooth = True
    me_g = bpy.data.meshes.new("Podium_GooseneckSmooth")
    bm_g.to_mesh(me_g)
    bm_g.free()
    o_g = bpy.data.objects.new("Podium_GooseneckSmooth", me_g)
    o_g.data.materials.append(M["chrome"])
    col.objects.link(o_g)
    o_g.parent = p_root
    s2.add_cyl("Podium_FaucetNozzle", 0.010, 0.011, 0.022, M["hardware_metal"], col, p_root,
               loc=(f_x, f_y - 2.0 * r_arc, zc_arc - 0.026), segs=18)
    # Side cold-water control handle + blue index cap
    s2.add_cyl("Podium_ValveStem", 0.007, 0.007, 0.034, M["chrome"], col, p_root,
               loc=(f_x + 0.022, f_y, H + 0.044), rot=(0, math.pi * 0.5, 0), segs=14)
    s2.add_cyl("Podium_ValveKnob", 0.014, 0.011, 0.024, M["faucet_knob"], col, p_root,
               loc=(f_x + 0.042, f_y, H + 0.044), rot=(0, math.pi * 0.5, 0), segs=16)
    s2.add_cyl("Podium_ValveCapBlue", 0.0075, 0.0075, 0.004, M["faucet_blue"], col, p_root,
               loc=(f_x + 0.055, f_y, H + 0.044), rot=(0, math.pi * 0.5, 0), segs=14)

    # 3. Recessed Tabletop AV / 220V Power / Multimedia Control Box (Flush Beveled Frame + Crisp Panel!)
    av_x, av_y = 0.54, 0.06
    _add_wn_box("Podium_AV_Bezel", (0.268, 0.192, 0.014), M["podium_accent"], col, p_root,
                loc=(av_x, av_y, H + 0.005), bevel_w=0.0025)
    # Crisp flush control panel facing +Z (oriented right-side up when viewing from front-left podium angle!)
    _add_uv_rect_sub("Podium_AV_Panel", 0.242, 0.168, M["podium_ctrl"], col, p_root,
                     loc=(av_x, av_y, H + 0.0128), rot=(0, 0, 0.0), uv_box=(0, 0, 1, 1))
    # Brushed dark cable grommet beside AV box
    s2.add_cyl("Podium_GrommetOuter", 0.032, 0.032, 0.008, M["podium_accent"], col, p_root,
               loc=(0.86, 0.16, H + 0.003), segs=20)
    s2.add_cyl("Podium_GrommetHole", 0.022, 0.022, 0.009, M["cab_plinth"], col, p_root,
               loc=(0.86, 0.16, H + 0.0035), segs=16)

    # 4. Recessed Matte-Black Toe-Kick Plinth (Z=0..0.085m)
    # Two side plinth blocks (leaving central teacher kneehole open on +Y rear!)
    _add_wn_box("Podium_Plinth_L", (0.76, body_d - 0.09, plinth_h), M["cab_plinth"], col, p_root,
                loc=(-0.78, 0.0, plinth_h * 0.5), bevel_w=0.002)
    _add_wn_box("Podium_Plinth_R", (0.76, body_d - 0.09, plinth_h), M["cab_plinth"], col, p_root,
                loc=( 0.78, 0.0, plinth_h * 0.5), bevel_w=0.002)
    _add_wn_box("Podium_Plinth_FrontBar", (0.86, 0.18, plinth_h), M["cab_plinth"], col, p_root,
                loc=(0.0, -body_d * 0.5 + 0.13, plinth_h * 0.5), bevel_w=0.002)

    # 5. Structured Multi-Zone Cabinet Carcass (Hollow Left Under-Sink Bay + Right Drawer Pedestal + Center Modesty!)
    # Left under-sink pedestal (X = -1.20..-0.44): HOLLOW OPEN TOP so the recessed black epoxy sink bowl & stainless drain are 100% visible!
    ped_l_w = 0.76
    ped_l_cx = -0.82
    wall_th = 0.022
    # Lower shelf deck strictly BELOW the sink bowl bottom (Z = 0.085..0.640 < H - bowl_d = 0.675!)
    _add_wn_box("Podium_Ped_L_Bot", (ped_l_w, body_d, 0.024), M["podium_body"], col, p_root,
                loc=(ped_l_cx, 0.0, plinth_h + 0.012), bevel_w=0.002)
    _add_wn_box("Podium_Ped_L_SideOut", (wall_th, body_d, body_h), M["podium_body"], col, p_root,
                loc=(ped_l_cx - ped_l_w * 0.5 + wall_th * 0.5, 0.0, body_zc), bevel_w=0.002)
    _add_wn_box("Podium_Ped_L_SideIn", (wall_th, body_d, body_h), M["podium_body"], col, p_root,
                loc=(ped_l_cx + ped_l_w * 0.5 - wall_th * 0.5, 0.0, body_zc), bevel_w=0.002)
    _add_wn_box("Podium_Ped_L_FrontWall", (ped_l_w - 2 * wall_th, wall_th, body_h), M["podium_body"], col, p_root,
                loc=(ped_l_cx, -body_d * 0.5 + wall_th * 0.5, body_zc), bevel_w=0.0015)
    _add_wn_box("Podium_Ped_L_RearWall", (ped_l_w - 2 * wall_th, wall_th, body_h), M["podium_body"], col, p_root,
                loc=(ped_l_cx,  body_d * 0.5 - wall_th * 0.5, body_zc), bevel_w=0.0015)
    # Right storage/drawer pedestal (X = +0.44..+1.20)
    _add_wn_box("Podium_Ped_R", (0.76, body_d, body_h), M["podium_body"], col, p_root,
                loc=( 0.82, 0.0, body_zc), bevel_w=0.0025)
    # Center front modesty wall (X = -0.44..+0.44, Y = -0.37..-0.24 -> leaves deep 0.56m rear teacher kneehole!)
    _add_wn_box("Podium_CenterModesty", (0.88, 0.11, body_h), M["podium_accent"], col, p_root,
                loc=(0.0, -body_d * 0.5 + 0.075, body_zc), bevel_w=0.0025)
    # Recessed horizontal ventilation louver slots & brushed aluminum accent strips on center modesty panel (-Y face!)
    for lz in (0.28, 0.36, 0.44, 0.52, 0.60, 0.68):
        _add_wn_box(f"Podium_Louver_{lz:.2f}", (0.68, 0.012, 0.014), M["cab_alum"], col, p_root,
                    loc=(0.0, -body_d * 0.5 + 0.018, lz), bevel_w=0.0012)
    # Top teacher pull-out keyboard/document tray inside rear kneehole!
    _add_wn_box("Podium_RearTray", (0.84, 0.36, 0.024), M["podium_accent"], col, p_root,
                loc=(0.0, 0.12, H - top_t - 0.068), bevel_w=0.002)

    # 6. Front (-Y Student-Facing) Partitioned Doors, 3-Tier Drawers, 3mm Shadow Seams & Brushed Pulls!
    fy_face = -body_d * 0.5 - 0.010
    # Dark vertical architectural pilasters framing left/center/right bays
    for px in (-1.19, -0.45, 0.45, 1.19):
        _add_wn_box(f"Podium_Pilaster_{px:.2f}", (0.032, 0.026, body_h), M["podium_accent"], col, p_root,
                    loc=(px, fy_face + 0.004, body_zc), bevel_w=0.002)
    # Left front under-sink double doors (3mm center gap!)
    _add_wn_box("Podium_FrontSeam_L", (0.70, 0.010, body_h - 0.02), M["cab_plinth"], col, p_root,
                loc=(-0.82, fy_face + 0.008, body_zc), bevel_w=0.0)
    dw_l = 0.344
    for sd_x in (-1, 1):
        dx = -0.82 + sd_x * (dw_l * 0.5 + 0.002)
        _add_wn_box(f"Podium_FrontDoorL_{sd_x}", (dw_l, 0.018, body_h - 0.020), M["podium_body"], col, p_root,
                    loc=(dx, fy_face, body_zc), bevel_w=0.0022)
        # Brushed stainless vertical pull bar
        px_h = -0.82 + sd_x * 0.044
        _add_wn_box(f"Podium_PullDoorL_{sd_x}", (0.010, 0.010, 0.135), M["hardware_metal"], col, p_root,
                    loc=(px_h, fy_face - 0.024, body_zc + 0.14), bevel_w=0.0018)
        for sz in (-0.052, 0.052):
            _add_wn_box(f"Podium_PullPostL_{sd_x}_{sz:.2f}", (0.008, 0.018, 0.008), M["hardware_metal"], col, p_root,
                        loc=(px_h, fy_face - 0.014, body_zc + 0.14 + sz), bevel_w=0.001)

    # Right front 3-tier drawer bank (3 beveled drawer fronts w/ 3mm horizontal shadow reveals & horizontal pulls!)
    _add_wn_box("Podium_FrontSeam_R", (0.70, 0.010, body_h - 0.02), M["cab_plinth"], col, p_root,
                loc=(0.82, fy_face + 0.008, body_zc), bevel_w=0.0)
    dr_heights = (0.165, 0.220, 0.330)  # Top shallow + middle + deep bottom file/apparatus drawer!
    z_cur = H - top_t - 0.012
    for di, dh in enumerate(dr_heights):
        dz = z_cur - dh * 0.5
        _add_wn_box(f"Podium_FrontDrawer_{di}", (0.692, 0.018, dh - 0.004), M["podium_body"], col, p_root,
                    loc=(0.82, fy_face, dz), bevel_w=0.0022)
        # Centered horizontal brushed stainless bar pull
        _add_wn_box(f"Podium_PullDrw_{di}", (0.145, 0.010, 0.010), M["hardware_metal"], col, p_root,
                    loc=(0.82, fy_face - 0.024, dz + 0.015), bevel_w=0.0018)
        for sx in (-0.056, 0.056):
            _add_wn_box(f"Podium_PullDrwPost_{di}_{sx:.2f}", (0.008, 0.018, 0.008), M["hardware_metal"], col, p_root,
                        loc=(0.82 + sx, fy_face - 0.014, dz + 0.015), bevel_w=0.001)
        z_cur -= dh

    # 7. Rear (+Y Teacher-Facing) 360° Complete Doors & Drawers (visible when walking behind podium!)
    ry_face = body_d * 0.5 + 0.010
    _add_wn_box("Podium_RearDoor_L", (0.68, 0.018, body_h - 0.024), M["podium_body"], col, p_root,
                loc=(-0.82, ry_face, body_zc), bevel_w=0.002)
    _add_wn_box("Podium_RearPull_L", (0.010, 0.010, 0.13), M["hardware_metal"], col, p_root,
                loc=(-0.54, ry_face + 0.022, body_zc + 0.14), bevel_w=0.0018)
    z_cur = H - top_t - 0.012
    for di, dh in enumerate(dr_heights):
        dz = z_cur - dh * 0.5
        _add_wn_box(f"Podium_RearDrawer_{di}", (0.68, 0.018, dh - 0.004), M["podium_body"], col, p_root,
                    loc=(0.82, ry_face, dz), bevel_w=0.002)
        _add_wn_box(f"Podium_RearPullDrw_{di}", (0.140, 0.010, 0.010), M["hardware_metal"], col, p_root,
                    loc=(0.82, ry_face + 0.022, dz + 0.012), bevel_w=0.0018)
        z_cur -= dh

    return p_root


# =============================================================================
# 4. TARGET 2B: DUAL-TRACK SLIDING GREEN BLACKBOARD + SEEWO 86" INTERACTIVE WHITEBOARD
# =============================================================================
def build_front_teaching_wall(M, col, parent, y_front):
    """
    Modern Chinese smart classroom front teaching wall (`Y = +6.60 m`, centered at `X = 0`):
      - 4.44m W x 1.38m H extruded beveled silver-anodized aluminum perimeter frame (`118 mm` deep)
      - Real upper & lower dual-channel aluminum sliding rails w/ recessed dark roller tracks
      - Staggered left & right matte dark-green sliding chalkboards on FRONT track (`blackboard_green_hd.png`)
      - Full-width beveled extruded aluminum chalk tray w/ rubber end caps, felt eraser & neat chalk sticks
      - Recessed 86-inch Seewo-style interactive flat panel (`1.96m x 1.14m x 68mm`) on rear plane:
        wall-mount steel brackets, ultra-slim dark brushed bezel, speaker grille chin, front pen tray +
        2 styluses, crisp `seewo_lesson_screen.png`, and real anti-glare glass reflection overlay!
    """
    tw_root = s2._empty("Front_Teaching_Wall", col, parent=parent, loc=(0.0, y_front, 0.0))
    W_bb, H_bb = 4.44, 1.38
    zc = 1.74  # Z = 1.05..2.43 m (exact ergonomic Chinese classroom height!)
    frame_d = 0.118

    # 1. Outer Extruded Silver-Anodized Aluminum Frame & Upper/Lower Dual Sliding Tracks!
    # Rear aluminum mounting backboard (inside frame behind panels)
    _add_wn_box("BB_RearBackplate", (W_bb - 0.04, 0.014, H_bb - 0.04), M["podium_accent"], col, tw_root,
                loc=(0.0, -0.008, zc), bevel_w=0.0)
    # Top & Bottom extruded dual-track aluminum rails (projecting 118 mm from wall!)
    for sz, rname in ((zc + H_bb * 0.5 - 0.024, "TopRail"), (zc - H_bb * 0.5 + 0.024, "BotRail")):
        _add_wn_box(f"BB_{rname}_Main", (W_bb, frame_d, 0.048), M["bb_frame"], col, tw_root,
                    loc=(0.0, -frame_d * 0.5, sz), bevel_w=0.003)
        # Two distinct parallel dark recessed track grooves (front sliding track & rear track!)
        for ty in (-0.036, -0.092):
            _add_wn_box(f"BB_{rname}_Groove_{ty:.3f}", (W_bb - 0.09, 0.014, 0.012), M["cab_track_dark"], col, tw_root,
                        loc=(0.0, ty, sz + (-0.022 if "Top" in rname else 0.022)), bevel_w=0.0)
    # Left & Right vertical aluminum perimeter jambs + dark corner caps
    for sx in (-1, 1):
        _add_wn_box(f"BB_SideJamb_{sx}", (0.048, frame_d, H_bb - 0.096), M["bb_frame"], col, tw_root,
                    loc=(sx * (W_bb * 0.5 - 0.024), -frame_d * 0.5, zc), bevel_w=0.003)
        for sz in (-1, 1):
            _add_wn_box(f"BB_CornerCap_{sx}_{sz}", (0.052, frame_d + 0.004, 0.052), M["cab_cap_black"], col, tw_root,
                        loc=(sx * (W_bb * 0.5 - 0.024), -frame_d * 0.5, zc + sz * (H_bb * 0.5 - 0.024)), bevel_w=0.004)

    # 2. Full-Width Beveled Aluminum Chalk Tray + Rubber End Caps + Felt Eraser + Neat Chalk Sticks!
    tray_z = zc - H_bb * 0.5 - 0.008
    _add_wn_box("BB_ChalkTray_Deck", (W_bb - 0.02, 0.082, 0.014), M["bb_frame"], col, tw_root,
                loc=(0.0, -frame_d - 0.036, tray_z), bevel_w=0.002)
    _add_wn_box("BB_ChalkTray_Lip", (W_bb - 0.02, 0.012, 0.032), M["bb_frame"], col, tw_root,
                loc=(0.0, -frame_d - 0.072, tray_z + 0.010), bevel_w=0.0025)
    for sx in (-1, 1):
        _add_wn_box(f"BB_ChalkTray_Cap_{sx}", (0.016, 0.086, 0.034), M["cab_cap_black"], col, tw_root,
                    loc=(sx * (W_bb * 0.5 - 0.008), -frame_d - 0.036, tray_z + 0.010), bevel_w=0.0025)
    # 1 realistic wooden-back felt blackboard eraser + 4 neat chalk sticks on left side of chalk tray!
    _add_wn_box("BB_Eraser_Wood", (0.132, 0.044, 0.020), M["eraser_wood"], col, tw_root,
                loc=(-1.38, -frame_d - 0.036, tray_z + 0.028), rot=(0, 0, math.radians(4.0)), bevel_w=0.003)
    _add_wn_box("BB_Eraser_Felt", (0.130, 0.042, 0.014), M["podium_accent"], col, tw_root,
                loc=(-1.38, -frame_d - 0.036, tray_z + 0.014), rot=(0, 0, math.radians(4.0)), bevel_w=0.001)
    for ci, (cx_c, cy_c, yaw_c) in enumerate((
        (-1.16, -0.030, 2.0), (-1.06, -0.042, -5.0), (-0.97, -0.028, 3.0), (1.32, -0.036, -2.0)
    )):
        s2.add_cyl(f"BB_Chalk_{ci}", 0.0045, 0.0045, 0.078, M["chalk_white"], col, tw_root,
                   loc=(cx_c, -frame_d + cy_c, tray_z + 0.012),
                   rot=(0, math.pi * 0.5, math.radians(yaw_c)), segs=10)

    # 3. Left & Right Staggered Sliding Matte Green Chalkboard Panels (Front Track: Y = -0.092, stepped clearly forward!)
    panel_w = 1.15
    panel_h = H_bb - 0.104  # 1.276 m
    for side_s, px_c in (("L", -1.585), ("R", 1.585)):
        py_panel = -0.092  # Front sliding lane -> stands ~22 mm proud of Seewo bezel!
        # Slim aluminum sliding panel frame + recessed dark finger pull pocket
        _add_wn_box(f"BB_SlidePanelBody_{side_s}", (panel_w, 0.024, panel_h), M["bb_frame"], col, tw_root,
                    loc=(px_c, py_panel, zc), bevel_w=0.002)
        # Matte green porcelain-steel chalkboard writing face (faces -Y toward students!)
        u_sub = (0.0, 0.0, 0.5, 1.0) if side_s == "L" else (0.5, 0.0, 1.0, 1.0)
        _add_uv_rect_sub(
            f"BB_GreenFace_{side_s}", panel_w - 0.034, panel_h - 0.034, M["bb_green"], col, tw_root,
            loc=(px_c, py_panel - 0.013, zc), rot=(math.pi * 0.5, 0, 0), uv_box=u_sub
        )
        # Recessed vertical aluminum sliding handle slot on inner edge!
        hx = px_c + (panel_w * 0.5 - 0.042 if side_s == "L" else -panel_w * 0.5 + 0.042)
        _add_wn_box(f"BB_SlideHandle_{side_s}", (0.018, 0.008, 0.155), M["cab_track_dark"], col, tw_root,
                    loc=(hx, py_panel - 0.014, zc - 0.06), bevel_w=0.0015)

    # 4. Centered 86-Inch Seewo-Style Interactive Flat Panel (Recessed on rear plane Y = -0.016..-0.084!)
    sw_w, sw_h, sw_d = 1.98, 1.15, 0.068
    sw_y_back = -0.018
    sw_y_front = sw_y_back - sw_d  # -0.086 (sits naturally recessed inside dual-track bay!)
    # Rear steel wall-mount brackets (visible from side oblique angles!)
    for bx in (-0.52, 0.52):
        _add_wn_box(f"Seewo_WallBracket_{bx:.2f}", (0.055, 0.022, 0.72), M["podium_accent"], col, tw_root,
                    loc=(bx, -0.012, zc), bevel_w=0.0015)
    # Main dark anodized chassis housing (real 68 mm depth w/ beveled rear edges!)
    _add_wn_box("Seewo_Chassis", (sw_w, sw_d, sw_h), M["seewo_bezel"], col, tw_root,
                loc=(0.0, sw_y_back - sw_d * 0.5, zc), bevel_w=0.004)
    # Ultra-slim raised front bezel perimeter (18mm top/sides, 38mm bottom speaker chin!)
    b_top, b_side, b_bot = 0.020, 0.020, 0.042
    _add_wn_box("Seewo_BezelTop", (sw_w, 0.010, b_top), M["seewo_bezel"], col, tw_root,
                loc=(0.0, sw_y_front - 0.004, zc + sw_h * 0.5 - b_top * 0.5), bevel_w=0.002)
    _add_wn_box("Seewo_BezelBot", (sw_w, 0.012, b_bot), M["seewo_bezel"], col, tw_root,
                loc=(0.0, sw_y_front - 0.005, zc - sw_h * 0.5 + b_bot * 0.5), bevel_w=0.002)
    for sx in (-1, 1):
        _add_wn_box(f"Seewo_BezelSide_{sx}", (b_side, 0.010, sw_h - b_top - b_bot), M["seewo_bezel"], col, tw_root,
                    loc=(sx * (sw_w * 0.5 - b_side * 0.5), sw_y_front - 0.004, zc + (b_bot - b_top) * 0.5), bevel_w=0.002)
    # Lower speaker grille bar + subtle green power status LED + magnetic pen tray w/ 2 styluses!
    chin_z = zc - sw_h * 0.5 + b_bot * 0.5
    for spx in (-0.64, 0.64):
        _add_wn_box(f"Seewo_Speaker_{spx:.2f}", (0.28, 0.004, 0.014), M["cab_track_dark"], col, tw_root,
                    loc=(spx, sw_y_front - 0.011, chin_z), bevel_w=0.0005)
    _add_wn_box("Seewo_PowerLED", (0.010, 0.004, 0.004), M["vent_led"], col, tw_root,
                loc=(0.86, sw_y_front - 0.012, chin_z), bevel_w=0.0)
    # Magnetic pen tray + 2 touch styluses along bottom chin
    _add_wn_box("Seewo_PenTray", (0.56, 0.026, 0.010), M["seewo_bezel"], col, tw_root,
                loc=(0.0, sw_y_front - 0.020, chin_z - 0.014), bevel_w=0.002)
    for stx in (-0.11, 0.10):
        s2.add_cyl(f"Seewo_Stylus_{stx:.2f}", 0.0045, 0.0045, 0.135, M["cab_alum"], col, tw_root,
                   loc=(stx, sw_y_front - 0.022, chin_z - 0.005), rot=(0, math.pi * 0.5, 0), segs=10)

    # Crisp Restrained Chemistry Lesson LCD Screen (16:9 inside bezel!)
    lcd_w = sw_w - 2 * b_side
    lcd_h = sw_h - b_top - b_bot
    lcd_z = zc + (b_bot - b_top) * 0.5
    _add_uv_rect_sub("Seewo_LCD_Display", lcd_w, lcd_h, M["seewo_screen"], col, tw_root,
                     loc=(0.0, sw_y_front - 0.0015, lcd_z), rot=(math.pi * 0.5, 0, 0), uv_box=(0, 0, 1, 1))
    # Front Anti-Glare Tempered Glass Reflection Overlay (3.5 mm in front of LCD -> catches ceiling LED glare!)
    ag = _add_uv_rect_sub("Seewo_AG_GlassOverlay", lcd_w, lcd_h, M["seewo_ag_glass"], col, tw_root,
                          loc=(0.0, sw_y_front - 0.0055, lcd_z), rot=(math.pi * 0.5, 0, 0), uv_box=(0, 0, 1, 1))
    ag.visible_shadow = False

    return tw_root


# =============================================================================
# 5. TARGET 3: 360° CLASSROOM ARCHITECTURAL DETAILS + PHOTOGRAPHIC CAMPUS VISTA
# =============================================================================
def _build_detailed_door(name, M, col, parent, loc, rot_z=0.0):
    """Authentic school corridor door: beveled steel frame casing, flush leaf w/ 3mm seam, 8mm undercut, vision glass, stainless lever handle & closer!"""
    dr = s2._empty(name, col, parent=parent, loc=loc, rot=(0, 0, rot_z))
    dw, dh = 1.00, 2.14
    fw = 0.065
    # Outer beveled door casing jambs & header (projects 38mm from wall)
    _add_wn_box(f"{name}_FrameTop", (dw + 2 * fw, 0.082, fw), M["room_win_frame"], col, dr,
                loc=(0, 0.02, dh + fw * 0.5), bevel_w=0.003)
    for sx in (-1, 1):
        _add_wn_box(f"{name}_FrameJamb_{sx}", (fw, 0.082, dh), M["room_win_frame"], col, dr,
                    loc=(sx * (dw * 0.5 + fw * 0.5), 0.02, dh * 0.5), bevel_w=0.003)
    # Dark interior reveal gap & 8mm bottom threshold shadow
    _add_wn_box(f"{name}_RevealBack", (dw, 0.012, dh), M["cab_plinth"], col, dr, loc=(0, 0.004, dh * 0.5), bevel_w=0.0)
    # Solid flush door leaf (leaves crisp 3mm side/top gaps and 8mm bottom undercut gap!)
    _add_wn_box(f"{name}_Leaf", (dw - 0.008, 0.044, dh - 0.012), M["door_leaf"], col, dr,
                loc=(0, 0.028, 0.008 + (dh - 0.012) * 0.5), bevel_w=0.0025)
    # Vertical classroom corridor vision-glass window bead & frosted pane
    vx, vz = 0.22, 1.48
    _add_wn_box(f"{name}_VisionFrame", (0.20, 0.052, 0.66), M["room_win_frame"], col, dr, loc=(vx, 0.028, vz), bevel_w=0.002)
    vg = _add_uv_rect_sub(f"{name}_VisionGlass", 0.16, 0.62, M["cab_glass_pane"], col, dr,
                          loc=(vx, 0.055, vz), rot=(-math.pi * 0.5, 0, 0))
    vg.visible_shadow = False
    # Brushed stainless steel escutcheon plate & tubular lever handle (Z = 1.02 m)
    hx = -dw * 0.5 + 0.095
    _add_wn_box(f"{name}_Escutcheon", (0.044, 0.008, 0.175), M["hardware_metal"], col, dr, loc=(hx, 0.054, 1.02), bevel_w=0.002)
    s2.add_cyl(f"{name}_HandleNeck", 0.011, 0.011, 0.046, M["hardware_metal"], col, dr,
               loc=(hx, 0.075, 1.05), rot=(math.pi * 0.5, 0, 0), segs=12)
    s2.add_cyl(f"{name}_HandleLever", 0.010, 0.010, 0.125, M["hardware_metal"], col, dr,
               loc=(hx + 0.056, 0.095, 1.05), rot=(0, math.pi * 0.5, 0), segs=12)
    # Overhead silver hydraulic door closer bar
    _add_wn_box(f"{name}_CloserBody", (0.21, 0.042, 0.044), M["cab_alum"], col, dr, loc=(0.24, 0.068, dh - 0.07), bevel_w=0.003)
    return dr


def build_stage04c_classroom_shell(M, col):
    """Complete refined 10.20m x 12.00m x 3.28m modern Chinese middle-school chemistry laboratory."""
    rroot = s2._empty("Classroom_Shell_Stage04C", col, loc=(0, 0, 0))
    x0, x1 = s4a.ROOM_CFG["x_min"], s4a.ROOM_CFG["x_max"]  # -5.10 .. +5.10
    y0, y1 = s4a.ROOM_CFG["y_min"], s4a.ROOM_CFG["y_max"]  # -5.40 .. +6.60
    W_room = x1 - x0   # 10.20 m
    D_room = y1 - y0   # 12.00 m
    H_room = s4a.ROOM_CFG["h"]  # 3.28 m
    yc = (y0 + y1) * 0.5        # +0.60 m

    # 1. 600x600 mm Warm Sandy-Beige Ceramic Tile Floor
    s4a._add_uv_plane("Room_Floor", W_room, D_room, M["room_floor"], col, rroot,
                      loc=(0, yc, 0.0), uv_repeat=(W_room / 1.20, D_room / 1.20))

    # 2. Recessed 3D 600x600 mm T-Bar Ceiling Grid + Beveled Aluminum-Frame Recessed LED Troffers + HVAC Diffusers!
    # Main acoustic ceiling slab sits 12 mm recessed above T-bar bottom flange (Z = 3.292 m)!
    s4a._add_uv_plane("Room_Ceiling", W_room, D_room, M["room_ceiling"], col, rroot,
                      loc=(0, yc, H_room + 0.012), rot=(math.pi, 0, 0), uv_repeat=(1, 1))
    # Inverted-T aluminum ceiling grid bars (bottom flange + vertical recessed web!)
    for gx in [x0 + 0.60 * i for i in range(1, 17)]:
        s2.add_box(f"CeilGridX_Flange_{gx:.2f}", (0.024, D_room, 0.005), M["room_ceil_grid"], col, rroot,
                   loc=(gx, yc, H_room - 0.002), bevel_w=0.0)
        s2.add_box(f"CeilGridX_Web_{gx:.2f}", (0.008, D_room, 0.014), M["room_ceil_grid"], col, rroot,
                   loc=(gx, yc, H_room + 0.006), bevel_w=0.0)
    for gy in [y0 + 0.60 * j for j in range(1, 20)]:
        s2.add_box(f"CeilGridY_Flange_{gy:.2f}", (W_room, 0.024, 0.005), M["room_ceil_grid"], col, rroot,
                   loc=(0, gy, H_room - 0.002), bevel_w=0.0)
        s2.add_box(f"CeilGridY_Web_{gy:.2f}", (W_room, 0.008, 0.014), M["room_ceil_grid"], col, rroot,
                   loc=(0, gy, H_room + 0.006), bevel_w=0.0)
    # Perimeter ceiling wall angle molding (clean 3D wall-to-ceiling shadow line!)
    _add_wn_box("CeilAngle_Front", (W_room, 0.026, 0.020), M["room_ceil_grid"], col, rroot, loc=(0, y1 - 0.013, H_room - 0.004), bevel_w=0.002)
    _add_wn_box("CeilAngle_Rear",  (W_room, 0.026, 0.020), M["room_ceil_grid"], col, rroot, loc=(0, y0 + 0.013, H_room - 0.004), bevel_w=0.002)
    _add_wn_box("CeilAngle_Right", (0.026, D_room, 0.020), M["room_ceil_grid"], col, rroot, loc=(x1 - 0.013, yc, H_room - 0.004), bevel_w=0.002)
    _add_wn_box("CeilAngle_Left",  (0.026, D_room, 0.020), M["room_ceil_grid"], col, rroot, loc=(x0 + 0.013, yc, H_room - 0.004), bevel_w=0.002)

    # 18 Recessed Beveled Anodized-Aluminum LED Panel Troffers (real stepped frame + recessed acrylic diffuser!)
    for lx in (-2.70, 0.00, 2.70):
        for ly in (-3.60, -1.80, 0.00, 1.80, 3.60, 5.10):
            # 4 beveled frame rails surrounding recessed diffuser
            for sy in (-1, 1):
                _add_wn_box(f"LED_RailY_{lx:.1f}_{ly:.1f}_{sy}", (0.60, 0.024, 0.016), M["room_led_frame"], col, rroot,
                            loc=(lx, ly + sy * 0.588, H_room - 0.006), bevel_w=0.002)
            for sx in (-1, 1):
                _add_wn_box(f"LED_RailX_{lx:.1f}_{ly:.1f}_{sx}", (0.024, 1.152, 0.016), M["room_led_frame"], col, rroot,
                            loc=(lx + sx * 0.288, ly, H_room - 0.006), bevel_w=0.002)
            s4a._add_uv_plane(f"LED_Panel_{lx:.1f}_{ly:.1f}", 0.556, 1.156, M["room_led"], col, rroot,
                              loc=(lx, ly, H_room + 0.001), rot=(math.pi, 0, 0))

    # 4 Neat Ceiling Louvered Aluminum HVAC Diffusers + Subtle Chrome Fire Sprinkler Rosettes!
    for hx, hy in ((-0.90, -2.70), (0.90, 0.90), (-0.90, 4.20), (3.30, 2.70)):
        _add_wn_box(f"HVAC_Outer_{hx:.1f}_{hy:.1f}", (0.56, 0.56, 0.016), M["room_led_frame"], col, rroot,
                    loc=(hx, hy, H_room - 0.006), bevel_w=0.002)
        for li in range(3):
            sz_l = 0.44 - li * 0.12
            _add_wn_box(f"HVAC_Louver_{hx:.1f}_{hy:.1f}_{li}", (sz_l, sz_l, 0.010), M["cab_track_dark"], col, rroot,
                        loc=(hx, hy, H_room - 0.010), bevel_w=0.001)
    for sx_p, sy_p in ((-2.10, -0.90), (2.10, -0.90), (-2.10, 2.70), (2.10, 2.70)):
        s2.add_cyl(f"Sprinkler_{sx_p:.1f}_{sy_p:.1f}", 0.028, 0.028, 0.010, M["hardware_metal"], col, rroot,
                   loc=(sx_p, sy_p, H_room - 0.008), segs=12)

    # 3. Perimeter Architectural Walls + Continuous Beveled Baseboards + Wainscot Molding + Switches/Outlets
    s4a._add_uv_plane("Wall_Front", W_room, H_room + 0.02, M["room_wall"], col, rroot,
                      loc=(0, y1, (H_room + 0.02) * 0.5), rot=(math.pi * 0.5, 0, 0))
    s4a._add_uv_plane("Wall_Rear", W_room, H_room + 0.02, M["room_wall"], col, rroot,
                      loc=(0, y0, (H_room + 0.02) * 0.5), rot=(-math.pi * 0.5, 0, 0))
    s4a._add_uv_plane("Wall_Right", D_room, H_room + 0.02, M["room_wall"], col, rroot,
                      loc=(x1, yc, (H_room + 0.02) * 0.5), rot=(math.pi * 0.5, 0, -math.pi * 0.5))

    # Continuous beveled dark ceramic baseboards around all walls & piers!
    _add_wn_box("Baseboard_Front", (W_room, 0.018, 0.112), M["room_baseboard"], col, rroot, loc=(0, y1 - 0.009, 0.056), bevel_w=0.003)
    _add_wn_box("Baseboard_Rear",  (W_room, 0.018, 0.112), M["room_baseboard"], col, rroot, loc=(0, y0 + 0.009, 0.056), bevel_w=0.003)
    _add_wn_box("Baseboard_Right", (0.018, D_room, 0.112), M["room_baseboard"], col, rroot, loc=(x1 - 0.009, yc, 0.056), bevel_w=0.003)
    _add_wn_box("Baseboard_Left",  (0.018, D_room, 0.112), M["room_baseboard"], col, rroot, loc=(x0 + 0.009, yc, 0.056), bevel_w=0.003)
    _add_wn_box("Wainscot_Right",  (0.018, D_room, 0.036), M["room_wall_wainscot"], col, rroot, loc=(x1 - 0.009, yc, 1.24), bevel_w=0.003)
    _add_wn_box("Wainscot_Front",  (W_room, 0.018, 0.036), M["room_wall_wainscot"], col, rroot, loc=(0, y1 - 0.009, 1.24), bevel_w=0.003)

    # Restrained wall light-switch panels & dado 220V power outlets
    for sw_name, sw_loc, sw_rot in (
        ("Switch_RearDoor",  (2.94, y0 + 0.012, 1.32), (0, 0, 0)),
        ("Switch_FrontDoor", (x1 - 0.012, 4.96, 1.32), (0, 0, math.pi * 0.5)),
        ("Outlet_Right_1",   (x1 - 0.012, -1.80, 0.36), (0, 0, math.pi * 0.5)),
        ("Outlet_Right_2",   (x1 - 0.012,  2.20, 0.36), (0, 0, math.pi * 0.5)),
        ("Outlet_Front_L",   (-2.85, y1 - 0.012, 0.36), (0, 0, 0)),
    ):
        _add_wn_box(sw_name, (0.088, 0.012, 0.088), M["wall_switch"], col, rroot, loc=sw_loc, rot=sw_rot, bevel_w=0.002)

    # 4. Left Window Wall (X = -5.10) with Deep Masonry Jambs, Detailed Black Aluminum Frames, Beveled Overhanging Sills,
    #    Top Curtain Track Valance Boxes & 3D Multi-Frequency Pleated Cream Curtains!
    wall_t = 0.22  # Deep architectural exterior wall thickness (creates Ref 3 deep dark window reveals!)
    _add_wn_box("Wall_Left_Dado",   (wall_t, D_room, 0.90), M["room_wall"], col, rroot,
                loc=(x0 - wall_t * 0.5, yc, 0.45), bevel_w=0.002)
    _add_wn_box("Wall_Left_Lintel", (wall_t, D_room, 0.36), M["room_wall"], col, rroot,
                loc=(x0 - wall_t * 0.5, yc, 3.12), bevel_w=0.002)
    for py0, py1 in ((-5.40, -4.60), (-0.05, 0.56), (5.50, 6.60)):
        pw = py1 - py0
        pyc = (py0 + py1) * 0.5
        _add_wn_box(f"Wall_Left_Pier_{py0:.1f}", (0.36, pw, H_room + 0.02), M["room_wall"], col, rroot,
                    loc=(x0 + 0.02, pyc, (H_room + 0.02) * 0.5), bevel_w=0.003)
        # Wrap baseboard cleanly around projecting structural pillar!
        _add_wn_box(f"Baseboard_Pier_{py0:.1f}", (0.38, pw + 0.02, 0.112), M["room_baseboard"], col, rroot,
                    loc=(x0 + 0.02, pyc, 0.056), bevel_w=0.0025)

    # Framed HD 《中学化学实验室安全操作规程》 Poster on Central Pillar (Ref 4 exact!)
    poster_x = x0 + 0.205
    _add_wn_box("Poster_FrameBack", (0.016, 0.556, 0.756), M["cab_alum"], col, rroot,
                loc=(poster_x + 0.004, 0.255, 1.72), bevel_w=0.0025)
    _add_uv_rect_sub("LeftPillar_SafetyPoster", 0.520, 0.720, M["room_poster"], col, rroot,
                     loc=(poster_x + 0.013, 0.255, 1.72), rot=(math.pi * 0.5, 0, math.pi * 0.5), uv_box=(0, 0, 1, 1))
    pg = _add_uv_rect_sub("LeftPillar_PosterGlass", 0.522, 0.722, M["cab_glass_pane"], col, rroot,
                          loc=(poster_x + 0.016, 0.255, 1.72), rot=(math.pi * 0.5, 0, math.pi * 0.5))
    pg.visible_shadow = False

    # Two Large Black-Framed Daylight Window Bays + Overhanging Sills + Valance Boxes + 3D Pleated Curtains!
    win_spans = [(-4.60, -0.05), (0.56, 5.50)]
    for wi, (wy0, wy1) in enumerate(win_spans):
        ww = wy1 - wy0
        wyc = (wy0 + wy1) * 0.5
        wh = 2.02
        wzc = 1.92
        wx_frame = x0 - 0.11  # Recessed 110 mm inside exterior wall jamb!

        # Clear low-tint window glass pane (no shadow casting so sunlight streams freely!)
        wg = s4a._add_uv_plane(f"Win_Glass_{wi}", ww - 0.08, wh - 0.08, M["win_clear_glass"], col, rroot,
                               loc=(wx_frame - 0.02, wyc, wzc), rot=(math.pi * 0.5, 0, math.pi * 0.5))
        wg.visible_shadow = False

        # Solid Beveled Overhanging Window Sill Board (projects 68 mm into room -> casts crisp dark underside shadow!)
        _add_beveled_window_sill(f"Win_Sill_{wi}", ww + 0.06, 0.27, 0.036, M["room_sill"], col, rroot,
                                 loc=(x0 - 0.055, wyc, 0.905))

        # Black Powder-Coated Aluminum Outer Frame + Inner Glazing Beads + Transom + Vertical Mullions + Handles!
        _add_wn_box(f"Win_TopFrame_{wi}", (0.085, ww, 0.058), M["room_win_frame"], col, rroot, loc=(wx_frame, wyc, 2.915), bevel_w=0.0025)
        _add_wn_box(f"Win_BotFrame_{wi}", (0.085, ww, 0.052), M["room_win_frame"], col, rroot, loc=(wx_frame, wyc, 0.946), bevel_w=0.0025)
        _add_wn_box(f"Win_Transom_{wi}",  (0.068, ww, 0.044), M["room_win_frame"], col, rroot, loc=(wx_frame, wyc, 2.385), bevel_w=0.002)
        # Inner glazing bead step along transom
        _add_wn_box(f"Win_TransomBead_{wi}", (0.022, ww - 0.06, 0.016), M["podium_accent"], col, rroot, loc=(wx_frame + 0.028, wyc, 2.360), bevel_w=0.001)

        n_mull = 4
        for mi in range(n_mull + 1):
            my = wy0 + ww * (mi / float(n_mull))
            _add_wn_box(f"Win_Mull_{wi}_{mi}", (0.072, 0.050, wh), M["room_win_frame"], col, rroot,
                        loc=(wx_frame, my, wzc), bevel_w=0.0025)
            # Small silver casement window handle on operable bays!
            if 0 < mi < n_mull:
                _add_wn_box(f"Win_HandleBase_{wi}_{mi}", (0.016, 0.018, 0.058), M["cab_alum"], col, rroot,
                            loc=(wx_frame + 0.040, my + 0.032, 1.48), bevel_w=0.0015)
                _add_wn_box(f"Win_HandleLever_{wi}_{mi}", (0.012, 0.012, 0.092), M["hardware_metal"], col, rroot,
                            loc=(wx_frame + 0.054, my + 0.032, 1.43), bevel_w=0.0015)

        # Top Curtain Track Valance Box (Z = 2.95..3.08, projecting 135 mm from wall!)
        _add_wn_box(f"Curtain_Valance_{wi}", (0.145, ww + 0.08, 0.125), M["room_wall"], col, rroot,
                    loc=(x0 + 0.065, wyc, 3.015), bevel_w=0.0025)
        _add_wn_box(f"Curtain_TrackRail_{wi}", (0.018, ww + 0.04, 0.014), M["cab_alum"], col, rroot,
                    loc=(x0 + 0.075, wyc, 2.948), bevel_w=0.001)

        # Genuine 3D Multi-Frequency Pleated Cream Drapery Curtains (deeper folds & clean hem!)
        if wi == 0:
            # Rear window bay: deep pleated cream drapery tucked cleanly behind 5-bay cabinet crown (Z=1.96..2.95, Ref 4!)
            _add_3d_pleated_curtain("Curtain_RearBay_3D", ww - 0.02, 1.00, 0.044, M["room_curtain"], col, rroot,
                                    loc=(x0 + 0.068, wyc, 2.45), segs_y=64, segs_z=10, seed=1)
        else:
            # Front window bay: fuller gathered drapery panels cleanly finishing below window sill!
            for side_c, cy_c, sd_c in (("L", wy0 + 0.42, 2), ("R", wy1 - 0.42, 3)):
                _add_3d_pleated_curtain(f"Curtain_Front_{side_c}_3D", 0.80, 2.18, 0.046, M["room_curtain"], col, rroot,
                                        loc=(x0 + 0.074, cy_c, 1.86), segs_y=36, segs_z=14, seed=sd_c)

    # 5. Wide Panoramic Photographic DSLR Sunlit Campus Courtyard Backdrop outside Left Windows!
    #    Covers Y_blender = -10.5 .. +16.5 m (27 m span!) so EVERY oblique angle sees sunlit campus trees & building!
    vista_obj = s4a._add_uv_plane(
        "Room_CampusVista", 27.0, 6.2, M["campus_vista"], col, rroot,
        loc=(-8.60, 3.00, 2.02), rot=(math.pi * 0.5, 0, math.pi * 0.5), uv_repeat=(1.55, 1.0)
    )
    vista_obj.visible_shadow = False

    # 6. Target 1: Left-Wall 5-Bay Refined Aluminum-Glass Instrument Cabinets!
    build_refined_5bay_cabinets(M, col, rroot, x0)

    # 7. Target 2: Teacher Demo Desk (360° Complete) & Dual-Track Sliding Blackboard + Seewo Whiteboard!
    build_teacher_demo_desk(M, col, rroot)
    build_front_teaching_wall(M, col, rroot, y1)

    # 8. Detailed Classroom Doors (Rear Wall Entrance + Front-Right Corridor Door) & Rear Notice Board!
    _build_detailed_door("Rear_Door", M, col, rroot, loc=(3.65, y0, 0.0), rot_z=0.0)
    _build_detailed_door("FrontRight_Door", M, col, rroot, loc=(x1, 5.72, 0.0), rot_z=math.pi * 0.5)
    # Rear aluminum-framed glass notice board
    _add_wn_box("Rear_NoticeFrame", (1.84, 0.036, 1.14), M["cab_alum"], col, rroot, loc=(-0.50, y0 + 0.022, 1.62), bevel_w=0.0025)
    _add_wn_box("Rear_NoticeBacking", (1.76, 0.016, 1.06), M["room_wall_wainscot"], col, rroot, loc=(-0.50, y0 + 0.026, 1.62), bevel_w=0.0)

    # 9. 7 Lightweight Environmental Placeholder Islands (STRICT STAGE 4C BOUNDARY — DO NOT INSTANTIATE HERO!)
    for ci, cx in enumerate(s4a.ROOM_CFG["col_xs"]):
        for ri, ry in enumerate(s4a.ROOM_CFG["row_ys"]):
            if (ci, ri) == s4a.ROOM_CFG["hero_slot"]:
                continue
            s4a._build_placeholder_island(f"EnvIsland_C{ci + 1}_R{ri + 1}", M, col, rroot, loc=(cx, ry, 0.0))

    return rroot


# =============================================================================
# 6. TARGET 4: CALIBRATED REF-3 DIRECTIONAL WINDOW-LIGHT RIG (NO CRUSHED BLACKS!)
# =============================================================================
def _build_stage04c_physical_lights(scene, c_lights):
    """
    Calibrated to Ref 3 directional daylight dynamics while preserving bright newly-built classroom feel:
      - Directional left-window daylight portals (tighter 88 deg spread -> clear cross-room decay
        Left Window -> Left Aisle -> Central Aisle -> Right Wall + authentic backlit window wall!)
      - Crisp low-angle oblique sunlit courtyard beam (6.5 deg penumbra -> sunlit sills & diagonal floor wash!)
      - Balanced neutral-warm ceiling LED strips (60 W each -> natural indoor fill without flattening window directionality!)
    """
    win_portals = [
        ("Light_WinPortal_Rear",  (-4.92, -2.325, 1.92), (4.45, 1.92), 380.0, 86.0),
        ("Light_WinPortal_Front", (-4.92,  3.030, 1.92), (4.85, 1.92), 720.0, 80.0),
    ]
    for lname, loc, (sx, sy), power, spr_deg in win_portals:
        ld = bpy.data.lights.new(lname, type="AREA")
        ld.shape = "RECTANGLE"
        ld.size = sx
        ld.size_y = sy
        ld.energy = power
        ld.color = (0.90, 0.96, 1.00)  # Crisp 6200K natural northern sky daylight
        ld.spread = math.radians(spr_deg)
        lo = bpy.data.objects.new(lname, ld)
        lo.location = loc
        lo.rotation_euler = (0.0, -math.pi * 0.5, 0.0)  # Emits strictly along +X into classroom!
        c_lights.objects.link(lo)

    # Oblique sunlit courtyard sunbeam streaming through left windows onto sills, left aisle & central floor!
    sun_d = bpy.data.lights.new("Light_Sun_LeftWindow", type="SUN")
    sun_d.energy = 3.8
    sun_d.color = (1.00, 0.965, 0.895)  # Warm 5400K morning sun
    sun_d.angle = math.radians(5.8)     # Crisp-yet-soft natural sunlight penumbra
    sun_o = bpy.data.objects.new("Light_Sun_LeftWindow", sun_d)
    sun_o.location = (-8.5, -1.0, 5.2)
    sun_o.rotation_euler = (math.radians(56.0), math.radians(-16.0), math.radians(-66.0))
    c_lights.objects.link(sun_o)

    # 6 Neutral-Warm Recessed Ceiling LED Strips (4800K, balanced at 54W so directional window daylight dominates!)
    for lx in (-2.70, 0.00, 2.70):
        for ly, sy_len in ((-1.80, 4.80), (3.30, 4.60)):
            lname = f"Light_LEDStrip_{lx:.1f}_{ly:.1f}"
            ld = bpy.data.lights.new(lname, type="AREA")
            ld.shape = "RECTANGLE"
            ld.size = 0.56
            ld.size_y = sy_len
            ld.energy = 54.0
            ld.color = (1.00, 0.972, 0.930)
            ld.spread = math.radians(122.0)
            lo = bpy.data.objects.new(lname, ld)
            lo.location = (lx, ly, 3.255)
            c_lights.objects.link(lo)

    # Outdoor sky world (luminous azure daylight for bounces & reflections)
    world = bpy.data.worlds.get("Stage04C_DaylightWorld") or bpy.data.worlds.new("Stage04C_DaylightWorld")
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    ow = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.68, 0.80, 0.95, 1.0)
    bg.inputs["Strength"].default_value = 1.30
    nt.links.new(bg.outputs["Background"], ow.inputs["Surface"])
    scene.world = world


# =============================================================================
# STEP 1: BUILD FULL STAGE 4C SCENE, PACK 5 UV2 ATLASES, SAVE .BLEND & EXPORT GLBs
# =============================================================================
def step1_build_scene(export_preview_glbs=True):
    t0 = time.time()
    new_scene = bpy.data.scenes.new("LabV2_Stage04C_Tmp")
    if bpy.context.window_manager.windows:
        bpy.context.window_manager.windows[-1].scene = new_scene
    for sc in list(bpy.data.scenes):
        if sc != new_scene:
            bpy.data.scenes.remove(sc)
    new_scene.name = "LabV2_Stage04C_Fixtures"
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

    c_hero = bpy.data.collections.new("Stage04C_Hero_Island")
    c_room = bpy.data.collections.new("Stage04C_Classroom_Fixtures")
    c_lights = bpy.data.collections.new("Stage04C_Lights")
    for c in (c_hero, c_room, c_lights):
        scene.collection.children.link(c)

    M = build_stage04c_materials()

    # 1. Build Approved High-Res Hero Double Island at Col 2, Row 1 (2.20, -2.28, 0.0)
    hero_loc = s4a.HERO_WORLD_LOC
    hero_root = s2._empty("Stage04C_Hero_Island", c_hero, loc=hero_loc)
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

    # 2. Build Complete Refined Stage 4C Classroom Fixtures & 360° Architecture!
    room_root = build_stage04c_classroom_shell(M, c_room)
    bpy.context.view_layer.update()

    # 3. Partition Room Meshes into 4 Clean UV2 Lightmap Atlases + Dynamic/Glass/Emissive Groups!
    #    - Room_Floor_LM          -> lm_floor.png (2048x2048 planar!)
    #    - Room_WallsCeil_LM      -> lm_walls_ceiling.png (1536x1536)
    #    - Room_CabinetsFront_LM  -> lm_cabinets_front.png (2048x2048 DEDICATED HIGH-DENSITY ATLAS!)
    #    - Room_Context_LM        -> lm_room_context.png (1536x1536, 7 placeholder islands)
    floor_objs, walls_ceil_objs, cab_front_objs, context_objs = [], [], [], []
    led_objs, win_glass_objs, trans_glass_objs = [], [], []

    for o in list(c_room.objects):
        if o.type != "MESH":
            continue
        nm = o.name
        mnames = [m.name for m in o.data.materials if m]
        if nm == "Room_Floor":
            floor_objs.append(o)
        elif nm == "Room_CampusVista":
            continue  # Keep standalone photographic sunlit vista backdrop!
        elif nm.startswith("LED_Panel_") or nm == "Seewo_LCD_Display":
            led_objs.append(o)
        elif nm.startswith("Win_Glass_"):
            win_glass_objs.append(o)
        elif any(k in mn for mn in mnames for k in ("GlassPane", "GlassEdgeGreen", "AG_Glass", "EmptyBottleGlass", "CabinetGlass")):
            trans_glass_objs.append(o)
        elif nm.startswith(("Cab_", "Podium_", "BB_", "Seewo_")):
            cab_front_objs.append(o)
        elif nm.startswith("EnvIsland_"):
            context_objs.append(o)
        else:
            walls_ceil_objs.append(o)

    o_floor = s4b._join_evaluated_meshes("Room_Floor_LM", floor_objs, c_room, room_root)
    o_walls = s4b._join_evaluated_meshes("Room_WallsCeil_LM", walls_ceil_objs, c_room, room_root)
    o_cabfr = s4b._join_evaluated_meshes("Room_CabinetsFront_LM", cab_front_objs, c_room, room_root)
    o_ctx   = s4b._join_evaluated_meshes("Room_Context_LM", context_objs, c_room, room_root)
    if led_objs:
        s4b._join_evaluated_meshes("Room_Emissive", led_objs, c_room, room_root)
    if win_glass_objs:
        wg = s4b._join_evaluated_meshes("Room_WinGlass", win_glass_objs, c_room, room_root)
        wg.visible_shadow = False
    if trans_glass_objs:
        tg = s4b._join_evaluated_meshes("Room_FixtureGlass", trans_glass_objs, c_room, room_root)
        tg.visible_shadow = False

    # 4. Join Hero Island's 4 Static Lightmap Meshes (preserving GlassPlanar, Stools, Arms, Faucet, Props!)
    hero_static_objs = []
    for comp_name in ("Station_L", "Station_R", "Sink_Cabinet", "Vent_Module"):
        comp_root = bpy.data.objects.get(comp_name)
        if not comp_root:
            continue
        static_meshes = []
        stk = [comp_root]
        while stk:
            cur = stk.pop()
            if cur.type == "MESH" and "GlassPlanar" not in cur.name and "GlassEdgeRim" not in cur.name:
                static_meshes.append(cur)
            stk.extend(cur.children)
        if static_meshes:
            joined_c = s4b._join_evaluated_meshes(f"{comp_name}_Static_LM", static_meshes, c_hero, hero_root, world_offset=hero_loc)
            hero_static_objs.append(joined_c)

    bpy.context.view_layer.update()

    # 5. Pack Clean Non-Overlapping UV2 (`UVMap_Lightmap`) on ALL 5 Lightmap Atlases!
    s4b._ensure_uv2_smart_pack([o_floor], margin=0.015, planar_floor=True)
    s4b._ensure_uv2_smart_pack([o_walls], margin=0.007, planar_floor=False)
    s4b._ensure_uv2_smart_pack([o_cabfr], margin=0.006, planar_floor=False)
    s4b._ensure_uv2_smart_pack([o_ctx],   margin=0.007, planar_floor=False)
    s4b._ensure_uv2_smart_pack(hero_static_objs, margin=0.010, planar_floor=False)

    # 6. Build Calibrated Directional Window-Light Rig
    _build_stage04c_physical_lights(scene, c_lights)

    os.makedirs(os.path.dirname(BLEND_PATH), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)

    res = {
        "step": "step1_build_scene",
        "elapsed_s": round(time.time() - t0, 2),
        "blend_path": BLEND_PATH,
        "bake_targets": {
            "floor": o_floor.name,
            "walls_ceil": o_walls.name,
            "cabinets_front": o_cabfr.name,
            "context": o_ctx.name,
            "hero_static": [o.name for o in hero_static_objs],
        },
        "tris": {
            "floor": sum(len(p.vertices) - 2 for p in o_floor.data.polygons),
            "walls_ceil": sum(len(p.vertices) - 2 for p in o_walls.data.polygons),
            "cabinets_front": sum(len(p.vertices) - 2 for p in o_cabfr.data.polygons),
            "context": sum(len(p.vertices) - 2 for p in o_ctx.data.polygons),
        },
    }
    if export_preview_glbs:
        exp = export_stage04c_glbs()
        res["export"] = exp
    return res


def export_stage04c_glbs():
    """Exports both `stage04c_room_fixtures.glb` & `stage04c_hero_island.glb` preserving UV0 & UV2!"""
    t0 = time.time()
    scene = bpy.context.scene
    c_hero = bpy.data.collections.get("Stage04C_Hero_Island")
    c_room = bpy.data.collections.get("Stage04C_Classroom_Fixtures")
    hero_root = bpy.data.objects.get("Stage04C_Hero_Island")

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

    saved_loc = hero_root.location.copy()
    hero_root.location = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()
    try:
        tmp_col = bpy.data.collections.new("_TmpHeroExportS4C")
        scene.collection.children.link(tmp_col)
        deps = bpy.context.evaluated_depsgraph_get()
        exp_root = s2._empty("Stage04C_Hero_Island", tmp_col, loc=(0, 0, 0))
        exp_objs = [exp_root]
        try:
            for ch in hero_root.children:
                if ch.type == "MESH" and ch.name.endswith("_Static_LM"):
                    me_c = ch.data.copy()
                    do = bpy.data.objects.new(ch.name, me_c)
                    do.matrix_world = ch.matrix_world.copy()
                    do.parent = exp_root
                    tmp_col.objects.link(do)
                    exp_objs.append(do)
                else:
                    groups = {"Opaque": [], "GlassPlanar": [], "Glass": [], "Gauze": []}
                    stk = [ch]
                    while stk:
                        cur = stk.pop()
                        if cur.type == "MESH":
                            mnames = [m.name for m in cur.data.materials if m]
                            if "GlassPlanar" in cur.name:
                                groups["GlassPlanar"].append(cur)
                            elif any("Wire_Gauze" in mn for mn in mnames):
                                groups["Gauze"].append(cur)
                            elif any("Hood_Clear_PC" in mn for mn in mnames):
                                groups["Glass"].append(cur)
                            else:
                                groups["Opaque"].append(cur)
                        stk.extend(cur.children)
                    asm = s2._empty(ch.name, tmp_col, parent=exp_root, loc=(0, 0, 0))
                    exp_objs.append(asm)
                    for gk, ml in groups.items():
                        if not ml:
                            continue
                        dups = []
                        for mo in ml:
                            eo = mo.evaluated_get(deps)
                            me_e = bpy.data.meshes.new_from_object(eo)
                            me_e.transform(mo.matrix_world)
                            do = bpy.data.objects.new(f"{ch.name}_{gk}_tmp", me_e)
                            tmp_col.objects.link(do)
                            dups.append(do)
                        bpy.ops.object.select_all(action="DESELECT")
                        for do in dups:
                            do.select_set(True)
                        bpy.context.view_layer.objects.active = dups[0]
                        if len(dups) > 1:
                            bpy.ops.object.join()
                        j = bpy.context.view_layer.objects.active
                        j.name = f"{ch.name}_{gk}"
                        j.data.name = f"{ch.name}_{gk}"
                        j.parent = asm
                        exp_objs.append(j)

            bpy.ops.object.select_all(action="DESELECT")
            for eo in exp_objs:
                eo.select_set(True)
            bpy.ops.export_scene.gltf(
                filepath=GLB_HERO,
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
        finally:
            bpy.ops.object.select_all(action="DESELECT")
            for o in list(tmp_col.objects):
                me_t = o.data if o.type == "MESH" else None
                bpy.data.objects.remove(o, do_unlink=True)
                if me_t and me_t.users == 0:
                    bpy.data.meshes.remove(me_t)
            bpy.data.collections.remove(tmp_col)
    finally:
        hero_root.location = saved_loc
        bpy.context.view_layer.update()

    hero_stats = s3.parse_glb_mesh_stats(GLB_HERO)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    return {
        "elapsed_s": round(time.time() - t0, 2),
        "room_glb": {k: v for k, v in room_stats.items() if k != "mesh_breakdown"},
        "hero_glb": {k: v for k, v in hero_stats.items() if k != "mesh_breakdown"},
        "room_meshes": list(room_stats["mesh_breakdown"].keys()),
        "hero_meshes": list(hero_stats["mesh_breakdown"].keys()),
    }


# =============================================================================
# ROUND 2: TARGETED STAGED CYCLES GI RE-BAKE (FAST < 75s EACH, ZERO TIMEOUT!)
# =============================================================================
def _run_stage04c_bake(target_names, out_path, res=1536, bake_type="DIFFUSE", samples=18, margin=10):
    """
    Fast, physically accurate 3-bounce Cycles diffuse irradiance / AO bake:
      - Temporarily hides thin transparent glass panes (`Room_WinGlass`, `Room_FixtureGlass`) during
        diffuse bake so transparent ray-chains never bottleneck Cycles AND daylight streams freely
        into the 5-bay glass instrument cabinets to cast crisp shelf shadows!
      - Encodes linear HDR irradiance via `LM_LINEAR_SCALE = 0.22` (unclipped up to 4.55 linear!)
      - Paired with `denoise_stage04c_lightmaps.py` (2x masked 3x3 median + multi-scale bilateral)
        for silky-smooth, zero-firefly, zero-blotch lightmaps!
    """
    t0 = time.time()
    scene = bpy.context.scene
    targets = [bpy.data.objects[nm] for nm in target_names if nm in bpy.data.objects]
    assert targets, f"No bake targets found: {target_names}"

    # Temporarily hide thin window & cabinet glass overlays during diffuse GI bake
    hidden_glass = []
    if bake_type == "DIFFUSE":
        for gname in ("Room_WinGlass", "Room_FixtureGlass"):
            go = bpy.data.objects.get(gname)
            if go and not go.hide_render:
                go.hide_render = True
                hidden_glass.append(go)

    img_name = f"_Bake4C_{os.path.basename(out_path)}"
    if img_name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[img_name])
    img = bpy.data.images.new(img_name, width=res, height=res, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Non-Color" if bake_type == "AO" else "Linear Rec.709"

    added_nodes = []
    saved_metallics = []
    seen_mats = set()
    for o in targets:
        o.data.uv_layers.active_index = 1
        for m in o.data.materials:
            if not m or not m.use_nodes or m.name in seen_mats:
                continue
            seen_mats.add(m.name)
            nt = m.node_tree
            if bake_type == "DIFFUSE":
                for n in nt.nodes:
                    if n.type == "BSDF_PRINCIPLED":
                        prev_m = n.inputs["Metallic"].default_value
                        if prev_m > 0.001:
                            saved_metallics.append((n.inputs["Metallic"], prev_m))
                            n.inputs["Metallic"].default_value = 0.0
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image = img
            uvn = nt.nodes.new("ShaderNodeUVMap")
            uvn.uv_map = "UVMap_Lightmap"
            nt.links.new(uvn.outputs["UV"], tn.inputs["Vector"])
            for n in nt.nodes:
                n.select = False
            tn.select = True
            nt.nodes.active = tn
            added_nodes.append((nt, tn, uvn))

    glass_mat = bpy.data.materials.get("M_Glass_Top")
    prev_trans = None
    if bake_type == "AO" and glass_mat and glass_mat.use_nodes:
        bsdf = [n for n in glass_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"][0]
        if "Transmission Weight" in bsdf.inputs:
            prev_trans = bsdf.inputs["Transmission Weight"].default_value
            bsdf.inputs["Transmission Weight"].default_value = 0.0

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.050
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 1
    scene.cycles.transmission_bounces = 2
    scene.cycles.transparent_max_bounces = 2
    scene.cycles.use_denoising = False
    scene.render.bake.margin = margin
    scene.render.bake.use_clear = True

    if bake_type == "DIFFUSE":
        scene.render.bake.use_pass_direct = True
        scene.render.bake.use_pass_indirect = True
        scene.render.bake.use_pass_color = False
    elif bake_type == "AO":
        if hasattr(scene.world, "light_settings"):
            scene.world.light_settings.distance = 0.38

    try:
        bpy.ops.object.select_all(action="DESELECT")
        for o in targets:
            o.select_set(True)
        bpy.context.view_layer.objects.active = targets[0]
        bpy.ops.object.bake(type=bake_type)
    finally:
        for go in hidden_glass:
            go.hide_render = False
        for inp, prev_m in saved_metallics:
            inp.default_value = prev_m
        if prev_trans is not None and glass_mat:
            bsdf = [n for n in glass_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"][0]
            bsdf.inputs["Transmission Weight"].default_value = prev_trans
        for nt, tn, uvn in added_nodes:
            nt.nodes.remove(tn)
            nt.nodes.remove(uvn)
        for o in targets:
            o.data.uv_layers.active_index = 0

    px = np.array(img.pixels[:], dtype=np.float32).reshape((res, res, 4))
    rgb = np.maximum(px[:, :, :3], 0.0)
    mask_v = rgb.mean(axis=2) > 0.005
    lin_mean = float(rgb[mask_v].mean()) if mask_v.any() else 0.0
    lin_p95 = float(np.percentile(rgb[mask_v], 95)) if mask_v.any() else 0.0

    if bake_type == "DIFFUSE":
        scaled = np.clip(rgb * LM_LINEAR_SCALE, 0.0, 1.0)
        srgb = np.where(scaled <= 0.0031308, scaled * 12.92, 1.055 * np.power(np.maximum(scaled, 1e-7), 1.0 / 2.4) - 0.055)
        out_u8 = np.clip(srgb * 255.0 + 0.5, 0, 255).astype(np.uint8)
    else:
        out_u8 = np.clip(rgb * 255.0 + 0.5, 0, 255).astype(np.uint8)

    out_u8 = np.flipud(out_u8)
    import generate_stage04c_textures as g4c
    g4c.save_png(out_path, out_u8)
    bpy.data.images.remove(img)

    return {
        "out_path": out_path,
        "res": f"{res}x{res}",
        "bake_type": bake_type,
        "samples": samples,
        "elapsed_s": round(time.time() - t0, 2),
        "bytes": os.path.getsize(out_path),
        "linear_mean": round(lin_mean, 4),
        "linear_p95": round(lin_p95, 4),
    }


def step2_bake_floor():
    return _run_stage04c_bake(["Room_Floor_LM"], LM_FLOOR, res=1536, bake_type="DIFFUSE", samples=20, margin=12)


def step3_bake_walls_ceiling():
    return _run_stage04c_bake(["Room_WallsCeil_LM"], LM_WALLS, res=1536, bake_type="DIFFUSE", samples=18, margin=12)


def step4_bake_cabinets_front():
    # Dedicated 1536x1536 high-density GI Lightmap for 5-bay cabinets + teacher demo desk + blackboard wall!
    return _run_stage04c_bake(["Room_CabinetsFront_LM"], LM_CAB_FRONT, res=1536, bake_type="DIFFUSE", samples=20, margin=10)


def step5_bake_context():
    return _run_stage04c_bake(["Room_Context_LM"], LM_CONTEXT, res=1024, bake_type="DIFFUSE", samples=16, margin=8)


def step6_bake_hero_and_ao():
    hero_names = ["Station_L_Static_LM", "Station_R_Static_LM", "Sink_Cabinet_Static_LM", "Vent_Module_Static_LM"]
    r_lm = _run_stage04c_bake(hero_names, LM_HERO, res=1536, bake_type="DIFFUSE", samples=20, margin=10)
    r_ao = _run_stage04c_bake(hero_names, AO_HERO, res=1024, bake_type="AO", samples=20, margin=8)
    return {"lm_hero": r_lm, "ao_hero": r_ao}


def step7_bake_hdri_and_export():
    t0 = time.time()
    scene = bpy.context.scene
    c_hero = bpy.data.collections.get("Stage04C_Hero_Island")

    # Render updated 360-deg Cycles Equirectangular GI HDRI capturing refined cabinets, teaching wall & DSLR campus vista!
    cam_d = bpy.data.cameras.new("Stage04C_HDRI_Cam")
    cam_d.type = "PANO"
    cam_d.panorama_type = "EQUIRECTANGULAR"
    cam_o = bpy.data.objects.new("Stage04C_HDRI_Cam", cam_d)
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

    exp = export_stage04c_glbs()
    return {
        "step": "step7_bake_hdri_and_export",
        "elapsed_s": round(time.time() - t0, 2),
        "hdr_bytes": os.path.getsize(HDR_GI),
        **exp,
    }
