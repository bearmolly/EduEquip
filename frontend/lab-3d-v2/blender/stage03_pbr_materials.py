"""
EduEquip Lab 3D V2 — Stage 3 Revision (High-Contrast Photographic PBR + Scheme A/B Split):
  - Scheme A (`stage03_scheme_a_empty.glb`): Pure empty modern newly-built chemistry lab island
    (2 Student Tables, 1 Shared Sink Pillar & Triple Faucet, 4 Curved Chrome Stools, 1 Overhead Vent
     Module & 4 FUMEX Articulated Extraction Arms with Crystal-Clear Polycarbonate Dome Hoods).
  - Scheme B (`stage03_scheme_b_minimal.glb` + default `stage03_hero_island_pbr.glb`):
    Scheme A + ONLY 1 refined Blue Cast-Iron Retort Stand + 1 Black Matte Tripod w/ Ceramic Wire Gauze
    placed naturally on Station_L while Station_R stays 100% EMPTY (>96% total clear desktop area!).
  - Optional Apparatus (`stage03_optional_apparatus.glb` & hidden collection `Optional_Apparatus_Hidden`):
    Preserves ALL glassware (beakers, flasks, test-tube racks, alcohol lamps, reagent bottles & concave
    meniscus liquids) cleanly hidden by default for optional reuse, NEVER deleted!

STRICT STAGE 3 BOUNDARIES:
  - ZERO modifications to V1, Stage 1 archives, or Stage 2 archives.
  - Saves editable `.blend` to `frontend/lab-3d-v2/blender/stage03_pbr_materials.blend` (kept open!).
"""
import os
import sys
import math
import json
import shutil
import struct
import bpy
import bmesh
from mathutils import Vector

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

import stage02_hero_island as s2  # Read-only reuse of Stage 2 verified industrial geometry!

BASE_DIR = os.path.abspath(os.path.join(THIS_DIR, ".."))
TEX_DIR = os.path.join(BASE_DIR, "textures", "stage03")
HDR_PATH = os.path.join(TEX_DIR, "lab_test_env.hdr")
BLEND_PATH = os.path.join(BASE_DIR, "blender", "stage03_pbr_materials.blend")
GLB_SCHEME_A = os.path.join(BASE_DIR, "models", "stage03_scheme_a_empty.glb")
GLB_SCHEME_B = os.path.join(BASE_DIR, "models", "stage03_scheme_b_minimal.glb")
GLB_DEFAULT = os.path.join(BASE_DIR, "models", "stage03_hero_island_pbr.glb")
GLB_OPTIONAL = os.path.join(BASE_DIR, "models", "stage03_optional_apparatus.glb")


# =============================================================================
# 1. PBR TEXTURE LOADER & HIGH-CONTRAST PHYSICAL NODE GRAPH BUILDER
# =============================================================================
_IMG_CACHE = {}


def load_img(fname, colorspace="Non-Color"):
    key = (fname, colorspace)
    if key in _IMG_CACHE and _IMG_CACHE[key].name in bpy.data.images:
        return _IMG_CACHE[key]
    path = os.path.join(TEX_DIR, fname)
    # Force fresh reload if already in bpy.data.images so updated PNGs always pick up!
    for existing in list(bpy.data.images):
        if os.path.abspath(bpy.path.abspath(existing.filepath)) == os.path.abspath(path):
            existing.reload()
            existing.colorspace_settings.name = colorspace
            try:
                existing.pack()
            except Exception:
                pass
            _IMG_CACHE[key] = existing
            return existing
    img = bpy.data.images.load(path, check_existing=False)
    img.colorspace_settings.name = colorspace
    try:
        img.pack()
    except Exception:
        pass
    _IMG_CACHE[key] = img
    return img


