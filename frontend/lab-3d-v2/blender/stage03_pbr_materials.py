"""
EduEquip Lab 3D V2 — Stage 3:
Complete Physical-Scale PBR Material System, Real Window/LED Indoor HDRI Environment,
Concave Liquid Meniscus Geometry, Crisp Forward-Reading Decals & Blender/Three.js Consistency Pipeline.

STRICT STAGE 3 BOUNDARIES:
  - Builds ONLY 1 hero double-linked island in isolated scene `LabV2_Stage03_PBR`.
  - ZERO modifications to V1, Stage 1 archives, or Stage 2 archives (`stage02_hero_island.py/.blend/.glb`).
  - Saves editable `.blend` to `frontend/lab-3d-v2/blender/stage03_pbr_materials.blend` (keeps open in Blender!).
  - Exports PBR GLB with real glTF `KHR_materials_transmission / ior / clearcoat` to
    `frontend/lab-3d-v2/models/stage03_hero_island_pbr.glb`.
  - Computes exact Blender raw vs evaluated vs GLB exported vertex/triangle counts for Stage 3 audit!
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

import stage02_hero_island as s2  # Read-only reuse of Stage 2 verified industrial geometry!

BASE_DIR = os.path.abspath(os.path.join(THIS_DIR, ".."))
TEX_DIR = os.path.join(BASE_DIR, "textures", "stage03")
HDR_PATH = os.path.join(TEX_DIR, "lab_test_env.hdr")
BLEND_PATH = os.path.join(BASE_DIR, "blender", "stage03_pbr_materials.blend")
GLB_PATH = os.path.join(BASE_DIR, "models", "stage03_hero_island_pbr.glb")


# =============================================================================
# 1. PBR TEXTURE LOADER & GLTF-COMPATIBLE NODE GRAPH BUILDER
# =============================================================================
_IMG_CACHE = {}


def load_img(fname, colorspace="Non-Color"):
    key = (fname, colorspace)
    if key in _IMG_CACHE and _IMG_CACHE[key].name in bpy.data.images:
        return _IMG_CACHE[key]
    path = os.path.join(TEX_DIR, fname)
    img = bpy.data.images.load(path, check_existing=True)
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
    coat_rough=0.05,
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

    # Shared UV Mapping node for physical millimeter tiling
    tex_coord = None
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

    # Blender 5.3 EEVEE / glTF surface mode
    if use_alpha_blend or alpha < 0.99 or alpha_from_albedo:
        mat.surface_render_method = "BLENDED"
    else:
        mat.surface_render_method = "DITHERED"
    if transmission > 0.25 and hasattr(mat, "use_raytrace_refraction"):
        mat.use_raytrace_refraction = True
    return mat


def build_stage03_pbr_materials():
    """
    Complete Stage 3 PBR Material Library:
      - 5 distinct white industrial materials (NO shared white!)
      - 4 distinct physical metal tiers (Mirror Chrome / Brushed Anodized Aluminum / Stainless / Powder-Coat & Cast Iron)
      - Crystal-clear polycarbonate hood (zero milky haze!) + 12mm tempered glass tabletop + optical green edge
      - Physical-scale micro-normals & roughness variation calibrated to newly-built school lab cleanliness!
    """
    return {
        # 1. Tempered Glass Tabletop (12mm) + Beveled Optical Green Edge + Core Board + Matte Rubber Trim
        "glass_top": make_pbr_mat(
            "M_Glass_Top", base_color=(0.86, 0.96, 0.95, 1.0),
            metallic=0.0, roughness=0.032, ior=1.52, coat=1.0, coat_rough=0.025,
            transmission=0.72, alpha=1.0
        ),
        "glass_edge": make_pbr_mat(
            "M_Glass_Edge", base_color=(0.14, 0.42, 0.37, 1.0),
            metallic=0.0, roughness=0.08, ior=1.52, coat=0.95, coat_rough=0.04,
            transmission=0.22
        ),
        "table_core": make_pbr_mat(
            "M_Table_Core", base_color=(0.52, 0.64, 0.64, 1.0),
            rough_tex="powder_coat_rough.png", norm_tex="powder_coat_norm.png", norm_strength=0.16, uv_scale=(4.0, 4.0)
        ),
        "rubber_trim": make_pbr_mat(
            "M_Rubber_Trim", base_color=(0.09, 0.10, 0.12, 1.0),
            rough_tex="rubber_nylon_rough.png", norm_tex="rubber_nylon_norm.png", norm_strength=0.50, uv_scale=(14.0, 14.0)
        ),

        # 2. Four Physical Metal Tiers
        "chrome": make_pbr_mat(
            "M_Chrome_Mirror", base_color=(0.95, 0.96, 0.98, 1.0),
            metallic=1.0, rough_tex="chrome_micro_rough.png", uv_scale=(3.0, 3.0)
        ),
        "arm_alum": make_pbr_mat(
            "M_Arm_Aluminum", base_color=(0.82, 0.84, 0.87, 1.0),
            metallic=0.94, rough_tex="alum_brushed_rough.png", norm_tex="alum_brushed_norm.png",
            norm_strength=0.26, uv_scale=(6.0, 3.0)
        ),
        "steel_frame": make_pbr_mat(
            "M_Steel_Profile", base_color=(0.74, 0.76, 0.79, 1.0),
            metallic=0.88, rough_tex="alum_brushed_rough.png", norm_tex="alum_brushed_norm.png",
            norm_strength=0.22, uv_scale=(4.0, 2.5)
        ),
        "hardware_metal": make_pbr_mat(
            "M_Hardware_Metal", base_color=(0.80, 0.81, 0.82, 1.0),
            metallic=0.98, rough_tex="stainless_rough.png", norm_tex="stainless_norm.png",
            norm_strength=0.18, uv_scale=(10.0, 10.0)
        ),
        "stool_steel": make_pbr_mat(
            "M_Stool_Steel", base_color=(0.14, 0.15, 0.17, 1.0),
            metallic=0.72, rough_tex="powder_coat_rough.png", norm_tex="powder_coat_norm.png",
            norm_strength=0.28, coat=0.25, uv_scale=(8.0, 8.0)
        ),

        # 3. Five Distinct Differentiated White Industrial Materials (ZERO shared white!)
        "arm_white": make_pbr_mat(
            "M_Arm_Joint_White_PP", base_color=(0.94, 0.932, 0.912, 1.0),  # Warm satin molded PP/ABS
            rough_tex="plastic_pp_rough.png", norm_tex="plastic_pp_norm.png",
            norm_strength=0.18, coat=0.28, coat_rough=0.16, uv_scale=(10.0, 10.0)
        ),
        "hood_collar_white": make_pbr_mat(
            "M_Hood_Collar_White_Ribbed", base_color=(0.91, 0.93, 0.955, 1.0),  # Cooler rigid threaded collar
            rough_tex="plastic_pp_rough.png", norm_tex="plastic_pp_norm.png",
            norm_strength=0.22, coat=0.18, coat_rough=0.22, uv_scale=(12.0, 12.0)
        ),
        "vent_white": make_pbr_mat(
            "M_Vent_Housing_PowderWhite", base_color=(0.92, 0.928, 0.936, 1.0),  # Industrial powder-coated steel white
            metallic=0.06, rough_tex="powder_coat_rough.png", norm_tex="powder_coat_norm.png",
            norm_strength=0.25, coat=0.38, coat_rough=0.14, uv_scale=(3.5, 3.5)
        ),
        "faucet_white": make_pbr_mat(
            "M_Faucet_EpoxyWhite", base_color=(0.96, 0.965, 0.972, 1.0),  # High-gloss epoxy brass lab faucet!
            metallic=0.05, roughness=0.11, coat=0.92, coat_rough=0.035
        ),
        "vent_plate": make_pbr_mat(
            "M_Socket_ABS_White", base_color=(0.90, 0.90, 0.885, 1.0),  # Electrical matte-satin ABS white
            rough_tex="plastic_pp_rough.png", norm_tex="plastic_pp_norm.png",
            norm_strength=0.16, uv_scale=(16.0, 16.0)
        ),

        # 4. Crystal-Clear Polycarbonate Hood (ZERO milky lampshade haze!)
        "hood_clear": make_pbr_mat(
            "M_Hood_Clear_PC", base_color=(0.985, 0.992, 1.0, 1.0),
            metallic=0.0, roughness=0.042, ior=1.58, coat=1.0, coat_rough=0.025,
            transmission=0.94, alpha=1.0
        ),

        # 5. FUMEX Accent Panels, Knurled Nylon Knobs & Spec Nameplate
        "arm_inlay": make_pbr_mat(
            "M_Arm_InlayGrey", base_color=(0.55, 0.58, 0.62, 1.0),
            rough_tex="plastic_pp_rough.png", norm_tex="plastic_pp_norm.png",
            norm_strength=0.24, uv_scale=(12.0, 12.0)
        ),
        "arm_knob": make_pbr_mat(
            "M_Arm_KnobDark", base_color=(0.08, 0.095, 0.125, 1.0),
            rough_tex="rubber_nylon_rough.png", norm_tex="rubber_nylon_norm.png",
            norm_strength=0.45, uv_scale=(18.0, 18.0)
        ),
        "arm_label": make_pbr_mat(
            "M_Arm_FumexLabel", albedo_tex="decal_fumex_label.png",
            metallic=0.15, roughness=0.28, coat=0.35, uv_scale=(1.0, 1.0)
        ),

        # 6. Sink Composite, Cabinet Door, Faucet Knobs & Color Index Caps
        "sink_epoxy": make_pbr_mat(
            "M_Sink_Epoxy_Composite", base_color=(0.028, 0.032, 0.038, 1.0),  # Rich matte deep charcoal (NOT washed grey, NOT dead black!)
            rough_tex="epoxy_sink_rough.png", norm_tex="epoxy_sink_norm.png",
            norm_strength=0.38, coat=0.18, coat_rough=0.32, uv_scale=(6.0, 6.0)
        ),
        "sink_door": make_pbr_mat(
            "M_Sink_Door", base_color=(0.56, 0.58, 0.61, 1.0),
            metallic=0.12, rough_tex="powder_coat_rough.png", norm_tex="powder_coat_norm.png",
            norm_strength=0.24, coat=0.25, coat_rough=0.20, uv_scale=(4.0, 4.0)
        ),
        "faucet_knob": make_pbr_mat(
            "M_Faucet_Knob", base_color=(0.50, 0.53, 0.56, 1.0),
            rough_tex="rubber_nylon_rough.png", norm_tex="rubber_nylon_norm.png",
            norm_strength=0.32, uv_scale=(16.0, 16.0)
        ),
        "faucet_blue": make_pbr_mat(
            "M_Faucet_IndexBlue", base_color=(0.08, 0.38, 0.84, 1.0), roughness=0.24, coat=0.6
        ),
        "faucet_green": make_pbr_mat(
            "M_Faucet_IndexGreen", base_color=(0.10, 0.62, 0.34, 1.0), roughness=0.24, coat=0.6
        ),

        # 7. Cubby, Stool Pebble Leather & Vent Fascia / Emissive Digital LCD
        "cubby_lav": make_pbr_mat(
            "M_Cubby_Lavender", base_color=(0.48, 0.46, 0.64, 1.0),
            rough_tex="powder_coat_rough.png", norm_tex="powder_coat_norm.png",
            norm_strength=0.26, uv_scale=(5.0, 5.0)
        ),
        "stool_seat": make_pbr_mat(
            "M_Stool_Seat", base_color=(0.46, 0.44, 0.58, 1.0),
            rough_tex="leather_seat_rough.png", norm_tex="leather_seat_norm.png",
            norm_strength=0.42, coat=0.14, coat_rough=0.30, uv_scale=(10.0, 10.0)
        ),
        "vent_charcoal": make_pbr_mat(
            "M_Vent_Charcoal", base_color=(0.055, 0.068, 0.092, 1.0),
            metallic=0.14, rough_tex="powder_coat_rough.png", norm_tex="powder_coat_norm.png",
            norm_strength=0.28, uv_scale=(6.0, 6.0)
        ),
        "vent_screen": make_pbr_mat(
            "M_Vent_DisplayLCD", albedo_tex="decal_vent_display.png",
            roughness=0.12, coat=0.75, coat_rough=0.04,
            emit_tex="decal_vent_display.png", emit_strength=1.35, uv_scale=(1.0, 1.0)
        ),
        "vent_led": make_pbr_mat(
            "M_Vent_LED", base_color=(0.12, 0.96, 0.44, 1.0), roughness=0.18, emit_strength=3.2
        ),
        "vent_red": make_pbr_mat(
            "M_Vent_SwitchRed", base_color=(0.78, 0.11, 0.11, 1.0), roughness=0.28, coat=0.4
        ),

        # 8. Desktop Chemistry Apparatus (Cast Iron, Borosilicate Glass, Meniscus Liquids, Beech Wood, Woven Gauze, Decals)
        "retort_blue": make_pbr_mat(
            "M_Retort_Blue", base_color=(0.11, 0.31, 0.72, 1.0),
            metallic=0.18, rough_tex="cast_iron_rough.png", norm_tex="cast_iron_norm.png",
            norm_strength=0.46, coat=0.42, coat_rough=0.20, uv_scale=(8.0, 8.0)
        ),
        "tripod_black": make_pbr_mat(
            "M_Tripod_Black", base_color=(0.09, 0.10, 0.11, 1.0),
            metallic=0.58, rough_tex="cast_iron_rough.png", norm_tex="cast_iron_norm.png",
            norm_strength=0.40, uv_scale=(10.0, 10.0)
        ),
        "ceramic_white": make_pbr_mat(
            "M_Ceramic_White", base_color=(0.93, 0.92, 0.89, 1.0),
            rough_tex="rubber_nylon_rough.png", norm_tex="rubber_nylon_norm.png",
            norm_strength=0.25, uv_scale=(12.0, 12.0)
        ),
        "wire_gauze": make_pbr_mat(
            "M_Wire_Gauze", albedo_tex="wire_gauze_albedo.png",
            metallic=0.82, roughness=0.38, norm_tex="wire_gauze_norm.png",
            norm_strength=0.70, uv_scale=(3.5, 3.5)
        ),
        "glass_lab": make_pbr_mat(
            "M_Glass_Labware", base_color=(0.97, 0.995, 1.0, 1.0),
            metallic=0.0, roughness=0.032, ior=1.47, coat=1.0, coat_rough=0.02,
            transmission=0.95, alpha=1.0
        ),
        "liquid_cyan": make_pbr_mat(
            "M_Liquid_Cyan", base_color=(0.12, 0.56, 0.82, 1.0),
            roughness=0.04, ior=1.333, coat=1.0, coat_rough=0.02
        ),
        "liquid_amber": make_pbr_mat(
            "M_Liquid_Amber", base_color=(0.82, 0.48, 0.10, 1.0),
            roughness=0.04, ior=1.333, coat=1.0, coat_rough=0.02
        ),
        "liquid_ethanol": make_pbr_mat(
            "M_Liquid_Ethanol", base_color=(0.76, 0.84, 0.88, 1.0),
            roughness=0.03, ior=1.36, coat=1.0, coat_rough=0.02
        ),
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
        "wick_cotton": make_pbr_mat(
            "M_Wick_Cotton", base_color=(0.86, 0.82, 0.74, 1.0), roughness=0.94
        ),
        "decal_beaker_scale": make_pbr_mat(
            "M_Decal_BeakerScale", albedo_tex="decal_beaker_scale.png",
            roughness=0.36, use_alpha_blend=True, alpha_from_albedo=True
        ),
        "decal_reagent_label": make_pbr_mat(
            "M_Decal_ReagentLabel", albedo_tex="decal_reagent_label.png",
            rough_tex="plastic_pp_rough.png", norm_tex="plastic_pp_norm.png",
            norm_strength=0.12, uv_scale=(1.0, 1.0)
        ),

        # 9. Clean Newly-Built Lab Studio Floor & Walls (excluded from GLB!)
        "studio_floor": make_pbr_mat(
            "M_Studio_FloorTile", albedo_tex="floor_tile_albedo.png",
            rough_tex="floor_tile_rough.png", norm_tex="floor_tile_norm.png",
            norm_strength=0.55, uv_scale=(7.0, 6.0)  # 8.4m / 1.2m = 7 repeats (exact 600mm tiles!)
        ),
        "studio_grid": make_pbr_mat("M_Studio_Grid", base_color=(0.60, 0.58, 0.54, 1.0), roughness=0.85),
        "studio_wall": make_pbr_mat(
            "M_Studio_Wall", base_color=(0.89, 0.90, 0.89, 1.0),
            rough_tex="powder_coat_rough.png", norm_tex="powder_coat_norm.png",
            norm_strength=0.10, uv_scale=(6.0, 2.5)
        ),
        "studio_ceil": make_pbr_mat("M_Studio_Ceil", base_color=(0.91, 0.91, 0.90, 1.0), roughness=0.88, emit_strength=0.18),
        "studio_led":  make_pbr_mat("M_Studio_LED", base_color=(0.98, 0.99, 1.0, 1.0), roughness=0.15, emit_strength=14.0),
    }


# =============================================================================
# 2. STAGE 3 GEOMETRY REFINEMENTS: CONCAVE MENISCUS & FORWARD-READING DECALS
# =============================================================================
def _make_meniscus_mesh(name, r_bot, r_top, height, climb_h, mat, col, parent, loc):
    """
    Creates realistic liquid volume with concave capillary meniscus rim climbing up inner glass wall!
    """
    prof = [
        (0.000,         0.000),
        (r_bot * 0.88,  0.000),
        (r_bot,         0.002),
        (r_top,         height + climb_h),       # Outer meniscus wall climb!
        (r_top * 0.95,  height + climb_h * 0.45),
        (r_top * 0.85,  height + climb_h * 0.12),
        (r_top * 0.65,  height),                 # Flat/gently concave center!
        (0.000,         height - climb_h * 0.08),
    ]
    return s2.add_lathe(name, prof, mat, col, parent=parent, loc=loc, segs=28)


def _make_cyl_decal_wrap(name, radius, height, mat, col, parent, loc, yaw_deg=0.0, segs=32):
    """
    Creates an open cylindrical decal sleeve with GUARANTEED forward-reading, non-mirrored UVs!
    U=0.5 faces -Y (front camera direction) at yaw_deg=0.
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    v_bot = []
    v_top = []
    h2 = height * 0.5
    # Start angle at +pi/2 (+Y back seam) going clockwise around Z so viewing from -Y reads LEFT->RIGHT!
    for i in range(segs + 1):
        u = i / float(segs)
        ang = math.pi * 0.5 - u * 2.0 * math.pi  # u=0 -> +Y, u=0.25 -> +X, u=0.5 -> -Y (front!), u=0.75 -> -X
        # Wait: when viewing from -Y looking toward +Y, screen-LEFT is -X and screen-RIGHT is +X!
        # Let's verify: u=0.0 -> +Y, u=0.25 -> -X (LEFT of front!), u=0.5 -> -Y (CENTER front!), u=0.75 -> +X (RIGHT of front!)
        ang = math.pi * 0.5 + u * 2.0 * math.pi
        v_bot.append(bm.verts.new((radius * math.cos(ang), radius * math.sin(ang), -h2)))
        v_top.append(bm.verts.new((radius * math.cos(ang), radius * math.sin(ang),  h2)))

    for i in range(segs):
        u0 = i / float(segs)
        u1 = (i + 1) / float(segs)
        f = bm.faces.new((v_bot[i], v_bot[i + 1], v_top[i + 1], v_top[i]))
        for loop, uv in zip(f.loops, ((u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0))):
            loop[uv_layer].uv = uv

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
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
    """Creates crisp 1:1 planar UV quad for emissive digital LCD screen facing -Y or +Y!"""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    hw, hh = width * 0.5, height * 0.5
    if face_minus_y:
        verts = [
            bm.verts.new((-hw, 0.0, -hh)),
            bm.verts.new(( hw, 0.0, -hh)),
            bm.verts.new(( hw, 0.0,  hh)),
            bm.verts.new((-hw, 0.0,  hh)),
        ]
    else:
        verts = [
            bm.verts.new(( hw, 0.0, -hh)),
            bm.verts.new((-hw, 0.0, -hh)),
            bm.verts.new((-hw, 0.0,  hh)),
            bm.verts.new(( hw, 0.0,  hh)),
        ]
    f = bm.faces.new(verts)
    for loop, uv in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
        loop[uv_layer].uv = uv
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    me.update()
    obj = bpy.data.objects.new(name, me)
    obj.location = loc
    obj.parent = parent
    col.objects.link(obj)
    return obj


