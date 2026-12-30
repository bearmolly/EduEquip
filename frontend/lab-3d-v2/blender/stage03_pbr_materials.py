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
    Revision 3 Deep Photorealistic PBR Library (Calibrated Directly to Ref 4 400% Crops & Real Product Photos):
      - Anti-whiteout physical albedos: medium-dark cool industrial steel legs/doors (~0.28–0.32),
        deep occluded under-table steel (~0.11), calm slate-lavender cubbies/stools (~0.24–0.26).
      - Multi-layer 12mm tempered glass: cool cyan-grey substrate + non-uniform optical green bevel edge
        (`glass_edge_optical.png`) + recessed 1.8mm dark reveal gap + clean planar reflective top slab.
      - Photo-accurate Scheme B equipment: royal-blue sand-coat cast-iron retort stand w/ black iron ring
        & dark cast bosshead + slender black steel tripod w/ alpha-cutout see-through woven wire gauze.
    """
    return {
        # 1. 12mm Multi-Layer Tempered Glass Tabletop (Ref 4 400% Crop Calibrated!)
        "glass_top": make_pbr_mat(
            "M_Glass_Top", base_color=(0.76, 0.90, 0.89, 1.0),
            metallic=0.0, roughness=0.015, ior=1.52, coat=1.0, coat_rough=0.012,
            transmission=0.72, alpha=1.0
        ),
        "glass_edge": make_pbr_mat(
            "M_Glass_Edge", albedo_tex="glass_edge_optical.png",
            metallic=0.0, roughness=0.045, ior=1.52, coat=1.0, coat_rough=0.018,
            transmission=0.14, uv_scale=(1.0, 1.0)
        ),
        "glass_reveal": make_pbr_mat(
            "M_Glass_RevealGap", base_color=(0.012, 0.015, 0.018, 1.0),
            metallic=0.0, roughness=0.92
        ),
        "table_core": make_pbr_mat(
            "M_Table_Core", base_color=(0.18, 0.32, 0.34, 1.0),   # Calm Ref-4 cool cyan-grey substrate (zero washout!)
            rough_tex="powder_coat_rough.png", norm_tex="powder_coat_norm.png", norm_strength=0.16, uv_scale=(4.0, 4.0)
        ),
        "table_underside": make_pbr_mat(
            "M_Table_Underside_Dark", base_color=(0.028, 0.032, 0.038, 1.0),  # Deep occluded matte underside steel (ZERO whiteout!)
            metallic=0.0, roughness=0.78
        ),
        "rubber_trim": make_pbr_mat(
            "M_Rubber_Trim", base_color=(0.016, 0.019, 0.024, 1.0),  # Deep matte charcoal bumper trim (Ref 4!)
            rough_tex="rubber_nylon_rough.png", norm_tex="rubber_nylon_norm.png", norm_strength=0.56, uv_scale=(14.0, 14.0)
        ),

        # 2. Four Physical Metal Tiers (Mirror Chrome / Brushed Aluminum / Medium Steel Frame / Stainless)
        "chrome": make_pbr_mat(
            "M_Chrome_Mirror", base_color=(0.80, 0.82, 0.86, 1.0),
            metallic=1.0, roughness=0.032, rough_tex="chrome_micro_rough.png", uv_scale=(3.0, 3.0)
        ),
        "arm_alum": make_pbr_mat(
            "M_Arm_Aluminum", base_color=(0.58, 0.61, 0.64, 1.0),
            metallic=0.90, rough_tex="alum_brushed_rough.png", norm_tex="alum_brushed_norm.png",
            norm_strength=0.34, uv_scale=(6.0, 3.0)
        ),
        "steel_frame": make_pbr_mat(
            "M_Steel_Profile", base_color=(0.17, 0.185, 0.205, 1.0),  # Exact Ref-4 medium-dark extruded aluminum frame!
            metallic=0.58, rough_tex="alum_brushed_rough.png", norm_tex="alum_brushed_norm.png",
            norm_strength=0.30, uv_scale=(4.0, 2.5)
        ),
        "hardware_metal": make_pbr_mat(
            "M_Hardware_Metal", base_color=(0.64, 0.67, 0.70, 1.0),
            metallic=0.94, rough_tex="stainless_rough.png", norm_tex="stainless_norm.png",
            norm_strength=0.24, uv_scale=(10.0, 10.0)
        ),
        "stool_steel": make_pbr_mat(
            "M_Stool_Steel", base_color=(0.025, 0.028, 0.035, 1.0),
            metallic=0.62, rough_tex="powder_coat_rough.png", norm_tex="powder_coat_norm.png",
            norm_strength=0.32, coat=0.18, uv_scale=(8.0, 8.0)
        ),

        # 3. Five Physically Calibrated Differentiated Whites (albedo 0.60–0.76 -> rich sculptural shading, ZERO whiteout!)
        "arm_white": make_pbr_mat(
            "M_Arm_Joint_White_PP", base_color=(0.62, 0.615, 0.600, 1.0),
            rough_tex="plastic_pp_rough.png", norm_tex="plastic_pp_norm.png",
            norm_strength=0.36, coat=0.18, coat_rough=0.22, uv_scale=(12.0, 12.0)
        ),
        "arm_seam_ao": make_pbr_mat(
            "M_Arm_PartingSeam", base_color=(0.12, 0.14, 0.17, 1.0),
            roughness=0.72
        ),
        "hood_collar_white": make_pbr_mat(
            "M_Hood_Collar_White_Ribbed", base_color=(0.60, 0.625, 0.655, 1.0),
            rough_tex="plastic_pp_rough.png", norm_tex="plastic_pp_norm.png",
            norm_strength=0.28, coat=0.14, coat_rough=0.24, uv_scale=(14.0, 14.0)
        ),
        "vent_white": make_pbr_mat(
            "M_Vent_Housing_PowderWhite", base_color=(0.66, 0.67, 0.68, 1.0),
            metallic=0.05, rough_tex="powder_coat_rough.png", norm_tex="powder_coat_norm.png",
            norm_strength=0.30, coat=0.28, coat_rough=0.18, uv_scale=(3.5, 3.5)
        ),
        "faucet_white": make_pbr_mat(
            "M_Faucet_EpoxyWhite", base_color=(0.76, 0.77, 0.785, 1.0),
            metallic=0.04, roughness=0.10, coat=0.90, coat_rough=0.035
        ),
        "vent_plate": make_pbr_mat(
            "M_Socket_ABS_White", base_color=(0.64, 0.64, 0.625, 1.0),
            rough_tex="plastic_pp_rough.png", norm_tex="plastic_pp_norm.png",
            norm_strength=0.22, uv_scale=(16.0, 16.0)
        ),

        # 4. Crystal-Clear Polycarbonate Dome Hood (Ref 2!)
        "hood_clear": make_pbr_mat(
            "M_Hood_Clear_PC", base_color=(0.985, 0.992, 1.0, 1.0),
            metallic=0.0, roughness=0.034, ior=1.58, coat=1.0, coat_rough=0.016,
            transmission=0.95, alpha=1.0
        ),

        # 5. FUMEX Accent Inlays, Knurled Nylon Knobs & Spec Nameplate
        "arm_inlay": make_pbr_mat(
            "M_Arm_InlayGrey", base_color=(0.38, 0.41, 0.45, 1.0),
            rough_tex="plastic_pp_rough.png", norm_tex="plastic_pp_norm.png",
            norm_strength=0.30, uv_scale=(12.0, 12.0)
        ),
        "arm_knob": make_pbr_mat(
            "M_Arm_KnobDark", base_color=(0.042, 0.052, 0.072, 1.0),
            rough_tex="rubber_nylon_rough.png", norm_tex="rubber_nylon_norm.png",
            norm_strength=0.52, uv_scale=(18.0, 18.0)
        ),
        "arm_label": make_pbr_mat(
            "M_Arm_FumexLabel", albedo_tex="decal_fumex_label.png",
            metallic=0.14, roughness=0.28, coat=0.32, uv_scale=(1.0, 1.0)
        ),

        # 6. Sink Epoxy Composite, Cabinet Door & Faucet Controls
        "sink_epoxy": make_pbr_mat(
            "M_Sink_Epoxy_Composite", base_color=(0.007, 0.008, 0.011, 1.0),  # True Ref-4 deep jet-black epoxy sink!
            rough_tex="epoxy_sink_rough.png", norm_tex="epoxy_sink_norm.png",
            norm_strength=0.42, coat=0.08, coat_rough=0.36, uv_scale=(6.0, 6.0)
        ),
        "sink_door": make_pbr_mat(
            "M_Sink_Door", base_color=(0.20, 0.215, 0.235, 1.0),  # Exact Ref-4 medium-grey powder-coated cabinet door!
            metallic=0.08, rough_tex="powder_coat_rough.png", norm_tex="powder_coat_norm.png",
            norm_strength=0.28, coat=0.16, coat_rough=0.26, uv_scale=(4.0, 4.0)
        ),
        "faucet_knob": make_pbr_mat(
            "M_Faucet_Knob", base_color=(0.30, 0.33, 0.36, 1.0),
            rough_tex="rubber_nylon_rough.png", norm_tex="rubber_nylon_norm.png",
            norm_strength=0.36, uv_scale=(16.0, 16.0)
        ),
        "faucet_blue": make_pbr_mat(
            "M_Faucet_IndexBlue", base_color=(0.04, 0.28, 0.76, 1.0), roughness=0.22, coat=0.65
        ),
        "faucet_green": make_pbr_mat(
            "M_Faucet_IndexGreen", base_color=(0.05, 0.48, 0.24, 1.0), roughness=0.22, coat=0.65
        ),

        # 7. Cubby, Pebble Leather Stool Cushion & Vent Fascia / Emissive LCD
        "cubby_lav": make_pbr_mat(
            "M_Cubby_Lavender", base_color=(0.14, 0.135, 0.225, 1.0),  # Deep calm shaded matte slate-lavender (anti-whiteout!)
            roughness=0.72, norm_tex="powder_coat_norm.png",
            norm_strength=0.24, uv_scale=(5.0, 5.0)
        ),
        "stool_seat": make_pbr_mat(
            "M_Stool_Seat", base_color=(0.19, 0.18, 0.275, 1.0),       # Calm Ref-4 pebble leather lavender-grey!
            rough_tex="leather_seat_rough.png", norm_tex="leather_seat_norm.png",
            norm_strength=0.48, coat=0.10, coat_rough=0.32, uv_scale=(10.0, 10.0)
        ),
        "vent_charcoal": make_pbr_mat(
            "M_Vent_Charcoal", base_color=(0.022, 0.028, 0.040, 1.0),
            metallic=0.12, rough_tex="powder_coat_rough.png", norm_tex="powder_coat_norm.png",
            norm_strength=0.32, uv_scale=(6.0, 6.0)
        ),
        "vent_screen": make_pbr_mat(
            "M_Vent_DisplayLCD", albedo_tex="decal_vent_display.png",
            roughness=0.12, coat=0.75, coat_rough=0.04,
            emit_tex="decal_vent_display.png", emit_strength=1.20, uv_scale=(1.0, 1.0)
        ),
        "vent_led": make_pbr_mat(
            "M_Vent_LED", base_color=(0.12, 0.96, 0.44, 1.0), roughness=0.18, emit_strength=2.8
        ),
        "vent_red": make_pbr_mat(
            "M_Vent_SwitchRed", base_color=(0.68, 0.07, 0.07, 1.0), roughness=0.28, coat=0.42
        ),

        # 8. Scheme B Minimal Equipment (Photo-Accurate Royal-Blue Cast-Iron Retort + Slender Black Tripod & Open-Mesh Gauze!)
        "retort_blue": make_pbr_mat(
            "M_Retort_Blue", base_color=(0.008, 0.036, 0.28, 1.0),   # Exact Ref-4 deep royal cobalt-blue hammered cast iron!
            metallic=0.14, rough_tex="cast_iron_rough.png", norm_tex="cast_iron_norm.png",
            norm_strength=0.72, coat=0.14, coat_rough=0.30, uv_scale=(10.0, 10.0)
        ),
        "retort_bosshead": make_pbr_mat(
            "M_Retort_Bosshead", base_color=(0.055, 0.062, 0.072, 1.0), # Dark oxidized cast zinc-alloy clamp block!
            metallic=0.72, rough_tex="cast_iron_rough.png", norm_tex="cast_iron_norm.png",
            norm_strength=0.48, uv_scale=(14.0, 14.0)
        ),
        "tripod_black": make_pbr_mat(
            "M_Tripod_Black", base_color=(0.012, 0.014, 0.018, 1.0), # True deep charcoal-black powder-coated steel wire rod!
            metallic=0.42, rough_tex="cast_iron_rough.png", norm_tex="cast_iron_norm.png",
            norm_strength=0.44, coat=0.10, coat_rough=0.38, uv_scale=(14.0, 14.0)
        ),
        "ceramic_white": make_pbr_mat(
            "M_Ceramic_White", base_color=(0.68, 0.67, 0.63, 1.0),   # Natural matte fibrous off-white ceramic pad!
            rough_tex="rubber_nylon_rough.png", norm_tex="rubber_nylon_norm.png",
            norm_strength=0.44, uv_scale=(16.0, 16.0)
        ),
        "wire_gauze": make_pbr_mat(
            "M_Wire_Gauze", albedo_tex="wire_gauze_albedo.png",
            metallic=0.68, roughness=0.40, norm_tex="wire_gauze_norm.png",
            norm_strength=0.88, uv_scale=(1.0, 1.0),
            use_alpha_blend=False, alpha_from_albedo=True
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
# 2. MULTI-LAYER 12mm GLASS TABLETOP + ANTI-WHITEOUT UNDERSIDE UPGRADE
# =============================================================================
def _build_layered_glass_tabletop(troot, name, M, col):
    """
    Rebuilds the student table tabletop into a physically accurate 3-layer industrial assembly (Ref 4):
      1. Lower cool cyan-grey substrate board (`M_Table_Core` on top, `M_Table_Underside_Dark` underneath).
      2. Dark charcoal matte PVC/rubber perimeter bumper + corner guard caps + REAL physical 1.8 mm
         recessed shadow reveal gap (`M_Glass_RevealGap`) tucked directly beneath the glass perimeter.
      3. 12 mm tempered glass edge frame (`M_Glass_Edge` with custom vertical UV 0->1 mapping `glass_edge_optical.png`
         so bottom seam is deep ink-emerald -> chamfered mid green -> bright polished top highlight ridge!)
         plus a dedicated clean planar top surface (`{name}_GlassPlanar` at Z = 0.780 m, `M_Glass_Top`)
         for Three.js real-time dynamic Planar Reflection + Schlick Fresnel!
    """
    W = s2.CONFIRMED_FROM_PHOTO["table_w"]     # 1.240 m
    D = s2.CONFIRMED_FROM_PHOTO["table_d"]     # 0.620 m
    H = s2.CONFIRMED_FROM_PHOTO["table_h"]     # 0.780 m
    gt = s2.CONFIRMED_FROM_PHOTO["glass_thick"]  # 0.012 m

    # Remove old Stage 2 simple tabletop & bumper meshes for this station (preserving legs/cubby/aprons)
    remove_prefixes = (f"{name}_GlassTop", f"{name}_CoreBoard", f"{name}_Trim", f"{name}_CornerCap_")
    for ch in list(troot.children):
        if ch.name.startswith(remove_prefixes):
            bpy.data.objects.remove(ch, do_unlink=True)

    # Layer 1: Substrate Core Board (top = cool cyan-grey laminate, bottom/sides = dark occluded underside)
    bm_core = bmesh.new()
    bmesh.ops.create_cube(bm_core, size=1.0)
    bmesh.ops.scale(bm_core, vec=(W - 0.024, D - 0.024, 0.020), verts=bm_core.verts)
    for f in bm_core.faces:
        f.material_index = 0 if f.normal.z > 0.5 else 1
    s2._finish_mesh(bm_core, f"{name}_CoreBoard", [M["table_core"], M["table_underside"]], col, troot,
                    loc=(0, 0, H - gt - 0.0105), smooth=False, bevel_w=0.0)

    # Layer 2: Dark Charcoal Rubber Bumper Apron + Rounded Corner Guards + Real 1.8mm Recessed Reveal Gap!
    trim_h = 0.024
    trim_t = 0.0135
    # Bumper top sits at Z = H - gt - 0.0018 (= 0.7662 m), creating a physical 1.8 mm recessed reveal channel
    # right underneath the overhanging 12 mm tempered glass edge (Z = 0.7680..0.7800 m)!
    tz = (H - gt - 0.0018) - trim_h * 0.5
    s2.add_box(f"{name}_TrimF", (W - 0.020, trim_t, trim_h), M["rubber_trim"], col, troot,
               loc=(0, -D / 2 + trim_t / 2, tz), bevel_w=0.0032, bevel_segs=2)
    s2.add_box(f"{name}_TrimB", (W - 0.020, trim_t, trim_h), M["rubber_trim"], col, troot,
               loc=(0,  D / 2 - trim_t / 2, tz), bevel_w=0.0032, bevel_segs=2)
    s2.add_box(f"{name}_TrimL", (trim_t, D - 0.020, trim_h), M["rubber_trim"], col, troot,
               loc=(-W / 2 + trim_t / 2, 0, tz), bevel_w=0.0032, bevel_segs=2)
    s2.add_box(f"{name}_TrimR", (trim_t, D - 0.020, trim_h), M["rubber_trim"], col, troot,
               loc=( W / 2 - trim_t / 2, 0, tz), bevel_w=0.0032, bevel_segs=2)
    for sx in (-1, 1):
        for sy in (-1, 1):
            s2.add_box(f"{name}_CornerCap_{sx}_{sy}", (0.023, 0.023, trim_h + 0.002), M["rubber_trim"], col, troot,
                       loc=(sx * (W / 2 - 0.0115), sy * (D / 2 - 0.0115), tz + 0.0005), bevel_w=0.0042, bevel_segs=2)

    # Recessed dark assembly reveal strip inside the 1.8 mm gap between glass bottom & rubber bumper
    s2.add_box(f"{name}_RevealGap", (W - 0.015, D - 0.015, 0.0024), M["glass_reveal"], col, troot,
               loc=(0, 0, H - gt - 0.0009), bevel_w=0.0)

    # Layer 3a: 12 mm Tempered Glass Optical Bevel Rim (custom vertical UVs V=0 bottom -> V=1 top chamfer ridge!)
    gw = W - 0.009
    gd = D - 0.009
    hw, hd = gw * 0.5, gd * 0.5
    cham = 0.0022   # 2.2 mm crisp 45-degree polished top & bottom glass chamfers
    rc = 0.0075     # 7.5 mm rounded safety glass corners
    # Generate rounded rectangle perimeter points (CCW)
    perim = []
    arc_segs = 5
    corners = [
        ( hw - rc, -hd + rc, -math.pi * 0.5, 0.0),
        ( hw - rc,  hd - rc,  0.0,           math.pi * 0.5),
        (-hw + rc,  hd - rc,  math.pi * 0.5, math.pi),
        (-hw + rc, -hd + rc,  math.pi,       math.pi * 1.5),
    ]
    for cx, cy, a0, a1 in corners:
        for k in range(arc_segs + 1):
            a = a0 + (a1 - a0) * (k / float(arc_segs))
            perim.append((cx + rc * math.cos(a), cy + rc * math.sin(a)))

    # Vertical cross-section levels (inset, z_local, v_coord) from bottom seam (0.0) to top flat chamfer (1.0)
    # Terminates cleanly edge-to-edge with GlassPlanar at (cham, H) so ZERO coplanar overlap/sawtooth occurs!
    z0 = H - gt
    levels = [
        (cham,  z0 + 0.0000, 0.00),  # Bottom chamfer inner edge (deep dark ink-emerald)
        (0.0,   z0 + cham,   0.18),  # Bottom vertical wall start
        (0.0,   H  - cham,   0.76),  # Top vertical wall end
        (cham,  H,           1.00),  # Top polished 45-deg bevel ridge meeting GlassPlanar cleanly!
    ]

    bm_rim = bmesh.new()
    uv_rim = bm_rim.loops.layers.uv.verify()
    n_p = len(perim)
    # Compute cumulative arc length for clean horizontal U tiling
    u_vals = [0.0]
    for i in range(n_p):
        x0, y0 = perim[i]
        x1, y1 = perim[(i + 1) % n_p]
        u_vals.append(u_vals[-1] + math.hypot(x1 - x0, y1 - y0))
    total_len = u_vals[-1]

    rings = []
    for inset, z_lvl, v_uv in levels:
        ring = []
        for (px, py) in perim:
            # Inset radially toward center along local corner normal
            sx = 1.0 if px >= 0 else -1.0
            sy = 1.0 if py >= 0 else -1.0
            ix = px - sx * inset if abs(px) > hw - rc - 1e-4 else px
            iy = py - sy * inset if abs(py) > hd - rc - 1e-4 else py
            # Smooth radial inset on corner arcs
            if abs(px) > hw - rc - 1e-4 and abs(py) > hd - rc - 1e-4:
                ccx = sx * (hw - rc)
                ccy = sy * (hd - rc)
                dx, dy = px - ccx, py - ccy
                dl = math.hypot(dx, dy) + 1e-8
                ix = ccx + dx * max(0.001, (dl - inset)) / dl
                iy = ccy + dy * max(0.001, (dl - inset)) / dl
            ring.append(bm_rim.verts.new((ix, iy, z_lvl)))
        rings.append((ring, v_uv))

    for li in range(len(rings) - 1):
        rA, vA = rings[li]
        rB, vB = rings[li + 1]
        for i in range(n_p):
            inext = (i + 1) % n_p
            u0 = (u_vals[i] / total_len) * 6.0
            u1 = (u_vals[i + 1] / total_len) * 6.0
            f = bm_rim.faces.new((rA[i], rA[inext], rB[inext], rB[i]))
            for loop, uv in zip(f.loops, ((u0, vA), (u1, vA), (u1, vB), (u0, vB))):
                loop[uv_rim].uv = uv

    bmesh.ops.recalc_face_normals(bm_rim, faces=bm_rim.faces)
    me_rim = bpy.data.meshes.new(f"{name}_GlassEdgeRim")
    bm_rim.to_mesh(me_rim); bm_rim.free()
    me_rim.polygons.foreach_set("use_smooth", [True] * len(me_rim.polygons))
    me_rim.materials.append(M["glass_edge"])
    me_rim.update()
    obj_rim = bpy.data.objects.new(f"{name}_GlassEdgeRim", me_rim)
    obj_rim.parent = troot
    col.objects.link(obj_rim)

    # Layer 3b: Dedicated Clean Planar Reflective Top Surface (`Z = 0.7800 m`, `M_Glass_Top`)
    # Exported cleanly as its own mesh node so Three.js binds Real-Time Planar Reflection + Schlick Fresnel directly!
    bm_top = bmesh.new()
    uv_top = bm_top.loops.layers.uv.verify()
    top_verts = []
    for (px, py) in perim:
        sx = 1.0 if px >= 0 else -1.0
        sy = 1.0 if py >= 0 else -1.0
        ix = px - sx * cham if abs(px) > hw - rc - 1e-4 else px
        iy = py - sy * cham if abs(py) > hd - rc - 1e-4 else py
        if abs(px) > hw - rc - 1e-4 and abs(py) > hd - rc - 1e-4:
            ccx, ccy = sx * (hw - rc), sy * (hd - rc)
            dx, dy = px - ccx, py - ccy
            dl = math.hypot(dx, dy) + 1e-8
            ix = ccx + dx * max(0.001, (dl - cham)) / dl
            iy = ccy + dy * max(0.001, (dl - cham)) / dl
        top_verts.append(bm_top.verts.new((ix, iy, H)))
    f_top = bm_top.faces.new(top_verts)
    for loop in f_top.loops:
        co = loop.vert.co
        loop[uv_top].uv = ((co.x + hw) / gw, (co.y + hd) / gd)
    bmesh.ops.triangulate(bm_top, faces=bm_top.faces)
    bmesh.ops.recalc_face_normals(bm_top, faces=bm_top.faces)
    me_top = bpy.data.meshes.new(f"{name}_GlassPlanar")
    bm_top.to_mesh(me_top); bm_top.free()
    me_top.materials.append(M["glass_top"])
    me_top.update()
    obj_top = bpy.data.objects.new(f"{name}_GlassPlanar", me_top)
    obj_top.parent = troot
    col.objects.link(obj_top)


# =============================================================================
# 3. PHOTO-ACCURATE SCHEME B EQUIPMENT (Blue Sloped-Skirt Retort + Slender Black Tripod)
# =============================================================================
def _make_sloped_cast_iron_base(name, w_bot, d_bot, h, mat, col, parent):
    """
    Authentic middle-school chemistry laboratory sloped-skirt cast-iron retort base
    (verified directly against Ref 4 400% crop & Wikimedia Commons `Retort_stand_2.jpg`):
      - Flat top deck (tapered inward by ~9 mm per side), chamfered perimeter shoulder
      - Sloped cast-iron outer walls flaring downward to the footprint
      - Arched underside cutouts along all 4 sides forming 4 integral cast corner feet resting cleanly at Z = 0!
    """
    bm = bmesh.new()
    # Grid subdivision along X and Y so the underside arches smoothly on all 4 sides!
    nx, ny = 10, 14
    x_bot = [(-0.5 + i / nx) * w_bot for i in range(nx + 1)]
    y_bot = [(-0.5 + j / ny) * d_bot for j in range(ny + 1)]
    w_top = w_bot - 0.018
    d_top = d_bot - 0.018
    x_top = [(-0.5 + i / nx) * w_top for i in range(nx + 1)]
    y_top = [(-0.5 + j / ny) * d_top for j in range(ny + 1)]

    def _arch_z(u, v):
        """Returns underside Z height: 0.000 at all 4 corner foot zones, arching smoothly up to 6.5mm in mid-spans!"""
        # Corner foot zones: within 22% of both edges -> solid flat foot at Z = 0
        dx = abs(u - 0.5) * 2.0  # 0 center .. 1 edge
        dy = abs(v - 0.5) * 2.0
        # Arch along X-sides (when dy is near 1 and dx < 0.72) and along Y-sides (when dx is near 1 and dy < 0.76)
        arch_x = max(0.0, 1.0 - (dx / 0.70) ** 2)
        arch_y = max(0.0, 1.0 - (dy / 0.76) ** 2)
        # Keep interior underside recessed (~8mm hollow casting pocket) while 4 corners drop cleanly to Z = 0!
        corner_mask = max(0.0, min(1.0, (dx - 0.62) / 0.16)) * max(0.0, min(1.0, (dy - 0.68) / 0.16))
        z_arch = 0.0068 * max(arch_x, arch_y) * (1.0 - corner_mask)
        # Recessed hollow underside belly inside perimeter
        if dx < 0.84 and dy < 0.86:
            z_arch = max(z_arch, 0.0075 * (1.0 - corner_mask))
        return z_arch

    # Create top deck grid (Z = h), shoulder ring (Z = h - 0.0025), and bottom skirt grid (Z = arch_z)
    top_grid = [[None] * (ny + 1) for _ in range(nx + 1)]
    bot_grid = [[None] * (ny + 1) for _ in range(nx + 1)]
    for i in range(nx + 1):
        u = i / float(nx)
        for j in range(ny + 1):
            v = j / float(ny)
            # Subtle rounded corner inset on footprint & deck
            cx = abs(u - 0.5) * 2.0
            cy = abs(v - 0.5) * 2.0
            r_round = 0.0
            if cx > 0.88 and cy > 0.88:
                r_round = 0.0045
            sx = 1.0 if x_bot[i] >= 0 else -1.0
            sy = 1.0 if y_bot[j] >= 0 else -1.0
            xb = x_bot[i] - sx * r_round
            yb = y_bot[j] - sy * r_round
            xt = x_top[i] - sx * (r_round * 0.85)
            yt = y_top[j] - sy * (r_round * 0.85)
            top_grid[i][j] = bm.verts.new((xt, yt, h))
            bot_grid[i][j] = bm.verts.new((xb, yb, _arch_z(u, v)))

    # Top faces & bottom faces
    for i in range(nx):
        for j in range(ny):
            bm.faces.new((top_grid[i][j], top_grid[i + 1][j], top_grid[i + 1][j + 1], top_grid[i][j + 1]))
            bm.faces.new((bot_grid[i][j], bot_grid[i][j + 1], bot_grid[i + 1][j + 1], bot_grid[i + 1][j]))

    # 4 Sloped outer skirt walls
    for i in range(nx):
        bm.faces.new((bot_grid[i][0], bot_grid[i + 1][0], top_grid[i + 1][0], top_grid[i][0]))
        bm.faces.new((bot_grid[i + 1][ny], bot_grid[i][ny], top_grid[i][ny], top_grid[i + 1][ny]))
    for j in range(ny):
        bm.faces.new((bot_grid[0][j + 1], bot_grid[0][j], top_grid[0][j], top_grid[0][j + 1]))
        bm.faces.new((bot_grid[nx][j], bot_grid[nx][j + 1], top_grid[nx][j + 1], top_grid[nx][j]))

    return s2._finish_mesh(bm, name, mat, col, parent, smooth=True, bevel_w=0.0022, bevel_segs=2, weighted_normal=True)


def _make_woven_wire_gauze_mesh(name, size_xy, thickness, mat, col, parent, loc, rot):
    """
    Square woven steel wire gauze (`126 × 126 mm`) with EXACT [0,1]x[0,1] planar UV mapping
    so `wire_gauze_albedo.png` (alpha-cutout open mesh + folded metallic perimeter hem) aligns 1:1 to all 4 edges!
    Includes subtle 0.6 mm natural flatness variation so it never looks like a sterile CAD slab.
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    n = 6
    hs = size_xy * 0.5
    ht = thickness * 0.5
    top_g = [[None] * (n + 1) for _ in range(n + 1)]
    bot_g = [[None] * (n + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        u = i / float(n)
        x = (u - 0.5) * size_xy
        for j in range(n + 1):
            v = j / float(n)
            y = (v - 0.5) * size_xy
            # Gentle 0.5mm natural hand-formed edge curve
            dz = 0.00045 * math.sin(u * math.pi) * math.sin(v * math.pi)
            top_g[i][j] = bm.verts.new((x, y,  ht + dz))
            bot_g[i][j] = bm.verts.new((x, y, -ht + dz))

    for i in range(n):
        for j in range(n):
            u0, u1 = i / float(n), (i + 1) / float(n)
            v0, v1 = j / float(n), (j + 1) / float(n)
            ft = bm.faces.new((top_g[i][j], top_g[i + 1][j], top_g[i + 1][j + 1], top_g[i][j + 1]))
            for lp, uv in zip(ft.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                lp[uv_layer].uv = uv
            fb = bm.faces.new((bot_g[i][j], bot_g[i][j + 1], bot_g[i + 1][j + 1], bot_g[i + 1][j]))
            for lp, uv in zip(fb.loops, ((u0, v0), (u0, v1), (u1, v1), (u1, v0))):
                lp[uv_layer].uv = uv

    # Thin solid perimeter folded metal edges (mapped inside the 3.5% solid hem margin -> opaque metal rim!)
    for i in range(n):
        u0, u1 = i / float(n), (i + 1) / float(n)
        f1 = bm.faces.new((bot_g[i][0], bot_g[i + 1][0], top_g[i + 1][0], top_g[i][0]))
        for lp, uv in zip(f1.loops, ((u0, 0.01), (u1, 0.01), (u1, 0.02), (u0, 0.02))):
            lp[uv_layer].uv = uv
        f2 = bm.faces.new((bot_g[i + 1][n], bot_g[i][n], top_g[i][n], top_g[i + 1][n]))
        for lp, uv in zip(f2.loops, ((u1, 0.99), (u0, 0.99), (u0, 0.98), (u1, 0.98))):
            lp[uv_layer].uv = uv
    for j in range(n):
        v0, v1 = j / float(n), (j + 1) / float(n)
        f3 = bm.faces.new((bot_g[0][j + 1], bot_g[0][j], top_g[0][j], top_g[0][j + 1]))
        for lp, uv in zip(f3.loops, ((0.01, v1), (0.01, v0), (0.02, v0), (0.02, v1))):
            lp[uv_layer].uv = uv
        f4 = bm.faces.new((bot_g[n][j], bot_g[n][j + 1], top_g[n][j + 1], top_g[n][j]))
        for lp, uv in zip(f4.loops, ((0.99, v0), (0.99, v1), (0.98, v1), (0.98, v0))):
            lp[uv_layer].uv = uv

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    me.polygons.foreach_set("use_smooth", [False] * len(me.polygons))
    me.materials.append(mat)
    me.update()
    obj = bpy.data.objects.new(name, me)
    obj.location = loc
    obj.rotation_euler = rot
    obj.parent = parent
    col.objects.link(obj)
    return obj


def _make_ribbed_thumbscrew(name, r_knob, length, mat_knob, mat_screw, col, parent, loc, rot):
    """Authentic ribbed cylindrical laboratory bosshead thumbscrew knob + exposed threaded steel shaft."""
    kroot = s2._empty(name, col, parent=parent, loc=loc, rot=rot)
    # Threaded steel shaft protruding into bosshead (-Z)
    s2.add_cyl(f"{name}_Shaft", 0.0026, 0.0026, length, mat_screw, col, kroot, loc=(0, 0, -length * 0.5), segs=12)
    # Fluted/ribbed grip barrel on outer end (+Z)
    bm = bmesh.new()
    flutes = 14
    n_p = flutes * 2
    r_in = r_knob * 0.87
    h_knob = 0.015
    r_bot, r_mid0, r_mid1, r_top = [], [], [], []
    for i in range(n_p):
        a = 2.0 * math.pi * i / n_p
        rr = r_knob if (i % 2 == 0) else r_in
        r_bot.append(bm.verts.new((r_knob * 0.72 * math.cos(a), r_knob * 0.72 * math.sin(a), 0.0)))
        r_mid0.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), 0.002)))
        r_mid1.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), h_knob - 0.002)))
        r_top.append(bm.verts.new((r_knob * 0.82 * math.cos(a), r_knob * 0.82 * math.sin(a), h_knob)))
    for rA, rB in ((r_bot, r_mid0), (r_mid0, r_mid1), (r_mid1, r_top)):
        for i in range(n_p):
            inext = (i + 1) % n_p
            bm.faces.new((rA[i], rA[inext], rB[inext], rB[i]))
    bm.faces.new(list(reversed(r_bot)))
    bm.faces.new(r_top)
    s2._finish_mesh(bm, f"{name}_Knob", mat_knob, col, kroot, smooth=True)
    return kroot


