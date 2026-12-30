"""
EduEquip Lab 3D V2 — Stage 4A:
  1. Five-Tier Physical Metal & Coating Calibration (Mirror Chrome / Anodized Brushed Aluminum /
     Bare Stainless Steel / Dielectric Powder-Coated Steel / Dielectric Baked Enamel Sheet Metal)
     — NEVER sets metalness=1 on powder-coated or baked-enamel coatings!
  2. Structural Upgrades for Table Legs/Frame, Sink Cabinet Sheet-Metal Folds & 3mm Door Seams,
     plus Real Cycles-Baked Under-Table Ambient Occlusion (`ao_underdesk.png` bound to `uv1`).
  3. Approved Stage 3 12mm Multi-Layer Glass Tabletop + Photo-Accurate Scheme B Props Preserved Intact.
  4. Full 10.20m x 12.00m x 3.28m Real Chemistry Classroom Shell (`stage04a_room_shell.glb`) with
     Exact Zero-Error Closure (`0.44 + 0.92 + 2.96 + 1.50 + 2.96 + 1.42 = 10.200 m`), 600mm Tiles,
     600mm Ceiling Grid + LED Panels, Left Windows + Pleated Curtains + Outdoor Campus Backdrop,
     5-Bay Glass Cabinets w/ Blue Bins, Front Blackboard/Whiteboard/Podium, and 7 Lightweight
     Environmental Placeholder Islands, leaving Row 1 Col 2 (X=+2.20, Y=-2.28) for the Hero Island!
  5. Cycles Real-Classroom Equirectangular HDRI (`room_env.hdr`) baked inside the actual room!

STRICT ARCHIVE PROTECTION:
  - ZERO modifications to V1, Stage 1, Stage 2, or Stage 3 files!
"""
import os
import sys
import math
import json
import struct
import bpy
import bmesh
from mathutils import Vector

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

import stage02_hero_island as s2     # Read-only geometry reuse
import stage03_pbr_materials as s3   # Read-only glass tabletop & Scheme B props reuse

BASE_DIR = os.path.abspath(os.path.join(THIS_DIR, ".."))
TEX_DIR = os.path.join(BASE_DIR, "textures", "stage04a")
BLEND_PATH = os.path.join(BASE_DIR, "blender", "stage04a_metals_in_room.blend")
GLB_HERO = os.path.join(BASE_DIR, "models", "stage04a_hero_island.glb")
GLB_ROOM = os.path.join(BASE_DIR, "models", "stage04a_room_shell.glb")
AO_PATH = os.path.join(TEX_DIR, "ao_underdesk.png")
HDR_PATH = os.path.join(TEX_DIR, "room_env.hdr")

# Exact Zero-Error Classroom Layout (0.44 + 0.92 + 2.96 + 1.50 + 2.96 + 1.42 = 10.200 m!)
ROOM_CFG = {
    "x_min": -5.10, "x_max": 5.10,    # 10.200 m width
    "y_min": -5.40, "y_max": 6.60,    # 12.000 m depth
    "h":      3.28,                   # 3.280 m ceiling height
    "col_xs": [-2.26, 2.20],          # Col 1 center (-2.26), Col 2 center (+2.20) -> 1.500 m central aisle!
    "row_ys": [-2.28, -0.76, 0.76, 2.28],
    "hero_slot": (1, 0),              # Col 2 (X=+2.20), Row 1 (Y=-2.28) — foreground Ref 4 hero position!
}
HERO_WORLD_LOC = (ROOM_CFG["col_xs"][1], ROOM_CFG["row_ys"][0], 0.0)  # (2.20, -2.28, 0.0) in Blender Z-up

_IMG_CACHE = {}


def load_img(fname, colorspace="Non-Color"):
    key = (fname, colorspace)
    if key in _IMG_CACHE and _IMG_CACHE[key].name in bpy.data.images:
        return _IMG_CACHE[key]
    path = os.path.join(TEX_DIR, fname)
    for ex in list(bpy.data.images):
        if os.path.abspath(bpy.path.abspath(ex.filepath)) == os.path.abspath(path):
            ex.reload()
            ex.colorspace_settings.name = colorspace
            try:
                ex.pack()
            except Exception:
                pass
            _IMG_CACHE[key] = ex
            return ex
    img = bpy.data.images.load(path, check_existing=False)
    img.colorspace_settings.name = colorspace
    try:
        img.pack()
    except Exception:
        pass
    _IMG_CACHE[key] = img
    return img