def apply_stage03_upgrades(M, c_hero, hero_root):
    """
    Upgrades Stage 2 base geometry in-place inside Stage 3 scene:
      1. Differentiates 5 white materials + faucet color-coded blue/green index caps + chrome rings.
      2. Replaces flat cylinder liquids with true concave meniscus volumes!
      3. Replaces/adds forward-reading cylindrical UV0 decals for FUMEX ME spec plates,
         250mL beaker graduations, Chinese reagent labels & emissive digital airflow LCD screens!
    """
    # 1. Assign distinct white hood collar material & green right valve index cap
    for obj in list(c_hero.objects):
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
            # Replace box-UV cylinder with crisp forward-reading cylindrical UV FUMEX ME nameplate!
            parent = obj.parent
            loc = obj.location.copy()
            bpy.data.objects.remove(obj, do_unlink=True)
            _make_cyl_decal_wrap(nm, s2.CONFIRMED_FROM_PHOTO["arm_tube_r"] + 0.0008, 0.070,
                                 M["arm_label"], c_hero, parent, loc, yaw_deg=0.0, segs=28)
        elif nm.startswith("Vent_CtrlScreen_"):
            # Replace box-UV screen with crisp 1:1 planar UV emissive LCD screen!
            parent = obj.parent
            loc = obj.location.copy()
            is_front = nm.endswith("_F")
            loc.y += (-0.0035 if is_front else 0.0035)
            bpy.data.objects.remove(obj, do_unlink=True)
            _make_planar_decal_quad(nm, 0.122, 0.050, M["vent_screen"], c_hero, parent, loc, face_minus_y=is_front)

    # 2. Upgrade Apparatus_L & Apparatus_R inside c_hero (never global bpy.data lookup!)
    H = s2.CONFIRMED_FROM_PHOTO["table_h"]
    c_objs_by_name = {o.name: o for o in c_hero.objects}
    for side, variant in (("Apparatus_L", 0), ("Apparatus_R", 1)):
        aroot = c_objs_by_name.get(side)
        if not aroot:
            continue

        # Replace flat cylinder liquids with true concave capillary meniscus meshes!
        def _replace_liquid(lname, r_bot, r_top, liq_h, climb, mat_liq, base_z):
            old = c_objs_by_name.get(lname)
            if not old:
                return
            par = old.parent
            loc = old.location.copy()
            loc.z = base_z
            bpy.data.objects.remove(old, do_unlink=True)
            _make_meniscus_mesh(lname, r_bot, r_top, liq_h, climb, mat_liq, c_hero, par, loc)

        _replace_liquid(f"{side}_BeakerLiquid", 0.0332, 0.0332, 0.052, 0.0028,
                        M["liquid_cyan"] if variant == 0 else M["liquid_amber"], H + 0.004)
        _replace_liquid(f"{side}_FlaskLiquid", 0.0345, 0.0255, 0.036, 0.0026,
                        M["liquid_amber"] if variant == 0 else M["liquid_cyan"], H + 0.004)
        _replace_liquid(f"{side}_LampFuel", 0.0370, 0.0325, 0.036, 0.0024,
                        M["liquid_ethanol"], H + 0.005)
        for ti, (fill_h, mat_liq) in enumerate(((0.044, M["liquid_cyan"]), (0.068, M["liquid_amber"]),
                                                (0.034, M["liquid_cyan"]), (0.058, M["liquid_amber"]))):
            _replace_liquid(f"{side}_TubeLiq_{ti}", 0.0064, 0.0064, fill_h, 0.0022, mat_liq, 0.017)

        # Add forward-reading white graduation decal sleeve around 250 mL Beaker (zero mirroring!)
        beak = c_objs_by_name.get(f"{side}_Beaker250")
        if beak:
            _make_cyl_decal_wrap(
                f"{side}_BeakerScaleDecal", 0.0368, 0.078,
                M["decal_beaker_scale"], c_hero, aroot,
                loc=(beak.location.x, beak.location.y, H + 0.050),
                yaw_deg=-12.0 if variant == 0 else 18.0, segs=32
            )

        # Add crisp Chinese paper chemistry label around Reagent Bottle!
        bot = c_objs_by_name.get(f"{side}_ReagentBottle")
        if bot:
            _make_cyl_decal_wrap(
                f"{side}_ReagentLabelDecal", 0.0266, 0.052,
                M["decal_reagent_label"], c_hero, aroot,
                loc=(bot.location.x, bot.location.y, H + 0.038),
                yaw_deg=-10.0 if variant == 0 else 16.0, segs=28
            )