def make_pbr_mat(
    name,
    base_color=(0.8, 0.8, 0.8, 1.0),
    metallic=0.0,
    roughness=0.4,
    ior=1.48,
    coat=0.0,
    coat_rough=0.04,
    transmission=0.0,
    alpha=1.0,
    albedo_tex=None,
    rough_tex=None,
    norm_tex=None,
    norm_strength=0.4,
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
        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (uv_scale[0], uv_scale[1], 1.0)
        nt.links.new(tex_coord.outputs["UV"], mapping.inputs["Vector"])

    if albedo_tex:
        t_alb = nt.nodes.new("ShaderNodeTexImage")
        t_alb.image = load_img(albedo_tex, "sRGB")
        nt.links.new(mapping.outputs["Vector"], t_alb.inputs["Vector"])
        nt.links.new(t_alb.outputs["Color"], bsdf.inputs["Base Color"])
        if alpha_from_albedo and "Alpha" in bsdf.inputs:
            nt.links.new(t_alb.outputs["Alpha"], bsdf.inputs["Alpha"])

    if rough_tex:
        t_r = nt.nodes.new("ShaderNodeTexImage")
        t_r.image = load_img(rough_tex, "Non-Color")
        nt.links.new(mapping.outputs["Vector"], t_r.inputs["Vector"])
        nt.links.new(t_r.outputs["Color"], bsdf.inputs["Roughness"])

    if norm_tex:
        t_n = nt.nodes.new("ShaderNodeTexImage")
        t_n.image = load_img(norm_tex, "Non-Color")
        nt.links.new(mapping.outputs["Vector"], t_n.inputs["Vector"])
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = norm_strength
        nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    if emit_tex and "Emission Color" in bsdf.inputs:
        t_em = nt.nodes.new("ShaderNodeTexImage")
        t_em.image = load_img(emit_tex, "sRGB")
        nt.links.new(mapping.outputs["Vector"], t_em.inputs["Vector"])
        nt.links.new(t_em.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emit_strength
    elif emit_strength > 0.0 and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = emit_color or base_color
        bsdf.inputs["Emission Strength"].default_value = emit_strength

    mat.surface_render_method = "BLENDED" if (use_alpha_blend or alpha < 0.99 or alpha_from_albedo) else "DITHERED"
    if transmission > 0.25 and hasattr(mat, "use_raytrace_refraction"):
        mat.use_raytrace_refraction = True
    return mat


def build_stage03_pbr_materials():
    """
    Revision 2 High-Contrast Physical PBR Library (Calibrated Directly to Ref 4 & Ref 2):
      - Realistic physical white albedos (~0.74–0.86, NEVER flat blown-out 1.0!) so molded curves show rich shading.
      - Cool cyan-grey backing + vivid deep emerald-teal 12mm tempered glass edge + crisp LED reflections.
      - High-contrast mirror chrome (0.04–0.07) + brushed aluminum + machined stainless + textured cast iron.
    """
    return {
        # 1. 12mm Tempered Glass Tabletop (Cool Cyan-Grey Core + Vivid Deep Emerald-Teal Bevel Edge + Dark Charcoal Trim!)
        "glass_top": make_pbr_mat(
            "M_Glass_Top", base_color=(0.78, 0.92, 0.90, 1.0),
            metallic=0.0, roughness=0.018, ior=1.52, coat=1.0, coat_rough=0.015,
            transmission=0.68, alpha=1.0
        ),
        "glass_edge": make_pbr_mat(
            "M_Glass_Edge", base_color=(0.045, 0.29, 0.24, 1.0),  # Unmistakable deep emerald-teal tempered glass edge (Ref 4!)
            metallic=0.0, roughness=0.055, ior=1.52, coat=1.0, coat_rough=0.025,
            transmission=0.18
        ),
        "table_core": make_pbr_mat(
            "M_Table_Core", base_color=(0.40, 0.56, 0.57, 1.0),   # Cool cyan-grey back-painted laminate (Ref 4!)
            rough_tex="powder_coat_rough.png", norm_tex="powder_coat_norm.png", norm_strength=0.14, uv_scale=(4.0, 4.0)
        ),
        "rubber_trim": make_pbr_mat(
            "M_Rubber_Trim", base_color=(0.055, 0.062, 0.072, 1.0),  # Deep charcoal matte bumper trim (Ref 4!)
            rough_tex="rubber_nylon_rough.png", norm_tex="rubber_nylon_norm.png", norm_strength=0.52, uv_scale=(14.0, 14.0)
        ),

        # 2. Four Physical Metal Tiers (Mirror Chrome / Brushed Anodized Aluminum / Stainless / Cast Iron & Steel)
        "chrome": make_pbr_mat(
            "M_Chrome_Mirror", base_color=(0.94, 0.95, 0.97, 1.0),
            metallic=1.0, roughness=0.055, rough_tex="chrome_micro_rough.png", uv_scale=(3.0, 3.0)
        ),
        "arm_alum": make_pbr_mat(
            "M_Arm_Aluminum", base_color=(0.76, 0.79, 0.82, 1.0),
            metallic=0.95, rough_tex="alum_brushed_rough.png", norm_tex="alum_brushed_norm.png",
            norm_strength=0.30, uv_scale=(6.0, 3.0)
        ),
        "steel_frame": make_pbr_mat(
            "M_Steel_Profile", base_color=(0.64, 0.67, 0.70, 1.0),  # Distinct light-grey extruded frame vs dark rubber trim
            metallic=0.86, rough_tex="alum_brushed_rough.png", norm_tex="alum_brushed_norm.png",
            norm_strength=0.26, uv_scale=(4.0, 2.5)
        ),
        "hardware_metal": make_pbr_mat(
            "M_Hardware_Metal", base_color=(0.76, 0.78, 0.80, 1.0),
            metallic=0.98, rough_tex="stainless_rough.png", norm_tex="stainless_norm.png",
            norm_strength=0.22, uv_scale=(10.0, 10.0)
        ),
        "stool_steel": make_pbr_mat(
            "M_Stool_Steel", base_color=(0.09, 0.10, 0.12, 1.0),
            metallic=0.76, rough_tex="powder_coat_rough.png", norm_tex="powder_coat_norm.png",
            norm_strength=0.30, coat=0.28, uv_scale=(8.0, 8.0)
        ),

        # 3. Five Physically Calibrated Differentiated Whites (albedo 0.74–0.86 -> rich sculptural shading, ZERO blown-out white!)
        "arm_white": make_pbr_mat(
            "M_Arm_Joint_White_PP", base_color=(0.77, 0.762, 0.742, 1.0),  # Warm satin molded PP with clear sculptural shading!
            rough_tex="plastic_pp_rough.png", norm_tex="plastic_pp_norm.png",
            norm_strength=0.30, coat=0.24, coat_rough=0.18, uv_scale=(12.0, 12.0)
        ),
        "arm_seam_ao": make_pbr_mat(
            "M_Arm_PartingSeam", base_color=(0.24, 0.26, 0.29, 1.0),       # Subtle dark parting-line / sleeve recess shadow ring!
            roughness=0.68
        ),
        "hood_collar_white": make_pbr_mat(
            "M_Hood_Collar_White_Ribbed", base_color=(0.74, 0.765, 0.795, 1.0),  # Cooler technical ribbed ABS collar
            rough_tex="plastic_pp_rough.png", norm_tex="plastic_pp_norm.png",
            norm_strength=0.26, coat=0.18, coat_rough=0.22, uv_scale=(14.0, 14.0)
        ),
        "vent_white": make_pbr_mat(
            "M_Vent_Housing_PowderWhite", base_color=(0.80, 0.81, 0.82, 1.0),    # Satin industrial powder-coated steel
            metallic=0.06, rough_tex="powder_coat_rough.png", norm_tex="powder_coat_norm.png",
            norm_strength=0.28, coat=0.38, coat_rough=0.14, uv_scale=(3.5, 3.5)
        ),
        "faucet_white": make_pbr_mat(
            "M_Faucet_EpoxyWhite", base_color=(0.86, 0.87, 0.885, 1.0),          # High-gloss epoxy coated brass faucet
            metallic=0.05, roughness=0.10, coat=0.95, coat_rough=0.03
        ),
        "vent_plate": make_pbr_mat(
            "M_Socket_ABS_White", base_color=(0.78, 0.78, 0.765, 1.0),           # Matte electrical ABS faceplates
            rough_tex="plastic_pp_rough.png", norm_tex="plastic_pp_norm.png",
            norm_strength=0.20, uv_scale=(16.0, 16.0)
        ),

        # 4. Crystal-Clear Polycarbonate Dome Hood (Ref 2!)
        "hood_clear": make_pbr_mat(
            "M_Hood_Clear_PC", base_color=(0.985, 0.992, 1.0, 1.0),
            metallic=0.0, roughness=0.036, ior=1.58, coat=1.0, coat_rough=0.018,
            transmission=0.95, alpha=1.0
        ),

        # 5. FUMEX Accent Inlays, Knurled Nylon Knobs & Spec Nameplate
        "arm_inlay": make_pbr_mat(
            "M_Arm_InlayGrey", base_color=(0.44, 0.47, 0.51, 1.0),
            rough_tex="plastic_pp_rough.png", norm_tex="plastic_pp_norm.png",
            norm_strength=0.28, uv_scale=(12.0, 12.0)
        ),
        "arm_knob": make_pbr_mat(
            "M_Arm_KnobDark", base_color=(0.055, 0.068, 0.095, 1.0),
            rough_tex="rubber_nylon_rough.png", norm_tex="rubber_nylon_norm.png",
            norm_strength=0.50, uv_scale=(18.0, 18.0)
        ),
        "arm_label": make_pbr_mat(
            "M_Arm_FumexLabel", albedo_tex="decal_fumex_label.png",
            metallic=0.14, roughness=0.28, coat=0.32, uv_scale=(1.0, 1.0)
        ),

        # 6. Sink Epoxy Composite, Cabinet Door & Faucet Controls
        "sink_epoxy": make_pbr_mat(
            "M_Sink_Epoxy_Composite", base_color=(0.022, 0.025, 0.030, 1.0),
            rough_tex="epoxy_sink_rough.png", norm_tex="epoxy_sink_norm.png",
            norm_strength=0.40, coat=0.20, coat_rough=0.28, uv_scale=(6.0, 6.0)
        ),
        "sink_door": make_pbr_mat(
            "M_Sink_Door", base_color=(0.50, 0.52, 0.55, 1.0),
            metallic=0.12, rough_tex="powder_coat_rough.png", norm_tex="powder_coat_norm.png",
            norm_strength=0.26, coat=0.24, coat_rough=0.20, uv_scale=(4.0, 4.0)
        ),
        "faucet_knob": make_pbr_mat(
            "M_Faucet_Knob", base_color=(0.44, 0.47, 0.50, 1.0),
            rough_tex="rubber_nylon_rough.png", norm_tex="rubber_nylon_norm.png",
            norm_strength=0.35, uv_scale=(16.0, 16.0)
        ),
        "faucet_blue": make_pbr_mat(
            "M_Faucet_IndexBlue", base_color=(0.07, 0.36, 0.84, 1.0), roughness=0.22, coat=0.65
        ),
        "faucet_green": make_pbr_mat(
            "M_Faucet_IndexGreen", base_color=(0.08, 0.58, 0.30, 1.0), roughness=0.22, coat=0.65
        ),

        # 7. Cubby, Pebble Leather Stool Cushion & Vent Fascia / Emissive LCD
        "cubby_lav": make_pbr_mat(
            "M_Cubby_Lavender", base_color=(0.44, 0.42, 0.60, 1.0),
            rough_tex="powder_coat_rough.png", norm_tex="powder_coat_norm.png",
            norm_strength=0.26, uv_scale=(5.0, 5.0)
        ),
        "stool_seat": make_pbr_mat(
            "M_Stool_Seat", base_color=(0.42, 0.40, 0.54, 1.0),
            rough_tex="leather_seat_rough.png", norm_tex="leather_seat_norm.png",
            norm_strength=0.46, coat=0.14, coat_rough=0.28, uv_scale=(10.0, 10.0)
        ),
        "vent_charcoal": make_pbr_mat(
            "M_Vent_Charcoal", base_color=(0.042, 0.052, 0.072, 1.0),
            metallic=0.14, rough_tex="powder_coat_rough.png", norm_tex="powder_coat_norm.png",
            norm_strength=0.30, uv_scale=(6.0, 6.0)
        ),
        "vent_screen": make_pbr_mat(
            "M_Vent_DisplayLCD", albedo_tex="decal_vent_display.png",
            roughness=0.12, coat=0.75, coat_rough=0.04,
            emit_tex="decal_vent_display.png", emit_strength=1.25, uv_scale=(1.0, 1.0)
        ),
        "vent_led": make_pbr_mat(
            "M_Vent_LED", base_color=(0.12, 0.96, 0.44, 1.0), roughness=0.18, emit_strength=3.0
        ),
        "vent_red": make_pbr_mat(
            "M_Vent_SwitchRed", base_color=(0.74, 0.10, 0.10, 1.0), roughness=0.28, coat=0.42
        ),

        # 8. Scheme B Minimal Equipment (Blue Sand-Coat Cast-Iron Retort Stand + Black Matte Tripod & Woven Gauze!)
        "retort_blue": make_pbr_mat(
            "M_Retort_Blue", base_color=(0.075, 0.24, 0.64, 1.0),
            metallic=0.20, rough_tex="cast_iron_rough.png", norm_tex="cast_iron_norm.png",
            norm_strength=0.55, coat=0.38, coat_rough=0.22, uv_scale=(9.0, 9.0)
        ),
        "tripod_black": make_pbr_mat(
            "M_Tripod_Black", base_color=(0.045, 0.050, 0.056, 1.0),
            metallic=0.62, rough_tex="cast_iron_rough.png", norm_tex="cast_iron_norm.png",
            norm_strength=0.45, uv_scale=(12.0, 12.0)
        ),
        "ceramic_white": make_pbr_mat(
            "M_Ceramic_White", base_color=(0.86, 0.85, 0.82, 1.0),
            rough_tex="rubber_nylon_rough.png", norm_tex="rubber_nylon_norm.png",
            norm_strength=0.32, uv_scale=(14.0, 14.0)
        ),
        "wire_gauze": make_pbr_mat(
            "M_Wire_Gauze", albedo_tex="wire_gauze_albedo.png",
            metallic=0.84, roughness=0.36, norm_tex="wire_gauze_norm.png",
            norm_strength=0.78, uv_scale=(4.0, 4.0)
        ),

        # 9. Preserved Optional Apparatus Materials (Exported ONLY to stage03_optional_apparatus.glb, hidden in A/B!)
        "glass_lab": make_pbr_mat(
            "M_Glass_Labware", base_color=(0.97, 0.995, 1.0, 1.0),
            metallic=0.0, roughness=0.032, ior=1.47, coat=1.0, coat_rough=0.02,
            transmission=0.95, alpha=1.0
        ),
        "liquid_cyan": make_pbr_mat("M_Liquid_Cyan", base_color=(0.12, 0.56, 0.82, 1.0), roughness=0.04, coat=1.0),
        "liquid_amber": make_pbr_mat("M_Liquid_Amber", base_color=(0.82, 0.48, 0.10, 1.0), roughness=0.04, coat=1.0),
        "liquid_ethanol": make_pbr_mat("M_Liquid_Ethanol", base_color=(0.76, 0.84, 0.88, 1.0), roughness=0.03, coat=1.0),
        "wood_rack": make_pbr_mat(
            "M_Wood_Rack", albedo_tex="wood_beech_albedo.png",
            rough_tex="wood_beech_rough.png", norm_tex="wood_beech_norm.png",
            norm_strength=0.36, uv_scale=(3.5, 3.5)
        ),
        "bottle_cap": make_pbr_mat(
            "M_Bottle_Cap", base_color=(0.12, 0.34, 0.76, 1.0),
            rough_tex="plastic_pp_rough.png", norm_tex="plastic_pp_norm.png",
            norm_strength=0.22, uv_scale=(16.0, 16.0)
        ),
        "wick_cotton": make_pbr_mat("M_Wick_Cotton", base_color=(0.82, 0.78, 0.70, 1.0), roughness=0.94),
        "decal_beaker_scale": make_pbr_mat(
            "M_Decal_BeakerScale", albedo_tex="decal_beaker_scale.png",
            roughness=0.36, use_alpha_blend=True, alpha_from_albedo=True
        ),
        "decal_reagent_label": make_pbr_mat(
            "M_Decal_ReagentLabel", albedo_tex="decal_reagent_label.png",
            rough_tex="plastic_pp_rough.png", norm_tex="plastic_pp_norm.png",
            norm_strength=0.12, uv_scale=(1.0, 1.0)
        ),

        # 10. Studio Reference Floor & Walls (excluded from GLB!)
        "studio_floor": make_pbr_mat(
            "M_Studio_FloorTile", albedo_tex="floor_tile_albedo.png",
            rough_tex="floor_tile_rough.png", norm_tex="floor_tile_norm.png",
            norm_strength=0.58, uv_scale=(7.0, 6.0)
        ),
        "studio_wall": make_pbr_mat("M_Studio_Wall", base_color=(0.84, 0.85, 0.84, 1.0), roughness=0.88),
        "studio_ceil": make_pbr_mat("M_Studio_Ceil", base_color=(0.88, 0.88, 0.87, 1.0), roughness=0.88, emit_strength=0.12),
        "studio_led":  make_pbr_mat("M_Studio_LED", base_color=(0.98, 0.99, 1.0, 1.0), roughness=0.15, emit_strength=18.0),
    }


# =============================================================================
# 2. MINIMAL SCHEME B EQUIPMENT BUILDER (ONLY 1 Retort Stand + 1 Tripod on Left Table!)
# =============================================================================
def build_minimal_scheme_b_props(M, col, parent, loc=(-0.86, 0.0, 0.0)):
    """
    Scheme B (Light Minimal Equipment):
      - Placed ONLY on Left Table (Station_L); Right Table (Station_R) stays 100% EMPTY!
      - 1 refined Blue Sand-Coat Cast-Iron Retort Stand (natural slight +5 deg angle)
      - 1 refined Black Matte Tripod + Woven Metal Wire Gauze w/ Matte Ceramic Center (natural -11 deg angle)
      - Total desktop footprint: ~0.06 m^2 / 1.538 m^2 = 96.1% clear desktop space!
    """
    proot = s2._empty("Minimal_Equipment_L", col, parent=parent, loc=loc)
    H = s2.CONFIRMED_FROM_PHOTO["table_h"]

    # 1. Refined Blue Sand-Coat Cast-Iron Retort Stand (slightly left-center of Station_L, natural +5 deg yaw!)
    rs = s2._empty("RetortStand_Hero", col, parent=proot, loc=(-0.20, -0.02, H), rot=(0, 0, math.radians(5.0)))
    # Heavy chamfered blue cast-iron base + 4 tiny dark rubber anti-scratch pad feet flush at Z=0
    s2.add_box("RS_BasePlate", (0.142, 0.212, 0.017), M["retort_blue"], col, rs,
               loc=(0, 0, 0.0105), bevel_w=0.0038, bevel_segs=2, weighted_normal=True)
    for sx in (-1, 1):
        for sy in (-1, 1):
            s2.add_cyl(f"RS_Pad_{sx}_{sy}", 0.008, 0.008, 0.0022, M["rubber_trim"], col, rs,
                       loc=(sx * 0.056, sy * 0.088, 0.0011), segs=12)
    # Machined stainless steel collar boss + brushed stainless upright rod + knurled bosshead + iron ring
    s2.add_cyl("RS_BossCollar", 0.0135, 0.016, 0.024, M["hardware_metal"], col, rs,
               loc=(0, 0.072, 0.030), segs=20, bevel_w=0.0018)
    s2.add_cyl("RS_StainlessRod", 0.0056, 0.0056, 0.500, M["hardware_metal"], col, rs,
               loc=(0, 0.072, 0.268), segs=18)
    z_c = 0.265
    s2.add_box("RS_BossheadBody", (0.027, 0.044, 0.025), M["hardware_metal"], col, rs,
               loc=(0, 0.055, z_c), bevel_w=0.0022, bevel_segs=2)
    s2.add_cyl("RS_ScrewBack", 0.0032, 0.0032, 0.028, M["hardware_metal"], col, rs,
               loc=(0, 0.088, z_c), rot=(math.radians(90), 0, 0), segs=12)
    s2.add_box("RS_WingBack", (0.028, 0.0055, 0.013), M["arm_knob"], col, rs,
               loc=(0, 0.102, z_c), bevel_w=0.0016, bevel_segs=1)
    s2.add_cyl("RS_ScrewSide", 0.0032, 0.0032, 0.026, M["hardware_metal"], col, rs,
               loc=(0.023, 0.047, z_c), rot=(0, math.radians(90), 0), segs=12)
    s2.add_box("RS_WingSide", (0.0055, 0.026, 0.013), M["arm_knob"], col, rs,
               loc=(0.037, 0.047, z_c), bevel_w=0.0016, bevel_segs=1)
    s2.add_seg("RS_RingStem", (0, 0.038, z_c), (0, -0.022, z_c), 0.0042, M["hardware_metal"], col, rs, segs=12)
    r_ret = 0.043
    ret_pts = [Vector((r_ret * math.cos(2 * math.pi * i / 28), -0.065 + r_ret * math.sin(2 * math.pi * i / 28), z_c)) for i in range(28)]
    s2.add_swept_tube("RS_IronRing", ret_pts, 0.0040, M["hardware_metal"], col, rs, ring_segs=12, closed_loop=True)

    # 2. Refined Black Matte Tripod + Woven Wire Gauze w/ Ceramic Center (right-center of Station_L, natural -11 deg yaw!)
    tp = s2._empty("TripodGauze_Hero", col, parent=proot, loc=(0.20, -0.03, H), rot=(0, 0, math.radians(-11.0)))
    tp_h = 0.148
    tp_r = 0.056
    tp_pts = [Vector((tp_r * math.cos(2 * math.pi * i / 30), tp_r * math.sin(2 * math.pi * i / 30), tp_h)) for i in range(30)]
    s2.add_swept_tube("TP_TopRing", tp_pts, 0.0050, M["tripod_black"], col, tp, ring_segs=14, closed_loop=True)
    for k in range(3):
        a = k * (2 * math.pi / 3.0) + 0.38
        p_top = (tp_r * math.cos(a), tp_r * math.sin(a), tp_h - 0.002)
        p_bot = (0.098 * math.cos(a), 0.098 * math.sin(a), 0.006)
        s2.add_seg(f"TP_Leg_{k}", p_top, p_bot, 0.0038, M["tripod_black"], col, tp, segs=12)
        s2.add_cyl(f"TP_Foot_{k}", 0.0065, 0.0052, 0.0085, M["rubber_trim"], col, tp,
                   loc=(p_bot[0], p_bot[1], 0.00425), segs=12, bevel_w=0.001)
    # Square woven wire gauze mat with folded metallic edge trim + matte white circular ceramic center!
    s2.add_box("TP_GauzeScreen", (0.126, 0.126, 0.0020), M["wire_gauze"], col, tp,
               loc=(0, 0, tp_h + 0.0062), rot=(0, 0, math.radians(14.0)), bevel_w=0.0005, bevel_segs=1)
    s2.add_cyl("TP_CeramicDisk", 0.045, 0.045, 0.0034, M["ceramic_white"], col, tp,
               loc=(0, 0, tp_h + 0.0070), segs=28, bevel_w=0.0009)

    return proot


# =============================================================================
# 3. CONCAVE MENISCUS & FORWARD-READING DECALS (Used for Arms/Vent + Hidden Optional Asset)
# =============================================================================
def _make_meniscus_mesh(name, r_bot, r_top, height, climb_h, mat, col, parent, loc):
    prof = [
        (0.000, 0.000), (r_bot * 0.88, 0.000), (r_bot, 0.002),
        (r_top, height + climb_h), (r_top * 0.95, height + climb_h * 0.45),
        (r_top * 0.85, height + climb_h * 0.12), (r_top * 0.65, height), (0.000, height - climb_h * 0.08),
    ]
    return s2.add_lathe(name, prof, mat, col, parent=parent, loc=loc, segs=28)


def _make_cyl_decal_wrap(name, radius, height, mat, col, parent, loc, yaw_deg=0.0, segs=32):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    v_bot, v_top = [], []
    h2 = height * 0.5
    for i in range(segs + 1):
        u = i / float(segs)
        ang = math.pi * 0.5 + u * 2.0 * math.pi
        v_bot.append(bm.verts.new((radius * math.cos(ang), radius * math.sin(ang), -h2)))
        v_top.append(bm.verts.new((radius * math.cos(ang), radius * math.sin(ang),  h2)))
    for i in range(segs):
        u0, u1 = i / float(segs), (i + 1) / float(segs)
        f = bm.faces.new((v_bot[i], v_bot[i + 1], v_top[i + 1], v_top[i]))
        for loop, uv in zip(f.loops, ((u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0))):
            loop[uv_layer].uv = uv
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.materials.append(mat)
    me.update()
    obj = bpy.data.objects.new(name, me)
    obj.location = loc
    obj.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))
    obj.parent = parent
    col.objects.link(obj)
    return obj