def make_mat(
    name,
    base_color=(0.75, 0.75, 0.75, 1.0),
    metallic=0.0,
    roughness=0.45,
    ior=1.48,
    coat=0.0,
    coat_rough=0.08,
    transmission=0.0,
    alpha=1.0,
    albedo_tex=None,
    rough_tex=None,
    norm_tex=None,
    norm_strength=0.35,
    uv_scale=(1.0, 1.0),
    emit_tex=None,
    emit_color=None,
    emit_strength=0.0,
    use_alpha_blend=False,
    alpha_from_albedo=False,
):
    if name in bpy.data.materials:
        mat = bpy.data.materials[name]
        mat.node_tree.nodes.clear()
    else:
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        mat.node_tree.nodes.clear()

    nt = mat.node_tree
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = ior
    if coat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = coat_rough
    if transmission > 0.0 and "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    if alpha < 0.999 and "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha

    mapping = None
    if any((albedo_tex, rough_tex, norm_tex, emit_tex)):
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (uv_scale[0], uv_scale[1], 1.0)
        nt.links.new(tc.outputs["UV"], mapping.inputs["Vector"])

    if albedo_tex:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = load_img(albedo_tex, "sRGB")
        nt.links.new(mapping.outputs["Vector"], t.inputs["Vector"])
        nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
        if alpha_from_albedo and "Alpha" in bsdf.inputs:
            nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])

    if rough_tex:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = load_img(rough_tex, "Non-Color")
        nt.links.new(mapping.outputs["Vector"], t.inputs["Vector"])
        nt.links.new(t.outputs["Color"], bsdf.inputs["Roughness"])

    if norm_tex:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = load_img(norm_tex, "Non-Color")
        nt.links.new(mapping.outputs["Vector"], t.inputs["Vector"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = norm_strength
        nt.links.new(t.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    if emit_tex and "Emission Color" in bsdf.inputs:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = load_img(emit_tex, "sRGB")
        nt.links.new(mapping.outputs["Vector"], t.inputs["Vector"])
        nt.links.new(t.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emit_strength
    elif emit_strength > 0.0 and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = emit_color or base_color
        bsdf.inputs["Emission Strength"].default_value = emit_strength

    mat.surface_render_method = "BLENDED" if (use_alpha_blend or alpha < 0.99) else "DITHERED"
    if transmission > 0.25 and hasattr(mat, "use_raytrace_refraction"):
        mat.use_raytrace_refraction = True
    return mat


# =============================================================================
# 1. FIVE-TIER PHYSICAL METAL & COATING LIBRARY + APPROVED GLASS & ROOM MATERIALS
# =============================================================================
def build_stage04a_materials():
    return {
        # --- TIER 1: MIRROR CHROME (Bare Metal, metalness=1.0, rough=0.035-0.055, #ccd2d8 sRGB -> 0.60,0.64,0.69 lin) ---
        "chrome": make_mat(
            "M_Chrome_Polished", base_color=(0.60, 0.64, 0.69, 1.0),
            metallic=1.0, roughness=0.045, rough_tex="chrome_polished_rough.png", uv_scale=(3.0, 3.0)
        ),

        # --- TIER 2: ANODIZED VERTICAL BRUSHED ALUMINUM (Bare Metal, metalness=0.85-0.90, rough=0.24-0.35) ---
        "alum_leg": make_mat(
            "M_Alum_Anodized_Leg", base_color=(0.46, 0.48, 0.51, 1.0),
            metallic=0.85, rough_tex="alum_anodized_leg_rough.png", norm_tex="alum_anodized_leg_norm.png",
            norm_strength=0.28, uv_scale=(4.0, 3.0)
        ),
        "alum_groove": make_mat(
            "M_Alum_Groove_Shadow", base_color=(0.22, 0.24, 0.26, 1.0),
            metallic=0.72, rough_tex="alum_anodized_leg_rough.png", norm_tex="alum_anodized_leg_norm.png",
            norm_strength=0.22, uv_scale=(4.0, 3.0)
        ),
        "arm_alum": make_mat(
            "M_Arm_Alum_Tube", base_color=(0.58, 0.61, 0.65, 1.0),
            metallic=0.90, rough_tex="alum_anodized_leg_rough.png", norm_tex="alum_anodized_leg_norm.png",
            norm_strength=0.24, uv_scale=(5.0, 2.5)
        ),

        # --- TIER 3: BARE MACHINED STAINLESS STEEL (metalness=0.97, #c6cacd sRGB -> 0.56,0.585,0.60 lin, rough=0.16-0.26) ---
        "hardware_metal": make_mat(
            "M_Stainless_Hardware", base_color=(0.56, 0.585, 0.60, 1.0),
            metallic=0.97, rough_tex="stainless_fine_rough.png", norm_tex="stainless_fine_norm.png",
            norm_strength=0.22, uv_scale=(10.0, 10.0)
        ),

        # --- TIER 4: POWDER-COATED STRUCTURAL STEEL (DIELECTRIC COATING! metalness=0.08-0.12, rough=0.36-0.46, coat=0.14-0.18) ---
        "steel_frame": make_mat(
            "M_Steel_Powder_Frame", base_color=(0.26, 0.275, 0.295, 1.0),
            metallic=0.10, rough_tex="powder_steel_rough.png", norm_tex="powder_steel_norm.png",
            norm_strength=0.16, coat=0.16, coat_rough=0.26, uv_scale=(14.0, 14.0)
        ),
        "table_underside": make_mat(
            "M_Steel_Powder_Underdesk", base_color=(0.065, 0.070, 0.078, 1.0),
            metallic=0.08, rough_tex="powder_steel_rough.png", norm_tex="powder_steel_norm.png",
            norm_strength=0.14, coat=0.10, coat_rough=0.32, uv_scale=(14.0, 14.0)
        ),
        "stool_steel": make_mat(
            "M_Stool_Steel", base_color=(0.018, 0.020, 0.026, 1.0),
            metallic=0.12, rough_tex="powder_steel_rough.png", norm_tex="powder_steel_norm.png",
            norm_strength=0.18, coat=0.16, coat_rough=0.28, uv_scale=(14.0, 14.0)
        ),
        "retort_blue": make_mat(
            "M_Retort_Base_Blue", base_color=(0.008, 0.036, 0.28, 1.0),
            metallic=0.10, rough_tex="cast_iron_rough.png", norm_tex="cast_iron_norm.png",
            norm_strength=0.72, coat=0.15, coat_rough=0.28, uv_scale=(10.0, 10.0)
        ),
        "retort_bosshead": make_mat(
            "M_Retort_Bosshead", base_color=(0.052, 0.058, 0.068, 1.0),
            metallic=0.72, rough_tex="cast_iron_rough.png", norm_tex="cast_iron_norm.png",
            norm_strength=0.48, uv_scale=(14.0, 14.0)
        ),
        "tripod_black": make_mat(
            "M_Tripod_Black", base_color=(0.012, 0.014, 0.018, 1.0),
            metallic=0.12, rough_tex="powder_steel_rough.png", norm_tex="powder_steel_norm.png",
            norm_strength=0.24, coat=0.12, coat_rough=0.34, uv_scale=(16.0, 16.0)
        ),

        # --- TIER 5: BAKED ENAMEL SHEET METAL (DIELECTRIC COATING! metalness=0.06-0.08, rough=0.26-0.34, coat=0.30-0.34) ---
        "sink_door": make_mat(
            "M_Sink_Cabinet_Door", base_color=(0.25, 0.265, 0.285, 1.0),
            metallic=0.07, rough_tex="enamel_sheet_rough.png", norm_tex="enamel_sheet_norm.png",
            norm_strength=0.12, coat=0.30, coat_rough=0.14, uv_scale=(10.0, 10.0)
        ),
        "vent_white": make_mat(
            "M_Vent_Housing_PowderWhite", base_color=(0.68, 0.69, 0.70, 1.0),
            metallic=0.06, rough_tex="enamel_sheet_rough.png", norm_tex="enamel_sheet_norm.png",
            norm_strength=0.12, coat=0.32, coat_rough=0.14, uv_scale=(8.0, 8.0)
        ),

        # --- APPROVED STAGE 3 TEMPERED GLASS BASELINE (PRESERVED!) ---
        "glass_top": make_mat(
            "M_Glass_Top", base_color=(0.76, 0.90, 0.89, 1.0),
            metallic=0.0, roughness=0.015, ior=1.52, coat=1.0, coat_rough=0.012, transmission=0.72
        ),
        "glass_edge": make_mat(
            "M_Glass_Edge", albedo_tex="glass_edge_optical.png",
            metallic=0.0, roughness=0.045, ior=1.52, coat=1.0, coat_rough=0.018, transmission=0.14, uv_scale=(1.0, 1.0)
        ),
        "glass_reveal": make_mat(
            "M_Glass_RevealGap", base_color=(0.010, 0.012, 0.016, 1.0), metallic=0.0, roughness=0.92
        ),
        "table_core": make_mat(
            "M_Table_Core", base_color=(0.18, 0.32, 0.34, 1.0),
            rough_tex="powder_steel_rough.png", norm_tex="powder_steel_norm.png", norm_strength=0.14, uv_scale=(4.0, 4.0)
        ),
        "rubber_trim": make_mat(
            "M_Rubber_Trim", base_color=(0.016, 0.019, 0.024, 1.0),
            rough_tex="rubber_nylon_rough.png", norm_tex="rubber_nylon_norm.png", norm_strength=0.56, uv_scale=(14.0, 14.0)
        ),

        # --- POLYMERS, EPOXY SINK, LEATHER, FAUCET & SCHEME B WIRE GAUZE ---
        "arm_white": make_mat(
            "M_Arm_Joint_White_PP", base_color=(0.64, 0.635, 0.620, 1.0),
            rough_tex="plastic_pp_rough.png", norm_tex="plastic_pp_norm.png",
            norm_strength=0.36, coat=0.18, coat_rough=0.22, uv_scale=(12.0, 12.0)
        ),
        "arm_seam_ao": make_mat("M_Arm_PartingSeam", base_color=(0.10, 0.12, 0.15, 1.0), roughness=0.72),
        "hood_collar_white": make_mat(
            "M_Hood_Collar_White_Ribbed", base_color=(0.60, 0.625, 0.655, 1.0),
            rough_tex="plastic_pp_rough.png", norm_tex="plastic_pp_norm.png",
            norm_strength=0.28, coat=0.14, coat_rough=0.24, uv_scale=(14.0, 14.0)
        ),
        "hood_clear": make_mat(
            "M_Hood_Clear_PC", base_color=(0.985, 0.992, 1.0, 1.0),
            metallic=0.0, roughness=0.034, ior=1.58, coat=1.0, coat_rough=0.016, transmission=0.95
        ),
        "arm_inlay": make_mat(
            "M_Arm_InlayGrey", base_color=(0.36, 0.39, 0.43, 1.0),
            rough_tex="plastic_pp_rough.png", norm_tex="plastic_pp_norm.png", norm_strength=0.30, uv_scale=(12.0, 12.0)
        ),
        "arm_knob": make_mat(
            "M_Arm_KnobDark", base_color=(0.038, 0.048, 0.068, 1.0),
            rough_tex="rubber_nylon_rough.png", norm_tex="rubber_nylon_norm.png", norm_strength=0.52, uv_scale=(18.0, 18.0)
        ),
        "arm_label": make_mat(
            "M_Arm_FumexLabel", albedo_tex="decal_fumex_label.png", metallic=0.14, roughness=0.28, coat=0.32
        ),
        "sink_epoxy": make_mat(
            "M_Sink_Epoxy_Composite", base_color=(0.007, 0.008, 0.011, 1.0),
            rough_tex="epoxy_sink_rough.png", norm_tex="epoxy_sink_norm.png",
            norm_strength=0.42, coat=0.08, coat_rough=0.36, uv_scale=(6.0, 6.0)
        ),
        "faucet_white": make_mat(
            "M_Faucet_EpoxyWhite", base_color=(0.76, 0.77, 0.785, 1.0),
            metallic=0.04, roughness=0.10, coat=0.90, coat_rough=0.035
        ),
        "faucet_knob": make_mat(
            "M_Faucet_Knob", base_color=(0.30, 0.33, 0.36, 1.0),
            rough_tex="rubber_nylon_rough.png", norm_tex="rubber_nylon_norm.png", norm_strength=0.36, uv_scale=(16.0, 16.0)
        ),
        "faucet_blue": make_mat("M_Faucet_IndexBlue", base_color=(0.04, 0.28, 0.76, 1.0), roughness=0.22, coat=0.65),
        "faucet_green": make_mat("M_Faucet_IndexGreen", base_color=(0.05, 0.48, 0.24, 1.0), roughness=0.22, coat=0.65),
        "cubby_lav": make_mat(
            "M_Cubby_Lavender", base_color=(0.14, 0.135, 0.225, 1.0),
            roughness=0.72, norm_tex="powder_steel_norm.png", norm_strength=0.22, uv_scale=(5.0, 5.0)
        ),
        "stool_seat": make_mat(
            "M_Stool_Seat", base_color=(0.19, 0.18, 0.275, 1.0),
            rough_tex="leather_seat_rough.png", norm_tex="leather_seat_norm.png",
            norm_strength=0.48, coat=0.10, coat_rough=0.32, uv_scale=(10.0, 10.0)
        ),
        "vent_charcoal": make_mat(
            "M_Vent_Charcoal", base_color=(0.022, 0.028, 0.040, 1.0),
            metallic=0.10, rough_tex="powder_steel_rough.png", norm_tex="powder_steel_norm.png", norm_strength=0.32, uv_scale=(6.0, 6.0)
        ),
        "vent_plate": make_mat(
            "M_Socket_ABS_White", base_color=(0.64, 0.64, 0.625, 1.0),
            rough_tex="plastic_pp_rough.png", norm_tex="plastic_pp_norm.png", norm_strength=0.22, uv_scale=(16.0, 16.0)
        ),
        "vent_screen": make_mat(
            "M_Vent_DisplayLCD", albedo_tex="decal_vent_display.png",
            roughness=0.12, coat=0.75, coat_rough=0.04, emit_tex="decal_vent_display.png", emit_strength=1.20
        ),
        "vent_led": make_mat("M_Vent_LED", base_color=(0.12, 0.96, 0.44, 1.0), roughness=0.18, emit_strength=2.8),
        "vent_red": make_mat("M_Vent_SwitchRed", base_color=(0.68, 0.07, 0.07, 1.0), roughness=0.28, coat=0.42),
        "ceramic_white": make_mat(
            "M_Ceramic_White", base_color=(0.68, 0.67, 0.63, 1.0),
            rough_tex="rubber_nylon_rough.png", norm_tex="rubber_nylon_norm.png", norm_strength=0.44, uv_scale=(16.0, 16.0)
        ),
        "wire_gauze": make_mat(
            "M_Wire_Gauze", albedo_tex="wire_gauze_albedo.png",
            metallic=0.62, roughness=0.42, norm_tex="wire_gauze_norm.png",
            norm_strength=0.88, uv_scale=(1.0, 1.0), use_alpha_blend=False, alpha_from_albedo=True
        ),

        # --- FULL CLASSROOM ARCHITECTURAL & ENVIRONMENTAL SHELL MATERIALS ---
        "room_floor": make_mat(
            "M_Room_FloorTile", albedo_tex="floor_tile_albedo.png",
            rough_tex="floor_tile_rough.png", norm_tex="floor_tile_norm.png",
            norm_strength=0.65, uv_scale=(1.0, 1.0)
        ),
        "room_wall": make_mat("M_Room_Wall", base_color=(0.74, 0.75, 0.73, 1.0), roughness=0.90),
        "room_wall_wainscot": make_mat("M_Room_Wainscot", base_color=(0.64, 0.66, 0.65, 1.0), roughness=0.78),
        "room_baseboard": make_mat("M_Room_Baseboard", base_color=(0.045, 0.052, 0.062, 1.0), roughness=0.62),
        "room_ceiling": make_mat("M_Room_Ceiling", base_color=(0.80, 0.81, 0.80, 1.0), roughness=0.90),
        "room_ceil_grid": make_mat("M_Room_CeilGrid", base_color=(0.48, 0.50, 0.52, 1.0), metallic=0.35, roughness=0.48),
        "room_led": make_mat("M_Room_LED_Panel", base_color=(0.98, 0.99, 1.0, 1.0), roughness=0.12, emit_strength=14.0),
        "room_win_frame": make_mat("M_Room_WindowFrame", base_color=(0.032, 0.038, 0.048, 1.0), metallic=0.45, roughness=0.36),
        "room_win_glass": make_mat("M_Room_WindowDaylight", base_color=(0.88, 0.93, 0.99, 1.0), roughness=0.06, emit_strength=6.5),
        "room_curtain": make_mat(
            "M_Room_Curtain", albedo_tex="curtain_pleat_albedo.png",
            norm_tex="curtain_pleat_norm.png", norm_strength=0.65, roughness=0.88, uv_scale=(2.0, 1.0)
        ),
        "room_cab_alum": make_mat("M_Room_CabinetAlum", base_color=(0.56, 0.58, 0.61, 1.0), metallic=0.78, roughness=0.34),
        "room_cab_body": make_mat("M_Room_CabinetBody", base_color=(0.66, 0.68, 0.70, 1.0), roughness=0.58),
        "room_cab_glass": make_mat(
            "M_Room_CabinetGlass", base_color=(0.88, 0.94, 0.94, 1.0), roughness=0.08, alpha=0.26, use_alpha_blend=True
        ),
        "room_bin_blue": make_mat("M_Room_BinBlue", base_color=(0.025, 0.14, 0.52, 1.0), roughness=0.44, coat=0.18),
        "room_blackboard": make_mat("M_Room_Blackboard", albedo_tex="blackboard_albedo.png", roughness=0.78),
        "room_whiteboard": make_mat("M_Room_Whiteboard", base_color=(0.82, 0.84, 0.85, 1.0), roughness=0.18, coat=0.60),
        "room_podium_wood": make_mat("M_Room_PodiumWood", base_color=(0.36, 0.25, 0.16, 1.0), roughness=0.55),
        "room_door": make_mat("M_Room_Door", base_color=(0.30, 0.34, 0.38, 1.0), roughness=0.48),
        "room_poster": make_mat("M_Room_SafetyPoster", albedo_tex="safety_poster_albedo.png", roughness=0.42),
        # Lightweight placeholder island materials (matching Ref 4 color palette cleanly!)
        "ph_glass": make_mat("M_PH_TableGlass", base_color=(0.24, 0.39, 0.40, 1.0), roughness=0.08, coat=0.90, coat_rough=0.04),
        "ph_frame": make_mat("M_PH_AlumFrame", base_color=(0.28, 0.30, 0.33, 1.0), metallic=0.68, roughness=0.34),
        "ph_sink_black": make_mat("M_PH_SinkBlack", base_color=(0.012, 0.014, 0.018, 1.0), roughness=0.42),
        "ph_sink_door": make_mat("M_PH_SinkDoor", base_color=(0.21, 0.225, 0.245, 1.0), metallic=0.08, roughness=0.32, coat=0.25),
        "ph_vent_white": make_mat("M_PH_VentWhite", base_color=(0.68, 0.69, 0.70, 1.0), roughness=0.34, coat=0.25),
        "ph_vent_dark": make_mat("M_PH_VentDark", base_color=(0.030, 0.036, 0.048, 1.0), roughness=0.45),
        "ph_chrome": make_mat("M_PH_StoolChrome", base_color=(0.55, 0.58, 0.62, 1.0), metallic=0.95, roughness=0.08),
    }


# =============================================================================
# 2. THREE FOCUS METAL STRUCTURAL UPGRADES (Table Frame / Sink Sheet-Metal / Stools)
# =============================================================================
def _upgrade_grooved_leg_materials(obj, M):
    """
    Assigns bare brushed anodized aluminum (`M_Alum_Anodized_Leg`) to outer vertical leg surfaces
    and recessed dark aluminum (`M_Alum_Groove_Shadow`) to the inner longitudinal extrusion flute channels,
    giving crisp Ref-4 extruded metal depth!
    """
    me = obj.data
    me.materials.clear()
    me.materials.append(M["alum_leg"])     # slot 0
    me.materials.append(M["alum_groove"])  # slot 1
    # Check face center radial distance on X/Y: recessed groove faces sit inset by 3.5 mm from ±0.028 / ±0.022
    for poly in me.polygons:
        c = poly.center
        ax, ay = abs(c.x), abs(c.y)
        in_x_groove = (ay > 0.017 and ay < 0.0215 and ax < 0.012)
        in_y_groove = (ax > 0.0235 and ax < 0.0275 and ay < 0.008)
        poly.material_index = 1 if (in_x_groove or in_y_groove) else 0
    me.update()


def upgrade_stage04a_hero_metals(M, c_hero):
    """
    Upgrades Hero Island base equipment with strict 5-tier metal/coating separation,
    outer leg-to-apron L-bracket gussets + exposed stainless hex bolts, and folded sheet-metal
    sink cabinet bevels & 3mm crisp dark door seams!
    """
    H = s2.CONFIRMED_FROM_PHOTO["table_h"]
    W = s2.CONFIRMED_FROM_PHOTO["table_w"]
    D = s2.CONFIRMED_FROM_PHOTO["table_d"]

    for obj in list(c_hero.objects):
        if obj.type != "MESH":
            continue
        nm = obj.name
        if "_Hood_Collar" in nm or "_Hood_Rib_" in nm:
            obj.data.materials.clear(); obj.data.materials.append(M["hood_collar_white"])
        elif nm == "Faucet_Valve_R_IndexCap":
            obj.data.materials.clear(); obj.data.materials.append(M["faucet_green"])
        elif "_SpecPlate" in nm:
            par, loc = obj.parent, obj.location.copy()
            bpy.data.objects.remove(obj, do_unlink=True)
            s3._make_cyl_decal_wrap(nm, s2.CONFIRMED_FROM_PHOTO["arm_tube_r"] + 0.0008, 0.070,
                                    M["arm_label"], c_hero, par, loc, yaw_deg=0.0, segs=28)
        elif nm.startswith("Vent_CtrlScreen_"):
            par, loc = obj.parent, obj.location.copy()
            is_front = nm.endswith("_F")
            loc.y += (-0.0035 if is_front else 0.0035)
            bpy.data.objects.remove(obj, do_unlink=True)
            s3._make_planar_decal_quad(nm, 0.122, 0.050, M["vent_screen"], c_hero, par, loc, face_minus_y=is_front)
        elif "_UpperCollar" in nm:
            s2.add_cyl(f"{nm}_SeamRing", s2.CONFIRMED_FROM_PHOTO["arm_tube_r"] + 0.0025,
                       s2.CONFIRMED_FROM_PHOTO["arm_tube_r"] + 0.0025, 0.003,
                       M["arm_seam_ao"], c_hero, obj.parent,
                       loc=(obj.location.x, obj.location.y, obj.location.z - 0.012), segs=24)
        # --- Table vertical grooved aluminum legs (Tier 2 bare brushed anodized aluminum!) ---
        elif "_Leg_" in nm and not any(k in nm for k in ("CapTop", "CapBot", "FootPad", "FootStem", "FootNut")):
            _upgrade_grooved_leg_materials(obj, M)
        # --- Table aprons & tie beams (Tier 4 dielectric powder-coated steel + WeightedNormal!) ---
        elif any(tag in nm for tag in ("_ApronF", "_ApronB", "_SideTop_", "_SideTie_")):
            obj.data.materials.clear(); obj.data.materials.append(M["steel_frame"])
            if not any(md.type == "WEIGHTED_NORMAL" for md in obj.modifiers):
                wn = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL"); wn.keep_sharp = True
        # --- Occluded under-table cross-rails & brackets (Dark powder-coated steel + WeightedNormal!) ---
        elif any(tag in nm for tag in ("_UnderRail_", "_Gusset_", "_CubbyRail_")):
            obj.data.materials.clear(); obj.data.materials.append(M["table_underside"])
            if not any(md.type == "WEIGHTED_NORMAL" for md in obj.modifiers):
                wn = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL"); wn.keep_sharp = True
        elif any(tag in nm for tag in ("_CubbyBot", "_CubbyBack", "_CubbyWall_")):
            if not any(md.type == "WEIGHTED_NORMAL" for md in obj.modifiers):
                wn = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL"); wn.keep_sharp = True
        # --- Sink cabinet sheet-metal fold upgrades (Tier 5 baked enamel + crisp 3.2mm fold bevel + WeightedNormal!) ---
        elif nm.startswith(("Sink_SidePanel_", "Sink_DoorFront", "Sink_DoorBack")):
            obj.data.materials.clear(); obj.data.materials.append(M["sink_door"])
            for md in obj.modifiers:
                if md.type == "BEVEL":
                    md.width = 0.0032
                    md.segments = 3
            if not any(md.type == "WEIGHTED_NORMAL" for md in obj.modifiers):
                wn = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL"); wn.keep_sharp = True

    # Upgrade both student tables to approved Stage 3 3-layer tempered glass + add precision leg-to-apron brackets & bolts!
    lx = W / 2 - 0.052
    ly = D / 2 - 0.048
    for st_name in ("Station_L", "Station_R"):
        troot = bpy.data.objects.get(st_name)
        if not troot:
            continue
        s3._build_layered_glass_tabletop(troot, st_name, M, c_hero)
        # Add clean industrial steel L-bracket flanges & exposed stainless socket-head bolts at leg-apron & tie-bar joints!
        for sx in (-1, 1):
            for sy in (-1, 1):
                # Top leg-to-apron dark reveal gasket + exposed side stainless fastener bolts
                s2.add_box(f"{st_name}_JointSeam_{sx}_{sy}", (0.060, 0.048, 0.0028), M["glass_reveal"], c_hero, troot,
                           loc=(sx * lx, sy * ly, H - 0.0365), bevel_w=0.0)
                s2.add_hex_bolt(f"{st_name}_ApronBoltF_{sx}_{sy}", 0.0042, 0.0035, M["hardware_metal"], c_hero, troot,
                                loc=(sx * (lx - 0.042), sy * (ly + 0.016), H - 0.056), rot=(math.radians(90), 0, 0))
                # Lower tie-bar corner reinforcement bracket + stainless bolt
                s2.add_box(f"{st_name}_TieBracket_{sx}_{sy}", (0.034, 0.022, 0.038), M["steel_frame"], c_hero, troot,
                           loc=(sx * lx, sy * (ly - 0.032), 0.148), bevel_w=0.0018, bevel_segs=2, weighted_normal=True)
                s2.add_hex_bolt(f"{st_name}_TieBolt_{sx}_{sy}", 0.0038, 0.003, M["hardware_metal"], c_hero, troot,
                                loc=(sx * (lx + 0.018), sy * (ly - 0.032), 0.148), rot=(0, math.radians(90), 0))

    # Sink Cabinet Corner Vertical Aluminum Stile Beads (matches Ref 4's crisp metal sink pillar corners!)
    sroot = bpy.data.objects.get("Sink_Cabinet")
    if sroot:
        sw = s2.CONFIRMED_FROM_PHOTO["sink_w"]
        sd = s2.CONFIRMED_FROM_PHOTO["sink_d"]
        plinth_h = 0.072
        body_h = s2.CONFIRMED_FROM_PHOTO["sink_h"] - 0.028 - 0.145 - plinth_h
        body_zc = plinth_h + body_h * 0.5
        for sx in (-1, 1):
            for sy in (-1, 1):
                s2.add_box(f"Sink_CornerStile_{sx}_{sy}", (0.014, 0.014, body_h + 0.002), M["alum_leg"], c_hero, sroot,
                           loc=(sx * (sw * 0.5 - 0.004), sy * (sd * 0.5 - 0.006), body_zc),
                           bevel_w=0.0022, bevel_segs=2, weighted_normal=True)
        # Crisp dark 3mm shadow reveal frame around front door perimeter
        s2.add_box("Sink_FrontDoorShadowFrame", (sw - 0.018, 0.004, body_h - 0.002), M["glass_reveal"], c_hero, sroot,
                   loc=(0, -sd * 0.5 + 0.018, body_zc), bevel_w=0.0)


# =============================================================================
# 3. FULL 10.20m x 12.00m x 3.28m REAL CLASSROOM SHELL (Stage 4A)
# =============================================================================
def _add_uv_plane(name, w, d, mat, col, parent, loc, rot=(0, 0, 0), uv_repeat=(1.0, 1.0)):
    bm = bmesh.new()
    uv = bm.loops.layers.uv.verify()
    hw, hd = w * 0.5, d * 0.5
    f = bm.faces.new([
        bm.verts.new((-hw, -hd, 0)),
        bm.verts.new(( hw, -hd, 0)),
        bm.verts.new(( hw,  hd, 0)),
        bm.verts.new((-hw,  hd, 0)),
    ])
    for lp, (u, v) in zip(f.loops, ((0, 0), (uv_repeat[0], 0), (uv_repeat[0], uv_repeat[1]), (0, uv_repeat[1]))):
        lp[uv].uv = (u, v)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    me.update()
    o = bpy.data.objects.new(name, me)
    o.location = loc; o.rotation_euler = rot; o.parent = parent
    col.objects.link(o)
    return o


def _build_placeholder_island(name, M, col, parent, loc):
    """
    Ultra-lightweight (~420 tris) color-matched environmental placeholder island matching Ref 4 exact palette
    for the other 7 classroom slots — gives real depth in eye-level walkthroughs, glass planar reflections,
    and chrome stool CubeCamera probes without bloating scene polygon budget!
    """
    pr = s2._empty(name, col, parent=parent, loc=loc)
    tw, td, th = 1.24, 0.62, 0.78
    sw, sd, sh = 0.48, 0.64, 0.80
    off = sw * 0.5 + tw * 0.5

    # Two student tables (glass top + charcoal bumper + 4 slender aluminum legs + apron + cubby hint)
    for side, sx in (("L", -off), ("R", off)):
        s2.add_box(f"{name}_Top_{side}", (tw - 0.008, td - 0.008, 0.014), M["ph_glass"], col, pr,
                   loc=(sx, 0, th - 0.007), bevel_w=0.0)
        s2.add_box(f"{name}_Bumper_{side}", (tw, td, 0.024), M["rubber_trim"], col, pr,
                   loc=(sx, 0, th - 0.026), bevel_w=0.0)
        s2.add_box(f"{name}_Apron_{side}", (tw - 0.08, td - 0.10, 0.045), M["ph_frame"], col, pr,
                   loc=(sx, 0, th - 0.060), bevel_w=0.0)
        s2.add_box(f"{name}_Cubby_{side}", (tw - 0.24, 0.32, 0.090), M["cubby_lav"], col, pr,
                   loc=(sx, 0.02, th - 0.130), bevel_w=0.0)
        for lx in (-1, 1):
            for ly in (-1, 1):
                s2.add_box(f"{name}_Leg_{side}_{lx}_{ly}", (0.052, 0.042, th - 0.036), M["ph_frame"], col, pr,
                           loc=(sx + lx * (tw * 0.5 - 0.052), ly * (td * 0.5 - 0.048), (th - 0.036) * 0.5), bevel_w=0.0)
        # 2 lightweight stools tucked underneath (seat + chrome stem + ring hint)
        for st_i, dx in enumerate((-0.29, 0.29)):
            s2.add_cyl(f"{name}_StSeat_{side}_{st_i}", 0.155, 0.155, 0.034, M["stool_seat"], col, pr,
                       loc=(sx + dx, -0.18, 0.46), segs=12)
            s2.add_cyl(f"{name}_StStem_{side}_{st_i}", 0.020, 0.020, 0.32, M["ph_chrome"], col, pr,
                       loc=(sx + dx, -0.18, 0.28), segs=8)
            s2.add_cyl(f"{name}_StBase_{side}_{st_i}", 0.20, 0.20, 0.018, M["ph_chrome"], col, pr,
                       loc=(sx + dx, -0.18, 0.09), segs=10)

    # Central dark sink pillar + baked-enamel grey cabinet door + white gooseneck faucet silhouette
    s2.add_box(f"{name}_SinkTop", (sw, sd, 0.17), M["ph_sink_black"], col, pr, loc=(0, 0, sh - 0.085), bevel_w=0.0)
    s2.add_box(f"{name}_SinkBody", (sw - 0.01, sd - 0.01, 0.56), M["ph_sink_door"], col, pr, loc=(0, 0, 0.072 + 0.28), bevel_w=0.0)
    s2.add_box(f"{name}_SinkPlinth", (sw - 0.04, sd - 0.06, 0.072), M["ph_sink_black"], col, pr, loc=(0, 0, 0.036), bevel_w=0.0)
    s2.add_cyl(f"{name}_FaucetStem", 0.014, 0.014, 0.32, M["faucet_white"], col, pr, loc=(0, 0.22, sh + 0.16), segs=8)

    # Overhead trapezoidal vent box + vertical ceiling duct + 4 PROPERLY CONNECTED 2-segment articulated arms (ZERO floating sticks!)
    vz = 2.68
    s2.add_box(f"{name}_VentBox", (1.88, 0.42, 0.24), M["ph_vent_white"], col, pr, loc=(0, 0, vz), bevel_w=0.0)
    s2.add_box(f"{name}_VentBand", (1.82, 0.432, 0.095), M["ph_vent_dark"], col, pr, loc=(0, 0, vz - 0.01), bevel_w=0.0)
    s2.add_box(f"{name}_VentDuct", (0.38, 0.24, 0.48), M["ph_vent_white"], col, pr, loc=(0, 0, 3.04), bevel_w=0.0)
    for ai, (ax, dx1, dy1, dx2, dy2, zh) in enumerate((
        (-0.78, -0.22, -0.06, -0.34, -0.10, 1.66),
        (-0.36, -0.14,  0.08, -0.20,  0.14, 1.76),
        ( 0.36,  0.16, -0.08,  0.24, -0.12, 1.70),
        ( 0.78,  0.24,  0.05,  0.34,  0.08, 1.68),
    )):
        p0 = (ax, 0.0, 2.56)
        p1 = (ax, 0.0, 2.38)
        p2 = (ax + dx1, dy1, 2.02)
        p3 = (ax + dx2, dy2, zh + 0.07)
        s2.add_seg(f"{name}_ArmS0_{ai}", p0, p1, 0.028, M["ph_vent_white"], col, pr, segs=8)
        s2.add_seg(f"{name}_ArmS1_{ai}", p1, p2, 0.026, M["ph_frame"], col, pr, segs=8)
        s2.add_seg(f"{name}_ArmS2_{ai}", p2, p3, 0.024, M["ph_vent_white"], col, pr, segs=8)
        # Compact dark joint collars at p1 & p2 so background arms read as genuine FUMEX silhouettes!
        s2.add_cyl(f"{name}_ArmJ1_{ai}", 0.036, 0.036, 0.06, M["ph_vent_dark"], col, pr, loc=p1, rot=(math.radians(90), 0, 0), segs=8)
        s2.add_cyl(f"{name}_ArmJ2_{ai}", 0.034, 0.034, 0.055, M["ph_vent_dark"], col, pr, loc=p2, rot=(math.radians(90), 0, 0), segs=8)
        # Connected translucent dome hood right at endpoint p3!
        s2.add_cyl(f"{name}_ArmCollar_{ai}", 0.038, 0.038, 0.04, M["ph_vent_white"], col, pr, loc=p3, segs=8)
        s2.add_cyl(f"{name}_ArmHood_{ai}", 0.155, 0.042, 0.12, M["room_cab_glass"], col, pr, loc=(p3[0], p3[1], zh), segs=12)
    return pr


def build_stage04a_classroom_shell(M, col):
    """
    Full 10.20 m x 12.00 m x 3.28 m real middle-school chemistry laboratory shell
    aligned to Stage 1 + Stage 2 zero-error closure (`0.44 + 0.92 + 2.96 + 1.50 + 2.96 + 1.42 = 10.200 m`).
    """
    rroot = s2._empty("Classroom_Shell_1020x1200", col, loc=(0, 0, 0))
    x0, x1 = ROOM_CFG["x_min"], ROOM_CFG["x_max"]
    y0, y1 = ROOM_CFG["y_min"], ROOM_CFG["y_max"]
    W_room = x1 - x0   # 10.20 m
    D_room = y1 - y0   # 12.00 m
    H_room = ROOM_CFG["h"]  # 3.28 m
    yc = (y0 + y1) * 0.5    # +0.60 m

    # 1. 600x600 mm Warm Sandy-Beige Ceramic Tile Floor (exact 1.20m tile texture = 2x2 tiles -> 8.5 x 10.0 repeats!)
    _add_uv_plane("Room_Floor", W_room, D_room, M["room_floor"], col, rroot,
                  loc=(0, yc, 0.0), uv_repeat=(W_room / 1.20, D_room / 1.20))

    # 2. Ceiling (Z = 3.28 m) + 600x600 mm Aluminum Grid + 3x5 Recessed LED Panel Array (Ref 4!)
    _add_uv_plane("Room_Ceiling", W_room, D_room, M["room_ceiling"], col, rroot,
                  loc=(0, yc, H_room), rot=(math.pi, 0, 0), uv_repeat=(1, 1))
    for gx in [x0 + 0.60 * i for i in range(1, 17)]:
        s2.add_box(f"CeilGridX_{gx:.2f}", (0.022, D_room, 0.012), M["room_ceil_grid"], col, rroot,
                   loc=(gx, yc, H_room - 0.006), bevel_w=0.0)
    for gy in [y0 + 0.60 * j for j in range(1, 20)]:
        s2.add_box(f"CeilGridY_{gy:.2f}", (W_room, 0.022, 0.012), M["room_ceil_grid"], col, rroot,
                   loc=(0, gy, H_room - 0.006), bevel_w=0.0)
    for lx in (-2.70, 0.00, 2.70):
        for ly in (-3.60, -1.80, 0.00, 1.80, 3.60, 5.10):
            s2.add_box(f"LED_Frame_{lx:.1f}_{ly:.1f}", (0.62, 1.22, 0.018), M["room_win_frame"], col, rroot,
                       loc=(lx, ly, H_room - 0.010), bevel_w=0.0)
            _add_uv_plane(f"LED_Panel_{lx:.1f}_{ly:.1f}", 0.56, 1.16, M["room_led"], col, rroot,
                          loc=(lx, ly, H_room - 0.021), rot=(math.pi, 0, 0))

    # 3. Four Perimeter Architectural Walls + Baseboards + Wainscot
    # Front wall (Y = +6.60, faces -Y)
    _add_uv_plane("Wall_Front", W_room, H_room, M["room_wall"], col, rroot,
                  loc=(0, y1, H_room * 0.5), rot=(math.pi * 0.5, 0, 0))
    # Rear wall (Y = -5.40, faces +Y)
    _add_uv_plane("Wall_Rear", W_room, H_room, M["room_wall"], col, rroot,
                  loc=(0, y0, H_room * 0.5), rot=(-math.pi * 0.5, 0, 0))
    # Right wall (X = +5.10, faces -X)
    _add_uv_plane("Wall_Right", D_room, H_room, M["room_wall"], col, rroot,
                  loc=(x1, yc, H_room * 0.5), rot=(math.pi * 0.5, 0, -math.pi * 0.5))
    # Dark baseboards around Front, Rear, Right walls
    s2.add_box("Baseboard_Front", (W_room, 0.02, 0.11), M["room_baseboard"], col, rroot, loc=(0, y1 - 0.01, 0.055), bevel_w=0.0)
    s2.add_box("Baseboard_Rear",  (W_room, 0.02, 0.11), M["room_baseboard"], col, rroot, loc=(0, y0 + 0.01, 0.055), bevel_w=0.0)
    s2.add_box("Baseboard_Right", (0.02, D_room, 0.11), M["room_baseboard"], col, rroot, loc=(x1 - 0.01, yc, 0.055), bevel_w=0.0)
    s2.add_box("Wainscot_Right",  (0.018, D_room, 0.032), M["room_wall_wainscot"], col, rroot, loc=(x1 - 0.009, yc, 1.25), bevel_w=0.0)

    # 4. Left Window Wall (X = -5.10) with Real Black-Framed Daylight Windows, Pleated Cream Curtains & Pillar Poster (Ref 4!)
    # Lower dado wall (Z = 0..0.92), upper lintel wall (Z = 2.94..3.28), corner & structural piers
    s2.add_box("Wall_Left_Dado",   (0.16, D_room, 0.92), M["room_wall"], col, rroot, loc=(x0 - 0.08, yc, 0.46), bevel_w=0.0)
    s2.add_box("Wall_Left_Lintel", (0.16, D_room, 0.34), M["room_wall"], col, rroot, loc=(x0 - 0.08, yc, 3.11), bevel_w=0.0)
    for py0, py1 in ((-5.40, -4.60), (-0.05, 0.56), (5.50, 6.60)):
        s2.add_box(f"Wall_Left_Pier_{py0:.1f}", (0.28, py1 - py0, H_room), M["room_wall"], col, rroot,
                   loc=(x0 + 0.06, (py0 + py1) * 0.5, H_room * 0.5), bevel_w=0.0)
    # Safety rules poster mounted on the central structural pillar (matches Ref 4 exact!)
    _add_uv_plane("LeftPillar_SafetyPoster", 0.52, 0.72, M["room_poster"], col, rroot,
                  loc=(x0 + 0.205, 0.255, 1.72), rot=(math.pi * 0.5, 0, math.pi * 0.5))

    # Large Black-Framed Daylight Window Bays + Pleated Light-Cream Drapery Curtains (Ref 4!)
    win_spans = [(-4.60, -0.05), (0.56, 5.50)]
    for wi, (wy0, wy1) in enumerate(win_spans):
        ww = wy1 - wy0
        wyc = (wy0 + wy1) * 0.5
        wh = 2.02
        wzc = 1.93
        # Glowing daylight window glass pane
        _add_uv_plane(f"Win_Glass_{wi}", ww - 0.06, wh - 0.06, M["room_win_glass"], col, rroot,
                      loc=(x0 - 0.08, wyc, wzc), rot=(math.pi * 0.5, 0, math.pi * 0.5))
        # Black aluminum perimeter frame & vertical/horizontal mullions
        s2.add_box(f"Win_TopF_{wi}", (0.08, ww, 0.055), M["room_win_frame"], col, rroot, loc=(x0 - 0.04, wyc, 2.93), bevel_w=0.0)
        s2.add_box(f"Win_BotF_{wi}", (0.12, ww, 0.055), M["room_win_frame"], col, rroot, loc=(x0 - 0.02, wyc, 0.92), bevel_w=0.0)
        s2.add_box(f"Win_Transom_{wi}", (0.06, ww, 0.040), M["room_win_frame"], col, rroot, loc=(x0 - 0.04, wyc, 2.38), bevel_w=0.0)
        n_mull = 4
        for mi in range(n_mull + 1):
            my = wy0 + ww * (mi / float(n_mull))
            s2.add_box(f"Win_Mull_{wi}_{mi}", (0.06, 0.045, wh), M["room_win_frame"], col, rroot,
                       loc=(x0 - 0.04, my, wzc), bevel_w=0.0)
        # Pleated cream curtains hanging naturally on upper/rear sections (leaving center sunlit bays open!)
        if wi == 0:
            # Rear window bay: cream curtains drawn above the 5-bay cabinets (exact Ref 4!)
            _add_uv_plane("Curtain_RearBay", ww - 0.08, 2.15, M["room_curtain"], col, rroot,
                          loc=(x0 + 0.04, wyc, 1.98), rot=(math.pi * 0.5, 0, math.pi * 0.5), uv_repeat=(3.0, 1.0))
        else:
            # Front window bay: side pleated drapery panels framing bright daylight view!
            for side_c, cy_c in (("L", wy0 + 0.42), ("R", wy1 - 0.42)):
                _add_uv_plane(f"Curtain_Front_{side_c}", 0.78, 2.18, M["room_curtain"], col, rroot,
                              loc=(x0 + 0.05, cy_c, 1.96), rot=(math.pi * 0.5, 0, math.pi * 0.5), uv_repeat=(0.8, 1.0))

    # 5. Left-Wall 5-Bay HOLLOW Aluminum-Glass Instrument Cabinets w/ Visible Blue Storage Bins (Ref 4!)
    cab_w, cab_d, cab_h = 0.84, 0.44, 2.06
    for ci in range(5):
        cy = -4.42 + ci * (cab_w + 0.012)
        cx = x0 + cab_d * 0.5
        # Hollow U-carcass (back panel + top + bottom + 2 side panels -> OPEN on +X front behind clear glass!)
        s2.add_box(f"Cab_Back_{ci}", (0.02, cab_w - 0.01, cab_h), M["room_cab_body"], col, rroot,
                   loc=(x0 + 0.01, cy, cab_h * 0.5), bevel_w=0.0)
        s2.add_box(f"Cab_Top_{ci}", (cab_d, cab_w - 0.01, 0.024), M["room_cab_body"], col, rroot,
                   loc=(cx, cy, cab_h - 0.012), bevel_w=0.0)
        s2.add_box(f"Cab_Bot_{ci}", (cab_d, cab_w - 0.01, 0.040), M["room_cab_body"], col, rroot,
                   loc=(cx, cy, 0.020), bevel_w=0.0)
        for sy in (-1, 1):
            s2.add_box(f"Cab_Side_{ci}_{sy}", (cab_d, 0.020, cab_h), M["room_cab_body"], col, rroot,
                       loc=(cx, cy + sy * (cab_w * 0.5 - 0.010), cab_h * 0.5), bevel_w=0.0)
        # Aluminum vertical & horizontal door stiles
        for sy in (-1, 1):
            s2.add_box(f"Cab_Stile_{ci}_{sy}", (0.026, 0.032, cab_h), M["room_cab_alum"], col, rroot,
                       loc=(x0 + cab_d - 0.013, cy + sy * (cab_w * 0.5 - 0.016), cab_h * 0.5), bevel_w=0.0)
        for sz in (0.03, 0.96, cab_h - 0.02):
            s2.add_box(f"Cab_Rail_{ci}_{sz:.2f}", (0.026, cab_w, 0.032), M["room_cab_alum"], col, rroot,
                       loc=(x0 + cab_d - 0.013, cy, sz), bevel_w=0.0)
        # Semi-transparent cabinet glass front revealing shelves & blue storage bins!
        _add_uv_plane(f"Cab_Glass_{ci}", cab_w - 0.06, cab_h - 0.08, M["room_cab_glass"], col, rroot,
                      loc=(x0 + cab_d - 0.002, cy, cab_h * 0.5), rot=(math.pi * 0.5, 0, math.pi * 0.5))
        # Shelves + iconic Ref-4 royal-blue lab storage bins inside!
        for sh_z in (0.52, 0.98, 1.44):
            s2.add_box(f"Cab_Shelf_{ci}_{sh_z:.2f}", (cab_d - 0.06, cab_w - 0.05, 0.018), M["room_cab_alum"], col, rroot,
                       loc=(cx, cy, sh_z), bevel_w=0.0)
            for bx in (-0.20, 0.18):
                if (ci + int(sh_z * 10) + (1 if bx > 0 else 0)) % 3 != 0:
                    s2.add_box(f"Cab_Bin_{ci}_{sh_z:.2f}_{bx:.2f}", (0.28, 0.24, 0.14), M["room_bin_blue"], col, rroot,
                               loc=(cx + 0.02, cy + bx, sh_z + 0.08), bevel_w=0.0)

    # 6. Front Teaching Wall (Y = +6.60): Sliding Green Blackboard + Centered Interactive Whiteboard + Teacher Podium!
    s2.add_box("Front_BlackboardFrame", (4.30, 0.06, 1.38), M["room_win_frame"], col, rroot, loc=(0, y1 - 0.03, 1.72), bevel_w=0.0)
    _add_uv_plane("Front_Blackboard", 4.18, 1.28, M["room_blackboard"], col, rroot,
                  loc=(0, y1 - 0.062, 1.72), rot=(math.pi * 0.5, 0, 0))
    s2.add_box("Front_WhiteboardBezel", (2.06, 0.04, 1.20), M["room_win_frame"], col, rroot, loc=(0, y1 - 0.085, 1.72), bevel_w=0.0)
    _add_uv_plane("Front_Whiteboard", 1.96, 1.10, M["room_whiteboard"], col, rroot,
                  loc=(0, y1 - 0.107, 1.72), rot=(math.pi * 0.5, 0, 0))
    # Teacher Demo Desk at Y = +4.79
    s2.add_box("Teacher_DeskTop", (2.42, 0.80, 0.038), M["ph_sink_black"], col, rroot, loc=(0, 4.79, 0.84), bevel_w=0.0)
    s2.add_box("Teacher_DeskBody", (2.34, 0.72, 0.82), M["room_podium_wood"], col, rroot, loc=(0, 4.79, 0.41), bevel_w=0.0)

    # 7. Rear Wall Entrance Door & Notice Board (Y = -5.40)
    s2.add_box("Rear_DoorFrame", (1.12, 0.08, 2.22), M["room_win_frame"], col, rroot, loc=(3.65, y0 + 0.04, 1.11), bevel_w=0.0)
    s2.add_box("Rear_DoorLeaf",  (1.00, 0.05, 2.14), M["room_door"], col, rroot, loc=(3.65, y0 + 0.05, 1.07), bevel_w=0.0)
    s2.add_box("Rear_NoticeBoard", (1.80, 0.03, 1.10), M["room_cab_alum"], col, rroot, loc=(-0.50, y0 + 0.02, 1.62), bevel_w=0.0)

    # 8. 7 Lightweight Color-Matched Environmental Placeholder Islands (leaving Hero Slot Col 2, Row 1 OPEN!)
    for ci, cx in enumerate(ROOM_CFG["col_xs"]):
        for ri, ry in enumerate(ROOM_CFG["row_ys"]):
            if (ci, ri) == ROOM_CFG["hero_slot"]:
                continue
            _build_placeholder_island(f"EnvIsland_C{ci + 1}_R{ri + 1}", M, col, rroot, loc=(cx, ry, 0.0))

    return rroot


# =============================================================================
# 4. CYCLES UNDER-TABLE AO BAKE (`uv1` `ao_underdesk.png`) + REAL CLASSROOM `room_env.hdr`
# =============================================================================
def _bake_underdesk_ao_uv1(scene, c_hero, c_room):
    """
    Creates clean non-overlapping UV channel `UVMap_AO` (`uv1` / `TEXCOORD_1`) on all table & sink
    structural meshes of Hero Island, bakes real Cycles Ambient Occlusion (`1024x1024`, distance=0.42m)
    with full occlusion from glass tabletops, stools & floor, and saves `textures/stage04a/ao_underdesk.png`!
    """
    ao_targets = []
    for o in c_hero.objects:
        if o.type != "MESH":
            continue
        nm = o.name
        if nm.startswith(("Station_L_", "Station_R_", "Sink_")) and not any(
            k in nm for k in ("GlassPlanar", "GlassEdgeRim", "Faucet_")
        ):
            ao_targets.append(o)

    if not ao_targets:
        return None

    # Create UVMap_AO on every target mesh & pack them jointly into [0,1]x[0,1] via smart_project!
    bpy.ops.object.select_all(action="DESELECT")
    for o in ao_targets:
        while len(o.data.uv_layers) < 2:
            o.data.uv_layers.new(name="UVMap_AO")
        o.data.uv_layers[1].name = "UVMap_AO"
        o.data.uv_layers.active_index = 1
        o.select_set(True)
    bpy.context.view_layer.objects.active = ao_targets[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.012)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Restore UV0 active for base textures, while UVMap_AO stays channel 1 for bake & glTF TEXCOORD_1!
    for o in ao_targets:
        o.data.uv_layers.active_index = 0

    # Prepare Cycles AO bake target image (1024x1024)
    img_name = "Stage04A_Underdesk_AO"
    if img_name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[img_name])
    ao_img = bpy.data.images.new(img_name, width=1024, height=1024, alpha=False)
    ao_img.colorspace_settings.name = "Non-Color"

    # Temporarily attach an unconnected ShaderNodeTexImage targeting ao_img on each material of ao_targets
    # using UVMap_AO so Cycles bakes cleanly onto UV1!
    added_nodes = []
    seen_mats = set()
    for o in ao_targets:
        o.data.uv_layers.active_index = 1  # Bake onto UVMap_AO!
        for m in o.data.materials:
            if not m or not m.use_nodes or m.name in seen_mats:
                continue
            seen_mats.add(m.name)
            nt = m.node_tree
            t_node = nt.nodes.new("ShaderNodeTexImage")
            t_node.image = ao_img
            uv_node = nt.nodes.new("ShaderNodeUVMap")
            uv_node.uv_map = "UVMap_AO"
            nt.links.new(uv_node.outputs["UV"], t_node.inputs["Vector"])
            for n in nt.nodes:
                n.select = False
            t_node.select = True
            nt.nodes.active = t_node
            added_nodes.append((nt, t_node, uv_node))

    # Configure clean, blotch-free Cycles AO bake (32 samples WITHOUT OIDN watercolor blotches + smooth filter!)
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = False
    if hasattr(scene.world, "light_settings"):
        scene.world.light_settings.distance = 0.36
    scene.render.bake.margin = 6
    scene.render.bake.use_clear = True

    # Ensure glass tabletops act as solid AO occluders during AO bake (otherwise sky ray passes through!)
    glass_mat = bpy.data.materials.get("M_Glass_Top")
    prev_trans = None
    if glass_mat and glass_mat.use_nodes:
        bsdf = [n for n in glass_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"][0]
        if "Transmission Weight" in bsdf.inputs:
            prev_trans = bsdf.inputs["Transmission Weight"].default_value
            bsdf.inputs["Transmission Weight"].default_value = 0.0

    # Temporarily hide room shell walls/ceiling EXCEPT floor so AO measures crisp local furniture & floor occlusion!
    hidden_room = []
    for o in c_room.objects:
        if o.name != "Room_Floor" and not o.hide_render:
            o.hide_render = True
            hidden_room.append(o)

    bpy.ops.object.select_all(action="DESELECT")
    for o in ao_targets:
        o.select_set(True)
    bpy.context.view_layer.objects.active = ao_targets[0]
    bpy.ops.object.bake(type="AO")

    # Restore glass transmission, room visibility, active UV0 & clean temporary bake nodes
    if prev_trans is not None and glass_mat:
        bsdf = [n for n in glass_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"][0]
        bsdf.inputs["Transmission Weight"].default_value = prev_trans
    for o in hidden_room:
        o.hide_render = False
    for nt, tn, uvn in added_nodes:
        nt.nodes.remove(tn)
        nt.nodes.remove(uvn)
    for o in ao_targets:
        o.data.uv_layers.active_index = 0

    # Gentle 3x3 smooth pass removes high-frequency Monte Carlo grain with ZERO OIDN watercolor blotches!
    import numpy as np
    px = np.array(ao_img.pixels[:], dtype=np.float32).reshape((1024, 1024, 4))
    rgb = px[:, :, :3]
    for _ in range(2):
        sm = (
            rgb * 4.0
            + (np.roll(rgb, 1, 0) + np.roll(rgb, -1, 0) + np.roll(rgb, 1, 1) + np.roll(rgb, -1, 1)) * 2.0
            + (np.roll(np.roll(rgb, 1, 0), 1, 1) + np.roll(np.roll(rgb, 1, 0), -1, 1)
               + np.roll(np.roll(rgb, -1, 0), 1, 1) + np.roll(np.roll(rgb, -1, 0), -1, 1))
        ) / 16.0
        # Preserve black background outside islands while smoothing inside baked islands cleanly
        mask = (rgb.mean(axis=2, keepdims=True) > 0.02).astype(np.float32)
        rgb = rgb * (1.0 - mask) + sm * mask
    px[:, :, :3] = np.clip(rgb, 0.0, 1.0)
    ao_img.pixels.foreach_set(px.ravel())

    ao_img.filepath_raw = AO_PATH
    ao_img.file_format = "PNG"
    ao_img.save()
    return AO_PATH


def _render_real_classroom_hdri(scene, c_hero):
    """
    Renders a genuine 360-degree equirectangular Cycles HDRI (`1024x512`, `room_env.hdr`)
    from INSIDE the real 10.20m x 12.00m x 3.28m classroom at the Hero Island position!
    """
    cam_data = bpy.data.cameras.new("HDRI_BakeCam")
    cam_data.type = "PANO"
    cam_data.panorama_type = "EQUIRECTANGULAR"
    cam_obj = bpy.data.objects.new("HDRI_BakeCam", cam_data)
    scene.collection.objects.link(cam_obj)
    cam_obj.location = (HERO_WORLD_LOC[0], HERO_WORLD_LOC[1], 1.32)
    cam_obj.rotation_euler = (math.pi * 0.5, 0.0, 0.0)
    prev_cam = scene.camera
    scene.camera = cam_obj

    # Temporarily hide Hero Island so HDRI captures the clean surrounding classroom!
    hidden_hero = []
    for o in c_hero.objects:
        if not o.hide_render:
            o.hide_render = True
            hidden_hero.append(o)

    # Add soft realistic daylight sky outside left windows + gentle indoor ceiling fill for Cycles HDRI capture
    world = bpy.data.worlds.get("Stage04A_SkyWorld") or bpy.data.worlds.new("Stage04A_SkyWorld")
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out_w = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.72, 0.80, 0.90, 1.0)
    bg.inputs["Strength"].default_value = 1.6
    nt.links.new(bg.outputs["Background"], out_w.inputs["Surface"])
    scene.world = world

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 20
    scene.cycles.max_bounces = 4
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "HDR"
    scene.render.filepath = HDR_PATH
    bpy.ops.render.render(write_still=True)

    # Restore Hero Island & cleanup temp panoramic camera
    for o in hidden_hero:
        o.hide_render = False
    scene.camera = prev_cam
    bpy.data.objects.remove(cam_obj, do_unlink=True)
    bpy.data.cameras.remove(cam_data)
    return HDR_PATH


# =============================================================================
# 5. MAIN BUILD PIPELINE (Builds Hero + Full Classroom, Bakes AO & HDRI, Exports Both GLBs!)
# =============================================================================
def _export_hero_local_glb(scene, hero_root):
    """Exports Hero Island cleanly at local origin (0,0,0) with GlassPlanar, Gauze, Glass, Opaque & UV1 preserved!"""
    saved_loc = hero_root.location.copy()
    hero_root.location = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()
    try:
        stats = s3._export_roots_to_glb(scene, list(hero_root.children), GLB_HERO, "Stage04A_Hero_Island")
    finally:
        hero_root.location = saved_loc
        bpy.context.view_layer.update()
    return stats


def _export_room_shell_glb(scene, room_root):
    """Exports the complete 10.20m x 12.00m x 3.28m Classroom Shell GLB cleanly."""
    os.makedirs(os.path.dirname(GLB_ROOM), exist_ok=True)
    tmp_col = bpy.data.collections.new("_TmpRoomExportS4A")
    scene.collection.children.link(tmp_col)
    deps = bpy.context.evaluated_depsgraph_get()
    exp_root = s2._empty("Stage04A_Classroom_Shell", tmp_col, loc=(0, 0, 0))
    exp_objs = [exp_root]
    try:
        groups = {"ArchOpaque": [], "LED": [], "Daylight": [], "Glass": [], "Placeholders": []}
        stk = [room_root]
        while stk:
            cur = stk.pop()
            if cur.type == "MESH":
                mnames = [m.name for m in cur.data.materials if m]
                if cur.name.startswith("EnvIsland_"):
                    groups["Placeholders"].append(cur)
                elif any("LED_Panel" in mn for mn in mnames):
                    groups["LED"].append(cur)
                elif any("WindowDaylight" in mn for mn in mnames):
                    groups["Daylight"].append(cur)
                elif any("CabinetGlass" in mn for mn in mnames):
                    groups["Glass"].append(cur)
                else:
                    groups["ArchOpaque"].append(cur)
            stk.extend(cur.children)

        for gkey, mlist in groups.items():
            if not mlist:
                continue
            dups = []
            for mo in mlist:
                eo = mo.evaluated_get(deps)
                me_eval = bpy.data.meshes.new_from_object(eo)
                me_eval.transform(mo.matrix_world)
                do = bpy.data.objects.new(f"Room_{gkey}_tmp", me_eval)
                tmp_col.objects.link(do)
                dups.append(do)
            bpy.ops.object.select_all(action="DESELECT")
            for do in dups:
                do.select_set(True)
            bpy.context.view_layer.objects.active = dups[0]
            if len(dups) > 1:
                bpy.ops.object.join()
            joined = bpy.context.view_layer.objects.active
            joined.name = f"Room_{gkey}"
            joined.data.name = f"Room_{gkey}"
            joined.parent = exp_root
            exp_objs.append(joined)

        bpy.ops.object.select_all(action="DESELECT")
        for eo in exp_objs:
            eo.select_set(True)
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
    finally:
        bpy.ops.object.select_all(action="DESELECT")
        for o in list(tmp_col.objects):
            me_tmp = o.data if o.type == "MESH" else None
            bpy.data.objects.remove(o, do_unlink=True)
            if me_tmp and me_tmp.users == 0:
                bpy.data.meshes.remove(me_tmp)
        bpy.data.collections.remove(tmp_col)
    return s3.parse_glb_mesh_stats(GLB_ROOM)


def build_stage04a_all(bake_ao=True, bake_hdri=True):
    _IMG_CACHE.clear()
    new_scene = bpy.data.scenes.new("LabV2_Stage04A_Tmp")
    if bpy.context.window_manager.windows:
        bpy.context.window_manager.windows[-1].scene = new_scene
    for sc in list(bpy.data.scenes):
        if sc != new_scene:
            bpy.data.scenes.remove(sc)
    new_scene.name = "LabV2_Stage04A_MetalsInRoom"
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

    c_hero = bpy.data.collections.new("Stage04A_Hero_Island")
    c_room = bpy.data.collections.new("Stage04A_Classroom_Shell")
    scene.collection.children.link(c_hero)
    scene.collection.children.link(c_room)

    M = build_stage04a_materials()

    # 1. Build High-Res Hero Double Island placed right at Row 1 Col 2 (X=+2.20, Y=-2.28) in the Real Classroom!
    hero_root = s2._empty("Stage04A_Hero_Island", c_hero, loc=HERO_WORLD_LOC)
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

    upgrade_stage04a_hero_metals(M, c_hero)
    # Preserve exact photo-accurate Scheme B props on Station_L only!
    s3.build_minimal_scheme_b_props(M, c_hero, hero_root, loc=(-off_t, 0.0, 0.0))

    # 2. Build Complete 10.20m x 12.00m x 3.28m Classroom Shell
    room_root = build_stage04a_classroom_shell(M, c_room)
    bpy.context.view_layer.update()

    # 3. Cycles Real Classroom Equirectangular HDRI + Cycles Under-Table AO Bake
    if bake_hdri:
        _render_real_classroom_hdri(scene, c_hero)
    if bake_ao:
        _bake_underdesk_ao_uv1(scene, c_hero, c_room)

    # Bind the freshly baked real classroom HDRI as scene world for editable .blend viewing!
    if os.path.exists(HDR_PATH):
        world = bpy.data.worlds.get("Stage04A_RoomHDRI") or bpy.data.worlds.new("Stage04A_RoomHDRI")
        world.use_nodes = True
        nt = world.node_tree; nt.nodes.clear()
        ow = nt.nodes.new("ShaderNodeOutputWorld")
        bg = nt.nodes.new("ShaderNodeBackground")
        bg.inputs["Strength"].default_value = 0.85
        te = nt.nodes.new("ShaderNodeTexEnvironment")
        te.image = load_img("room_env.hdr", "Linear Rec.709")
        nt.links.new(te.outputs["Color"], bg.inputs["Color"])
        nt.links.new(bg.outputs["Background"], ow.inputs["Surface"])
        scene.world = world

    # 4. Export BOTH GLBs (Hero Island at local origin + Full Classroom Shell)
    hero_stats = _export_hero_local_glb(scene, hero_root)
    room_stats = _export_room_shell_glb(scene, room_root)

    # 5. Save editable Blender file (kept OPEN in Blender!)
    os.makedirs(os.path.dirname(BLEND_PATH), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)

    return {
        "blend_path": BLEND_PATH,
        "hero_world_loc_blender": HERO_WORLD_LOC,
        "ao_path": AO_PATH if os.path.exists(AO_PATH) else None,
        "ao_bytes": os.path.getsize(AO_PATH) if os.path.exists(AO_PATH) else 0,
        "hdr_path": HDR_PATH if os.path.exists(HDR_PATH) else None,
        "hdr_bytes": os.path.getsize(HDR_PATH) if os.path.exists(HDR_PATH) else 0,
        "hero_glb": {k: v for k, v in hero_stats.items() if k != "mesh_breakdown"},
        "room_glb": {k: v for k, v in room_stats.items() if k != "mesh_breakdown"},
    }