# =============================================================================
# 3. REAL WINDOW/LED HDRI WORLD + STAGE 3 INSPECTION CAMERAS
# =============================================================================
STAGE03_CAMERAS = {
    "CAM_S3_Full": {
        "loc": (2.82, -3.55, 1.56),
        "target": (0.00, 0.00, 1.38),
        "lens": 28.0,
        "res": (1600, 1080),
    },
    "CAM_S3_GlassTop": {
        "loc": (2.05, -1.20, 1.06),
        "target": (0.98, -0.02, 0.77),
        "lens": 48.0,
        "res": (1440, 1080),
    },
    "CAM_S3_PCHood": {
        "loc": (0.12, -1.16, 1.88),
        "target": (0.80, -0.08, 1.76),
        "lens": 50.0,
        "res": (1440, 1080),
    },
    "CAM_S3_ChromeSink": {
        "loc": (0.92, -1.48, 0.76),
        "target": (0.18, -0.06, 0.60),
        "lens": 38.0,
        "res": (1440, 1080),
    },
    "CAM_S3_Apparatus": {
        "loc": (-0.64, -0.82, 1.04),
        "target": (-0.70, 0.05, 0.87),
        "lens": 56.0,
        "res": (1440, 1080),
    },
    "CAM_S3_Vent": {
        "loc": (-1.55, -2.35, 2.38),
        "target": (-0.05, -0.10, 2.66),
        "lens": 38.0,
        "res": (1440, 1080),
    },
}