def _make_planar_decal_quad(name, width, height, mat, col, parent, loc, face_minus_y=True):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    hw, hh = width * 0.5, height * 0.5
    pts = [(-hw, 0, -hh), (hw, 0, -hh), (hw, 0, hh), (-hw, 0, hh)] if face_minus_y else [(hw, 0, -hh), (-hw, 0, -hh), (-hw, 0, hh), (hw, 0, hh)]
    f = bm.faces.new([bm.verts.new(p) for p in pts])
    for loop, uv in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
        loop[uv_layer].uv = uv
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    me.update()
    obj = bpy.data.objects.new(name, me)
    obj.location = loc
    obj.parent = parent
    col.objects.link(obj)
    return obj


def upgrade_base_equipment_details(M, c_base):
    """
    Upgrades Scheme A base equipment:
      - Distinct cooler white hood collars + green right faucet index cap
      - Forward-reading FUMEX ME industrial spec nameplates on all 4 arms
      - Emissive 0.52 m/s digital airflow LCD screens on front & rear vent panels
      - Subtle dark parting-line seam accent rings on FUMEX joint collars for crisp industrial definition!
    """
    for obj in list(c_base.objects):
        if obj.type != "MESH":
            continue
        nm = obj.name
        if "_Hood_Collar" in nm or "_Hood_Rib_" in nm:
            obj.data.materials.clear()
            obj.data.materials.append(M["hood_collar_white"])
        elif nm == "Faucet_Valve_R_IndexCap":
            obj.data.materials.clear()
            obj.data.materials.append(M["faucet_green"])
        elif "_SpecPlate" in nm:
            par = obj.parent
            loc = obj.location.copy()
            bpy.data.objects.remove(obj, do_unlink=True)
            _make_cyl_decal_wrap(nm, s2.CONFIRMED_FROM_PHOTO["arm_tube_r"] + 0.0008, 0.070,
                                 M["arm_label"], c_base, par, loc, yaw_deg=0.0, segs=28)
        elif nm.startswith("Vent_CtrlScreen_"):
            par = obj.parent
            loc = obj.location.copy()
            is_front = nm.endswith("_F")
            loc.y += (-0.0035 if is_front else 0.0035)
            bpy.data.objects.remove(obj, do_unlink=True)
            _make_planar_decal_quad(nm, 0.122, 0.050, M["vent_screen"], c_base, par, loc, face_minus_y=is_front)
        elif "_UpperCollar" in nm:
            # Add crisp dark micro parting seam ring right where upper collar meets aluminum tube!
            s2.add_cyl(f"{nm}_SeamRing", s2.CONFIRMED_FROM_PHOTO["arm_tube_r"] + 0.0025,
                       s2.CONFIRMED_FROM_PHOTO["arm_tube_r"] + 0.0025, 0.003,
                       M["arm_seam_ao"], c_base, obj.parent,
                       loc=(obj.location.x, obj.location.y, obj.location.z - 0.012), segs=24)