def build_minimal_scheme_b_props(M, col, parent, loc=(-0.86, 0.0, 0.0)):
    """
    Scheme B (Photo-Accurate Minimal Equipment — Reconstructed from Ref 4 400% Crop & Real Lab Photos):
      - Placed ONLY on Left Table (Station_L); Right Table (Station_R) stays 100% EMPTY!
      - 1 Deep Royal-Blue Sloped-Skirt Cast-Iron Retort Stand (4 arched corner feet, cast boss + hex nut,
        slender Ø9.6mm brushed stainless rod, dark cast dual-slot bosshead + royal-blue/charcoal ribbed
        thumbscrews + black powder-coated iron ring!).
      - 1 Slender Black Steel Wire-Rod Tripod (Ø5.6mm top ring, 3 slender Ø5.4mm splayed legs with top
        weld-wrap loops & outward-flared bent ski-feet resting flat on glass, ZERO bulky rubber stool caps!)
        topped by 126x126mm alpha-cutout see-through woven dark steel wire gauze + raised matte ceramic circle.
    """
    proot = s2._empty("Minimal_Equipment_L", col, parent=parent, loc=loc)
    H = s2.CONFIRMED_FROM_PHOTO["table_h"]

    # 1. Deep Royal-Blue Sloped-Skirt Cast-Iron Retort Stand (natural +6 deg yaw!)
    rs = s2._empty("RetortStand_Hero", col, parent=proot, loc=(-0.21, -0.015, H), rot=(0, 0, math.radians(6.0)))
    base_h = 0.020
    _make_sloped_cast_iron_base("RS_CastBase", 0.136, 0.210, base_h, M["retort_blue"], col, rs)

    # Integral cast-iron boss socket + machined steel washer + hex locknut at rear center (Y = +0.070)
    rod_y = 0.070
    s2.add_cyl("RS_CastBoss", 0.0155, 0.0125, 0.0085, M["retort_blue"], col, rs,
               loc=(0, rod_y, base_h + 0.0035), segs=22, bevel_w=0.0014)
    s2.add_cyl("RS_Washer", 0.0108, 0.0108, 0.0022, M["hardware_metal"], col, rs,
               loc=(0, rod_y, base_h + 0.0086), segs=20)
    s2.add_hex_bolt("RS_LockNut", 0.0092, 0.0075, M["hardware_metal"], col, rs,
                    loc=(0, rod_y, base_h + 0.0132))

    # Slender brushed stainless steel upright rod (Ø 9.6 mm x 530 mm)
    rod_h = 0.530
    s2.add_cyl("RS_StainlessRod", 0.0048, 0.0048, rod_h, M["hardware_metal"], col, rs,
               loc=(0, rod_y, base_h + 0.008 + rod_h * 0.5), segs=20, bevel_w=0.0008, bevel_segs=1)

    # Authentic Cast Dual-Slot Orthogonal Bosshead + Ribbed Blue & Charcoal Thumbscrews!
    z_c = 0.278
    # Main dark cast body + slotted rear yoke jaw & forward horizontal clamp barrel
    s2.add_box("RS_BossheadMain", (0.022, 0.044, 0.024), M["retort_bosshead"], col, rs,
               loc=(0, rod_y - 0.018, z_c), bevel_w=0.0024, bevel_segs=2, weighted_normal=True)
    s2.add_cyl("RS_BossheadCollarV", 0.0095, 0.0095, 0.024, M["retort_bosshead"], col, rs,
               loc=(0, rod_y, z_c), segs=18, bevel_w=0.0014)
    s2.add_cyl("RS_BossheadCollarH", 0.0092, 0.0092, 0.022, M["retort_bosshead"], col, rs,
               loc=(0, rod_y - 0.036, z_c), rot=(math.radians(90), 0, 0), segs=18, bevel_w=0.0014)
    # Rear locking thumbscrew (royal-blue ribbed knob matching Ref 4!) + side stem lock thumbscrew (dark charcoal)
    _make_ribbed_thumbscrew("RS_ThumbBack", 0.0092, 0.018, M["retort_blue"], M["hardware_metal"], col, rs,
                            loc=(0, rod_y + 0.020, z_c), rot=(math.radians(-90), 0, 0))
    _make_ribbed_thumbscrew("RS_ThumbSide", 0.0086, 0.016, M["arm_knob"], M["hardware_metal"], col, rs,
                            loc=(0.020, rod_y - 0.032, z_c), rot=(0, math.radians(90), 0))

    # Black Powder-Coated Iron Retort Ring & Welded Stem (matches Ref 4 exact!)
    s2.add_seg("RS_RingStem", (0, rod_y - 0.034, z_c), (0, -0.022, z_c), 0.0032, M["tripod_black"], col, rs, segs=14)
    s2.add_cyl("RS_RingWeld", 0.0052, 0.0044, 0.009, M["tripod_black"], col, rs,
               loc=(0, -0.023, z_c), rot=(math.radians(90), 0, 0), segs=12)
    r_ret = 0.044
    ret_pts = [Vector((r_ret * math.cos(2 * math.pi * i / 32), -0.067 + r_ret * math.sin(2 * math.pi * i / 32), z_c)) for i in range(32)]
    s2.add_swept_tube("RS_IronRing", ret_pts, 0.0032, M["tripod_black"], col, rs, ring_segs=14, closed_loop=True)

    # 2. Slender Black Steel Wire-Rod Tripod + Alpha-Cutout Woven Ceramic Wire Gauze (natural -13 deg yaw!)
    tp = s2._empty("TripodGauze_Hero", col, parent=proot, loc=(0.20, -0.03, H), rot=(0, 0, math.radians(-13.0)))
    tp_h = 0.152
    tp_r = 0.055
    r_wire = 0.0028  # Ø 5.6 mm authentic slender steel wire rod!
    tp_pts = [Vector((tp_r * math.cos(2 * math.pi * i / 36), tp_r * math.sin(2 * math.pi * i / 36), tp_h)) for i in range(36)]
    s2.add_swept_tube("TP_TopRing", tp_pts, r_wire, M["tripod_black"], col, tp, ring_segs=14, closed_loop=True)

    # 3 slender splayed steel legs with top weld-wrap necks & outward-flared bent ski-feet (ZERO chunky rubber caps!)
    for k in range(3):
        a = k * (2 * math.pi / 3.0) + 0.42
        ca, sa = math.cos(a), math.sin(a)
        # Smooth continuous bent wire-rod path: weld wrap under ring -> wide splay -> curved elbow -> flat ski-foot on glass!
        leg_pts = [
            Vector(((tp_r - 0.001) * ca, (tp_r - 0.001) * sa, tp_h - 0.0015)),
            Vector(((tp_r + 0.003) * ca, (tp_r + 0.003) * sa, tp_h - 0.0065)),
            Vector(((tp_r + 0.009) * ca, (tp_r + 0.009) * sa, tp_h - 0.0200)),
            Vector((0.080 * ca,          0.080 * sa,          0.0580)),
            Vector((0.095 * ca,          0.095 * sa,          0.0110)),
            Vector((0.099 * ca,          0.099 * sa,          0.0042)),
            Vector((0.106 * ca,          0.106 * sa,          r_wire)),
            Vector((0.115 * ca,          0.115 * sa,          r_wire + 0.0005)),
        ]
        s2.add_swept_tube(f"TP_Leg_{k}", leg_pts, r_wire * 0.96, M["tripod_black"], col, tp, ring_segs=12, closed_loop=False)
        # Tiny forged weld collar where leg grips top ring
        s2.add_cyl(f"TP_WeldBead_{k}", 0.0042, 0.0038, 0.007, M["tripod_black"], col, tp,
                   loc=((tp_r + 0.0015) * ca, (tp_r + 0.0015) * sa, tp_h - 0.0032), segs=10)

    # True Open-Mesh See-Through Woven Steel Wire Gauze (126x126mm, exact [0,1] UV + physical folded metal rim!)
    gz_z = tp_h + r_wire + 0.0008
    gz_rot = (0, 0, math.radians(16.0))
    gz_root = s2._empty("TP_GauzeAssembly", col, parent=tp, loc=(0, 0, gz_z), rot=gz_rot)
    _make_woven_wire_gauze_mesh(
        "TP_GauzeScreen", 0.124, 0.0014, M["wire_gauze"], col, gz_root,
        loc=(0, 0, 0), rot=(0, 0, 0)
    )
    # Physical thin folded steel perimeter hem frame (gives crisp dark silhouette from side angles!)
    rim_t = 0.0038
    rim_h = 0.0018
    for sx in (-1, 1):
        s2.add_box(f"TP_GauzeHemX_{sx}", (rim_t, 0.126, rim_h), M["retort_bosshead"], col, gz_root,
                   loc=(sx * 0.0615, 0, 0), bevel_w=0.0004, bevel_segs=1)
    for sy in (-1, 1):
        s2.add_box(f"TP_GauzeHemY_{sy}", (0.126, rim_t, rim_h), M["retort_bosshead"], col, gz_root,
                   loc=(0, sy * 0.0615, 0), bevel_w=0.0004, bevel_segs=1)
    # Raised matte fibrous off-white circular ceramic center pad (Ø 84 mm x 2.2 mm, soft beveled edge!)
    s2.add_cyl("TP_CeramicDisk", 0.042, 0.041, 0.0024, M["ceramic_white"], col, gz_root,
               loc=(0, 0, 0.0007), segs=36, bevel_w=0.0008, bevel_segs=2)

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
        elif any(tag in nm for tag in ("_UnderRail_", "_Gusset_", "_CubbyRail_")):
            # Anti-whiteout: assign occluded deep matte steel + WeightedNormal so bottom faces NEVER bend normals upward into key light!
            obj.data.materials.clear()
            obj.data.materials.append(M["table_underside"])
            if not any(md.type == "WEIGHTED_NORMAL" for md in obj.modifiers):
                wn = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
                wn.keep_sharp = True
        elif any(tag in nm for tag in ("_CubbyBot", "_CubbyBack", "_CubbyWall_", "_ApronF", "_ApronB", "_SideTie_", "_SideTop_")):
            # Fix Stage 2 1-seg bevel smooth-normal bleed on planar beams & cubby underside!
            if not any(md.type == "WEIGHTED_NORMAL" for md in obj.modifiers):
                wn = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
                wn.keep_sharp = True

    # Upgrade both student tables to real 3-layer tempered glass + 1.8mm reveal gap + clean GlassPlanar top!
    for st_name in ("Station_L", "Station_R"):
        troot = bpy.data.objects.get(st_name)
        if troot:
            _build_layered_glass_tabletop(troot, st_name, M, c_base)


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
            groups = {"Opaque": [], "GlassPlanar": [], "Glass": [], "Gauze": [], "Decal": []}
            stack = [child]
            while stack:
                cur = stack.pop()
                if cur.type == "MESH":
                    mnames = [m.name for m in cur.data.materials if m]
                    if "GlassPlanar" in cur.name:
                        groups["GlassPlanar"].append(cur)
                    elif any("Wire_Gauze" in mn for mn in mnames):
                        groups["Gauze"].append(cur)
                    elif any("Decal_BeakerScale" in mn for mn in mnames):
                        groups["Decal"].append(cur)
                    elif any(mn in ("M_Hood_Clear_PC", "M_Glass_Labware") for mn in mnames):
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