def setup_stage03_hdri_world_and_studio(scene, M, col_studio, col_cams):
    H = s2.TENTATIVE_PARAMS["room_h"]
    # Tiled floor (600mm physical PBR ceramic tiles!) + clean wrap studio walls + real LED panels
    s2.add_box("Studio_Floor", (8.4, 7.2, 0.04), M["studio_floor"], col_studio, loc=(0, 0, -0.02), bevel_w=0.0)
    s2.add_box("Studio_WallBack",  (9.6, 0.08, H), M["studio_wall"], col_studio, loc=(0, 3.8, H / 2), bevel_w=0.0)
    s2.add_box("Studio_WallLeft",  (0.08, 9.6, H), M["studio_wall"], col_studio, loc=(-4.8, 0, H / 2), bevel_w=0.0)
    s2.add_box("Studio_WallRight", (0.08, 9.6, H), M["studio_wall"], col_studio, loc=( 4.8, 0, H / 2), bevel_w=0.0)
    s2.add_box("Studio_Ceiling",   (9.6, 9.6, 0.06), M["studio_ceil"], col_studio, loc=(0, 0, H + 0.03), bevel_w=0.0)
    for lx in (-1.8, 0.0, 1.8):
        for ly in (-1.2, 1.2):
            s2.add_box(f"Studio_LED_{lx}_{ly}", (0.60, 0.60, 0.012), M["studio_led"], col_studio,
                       loc=(lx, ly, H - 0.006), bevel_w=0.0)

    # Load real Cycles-baked Window+LED indoor HDRI (`lab_test_env.hdr`) into World!
    world = bpy.data.worlds.get("LabV2_Stage03_HDRIWorld") or bpy.data.worlds.new("LabV2_Stage03_HDRIWorld")
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out_w = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.85
    tex_env = nt.nodes.new("ShaderNodeTexEnvironment")
    hdr_img = bpy.data.images.load(HDR_PATH, check_existing=True)
    tex_env.image = hdr_img
    nt.links.new(tex_env.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out_w.inputs["Surface"])
    scene.world = world

    # Crisp directional window key + subtle soft fill matching lab_test_env.hdr left window + ceiling LEDs!
    def _area(lname, loc, rot_deg, sx, sy, energy, color=(1, 1, 1)):
        ld = bpy.data.lights.new(lname, type="AREA")
        ld.shape = "RECTANGLE"
        ld.size = sx
        ld.size_y = sy
        ld.energy = energy
        ld.color = color
        lo = bpy.data.objects.new(lname, ld)
        lo.location = loc
        lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        col_studio.objects.link(lo)
        return lo

    _area("S3_WindowKeyLeft", (-3.4, -0.6, 2.05), (68, 0, -76), 2.8, 1.8, 220, (0.94, 0.97, 1.00))
    _area("S3_CeilLED_Main",  ( 0.4, -0.6, 3.12), ( 0, 0,   0), 2.4, 1.6, 155, (0.99, 0.99, 1.00))
    _area("S3_FillFrontRight",( 2.6, -2.5, 2.20), (50, 0,  42), 2.2, 1.4,  85, (1.00, 0.98, 0.95))

    for cname, cfg in STAGE03_CAMERAS.items():
        cd = bpy.data.cameras.new(cname)
        cd.type = "PERSP"
        cd.lens = cfg["lens"]
        cd.clip_start = 0.02
        cd.clip_end = 100.0
        co = bpy.data.objects.new(cname, cd)
        co.location = Vector(cfg["loc"])
        co.rotation_euler = (Vector(cfg["target"]) - Vector(cfg["loc"])).to_track_quat("-Z", "Y").to_euler()
        col_cams.objects.link(co)

    scene.camera = bpy.data.objects["CAM_S3_Full"]
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 40
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.cycles.transmission_bounces = 8
    scene.cycles.transparent_max_bounces = 8
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = -0.15