def upgrade_optional_glassware(M, c_opt):
    """Upgrades preserved optional glassware collection with concave meniscus liquids & decals."""
    H = s2.CONFIRMED_FROM_PHOTO["table_h"]
    by_name = {o.name: o for o in c_opt.objects}
    for side, variant in (("Opt_Glassware_L", 0), ("Opt_Glassware_R", 1)):
        aroot = by_name.get(side)
        if not aroot:
            continue
        # Remove duplicated retort/tripod from optional glassware asset so optional asset is strictly glassware/bottles/rack!
        for o in list(c_opt.objects):
            if o.name.startswith((f"{side}_RS_", f"{side}_Tripod", f"{side}_Gauze")):
                bpy.data.objects.remove(o, do_unlink=True)

        def _rep(lname, rb, rt, lh, cl, m_l, bz):
            old = by_name.get(lname)
            if not old:
                return
            par, loc = old.parent, old.location.copy()
            loc.z = bz
            bpy.data.objects.remove(old, do_unlink=True)
            _make_meniscus_mesh(lname, rb, rt, lh, cl, m_l, c_opt, par, loc)

        _rep(f"{side}_BeakerLiquid", 0.0332, 0.0332, 0.052, 0.0028, M["liquid_cyan"] if variant == 0 else M["liquid_amber"], H + 0.004)
        _rep(f"{side}_FlaskLiquid", 0.0345, 0.0255, 0.036, 0.0026, M["liquid_amber"] if variant == 0 else M["liquid_cyan"], H + 0.004)
        _rep(f"{side}_LampFuel", 0.0370, 0.0325, 0.036, 0.0024, M["liquid_ethanol"], H + 0.005)
        for ti, (fh, ml) in enumerate(((0.044, M["liquid_cyan"]), (0.068, M["liquid_amber"]),
                                       (0.034, M["liquid_cyan"]), (0.058, M["liquid_amber"]))):
            _rep(f"{side}_TubeLiq_{ti}", 0.0064, 0.0064, fh, 0.0022, ml, 0.017)

        beak = by_name.get(f"{side}_Beaker250")
        if beak:
            _make_cyl_decal_wrap(f"{side}_BeakerScaleDecal", 0.0368, 0.078, M["decal_beaker_scale"], c_opt, aroot,
                                 loc=(beak.location.x, beak.location.y, H + 0.050), yaw_deg=-12.0 if variant == 0 else 18.0, segs=32)
        bot = by_name.get(f"{side}_ReagentBottle")
        if bot:
            _make_cyl_decal_wrap(f"{side}_ReagentLabelDecal", 0.0266, 0.052, M["decal_reagent_label"], c_opt, aroot,
                                 loc=(bot.location.x, bot.location.y, H + 0.038), yaw_deg=-10.0 if variant == 0 else 16.0, segs=28)


# =============================================================================
# 4. OPTIMIZED GLB EXPORT + BINARY STATS PARSER
# =============================================================================
def parse_glb_mesh_stats(glb_path):
    with open(glb_path, "rb") as f:
        magic, version, length = struct.unpack("<4sII", f.read(12))
        assert magic == b"glTF"
        chunk_len, chunk_type = struct.unpack("<I4s", f.read(8))
        assert chunk_type == b"JSON"
        gltf = json.loads(f.read(chunk_len).decode("utf-8"))

    accessors = gltf.get("accessors", [])
    total_verts, total_tris = 0, 0
    mesh_breakdown = {}
    for m in gltf.get("meshes", []):
        mv, mt = 0, 0
        for prim in m.get("primitives", []):
            pi = prim["attributes"].get("POSITION")
            if pi is not None:
                mv += accessors[pi]["count"]
            ii = prim.get("indices")
            if ii is not None:
                mt += accessors[ii]["count"] // 3
            elif pi is not None:
                mt += accessors[pi]["count"] // 3
        mesh_breakdown[m.get("name", "unnamed")] = {"verts": mv, "tris": mt}
        total_verts += mv
        total_tris += mt

    return {
        "glb_size_bytes": os.path.getsize(glb_path),
        "glb_total_verts": total_verts,
        "glb_total_tris": total_tris,
        "glb_mesh_count": len(gltf.get("meshes", [])),
        "glb_material_count": len(gltf.get("materials", [])),
        "glb_texture_count": len(gltf.get("textures", [])),
        "glb_extensions_used": gltf.get("extensionsUsed", []),
        "mesh_breakdown": mesh_breakdown,
    }