# =============================================================================
# 4. BINARY GLB VERTEX / TRIANGLE DELTA PARSER (EXACT QUANTITATIVE AUDIT!)
# =============================================================================
def parse_glb_mesh_stats(glb_path):
    """Reads binary glTF 2.0 JSON chunk directly to report exact exported vertex & triangle counts!"""
    with open(glb_path, "rb") as f:
        magic, version, length = struct.unpack("<4sII", f.read(12))
        assert magic == b"glTF"
        chunk_len, chunk_type = struct.unpack("<I4s", f.read(8))
        assert chunk_type == b"JSON"
        gltf = json.loads(f.read(chunk_len).decode("utf-8"))

    accessors = gltf.get("accessors", [])
    total_verts = 0
    total_tris = 0
    mesh_breakdown = {}
    for m in gltf.get("meshes", []):
        m_verts = 0
        m_tris = 0
        for prim in m.get("primitives", []):
            pos_idx = prim["attributes"].get("POSITION")
            if pos_idx is not None:
                m_verts += accessors[pos_idx]["count"]
            idx_acc = prim.get("indices")
            if idx_acc is not None:
                m_tris += accessors[idx_acc]["count"] // 3
            elif pos_idx is not None:
                m_tris += accessors[pos_idx]["count"] // 3
        mesh_breakdown[m.get("name", "unnamed")] = {"verts": m_verts, "tris": m_tris}
        total_verts += m_verts
        total_tris += m_tris

    return {
        "glb_total_verts": total_verts,
        "glb_total_tris": total_tris,
        "glb_mesh_count": len(gltf.get("meshes", [])),
        "glb_material_count": len(gltf.get("materials", [])),
        "glb_texture_count": len(gltf.get("textures", [])),
        "glb_extensions_used": gltf.get("extensionsUsed", []),
        "mesh_breakdown": mesh_breakdown,
    }