def _export_roots_to_glb(scene, roots_to_export, out_glb, root_name="Hero_Island_Double"):
    os.makedirs(os.path.dirname(out_glb), exist_ok=True)
    tmp_col = bpy.data.collections.new("_TmpGLBExportS3")
    scene.collection.children.link(tmp_col)
    deps = bpy.context.evaluated_depsgraph_get()
    exp_root = s2._empty(root_name, tmp_col, loc=(0, 0, 0))
    exp_objs = [exp_root]
    try:
        for child in roots_to_export:
            groups = {"Opaque": [], "Glass": [], "Decal": []}
            stack = [child]
            while stack:
                cur = stack.pop()
                if cur.type == "MESH":
                    mnames = [m.name for m in cur.data.materials if m]
                    if any("Decal_BeakerScale" in mn for mn in mnames):
                        groups["Decal"].append(cur)
                    elif any(mn in ("M_Hood_Clear_PC", "M_Glass_Labware", "M_Glass_Top") for mn in mnames):
                        groups["Glass"].append(cur)
                    else:
                        groups["Opaque"].append(cur)
                stack.extend(cur.children)

            asm_node = s2._empty(child.name, tmp_col, parent=exp_root, loc=(0, 0, 0))
            exp_objs.append(asm_node)
            for gkey, mlist in groups.items():
                if not mlist:
                    continue
                dups = []
                for mo in mlist:
                    eo = mo.evaluated_get(deps)
                    me_eval = bpy.data.meshes.new_from_object(eo)
                    me_eval.transform(mo.matrix_world)
                    bm_t = bmesh.new()
                    bm_t.from_mesh(me_eval)
                    bmesh.ops.triangulate(bm_t, faces=bm_t.faces)
                    bm_t.to_mesh(me_eval)
                    bm_t.free()
                    do = bpy.data.objects.new(f"{child.name}_{gkey}_tmp", me_eval)
                    tmp_col.objects.link(do)
                    dups.append(do)
                bpy.ops.object.select_all(action="DESELECT")
                for do in dups:
                    do.select_set(True)
                bpy.context.view_layer.objects.active = dups[0]
                if len(dups) > 1:
                    bpy.ops.object.join()
                joined = bpy.context.view_layer.objects.active
                joined.name = f"{child.name}_{gkey}"
                joined.data.name = f"{child.name}_{gkey}"
                joined.parent = asm_node
                exp_objs.append(joined)

        bpy.ops.object.select_all(action="DESELECT")
        for eo in exp_objs:
            eo.select_set(True)
        bpy.ops.export_scene.gltf(
            filepath=out_glb,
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

    return parse_glb_mesh_stats(out_glb)


def build_stage03_revision():
    # Clean isolated scene build (preserves Blender MCP addon/prefs!)
    _IMG_CACHE.clear()
    new_scene = bpy.data.scenes.new("LabV2_Stage03_PBR_Tmp")
    if bpy.context.window_manager.windows:
        bpy.context.window_manager.windows[-1].scene = new_scene
    for sc in list(bpy.data.scenes):
        if sc != new_scene:
            bpy.data.scenes.remove(sc)
    new_scene.name = "LabV2_Stage03_PBR"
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

    # Dedicated Stage 3 Collections: Scheme A Base / Scheme B Minimal Props / Hidden Optional Glassware / Studio
    c_base = bpy.data.collections.new("Stage03_SchemeA_Base")
    c_min  = bpy.data.collections.new("Stage03_SchemeB_Minimal")
    c_opt  = bpy.data.collections.new("Optional_Apparatus_Hidden")
    c_std  = bpy.data.collections.new("Stage03_Studio")
    for c in (c_base, c_min, c_opt, c_std):
        scene.collection.children.link(c)

    M = build_stage03_pbr_materials()
    hero_root = s2._empty("Hero_Island_Double", c_base, loc=(0, 0, 0))
    off_t = s2.CONFIRMED_FROM_PHOTO["sink_w"] * 0.5 + s2.CONFIRMED_FROM_PHOTO["table_w"] * 0.5

    # 1. Scheme A Pure Base Equipment (2 Tables, 1 Sink & Triple Faucet, 4 Chrome Stools, 1 Vent Module, 4 FUMEX Arms)
    s2.build_student_table("Station_L", M, c_base, hero_root, loc=(-off_t, 0.0, 0.0))
    s2.build_student_table("Station_R", M, c_base, hero_root, loc=( off_t, 0.0, 0.0))
    s2.build_sink_pillar_and_faucet(M, c_base, hero_root)

    stool_specs = [
        ("Stool_01", (-off_t - 0.30, -0.14, 0.0),  16.0),
        ("Stool_02", (-off_t + 0.28, -0.22, 0.0), -12.0),
        ("Stool_03", ( off_t - 0.29, -0.18, 0.0),  22.0),
        ("Stool_04", ( off_t + 0.30, -0.44, 0.0), -26.0),
    ]
    for sname, sloc, syaw in stool_specs:
        s2.build_lab_stool(sname, M, c_base, hero_root, loc=sloc, yaw_deg=syaw)

    s2.build_vent_module(M, c_base, hero_root)
    arm_records = []
    arm_specs = [
        ("Arm_01", (-0.80, -0.04), -1, (-0.28, 0.36, -0.08, -0.50, 0.34, -0.14, -0.78,  14.0, -12.0)),
        ("Arm_02", (-0.38,  0.04), -1, (-0.26, 0.28,  0.14, -0.38, 0.22,  0.22, -0.64, -24.0,  20.0)),
        ("Arm_03", ( 0.38, -0.04),  1, (-0.28, 0.30, -0.12, -0.46, 0.30, -0.16, -0.74,  18.0, -14.0)),
        ("Arm_04", ( 0.80,  0.04),  1, (-0.27, 0.38,  0.06, -0.44, 0.42,  0.04, -0.72, -16.0, -24.0)),
    ]
    for aname, mxy, bdir, pcfg in arm_specs:
        s2.build_fumex_arm(aname, M, c_base, hero_root, mxy, bdir, pcfg, arm_records)
    upgrade_base_equipment_details(M, c_base)

    # 2. Scheme B Minimal Equipment (ONLY 1 Blue Cast-Iron Retort Stand + 1 Black Tripod on Left Table; Right Table 100% Empty!)
    min_root = build_minimal_scheme_b_props(M, c_min, hero_root, loc=(-off_t, 0.0, 0.0))

    # 3. Preserved Optional Glassware Asset (Default Hidden in Blender, Exported Separately, NEVER Deleted!)
    opt_parent = s2._empty("Optional_Apparatus_Root", c_opt, loc=(0, 0, 0))
    s2.build_desktop_apparatus("Opt_Glassware_L", M, c_opt, opt_parent, loc=(-off_t, 0.0, 0.0), variant=0)
    s2.build_desktop_apparatus("Opt_Glassware_R", M, c_opt, opt_parent, loc=( off_t, 0.0, 0.0), variant=1)
    upgrade_optional_glassware(M, c_opt)

    # 4. High-Contrast Cycles World (lab_test_env.hdr V2) & Clean Studio Reference Floor
    world = bpy.data.worlds.get("LabV2_Stage03_HDRIWorld") or bpy.data.worlds.new("LabV2_Stage03_HDRIWorld")
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out_w = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.85
    tex_env = nt.nodes.new("ShaderNodeTexEnvironment")
    tex_env.image = load_img("lab_test_env.hdr", "Linear Rec.709")
    nt.links.new(tex_env.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out_w.inputs["Surface"])
    scene.world = world
    s2.add_box("Studio_Floor", (8.4, 7.2, 0.04), M["studio_floor"], c_std, loc=(0, 0, -0.02), bevel_w=0.0)

    # Update depsgraph BEFORE hiding Optional collection so we can export Optional GLB cleanly!
    bpy.context.view_layer.update()

    # Record exact Blender raw & evaluated counts for Scheme A & Scheme B
    deps = bpy.context.evaluated_depsgraph_get()
    scheme_a_children = [ch for ch in hero_root.children if ch != min_root]
    scheme_b_children = list(hero_root.children)
    opt_children = list(opt_parent.children)

    def _count_blender(roots):
        rv, ev, et = 0, 0, 0
        parts = {}
        for r in roots:
            r_rv, r_ev, r_et = 0, 0, 0
            z_min = 999.0
            stk = [r]
            while stk:
                cur = stk.pop()
                if cur.type == "MESH":
                    r_rv += len(cur.data.vertices)
                    eo = cur.evaluated_get(deps)
                    em = eo.to_mesh()
                    em.calc_loop_triangles()
                    r_ev += len(em.vertices)
                    r_et += len(em.loop_triangles)
                    mw = eo.matrix_world
                    for v in em.vertices:
                        z_min = min(z_min, (mw @ v.co).z)
                    eo.to_mesh_clear()
                stk.extend(cur.children)
            parts[r.name] = {"raw_verts": r_rv, "eval_verts": r_ev, "eval_tris": r_et, "z_min_m": round(z_min, 4)}
            rv += r_rv; ev += r_ev; et += r_et
        return {"raw_verts": rv, "eval_verts": ev, "eval_tris": et, "parts": parts}

    b_a = _count_blender(scheme_a_children)
    b_b = _count_blender(scheme_b_children)
    b_opt = _count_blender(opt_children)

    # Export all 3 distinct GLBs!
    glb_a = _export_roots_to_glb(scene, scheme_a_children, GLB_SCHEME_A, "Hero_Island_SchemeA")
    glb_b = _export_roots_to_glb(scene, scheme_b_children, GLB_SCHEME_B, "Hero_Island_SchemeB")
    shutil.copyfile(GLB_SCHEME_B, GLB_DEFAULT)  # Keep default stage03_hero_island_pbr.glb synced to Scheme B!
    glb_opt = _export_roots_to_glb(scene, opt_children, GLB_OPTIONAL, "Optional_Apparatus_Root")

    # Hide Optional_Apparatus_Hidden collection by default in Blender before saving .blend!
    c_opt.hide_viewport = True
    c_opt.hide_render = True
    vl_opt = scene.view_layers[0].layer_collection.children.get("Optional_Apparatus_Hidden")
    if vl_opt:
        vl_opt.hide_viewport = True

    os.makedirs(os.path.dirname(BLEND_PATH), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)

    # Exact desktop clear-space calculation
    single_area = s2.CONFIRMED_FROM_PHOTO["table_w"] * s2.CONFIRMED_FROM_PHOTO["table_d"]  # 0.7688 m^2
    total_area = single_area * 2.0  # 1.5376 m^2
    retort_area = 0.142 * 0.212     # 0.0301 m^2
    tripod_area = math.pi * (0.098 ** 2)  # 0.0302 m^2 bounding footprint
    used_b = retort_area + tripod_area    # 0.0603 m^2

    return scene, {
        "blend_path": BLEND_PATH,
        "hdr_size_bytes": os.path.getsize(HDR_PATH),
        "desktop_clear_space": {
            "total_desktop_area_m2": round(total_area, 4),
            "scheme_a_clear_pct": 100.0,
            "scheme_b_used_area_m2": round(used_b, 4),
            "scheme_b_left_table_clear_pct": round((1.0 - used_b / single_area) * 100.0, 2),
            "scheme_b_right_table_clear_pct": 100.0,
            "scheme_b_overall_clear_pct": round((1.0 - used_b / total_area) * 100.0, 2),
        },
        "scheme_a": {"blender": b_a, "glb": glb_a, "glb_path": GLB_SCHEME_A},
        "scheme_b": {"blender": b_b, "glb": glb_b, "glb_path": GLB_SCHEME_B},
        "optional_apparatus": {"blender": b_opt, "glb": glb_opt, "glb_path": GLB_OPTIONAL},
    }