def build_stage03_pbr_scene():
    # Safely isolate LabV2_Stage03_PBR without resetting addons/MCP preferences!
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

    col_names = ("Stage03_HeroIsland_PBR", "Stage03_Studio", "Stage03_Cameras")
    cols = {}
    for cn in col_names:
        if cn in bpy.data.collections:
            c = bpy.data.collections[cn]
            for o in list(c.objects):
                bpy.data.objects.remove(o, do_unlink=True)
        else:
            c = bpy.data.collections.new(cn)
        if c.name not in scene.collection.children:
            scene.collection.children.link(c)
        cols[cn] = c

    M = build_stage03_pbr_materials()
    c_hero = cols["Stage03_HeroIsland_PBR"]
    hero_root = s2._empty("Hero_Island_Double", c_hero, loc=(0, 0, 0))

    # Build exact Stage 2 industrial geometry reusing read-only builders with Stage 3 PBR materials!
    off_t = s2.CONFIRMED_FROM_PHOTO["sink_w"] * 0.5 + s2.CONFIRMED_FROM_PHOTO["table_w"] * 0.5
    s2.build_student_table("Station_L", M, c_hero, hero_root, loc=(-off_t, 0.0, 0.0))
    s2.build_student_table("Station_R", M, c_hero, hero_root, loc=( off_t, 0.0, 0.0))
    s2.build_sink_pillar_and_faucet(M, c_hero, hero_root)

    stool_specs = [
        ("Stool_01", (-off_t - 0.30, -0.14, 0.0),  16.0),
        ("Stool_02", (-off_t + 0.28, -0.22, 0.0), -12.0),
        ("Stool_03", ( off_t - 0.29, -0.18, 0.0),  22.0),
        ("Stool_04", ( off_t + 0.30, -0.44, 0.0), -26.0),
    ]
    for sname, sloc, syaw in stool_specs:
        s2.build_lab_stool(sname, M, c_hero, hero_root, loc=sloc, yaw_deg=syaw)

    s2.build_vent_module(M, c_hero, hero_root)
    arm_records = []
    arm_specs = [
        ("Arm_01", (-0.80, -0.04), -1, (-0.28, 0.36, -0.08, -0.50, 0.34, -0.14, -0.78,  14.0, -12.0)),
        ("Arm_02", (-0.38,  0.04), -1, (-0.26, 0.28,  0.14, -0.38, 0.22,  0.22, -0.64, -24.0,  20.0)),
        ("Arm_03", ( 0.38, -0.04),  1, (-0.28, 0.30, -0.12, -0.46, 0.30, -0.16, -0.74,  18.0, -14.0)),
        ("Arm_04", ( 0.80,  0.04),  1, (-0.27, 0.38,  0.06, -0.44, 0.42,  0.04, -0.72, -16.0, -24.0)),
    ]
    for aname, mxy, bdir, pcfg in arm_specs:
        s2.build_fumex_arm(aname, M, c_hero, hero_root, mxy, bdir, pcfg, arm_records)

    s2.build_desktop_apparatus("Apparatus_L", M, c_hero, hero_root, loc=(-off_t, 0.0, 0.0), variant=0)
    s2.build_desktop_apparatus("Apparatus_R", M, c_hero, hero_root, loc=( off_t, 0.0, 0.0), variant=1)

    # Apply Stage 3 physical upgrades: 5 distinct whites, concave meniscus liquids & forward-reading decals!
    apply_stage03_upgrades(M, c_hero, hero_root)

    # Setup real Window/LED HDRI world & Studio cameras
    setup_stage03_hdri_world_and_studio(scene, M, cols["Stage03_Studio"], cols["Stage03_Cameras"])

    if bpy.context.window_manager.windows:
        bpy.context.window_manager.windows[-1].scene = scene

    # Record Blender RAW (pre-modifier) vs EVALUATED (post-modifier) counts per top-level assembly
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    blender_stats = {}
    b_raw_verts_tot = 0
    b_eval_verts_tot = 0
    b_eval_tris_tot = 0

    for child in hero_root.children:
        stack = [child]
        rv, ev, et = 0, 0, 0
        z_min = 999.0
        while stack:
            cur = stack.pop()
            if cur.type == "MESH":
                rv += len(cur.data.vertices)
                eo = cur.evaluated_get(deps)
                em = eo.to_mesh()
                em.calc_loop_triangles()
                ev += len(em.vertices)
                et += len(em.loop_triangles)
                mw = eo.matrix_world
                for v in em.vertices:
                    wz = (mw @ v.co).z
                    if wz < z_min:
                        z_min = wz
                eo.to_mesh_clear()
            stack.extend(cur.children)
        blender_stats[child.name] = {
            "raw_verts": rv, "eval_verts": ev, "eval_tris": et, "z_min_m": round(z_min, 4)
        }
        b_raw_verts_tot += rv
        b_eval_verts_tot += ev
        b_eval_tris_tot += et

    # Save editable Stage 3 .blend (stays open on stage03_pbr_materials.blend!)
    os.makedirs(os.path.dirname(BLEND_PATH), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)

    # Export Optimized Stage 3 PBR GLB (group by Opaque / Transmissive / Decal per interactive node!)
    os.makedirs(os.path.dirname(GLB_PATH), exist_ok=True)
    tmp_col = bpy.data.collections.new("_TmpStage03GLB")
    scene.collection.children.link(tmp_col)
    exp_root = s2._empty("Hero_Island_Double", tmp_col, loc=(0, 0, 0))
    exp_objs = [exp_root]
    try:
        for child in hero_root.children:
            groups = {"Opaque": [], "Glass": [], "Decal": []}
            stack = [child]
            while stack:
                cur = stack.pop()
                if cur.type == "MESH":
                    mnames = [m.name for m in cur.data.materials if m]
                    if any("Decal_BeakerScale" in mn for mn in mnames):
                        groups["Decal"].append(cur)
                    elif any(mn in ("M_Hood_Clear_PC", "M_Glass_Labware", "M_Glass_Top") for mn in mnames):
                        # Keep liquids in Opaque pass so Three.js physical transmission pass refracts every concave meniscus cleanly!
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
            filepath=GLB_PATH,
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

    glb_stats = parse_glb_mesh_stats(GLB_PATH)
    audit = {
        "blend_path": BLEND_PATH,
        "glb_path": GLB_PATH,
        "glb_size_bytes": os.path.getsize(GLB_PATH),
        "hdr_path": HDR_PATH,
        "hdr_size_bytes": os.path.getsize(HDR_PATH),
        "blender_raw_verts_total": b_raw_verts_tot,
        "blender_eval_verts_total": b_eval_verts_tot,
        "blender_eval_tris_total": b_eval_tris_tot,
        "glb_exported_verts_total": glb_stats["glb_total_verts"],
        "glb_exported_tris_total": glb_stats["glb_total_tris"],
        "vertex_growth_ratio_vs_eval": round(glb_stats["glb_total_verts"] / max(b_eval_verts_tot, 1), 3),
        "vertex_growth_ratio_vs_raw": round(glb_stats["glb_total_verts"] / max(b_raw_verts_tot, 1), 3),
        "glb_material_count": glb_stats["glb_material_count"],
        "glb_texture_count": glb_stats["glb_texture_count"],
        "glb_extensions_used": glb_stats["glb_extensions_used"],
        "blender_parts": blender_stats,
        "glb_mesh_breakdown": glb_stats["mesh_breakdown"],
    }
    return scene, audit


def render_s3(scene, cam_name, out_path, samples=36):
    cfg = STAGE03_CAMERAS[cam_name]
    scene.camera = bpy.data.objects[cam_name]
    scene.render.resolution_x = cfg["res"][0]
    scene.render.resolution_y = cfg["res"][1]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = out_path
    scene.cycles.samples = samples
    bpy.ops.render.render(write_still=True, scene=scene.name)
    return out_path
