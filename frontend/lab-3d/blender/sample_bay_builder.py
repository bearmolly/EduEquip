"""
Photorealistic 1:1 True-Metric Blender 5.3 Builder + Cycles HDRI & Lightmap Baker
for EduEquip Smart Chemistry Lab — Phase 1 Sample Bay (sample_bay.blend / sample_bay.glb).
Reference Photo: uploaded_media_1798538981691.jpg (real Chinese middle-school chemistry lab).
"""
import os
import math
import bpy
import bmesh
from mathutils import Vector, Euler

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TEX_DIR = os.path.join(BASE_DIR, "textures", "sample-bay")
MODELS_DIR = os.path.join(BASE_DIR, "models")
BLEND_PATH = os.path.join(BASE_DIR, "blender", "sample_bay.blend")
GLB_PATH = os.path.join(MODELS_DIR, "sample_bay.glb")
HDRI_PATH = os.path.join(TEX_DIR, "sample_bay_env.hdr")
LM_PATH = os.path.join(TEX_DIR, "lm_bay.png")
AO_PATH = os.path.join(TEX_DIR, "ao_bay.png")


def _load_img(fname, colorspace="sRGB"):
    p = os.path.join(TEX_DIR, fname)
    if not os.path.exists(p):
        raise FileNotFoundError(p)
    for im in bpy.data.images:
        if os.path.abspath(bpy.path.abspath(im.filepath)) == p:
            try:
                im.colorspace_settings.name = colorspace
            except Exception:
                pass
            return im
    im = bpy.data.images.load(p)
    try:
        im.colorspace_settings.name = colorspace
    except Exception:
        pass
    return im


def _mat(
    name,
    color=(0.8, 0.8, 0.8, 1.0),
    metallic=0.0,
    roughness=0.5,
    ior=1.45,
    alpha=1.0,
    transmission=0.0,
    coat=0.0,
    coat_rough=0.08,
    emit_color=None,
    emit_strength=0.0,
    albedo_tex=None,
    normal_tex=None,
    normal_strength=0.35,
    rough_tex=None,
    uv_scale=(1.0, 1.0),
    alpha_blend=False,
):
    if name in bpy.data.materials:
        mat = bpy.data.materials[name]
        mat.node_tree.nodes.clear()
    else:
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        mat.node_tree.nodes.clear()
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = ior
    if "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha
    if "Transmission Weight" in bsdf.inputs and transmission > 0:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    if "Coat Weight" in bsdf.inputs and coat > 0:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = coat_rough
    if emit_color is not None and emit_strength > 0:
        bsdf.inputs["Emission Color"].default_value = emit_color
        bsdf.inputs["Emission Strength"].default_value = emit_strength
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    mapping = None
    if any((albedo_tex, normal_tex, rough_tex)) and uv_scale != (1.0, 1.0):
        tc = nodes.new("ShaderNodeTexCoord")
        mapping = nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (uv_scale[0], uv_scale[1], 1.0)
        links.new(tc.outputs["UV"], mapping.inputs["Vector"])

    if albedo_tex:
        t = nodes.new("ShaderNodeTexImage")
        t.image = _load_img(albedo_tex, "sRGB")
        if mapping:
            links.new(mapping.outputs["Vector"], t.inputs["Vector"])
        links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
        if alpha_blend:
            links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])

    if rough_tex:
        rt = nodes.new("ShaderNodeTexImage")
        rt.image = _load_img(rough_tex, "Non-Color")
        if mapping:
            links.new(mapping.outputs["Vector"], rt.inputs["Vector"])
        links.new(rt.outputs["Color"], bsdf.inputs["Roughness"])

    if normal_tex:
        ntx = nodes.new("ShaderNodeTexImage")
        ntx.image = _load_img(normal_tex, "Non-Color")
        if mapping:
            links.new(mapping.outputs["Vector"], ntx.inputs["Vector"])
        nm = nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = normal_strength
        links.new(ntx.outputs["Color"], nm.inputs["Color"])
        links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    mat.surface_render_method = "BLENDED" if (alpha_blend or alpha < 0.99) else "DITHERED"
    return mat


def build_materials():
    M = {}
    # Floor & Ceiling & Architecture
    M["floor_tile"] = _mat(
        "SB_FloorTile", color=(0.82, 0.79, 0.74, 1), roughness=0.34,
        albedo_tex="tile_albedo.png", normal_tex="tile_normal.png", normal_strength=0.45,
        rough_tex="tile_roughness.png", uv_scale=(7.0, 7.0),
    )
    M["ceiling_grid"] = _mat(
        "SB_CeilingGrid", color=(0.91, 0.91, 0.89, 1), roughness=0.72,
        albedo_tex="ceiling_albedo.png", uv_scale=(7.0, 7.0),
    )
    M["wall_latex"] = _mat(
        "SB_WallLatex", color=(0.86, 0.855, 0.835, 1), roughness=0.84,
        normal_tex="powdercoat_normal.png", normal_strength=0.06, uv_scale=(14.0, 6.0),
    )
    M["baseboard"] = _mat("SB_Baseboard", color=(0.68, 0.66, 0.63, 1), roughness=0.46)
    M["led_emissive"] = _mat(
        "SB_LEDPanel", color=(1, 1, 1, 1), roughness=0.15,
        emit_color=(1.0, 0.99, 0.96, 1.0), emit_strength=14.0,
    )
    M["led_frame"] = _mat("SB_LEDFrame", color=(0.76, 0.77, 0.79, 1), metallic=0.65, roughness=0.32)
    M["win_frame"] = _mat("SB_WinFrame", color=(0.06, 0.065, 0.072, 1), metallic=0.55, roughness=0.36)
    M["curtain_beige"] = _mat(
        "SB_CurtainBeige", color=(0.86, 0.83, 0.76, 1), roughness=0.88,
        albedo_tex="fabric_albedo.png", normal_tex="fabric_normal.png", normal_strength=0.22, uv_scale=(6.0, 8.0),
    )
    M["curtain_sheer"] = _mat(
        "SB_CurtainSheer", color=(0.97, 0.96, 0.93, 1), roughness=0.85, alpha=0.42, alpha_blend=True,
    )
    M["campus_view"] = _mat(
        "SB_CampusView", color=(1, 1, 1, 1), roughness=0.95,
        albedo_tex="campus_photo_view.png", emit_color=(1.0, 0.99, 0.95, 1.0), emit_strength=1.4,
    )
    M["safety_plaque"] = _mat("SB_SafetyPlaque", color=(1, 1, 1, 1), roughness=0.32, albedo_tex="safety_plaque.png")

    # Hero Tempered Glass Tabletop (Double-Layer: Pale Mint-Grey Backplate + 12mm Clear-Tint Glass + Green Edge + Dark PVC Bumper)
    M["table_sub_mint"] = _mat(
        "SB_TableSubMint", color=(0.56, 0.68, 0.66, 1.0), roughness=0.36,
    )
    M["table_glass_top"] = _mat(
        "SB_TableGlassTop", color=(0.82, 0.93, 0.90, 1.0), roughness=0.035,
        ior=1.52, alpha=0.36, transmission=0.65, coat=1.0, coat_rough=0.025, alpha_blend=True,
    )
    M["table_glass_edge"] = _mat(
        "SB_TableGlassEdge", color=(0.18, 0.36, 0.32, 1.0), roughness=0.08, ior=1.52, coat=0.9, coat_rough=0.04,
    )
    M["table_pvc_trim"] = _mat(
        "SB_TablePVCTrim", color=(0.20, 0.22, 0.24, 1.0), roughness=0.48,
        normal_tex="powdercoat_normal.png", normal_strength=0.14, uv_scale=(6.0, 2.0),
    )

    # Heavy Powder-Coated Industrial Steel Frame & Lavender-Grey Student Cubbies (matching photo!)
    M["steel_frame"] = _mat(
        "SB_SteelFrame", color=(0.56, 0.58, 0.61, 1.0), metallic=0.48, roughness=0.34, coat=0.18, coat_rough=0.25,
        normal_tex="powdercoat_normal.png", normal_strength=0.12, rough_tex="powdercoat_roughness.png", uv_scale=(4.0, 4.0),
    )
    M["steel_dark_cap"] = _mat("SB_SteelDarkCap", color=(0.07, 0.075, 0.085, 1.0), roughness=0.46)
    M["cubby_lavender"] = _mat(
        "SB_CubbyLavender", color=(0.54, 0.52, 0.63, 1.0), metallic=0.15, roughness=0.42,
        normal_tex="powdercoat_normal.png", normal_strength=0.10, uv_scale=(3.0, 3.0),
    )

    # Independent Dark Sink Pillar Cabinet + Triple White-Brass Gooseneck Faucet
    M["sink_phenolic_black"] = _mat(
        "SB_SinkPhenolicBlack", color=(0.045, 0.050, 0.058, 1.0), roughness=0.34,
        normal_tex="powdercoat_normal.png", normal_strength=0.08, uv_scale=(4.0, 4.0),
    )
    M["sink_basin_matte"] = _mat("SB_SinkBasinMatte", color=(0.032, 0.036, 0.042, 1.0), roughness=0.48)
    M["sink_door_grey"] = _mat(
        "SB_SinkDoorGrey", color=(0.48, 0.50, 0.52, 1.0), metallic=0.22, roughness=0.36, coat=0.2, coat_rough=0.22,
        normal_tex="powdercoat_normal.png", normal_strength=0.12, rough_tex="powdercoat_roughness.png", uv_scale=(3.0, 3.0),
    )
    M["faucet_enamel_white"] = _mat(
        "SB_FaucetWhite", color=(0.86, 0.87, 0.88, 1.0), metallic=0.10, roughness=0.18, coat=0.65, coat_rough=0.10,
    )
    M["faucet_knob_grey"] = _mat("SB_FaucetKnobGrey", color=(0.42, 0.45, 0.49, 1.0), roughness=0.40)
    M["faucet_cap_blue"] = _mat("SB_FaucetCapBlue", color=(0.12, 0.42, 0.80, 1.0), roughness=0.28)
    M["faucet_cap_red"] = _mat("SB_FaucetCapRed", color=(0.78, 0.16, 0.16, 1.0), roughness=0.28)

    # Mirror-Polished Chrome & Brushed Stainless Steel (high-impact realism!)
    M["chrome_mirror"] = _mat(
        "SB_ChromeMirror", color=(0.94, 0.95, 0.96, 1.0), metallic=1.0, roughness=0.065,
    )
    M["brushed_steel"] = _mat(
        "SB_BrushedSteel", color=(0.82, 0.84, 0.86, 1.0), metallic=0.95, roughness=0.26,
        normal_tex="brushed_normal.png", normal_strength=0.18, rough_tex="brushed_roughness.png", uv_scale=(3.0, 3.0),
    )
    M["rubber_black"] = _mat("SB_RubberBlack", color=(0.045, 0.048, 0.055, 1.0), roughness=0.68)
    M["stool_leather"] = _mat(
        "SB_StoolLeather", color=(0.56, 0.54, 0.62, 1.0), roughness=0.46, coat=0.15, coat_rough=0.35,
        normal_tex="leather_normal.png", normal_strength=0.28, uv_scale=(4.0, 4.0),
    )

    # Overhead Ventilation Housing + Charcoal Control Fascia + Articulated Arm + Clear PC Dome Hood
    M["vent_white"] = _mat(
        "SB_VentWhite", color=(0.88, 0.89, 0.90, 1.0), metallic=0.08, roughness=0.30, coat=0.25, coat_rough=0.18,
        normal_tex="powdercoat_normal.png", normal_strength=0.08, uv_scale=(6.0, 3.0),
    )
    M["vent_fascia_hd"] = _mat(
        "SB_VentFasciaHD", color=(1, 1, 1, 1), roughness=0.36, albedo_tex="vent_fascia_hd.png",
    )
    M["arm_joint_white"] = _mat("SB_ArmJointWhite", color=(0.90, 0.91, 0.92, 1.0), roughness=0.26, coat=0.25)
    M["arm_joint_black"] = _mat("SB_ArmJointBlack", color=(0.055, 0.060, 0.070, 1.0), roughness=0.36)
    M["hood_clear_pc"] = _mat(
        "SB_HoodClearPC", color=(0.94, 0.97, 0.99, 1.0), roughness=0.05, ior=1.58,
        alpha=0.26, transmission=0.92, coat=1.0, coat_rough=0.04, alpha_blend=True,
    )

    # Chemistry Lab Apparatus (Retort Stand, Tripod + Asbestos Gauze, Alcohol Lamp, Glassware)
    M["retort_cast_blue"] = _mat(
        "SB_RetortCastBlue", color=(0.09, 0.30, 0.72, 1.0), metallic=0.22, roughness=0.32, coat=0.35, coat_rough=0.18,
        normal_tex="powdercoat_normal.png", normal_strength=0.22, uv_scale=(3.0, 3.0),
    )
    M["cast_alu"] = _mat(
        "SB_CastAlu", color=(0.64, 0.66, 0.69, 1.0), metallic=0.82, roughness=0.38,
        normal_tex="powdercoat_normal.png", normal_strength=0.16, uv_scale=(4.0, 4.0),
    )
    M["tripod_black"] = _mat("SB_TripodBlack", color=(0.05, 0.055, 0.062, 1.0), metallic=0.72, roughness=0.42)
    M["gauze_mat"] = _mat("SB_GauzeMat", color=(1, 1, 1, 1), roughness=0.72, albedo_tex="gauze_albedo.png")
    M["ceramic_white"] = _mat("SB_CeramicWhite", color=(0.93, 0.92, 0.89, 1.0), roughness=0.24, coat=0.5)
    M["wick_cotton"] = _mat("SB_WickCotton", color=(0.86, 0.83, 0.75, 1.0), roughness=0.92)
    M["glass_boro"] = _mat(
        "SB_GlassBoro", color=(0.92, 0.97, 0.99, 1.0), roughness=0.04, ior=1.47,
        alpha=0.22, transmission=0.95, coat=1.0, coat_rough=0.03, alpha_blend=True,
    )
    M["beaker_scale_hd"] = _mat("SB_BeakerScaleHD", color=(1, 1, 1, 1), roughness=0.35, albedo_tex="beaker_scale_hd.png", alpha_blend=True)
    M["wood_beech"] = _mat("SB_WoodBeech", color=(1, 1, 1, 1), roughness=0.54, albedo_tex="wood_albedo.png")
    M["reagent_glass_clear"] = _mat("SB_ReagentWhite", color=(0.94, 0.95, 0.96, 1.0), roughness=0.22, coat=0.45)
    M["reagent_paper"] = _mat("SB_ReagentPaper", color=(1, 1, 1, 1), roughness=0.65, albedo_tex="reagent_paper_label.png")
    M["liq_clear"] = _mat("SB_LiqClear", color=(0.88, 0.94, 0.97, 1.0), roughness=0.04, ior=1.36, alpha=0.42, alpha_blend=True)
    M["liq_blue"] = _mat("SB_LiqBlue", color=(0.18, 0.56, 0.82, 1.0), roughness=0.05, ior=1.34, alpha=0.70, alpha_blend=True)
    M["liq_amber"] = _mat("SB_LiqAmber", color=(0.84, 0.56, 0.18, 1.0), roughness=0.05, ior=1.34, alpha=0.72, alpha_blend=True)
    M["liq_teal"] = _mat("SB_LiqTeal", color=(0.16, 0.64, 0.56, 1.0), roughness=0.05, ior=1.34, alpha=0.70, alpha_blend=True)

    # Background Lab Cabinet & Blue Storage Bins (direct echo of left background of photo!)
    M["cab_alu"] = _mat("SB_CabAlu", color=(0.76, 0.78, 0.80, 1.0), metallic=0.65, roughness=0.32)
    M["cab_bin_blue"] = _mat("SB_CabBinBlue", color=(0.11, 0.30, 0.72, 1.0), roughness=0.42)
    M["cab_glass"] = _mat("SB_CabGlass", color=(0.90, 0.96, 0.98, 1.0), roughness=0.06, alpha=0.16, alpha_blend=True)
    return M


# --- High-Precision BMesh Primitives (All Hard Edges Properly Beveled + Auto-UV0!) ---
def _link(obj, col):
    if obj.name not in col.objects:
        col.objects.link(obj)
    return obj


def _empty(name, col, parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    o = bpy.data.objects.new(name, None)
    o.empty_display_type = "PLAIN_AXES"
    o.empty_display_size = 0.08
    o.location = loc
    o.rotation_euler = rot
    if parent:
        o.parent = parent
    return _link(o, col)


def _auto_box_uv(bm, scale=1.0):
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            co = lp.vert.co
            if az >= ax and az >= ay:
                lp[uv].uv = (co.x * scale, co.y * scale)
            elif ax >= ay:
                lp[uv].uv = (co.y * scale, co.z * scale)
            else:
                lp[uv].uv = (co.x * scale, co.z * scale)


def _finish(bm, name, mat, col, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), smooth=True, box_uv=True, bake_group=False):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if box_uv and not bm.loops.layers.uv:
        _auto_box_uv(bm, 1.0)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    if mat is not None:
        mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    if parent:
        obj.parent = parent
    if bake_group:
        obj["sb_bake"] = True
    return _link(obj, col)


def box(name, size, mat, col, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.004, segs=2, bake=False):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=segs, profile=0.5, affect="EDGES", clamp_overlap=True)
    _auto_box_uv(bm, 1.0)
    return _finish(bm, name, mat, col, parent, loc, rot, smooth=(bevel > 0), box_uv=False, bake_group=bake)


def cyl(name, r, h, mat, col, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), segs=28, bevel=0.0015, bake=False):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r, radius2=r, depth=h)
    if bevel > 0:
        edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-4]
        if edges:
            bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    _auto_box_uv(bm, 2.0)
    return _finish(bm, name, mat, col, parent, loc, rot, smooth=True, box_uv=False, bake_group=bake)


def hex_bolt(name, r_head, h_head, mat, col, parent, loc=(0, 0, 0), rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=6, radius1=r_head, radius2=r_head, depth=h_head)
    edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-4]
    if edges:
        bmesh.ops.bevel(bm, geom=edges, offset=r_head * 0.14, segments=1, affect="EDGES", clamp_overlap=True)
    return _finish(bm, name, mat, col, parent, loc, rot, smooth=False)


def lathe(name, profile_rz, mat, col, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), segs=36, uv_cyl=False, flip_u=False):
    bm = bmesh.new()
    uv = bm.loops.layers.uv.verify() if uv_cyl else None
    rings = []
    zs = [p[1] for p in profile_rz]
    z0, zspan = min(zs), max(1e-5, max(zs) - min(zs))
    for r, z in profile_rz:
        if r <= 1e-5:
            rings.append([bm.verts.new((0.0, 0.0, z))])
        else:
            rings.append([bm.verts.new((r * math.cos(2 * math.pi * s / segs), r * math.sin(2 * math.pi * s / segs), z)) for s in range(segs)])
    for i in range(len(profile_rz) - 1):
        r0, r1 = rings[i], rings[i + 1]
        if len(r0) == 1 and len(r1) > 1:
            for s in range(segs):
                bm.faces.new((r0[0], r1[(s + 1) % segs], r1[s]))
        elif len(r0) > 1 and len(r1) == 1:
            for s in range(segs):
                bm.faces.new((r0[s], r0[(s + 1) % segs], r1[0]))
        elif len(r0) > 1 and len(r1) > 1:
            for s in range(segs):
                sn = (s + 1) % segs
                f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                if uv_cyl:
                    u0, u1 = s / segs, (s + 1) / segs
                    if flip_u:
                        u0, u1 = 1.0 - u0, 1.0 - u1
                    v0 = (profile_rz[i][1] - z0) / zspan
                    v1 = (profile_rz[i + 1][1] - z0) / zspan
                    f.loops[0][uv].uv = (u0, v0)
                    f.loops[1][uv].uv = (u1, v0)
                    f.loops[2][uv].uv = (u1, v1)
                    f.loops[3][uv].uv = (u0, v1)
    if not uv_cyl:
        _auto_box_uv(bm, 2.0)
    return _finish(bm, name, mat, col, parent, loc, rot, smooth=True, box_uv=False)


def tube(name, pts, r, mat, col, parent=None, segs=20, cap=True, bake=False):
    bm = bmesh.new()
    vecs = [Vector(p) for p in pts]
    rings = []
    for i, p in enumerate(vecs):
        if i == 0:
            t = (vecs[1] - vecs[0]).normalized()
        elif i == len(vecs) - 1:
            t = (vecs[-1] - vecs[-2]).normalized()
        else:
            t = ((vecs[i] - vecs[i - 1]).normalized() + (vecs[i + 1] - vecs[i]).normalized()).normalized()
        up = Vector((0, 0, 1)) if abs(t.z) < 0.92 else Vector((1, 0, 0))
        u = t.cross(up).normalized()
        v = t.cross(u).normalized()
        rings.append([bm.verts.new(p + (u * math.cos(2 * math.pi * s / segs) + v * math.sin(2 * math.pi * s / segs)) * r) for s in range(segs)])
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
    if cap:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    _auto_box_uv(bm, 2.0)
    return _finish(bm, name, mat, col, parent, smooth=True, box_uv=False, bake_group=bake)


def uv_plane(name, w, h, mat, col, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), uv_rep=(1, 1), bake=False):
    bm = bmesh.new()
    uv = bm.loops.layers.uv.verify()
    hw, hh = w * 0.5, h * 0.5
    vs = [bm.verts.new((-hw, -hh, 0)), bm.verts.new((hw, -hh, 0)), bm.verts.new((hw, hh, 0)), bm.verts.new((-hw, hh, 0))]
    f = bm.faces.new(vs)
    coords = [(0, 0), (uv_rep[0], 0), (uv_rep[0], uv_rep[1]), (0, uv_rep[1])]
    for lp, c in zip(f.loops, coords):
        lp[uv].uv = c
    return _finish(bm, name, mat, col, parent, loc, rot, smooth=False, box_uv=False, bake_group=bake)


# =============================================================================
# 1. HERO LAB TABLE (Double-layer 12mm Tempered Glass + Heavy Fluted Steel Frame + Cubbies)
# =============================================================================
def build_hero_table(name, M, col, loc=(0.26, 0.0, 0.0)):
    root = _empty(name, col, loc=loc)
    W, D, H = 1.44, 0.72, 0.78

    # Lower pale mint-seafoam back-painted substrate (sits directly under tempered glass)
    box(f"{name}_SubMint", (W - 0.036, D - 0.036, 0.016), M["table_sub_mint"], col, root, loc=(0, 0, H - 0.020), bevel=0.002, bake=True)
    # Upper 12mm real-thickness beveled tempered glass top
    box(f"{name}_GlassTop", (W - 0.028, D - 0.028, 0.012), M["table_glass_top"], col, root, loc=(0, 0, H - 0.006), bevel=0.003, segs=3)
    # Visible translucent emerald-green beveled perimeter glass rim strip (just inside PVC bumper)
    t_edge = 0.005
    box(f"{name}_GlassRimF", (W - 0.026, t_edge, 0.011), M["table_glass_edge"], col, root, loc=(0, -D / 2 + 0.014, H - 0.0065), bevel=0.001)
    box(f"{name}_GlassRimB", (W - 0.026, t_edge, 0.011), M["table_glass_edge"], col, root, loc=(0, D / 2 - 0.014, H - 0.0065), bevel=0.001)
    box(f"{name}_GlassRimL", (t_edge, D - 0.026, 0.011), M["table_glass_edge"], col, root, loc=(-W / 2 + 0.014, 0, H - 0.0065), bevel=0.001)
    box(f"{name}_GlassRimR", (t_edge, D - 0.026, 0.011), M["table_glass_edge"], col, root, loc=(W / 2 - 0.014, 0, H - 0.0065), bevel=0.001)

    # Heavy dark charcoal-grey PVC/rubber protective bumper edge frame + rounded corner protectors
    bh = 0.034
    bz = H - 0.016
    box(f"{name}_BumperF", (W - 0.020, 0.016, bh), M["table_pvc_trim"], col, root, loc=(0, -D / 2 + 0.004, bz), bevel=0.004)
    box(f"{name}_BumperB", (W - 0.020, 0.016, bh), M["table_pvc_trim"], col, root, loc=(0, D / 2 - 0.004, bz), bevel=0.004)
    box(f"{name}_BumperL", (0.016, D - 0.020, bh), M["table_pvc_trim"], col, root, loc=(-W / 2 + 0.004, 0, bz), bevel=0.004)
    box(f"{name}_BumperR", (0.016, D - 0.020, bh), M["table_pvc_trim"], col, root, loc=(W / 2 - 0.004, 0, bz), bevel=0.004)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cyl(f"{name}_CornerCap_{sx}_{sy}", 0.014, bh + 0.002, M["steel_dark_cap"], col, root, loc=(sx * (W / 2 - 0.006), sy * (D / 2 - 0.006), bz), segs=18, bevel=0.003)

    # Heavy Industrial Powder-Coated Steel Frame with Longitudinal Recessed Flute & Leveling Feet
    lx = W / 2 - 0.058
    ly = D / 2 - 0.056
    leg_h = H - 0.068
    for sx in (-1, 1):
        for sy in (-1, 1):
            px, py = sx * lx, sy * ly
            # Main extruded heavy steel leg column
            box(f"{name}_Leg_{sx}_{sy}", (0.064, 0.044, leg_h), M["steel_frame"], col, root, loc=(px, py, 0.036 + leg_h / 2), bevel=0.005, segs=2, bake=True)
            # Signature vertical fluted shadow channel along front/back face (visible in photo!)
            box(f"{name}_LegFlute_{sx}_{sy}", (0.014, 0.006, leg_h - 0.08), M["table_pvc_trim"], col, root, loc=(px, py + sy * 0.021, 0.036 + leg_h / 2), bevel=0.001)
            # Top & bottom dark polymer leg caps
            box(f"{name}_LegBotCap_{sx}_{sy}", (0.068, 0.048, 0.014), M["steel_dark_cap"], col, root, loc=(px, py, 0.032), bevel=0.002)
            # Adjustable leveling foot: stainless threaded stem + hex locknut + black rubber floor pad
            cyl(f"{name}_LevelStem_{sx}_{sy}", 0.007, 0.022, M["brushed_steel"], col, root, loc=(px, py, 0.020), segs=14, bevel=0.001)
            hex_bolt(f"{name}_LevelNut_{sx}_{sy}", 0.012, 0.007, M["brushed_steel"], col, root, loc=(px, py, 0.022))
            cyl(f"{name}_LevelPad_{sx}_{sy}", 0.024, 0.014, M["rubber_black"], col, root, loc=(px, py, 0.007), segs=20, bevel=0.003)
            # Corner gusset reinforcement bracket + hex bolts
            box(f"{name}_Gusset_{sx}_{sy}", (0.055, 0.055, 0.055), M["steel_frame"], col, root, loc=(px - sx * 0.045, py, H - 0.075), bevel=0.003)
            hex_bolt(f"{name}_Bolt_{sx}_{sy}", 0.006, 0.006, M["brushed_steel"], col, root, loc=(px - sx * 0.045, py + sy * 0.028, H - 0.075), rot=(math.radians(90), 0, 0))

        # Side upper tie beam & lower structural bar
        box(f"{name}_SideTopTie_{sx}", (0.046, D - 0.14, 0.054), M["steel_frame"], col, root, loc=(sx * lx, 0, H - 0.066), bevel=0.004, bake=True)
        box(f"{name}_SideLowTie_{sx}", (0.034, D - 0.15, 0.034), M["steel_frame"], col, root, loc=(sx * lx, 0, 0.15), bevel=0.003, bake=True)

    # Longitudinal front & back structural apron beams
    box(f"{name}_BeamF", (W - 0.15, 0.038, 0.056), M["steel_frame"], col, root, loc=(0, -ly, H - 0.066), bevel=0.004, bake=True)
    box(f"{name}_BeamB", (W - 0.15, 0.038, 0.056), M["steel_frame"], col, root, loc=(0, ly, H - 0.066), bevel=0.004, bake=True)
    # Recessed back modesty panel
    box(f"{name}_Modesty", (W - 0.16, 0.018, 0.28), M["steel_frame"], col, root, loc=(0, ly - 0.04, H - 0.22), bevel=0.003, bake=True)

    # Two recessed lavender-grey student under-table book/storage cubbies (exact photo detail!)
    for idx, cx in enumerate((-0.34, 0.34)):
        cw, cd, ch = 0.56, 0.38, 0.115
        cz = H - 0.155
        # Open-front U-tray (bottom, left, right, back)
        box(f"{name}_CubBot_{idx}", (cw, cd, 0.014), M["cubby_lavender"], col, root, loc=(cx, -0.08, cz), bevel=0.003, bake=True)
        box(f"{name}_CubSideL_{idx}", (0.014, cd, ch), M["cubby_lavender"], col, root, loc=(cx - cw / 2 + 0.007, -0.08, cz + ch / 2), bevel=0.002, bake=True)
        box(f"{name}_CubSideR_{idx}", (0.014, cd, ch), M["cubby_lavender"], col, root, loc=(cx + cw / 2 - 0.007, -0.08, cz + ch / 2), bevel=0.002, bake=True)
        box(f"{name}_CubBack_{idx}", (cw, 0.014, ch), M["cubby_lavender"], col, root, loc=(cx, -0.08 + cd / 2 - 0.007, cz + ch / 2), bevel=0.002, bake=True)

    return root


# =============================================================================
# 2. INDEPENDENT DARK SINK PILLAR CABINET + TRIPLE-OUTLET GOOSENECK LAB FAUCET
# Matches the foreground narrow black-top/grey-front sink unit in the real photo!
# =============================================================================
def build_sink_pillar(name, M, col, loc=(-0.73, 0.0, 0.0)):
    root = _empty(name, col, loc=loc)
    W, D, H = 0.54, 0.74, 0.805
    hole_w, hole_d = 0.40, 0.36
    sink_cy = -0.05
    plinth_h = 0.075

    # Matte-black recessed toe-kick plinth
    box(f"{name}_Plinth", (W - 0.04, D - 0.08, plinth_h), M["rubber_black"], col, root, loc=(0, 0.01, plinth_h / 2), bevel=0.002, bake=True)
    # Dark charcoal outer side stiles & rear carcass (leaving top hollow under sink!)
    body_h = H - plinth_h - 0.032
    body_z = plinth_h + body_h / 2
    box(f"{name}_SideL", (0.034, D - 0.02, body_h), M["sink_phenolic_black"], col, root, loc=(-W / 2 + 0.017, 0, body_z), bevel=0.003, bake=True)
    box(f"{name}_SideR", (0.034, D - 0.02, body_h), M["sink_phenolic_black"], col, root, loc=(W / 2 - 0.017, 0, body_z), bevel=0.003, bake=True)
    box(f"{name}_Back", (W - 0.04, 0.024, body_h), M["sink_phenolic_black"], col, root, loc=(0, D / 2 - 0.022, body_z), bevel=0.003, bake=True)
    box(f"{name}_Bot", (W - 0.04, D - 0.04, 0.024), M["sink_phenolic_black"], col, root, loc=(0, 0, plinth_h + 0.012), bevel=0.002, bake=True)

    # Flush satin warm-grey front cabinet door panel with crisp dark shadow gap (exact photo match!)
    box(f"{name}_FrontDoor", (W - 0.082, 0.022, body_h - 0.018), M["sink_door_grey"], col, root, loc=(0, -D / 2 + 0.016, body_z), bevel=0.004, bake=True)
    # Subtle dark top reveal strip above door
    box(f"{name}_FrontHeader", (W - 0.04, 0.024, 0.14), M["sink_phenolic_black"], col, root, loc=(0, -D / 2 + 0.014, H - 0.085), bevel=0.003, bake=True)

    # Thick matte-black solid phenolic sink deck WITH REAL CUTOUT (4 seamless deck slabs around hole)
    deck_t = 0.032
    dz = H - deck_t / 2
    y_f0, y_f1 = -D / 2, sink_cy - hole_d / 2
    y_b0, y_b1 = sink_cy + hole_d / 2, D / 2
    x_l0, x_l1 = -W / 2, -hole_w / 2
    x_r0, x_r1 = hole_w / 2, W / 2
    box(f"{name}_DeckF", (W, y_f1 - y_f0, deck_t), M["sink_phenolic_black"], col, root, loc=(0, (y_f0 + y_f1) / 2, dz), bevel=0.003, bake=True)
    box(f"{name}_DeckB", (W, y_b1 - y_b0, deck_t), M["sink_phenolic_black"], col, root, loc=(0, (y_b0 + y_b1) / 2, dz), bevel=0.003, bake=True)
    box(f"{name}_DeckL", (x_l1 - x_l0, hole_d, deck_t), M["sink_phenolic_black"], col, root, loc=((x_l0 + x_l1) / 2, sink_cy, dz), bevel=0.003, bake=True)
    box(f"{name}_DeckR", (x_r1 - x_r0, hole_d, deck_t), M["sink_phenolic_black"], col, root, loc=((x_r0 + x_r1) / 2, sink_cy, dz), bevel=0.003, bake=True)

    # Deep matte-black PP recessed sink basin (0.25 m deep!) + brushed stainless basket drain strainer
    sd = 0.25
    wt = 0.018
    box(f"{name}_BasinF", (hole_w, wt, sd), M["sink_basin_matte"], col, root, loc=(0, sink_cy - hole_d / 2 + wt / 2, H - sd / 2 - 0.004), bevel=0.002)
    box(f"{name}_BasinB", (hole_w, wt, sd), M["sink_basin_matte"], col, root, loc=(0, sink_cy + hole_d / 2 - wt / 2, H - sd / 2 - 0.004), bevel=0.002)
    box(f"{name}_BasinL", (wt, hole_d, sd), M["sink_basin_matte"], col, root, loc=(-hole_w / 2 + wt / 2, sink_cy, H - sd / 2 - 0.004), bevel=0.002)
    box(f"{name}_BasinR", (wt, hole_d, sd), M["sink_basin_matte"], col, root, loc=(hole_w / 2 - wt / 2, sink_cy, H - sd / 2 - 0.004), bevel=0.002)
    box(f"{name}_BasinBot", (hole_w, hole_d, 0.018), M["sink_basin_matte"], col, root, loc=(0, sink_cy, H - sd + 0.005), bevel=0.002)
    # Gleaming stainless drain strainer ring + dark waste holes
    cyl(f"{name}_DrainFlange", 0.040, 0.008, M["chrome_mirror"], col, root, loc=(0, sink_cy, H - sd + 0.018), segs=28, bevel=0.002)
    cyl(f"{name}_DrainCore", 0.024, 0.010, M["rubber_black"], col, root, loc=(0, sink_cy, H - sd + 0.019), segs=20, bevel=0.001)

    # TRIPLE-OUTLET WHITE-COATED BRASS HIGH-GOOSENECK LAB FAUCET (三联水龙头!)
    fy = sink_cy + hole_d / 2 + 0.11
    # Heavy circular base flange + hex tightening nut + enameled riser column
    cyl(f"{name}_FaucetFlange", 0.030, 0.014, M["chrome_mirror"], col, root, loc=(0, fy, H + 0.007), segs=28, bevel=0.003)
    hex_bolt(f"{name}_FaucetNut", 0.022, 0.016, M["chrome_mirror"], col, root, loc=(0, fy, H + 0.020))
    cyl(f"{name}_FaucetRiser", 0.017, 0.175, M["faucet_enamel_white"], col, root, loc=(0, fy, H + 0.105), segs=24, bevel=0.002)

    # Central 3-valve manifold body (left/right side valves + front center valve for main gooseneck)
    cyl(f"{name}_ManifoldCross", 0.015, 0.132, M["faucet_enamel_white"], col, root, loc=(0, fy, H + 0.135), rot=(0, math.radians(90), 0), segs=20, bevel=0.003)
    # 3 Fluted Ergonomic Rotary Control Knobs (Left, Right, Center-Front) + color index caps
    knob_specs = [
        ("L", (-0.082, fy, H + 0.135), (0, math.radians(90), 0), M["faucet_cap_blue"]),
        ("R", ( 0.082, fy, H + 0.135), (0, math.radians(90), 0), M["faucet_cap_red"]),
        ("C", ( 0.0,   fy - 0.042, H + 0.175), (math.radians(90), 0, 0), M["faucet_cap_blue"]),
    ]
    for klbl, kloc, krot, kcap in knob_specs:
        cyl(f"{name}_KnobBody_{klbl}", 0.016, 0.032, M["faucet_knob_grey"], col, root, loc=kloc, rot=krot, segs=12, bevel=0.003)
        # Index color cap on knob end
        off = Vector((0, 0, 0.017))
        off.rotate(Euler(krot))
        cyl(f"{name}_KnobCap_{klbl}", 0.0085, 0.004, kcap, col, root, loc=Vector(kloc) + off, rot=krot, segs=16, bevel=0.001)

    # Left & Right Angled Secondary Spouts with Stepped Conical Pagoda Hose-Barb Nozzles (防滑宝塔嘴!)
    for sgn, slbl in ((-1, "L"), (1, "R")):
        p0 = (sgn * 0.048, fy, H + 0.135)
        p1 = (sgn * 0.092, fy - 0.045, H + 0.132)
        p2 = (sgn * 0.115, fy - 0.095, H + 0.105)
        tube(f"{name}_SideSpout_{slbl}", [p0, p1, p2], 0.0085, M["faucet_enamel_white"], col, root, segs=16)
        # Stepped serrated pagoda nozzle (3 ridges tapering down!)
        pag_prof = [
            (0.0095, 0.0), (0.0110, -0.006), (0.0078, -0.008),
            (0.0098, -0.016), (0.0068, -0.018), (0.0084, -0.026),
            (0.0055, -0.034), (0.0038, -0.034),
        ]
        lathe(f"{name}_Pagoda_{slbl}", pag_prof, M["faucet_knob_grey"], col, root, loc=p2, rot=(math.radians(-26), math.radians(sgn * 14), 0), segs=18)

    # Tall High-Arch White Gooseneck Main Spout (30-segment smooth arch!) + Chrome Aerator
    arch_pts = [(0.0, fy, H + 0.185 + (i / 6) * 0.185) for i in range(7)]
    r_arch = 0.095
    for i in range(1, 25):
        ang = (i / 24.0) * math.pi
        arch_pts.append((0.0, (fy - r_arch) + r_arch * math.cos(ang), (H + 0.370) + r_arch * math.sin(ang)))
    arch_pts.append((0.0, fy - 2 * r_arch, H + 0.325))
    tube(f"{name}_Gooseneck", arch_pts, 0.0095, M["faucet_enamel_white"], col, root, segs=20)
    cyl(f"{name}_Aerator", 0.0115, 0.026, M["chrome_mirror"], col, root, loc=(0.0, fy - 2 * r_arch, H + 0.312), segs=20, bevel=0.002)

    return root


# =============================================================================
# 3. FIVE-STAR MIRROR-POLISHED CHROME LAB STOOL (五脚镜面镀铬实验凳)
# Direct 1:1 recreation of the gleaming arched chrome stools under the table in the photo!
# =============================================================================
def build_chrome_stool(name, M, col, loc=(0, 0, 0), yaw_deg=0.0):
    root = _empty(name, col, loc=loc, rot=(0, 0, math.radians(yaw_deg)))

    # Central mirror-chrome hub + telescoping pneumatic column
    cyl(f"{name}_Hub", 0.030, 0.075, M["chrome_mirror"], col, root, loc=(0, 0, 0.105), segs=24, bevel=0.003)
    cyl(f"{name}_GasOuter", 0.024, 0.21, M["chrome_mirror"], col, root, loc=(0, 0, 0.215), segs=24, bevel=0.002)
    cyl(f"{name}_GasInner", 0.015, 0.16, M["chrome_mirror"], col, root, loc=(0, 0, 0.370), segs=22, bevel=0.001)

    # 5 Gracefully Curved Arched Mirror-Chrome Star Legs + Mushroom Black Floor Glides!
    for k in range(5):
        ang = k * (2.0 * math.pi / 5.0)
        ca, sa = math.cos(ang), math.sin(ang)
        leg_pts = []
        for i in range(11):
            t = i / 10.0
            r = 0.024 + t * 0.215
            # Graceful convex arch matching the gleaming steel legs in the real photo!
            z = 0.125 + 0.016 * math.sin(t * math.pi * 0.85) - (t ** 1.75) * 0.095
            leg_pts.append((r * ca, r * sa, z))
        tube(f"{name}_ChromeLeg_{k}", leg_pts, 0.0115, M["chrome_mirror"], col, root, segs=16)

        # Black rubber/nylon mushroom floor glide resting cleanly on Z = 0.0
        gx, gy = 0.239 * ca, 0.239 * sa
        glide_prof = [
            (0.0, 0.0), (0.017, 0.0), (0.019, 0.005), (0.018, 0.016),
            (0.013, 0.022), (0.011, 0.034), (0.0, 0.034),
        ]
        lathe(f"{name}_Glide_{k}", glide_prof, M["rubber_black"], col, root, loc=(gx, gy, 0.0), segs=18)

        # 5 Radial footrest ring spoke struts
        tube(f"{name}_FootSpoke_{k}", [(0.024 * ca, 0.024 * sa, 0.175), (0.162 * ca, 0.162 * sa, 0.175)], 0.0065, M["chrome_mirror"], col, root, segs=12)

    # Circular mirror-chrome footrest ring
    ring_pts = [(0.165 * math.cos(2 * math.pi * i / 36), 0.165 * math.sin(2 * math.pi * i / 36), 0.175) for i in range(37)]
    tube(f"{name}_FootRing", ring_pts, 0.0085, M["chrome_mirror"], col, root, segs=14, cap=False)

    # Under-seat lift bracket & black height-adjustment paddle lever
    box(f"{name}_SeatMech", (0.11, 0.11, 0.024), M["rubber_black"], col, root, loc=(0, 0, 0.436), bevel=0.004)
    tube(f"{name}_LiftLever", [(0.04, 0, 0.432), (0.135, 0.02, 0.422)], 0.005, M["chrome_mirror"], col, root, segs=10)
    box(f"{name}_LiftPaddle", (0.036, 0.022, 0.010), M["rubber_black"], col, root, loc=(0.145, 0.022, 0.421), bevel=0.003)

    # Cushioned Leatherette Circular Seat with Stitched Perimeter Piping Bevel
    seat_prof = [
        (0.0, 0.444), (0.148, 0.446), (0.160, 0.456), (0.163, 0.478),
        (0.158, 0.492), (0.146, 0.498), (0.095, 0.502), (0.0, 0.503),
    ]
    lathe(f"{name}_SeatCushion", seat_prof, M["stool_leather"], col, root, segs=36)
    return root


# =============================================================================
# 4. OVERHEAD SUPPLY/EXHAUST MODULE & ARTICULATED UNIVERSAL EXTRACTION ARM
# Direct 1:1 industrial recreation of the overhead units dominating the top of the real photo!
# =============================================================================
def build_extractor_module(name, M, col, loc=(0.18, 0.02, 0.0)):
    root = _empty(name, col, loc=loc)
    ceil_z = 3.22

    # Two square-section vertical ceiling duct columns + ceiling collar flanges (exact photo match!)
    for idx, dx in enumerate((-0.44, 0.44)):
        dh = ceil_z - 2.78
        box(f"{name}_CeilDuct_{idx}", (0.16, 0.16, dh), M["vent_white"], col, root, loc=(dx, 0, 2.78 + dh / 2), bevel=0.006, bake=True)
        box(f"{name}_CeilFlange_{idx}", (0.24, 0.24, 0.024), M["vent_white"], col, root, loc=(dx, 0, ceil_z - 0.012), bevel=0.004, bake=True)

    # Wide Molded White Chamfered Overhead Ventilation Housing (1.56 m x 0.42 m x 0.25 m)
    hw, hd, hh = 1.56, 0.42, 0.25
    hz = 2.66
    box(f"{name}_Housing", (hw, hd, hh), M["vent_white"], col, root, loc=(0, 0, hz), bevel=0.036, segs=3, bake=True)
    # Subtle side end-cap seam grooves
    for sx in (-1, 1):
        box(f"{name}_EndSeam_{sx}", (0.006, hd - 0.04, hh - 0.04), M["table_pvc_trim"], col, root, loc=(sx * (hw / 2 - 0.12), 0, hz), bevel=0.001)

    # Embedded Matte-Charcoal Control Fascia Strip (Front -Y and Back +Y) + 3D Inset Socket/Controller Bezels!
    for fdir in (-1, 1):
        fy = fdir * (hd / 2 + 0.001)
        uv_plane(
            f"{name}_Fascia_{fdir}",
            hw - 0.12,
            0.142,
            M["vent_fascia_hd"],
            col,
            root,
            loc=(0, fy, hz - 0.008),
            rot=(math.radians(90), 0, 0 if fdir < 0 else math.radians(180)),
        )
        # Real 3D beveled white control & socket bezel frames protruding 5 mm for genuine grazing highlights!
        if fdir < 0:
            # Right digital airflow control module bezel
            box(f"{name}_CtrlBezel3D", (0.42, 0.010, 0.098), M["arm_joint_white"], col, root, loc=(0.42, fy - 0.002, hz - 0.008), bevel=0.002)
            # Re-project crisp fascia decal slightly in front of bezel so display & sockets stay sharp on the raised surface
            uv_plane(
                f"{name}_FasciaTopOverlay",
                hw - 0.12,
                0.142,
                M["vent_fascia_hd"],
                col,
                root,
                loc=(0, fy - 0.0075, hz - 0.008),
                rot=(math.radians(90), 0, 0),
            )

    # Bottom heavy steel mounting plate
    box(f"{name}_BotPlate", (hw - 0.22, hd - 0.10, 0.016), M["steel_frame"], col, root, loc=(0, 0, hz - hh / 2 - 0.006), bevel=0.003)

    # Heavy Circular Cast-Aluminum Ceiling Mount Flange + 6 Individual Hex Bolts!
    ax, ay = -0.10, -0.02
    z_mount = hz - hh / 2 - 0.014
    cyl(f"{name}_MountFlange", 0.092, 0.018, M["brushed_steel"], col, root, loc=(ax, ay, z_mount - 0.009), segs=32, bevel=0.003)
    for bi in range(6):
        ang = bi * math.pi / 3.0
        hex_bolt(f"{name}_MountBolt_{bi}", 0.007, 0.008, M["chrome_mirror"], col, root, loc=(ax + 0.072 * math.cos(ang), ay + 0.072 * math.sin(ang), z_mount - 0.020))
    # Black compression lock ring
    cyl(f"{name}_DropCollar", 0.048, 0.036, M["arm_joint_black"], col, root, loc=(ax, ay, z_mount - 0.032), segs=24, bevel=0.003)

    # Articulated 3-Segment Brushed-Aluminum & White Duct Pipes (exact sculptural geometry from photo!)
    p0 = Vector((ax, ay, z_mount - 0.015))
    p1 = Vector((ax, ay, 2.24))
    p2 = Vector((ax + 0.26, ay - 0.10, 1.98))
    p3 = Vector((ax + 0.10, ay - 0.04, 1.78))
    p_hood = Vector((p3.x, p3.y, 1.65))

    tube(f"{name}_Pipe0", [p0, p1], 0.036, M["brushed_steel"], col, root, segs=24)
    tube(f"{name}_Pipe1", [p1, p2], 0.034, M["brushed_steel"], col, root, segs=24)
    tube(f"{name}_Pipe2", [p2, p3], 0.033, M["brushed_steel"], col, root, segs=24)
    tube(f"{name}_Pipe3", [p3, p_hood], 0.033, M["arm_joint_white"], col, root, segs=24)

    # Detailed Swivel Joints: Double-Yoke Fork Brackets + Pivot Drum + Black Caps + 5-Lobe Star Knobs + Stainless Washers/Bolts!
    for jidx, jp in enumerate((p1, p2, p3)):
        jroot = _empty(f"{name}_Joint_{jidx+1}", col, parent=root, loc=jp)
        # Main white swivel drum
        cyl(f"{name}_JointDrum_{jidx+1}", 0.046, 0.082, M["arm_joint_white"], col, jroot, rot=(math.radians(90), 0, 0), segs=24, bevel=0.005)
        # Twin double-yoke cheek plates hugging the drum
        for sgn in (-1, 1):
            box(f"{name}_YokeCheek_{jidx+1}_{sgn}", (0.068, 0.012, 0.088), M["arm_joint_white"], col, jroot, loc=(0, sgn * 0.045, 0.012), bevel=0.003)
            # Matte-black circular joint cap
            cyl(f"{name}_JointCap_{jidx+1}_{sgn}", 0.040, 0.014, M["arm_joint_black"], col, jroot, loc=(0, sgn * 0.054, 0), rot=(math.radians(90), 0, 0), segs=24, bevel=0.003)
            # Chrome washer
            cyl(f"{name}_Washer_{jidx+1}_{sgn}", 0.015, 0.004, M["chrome_mirror"], col, jroot, loc=(0, sgn * 0.062, 0), rot=(math.radians(90), 0, 0), segs=18, bevel=0.001)
        # Opposite-side stainless hex nut
        hex_bolt(f"{name}_PivotBolt_{jidx+1}", 0.010, 0.010, M["chrome_mirror"], col, jroot, loc=(0, 0.068, 0), rot=(math.radians(90), 0, 0))
        # Sculpted 5-Lobe Black Star Tightening Handwheel Knob (黑色梅花紧固旋钮!) on front -Y side
        cyl(f"{name}_KnobStem_{jidx+1}", 0.009, 0.028, M["chrome_mirror"], col, jroot, loc=(0, -0.072, 0), rot=(math.radians(90), 0, 0), segs=14)
        cyl(f"{name}_KnobHub_{jidx+1}", 0.018, 0.022, M["arm_joint_black"], col, jroot, loc=(0, -0.088, 0), rot=(math.radians(90), 0, 0), segs=18, bevel=0.004)
        for li in range(5):
            la = li * (2 * math.pi / 5.0)
            cyl(
                f"{name}_KnobLobe_{jidx+1}_{li}",
                0.011,
                0.020,
                M["arm_joint_black"],
                col,
                jroot,
                loc=(0.017 * math.cos(la), -0.088, 0.017 * math.sin(la)),
                rot=(math.radians(90), 0, 0),
                segs=14,
                bevel=0.003,
            )

    # Wide-Mouth Thick-Walled Transparent Polycarbonate Dome Extraction Hood (with Rolled Rim + Internal Damper!)
    hroot = _empty(f"{name}_Hood", col, parent=root, loc=p_hood, rot=(math.radians(7), math.radians(-5), 0))
    cyl(f"{name}_HoodCollar", 0.042, 0.056, M["arm_joint_white"], col, hroot, loc=(0, 0, -0.018), segs=24, bevel=0.004)
    # External damper adjustment lever
    cyl(f"{name}_DamperPin", 0.006, 0.032, M["chrome_mirror"], col, hroot, loc=(0.048, 0, -0.022), rot=(0, math.radians(90), 0), segs=12)
    box(f"{name}_DamperLever", (0.010, 0.038, 0.012), M["arm_joint_black"], col, hroot, loc=(0.062, 0, -0.022), bevel=0.003)
    # Internal butterfly damper disc
    cyl(f"{name}_DamperDisc", 0.032, 0.004, M["arm_joint_black"], col, hroot, loc=(0, 0, -0.046), rot=(math.radians(22), 0, 0), segs=22)

    # True 4mm-thick flared polycarbonate dome/bell profile with rolled lower flange rim!
    dome_prof = [
        (0.039, -0.042),
        (0.058, -0.065),
        (0.102, -0.102),
        (0.146, -0.144),
        (0.172, -0.184),
        (0.182, -0.194),  # outer rolled lip
        (0.178, -0.200),  # bottom of rolled lip
        (0.168, -0.195),  # inner lip
        (0.141, -0.147),
        (0.097, -0.105),
        (0.053, -0.068),
        (0.035, -0.044),
    ]
    lathe(f"{name}_DomeBell", dome_prof, M["hood_clear_pc"], col, hroot, segs=40)
    return root


# =============================================================================
# 5. AUTHENTIC CHEMISTRY LAB APPARATUS ON GLASS TABLETOP (Z = 0.780 m)
# Retort Stand + Black Wire Tripod & Asbestos Gauze + Glass Alcohol Lamp +
# Beechwood 6-Hole Test Tube Rack + 250 mL Beaker + Conical Flask + Reagent Bottle
# =============================================================================
def build_apparatus(name, M, col, z_top=0.780):
    root = _empty(name, col, loc=(0.26, 0.0, z_top))

    # 5A. Blue Cast-Iron Heavy Retort Stand (铁架台) — Foreground-left of glass table (exact photo match!)
    rs = _empty(f"{name}_RetortStand", col, parent=root, loc=(-0.38, -0.02, 0.0), rot=(0, 0, math.radians(8)))
    box(f"{name}_RS_Base", (0.140, 0.215, 0.017), M["retort_cast_blue"], col, rs, loc=(0, 0, 0.011), bevel=0.004, segs=2)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cyl(f"{name}_RS_Foot_{sx}_{sy}", 0.007, 0.004, M["rubber_black"], col, rs, loc=(sx * 0.056, sy * 0.088, 0.002), segs=12, bevel=0.001)
    ry = 0.072
    cyl(f"{name}_RS_Collar", 0.013, 0.022, M["chrome_mirror"], col, rs, loc=(0, ry, 0.026), segs=18, bevel=0.002)
    cyl(f"{name}_RS_Rod", 0.0055, 0.48, M["brushed_steel"], col, rs, loc=(0, ry, 0.26), segs=18, bevel=0.001)
    # Die-cast aluminum bosshead + wing thumbscrew + horizontal utility clamp
    cz = 0.275
    box(f"{name}_RS_Bosshead", (0.026, 0.038, 0.028), M["cast_alu"], col, rs, loc=(0, ry - 0.008, cz), bevel=0.003)
    cyl(f"{name}_RS_ScrewStem", 0.0045, 0.024, M["chrome_mirror"], col, rs, loc=(0, ry + 0.018, cz), rot=(math.radians(90), 0, 0), segs=12)
    box(f"{name}_RS_Wing", (0.024, 0.005, 0.010), M["chrome_mirror"], col, rs, loc=(0, ry + 0.030, cz), bevel=0.002)
    cyl(f"{name}_RS_ClampArm", 0.0045, 0.115, M["brushed_steel"], col, rs, loc=(0, ry - 0.070, cz), rot=(math.radians(90), 0, 0), segs=14)
    for sgn in (-1, 1):
        tube(f"{name}_RS_Jaw_{sgn}", [(0, ry - 0.122, cz), (sgn * 0.018, ry - 0.138, cz), (sgn * 0.014, ry - 0.158, cz)], 0.004, M["rubber_black"], col, rs, segs=10)
    # Lower iron ring support
    rz = 0.165
    box(f"{name}_RS_RingBoss", (0.022, 0.028, 0.022), M["cast_alu"], col, rs, loc=(0, ry - 0.006, rz), bevel=0.002)
    cyl(f"{name}_RS_RingStem", 0.004, 0.062, M["brushed_steel"], col, rs, loc=(0, ry - 0.042, rz), rot=(math.radians(90), 0, 0), segs=12)
    rpts = [(0.038 * math.cos(2 * math.pi * i / 24), ry - 0.108 + 0.038 * math.sin(2 * math.pi * i / 24), rz) for i in range(25)]
    tube(f"{name}_RS_IronRing", rpts, 0.0038, M["tripod_black"], col, rs, segs=10, cap=False)

    # 5B. Black Steel Wire Tripod Stand + Square Woven Wire Gauze Asbestos Mat (三脚架 + 石棉网 — Iconic Photo Centerpiece!)
    tp = _empty(f"{name}_Tripod", col, parent=root, loc=(-0.02, -0.05, 0.0), rot=(0, 0, math.radians(-14)))
    tp_r = 0.054
    tp_h = 0.148
    ring_pts = [(tp_r * math.cos(2 * math.pi * i / 28), tp_r * math.sin(2 * math.pi * i / 28), tp_h) for i in range(29)]
    tube(f"{name}_TP_Ring", ring_pts, 0.0036, M["tripod_black"], col, tp, segs=12, cap=False)
    for k in range(3):
        ang = k * (2 * math.pi / 3.0) + 0.35
        ca, sa = math.cos(ang), math.sin(ang)
        leg_pts = [(tp_r * ca, tp_r * sa, tp_h), ((tp_r + 0.015) * ca, (tp_r + 0.015) * sa, tp_h - 0.012), (0.108 * ca, 0.108 * sa, 0.003)]
        tube(f"{name}_TP_Leg_{k}", leg_pts, 0.0034, M["tripod_black"], col, tp, segs=10)
    # Square wire gauze mat with white ceramic circle sitting cleanly on tripod ring
    uv_plane(f"{name}_TP_GauzeTop", 0.128, 0.128, M["gauze_mat"], col, tp, loc=(0, 0, tp_h + 0.0055))
    box(f"{name}_TP_GauzeRim", (0.129, 0.129, 0.0035), M["tripod_black"], col, tp, loc=(0, 0, tp_h + 0.0035), bevel=0.0008)

    # 5C. Clear Molded Borosilicate Glass Alcohol Lamp (透明玻璃酒精灯 — Photo Foreground Left!)
    al = _empty(f"{name}_AlcoholLamp", col, parent=root, loc=(-0.56, -0.10, 0.0))
    al_prof = [
        (0.0, 0.0), (0.032, 0.0), (0.038, 0.006), (0.039, 0.022),
        (0.034, 0.048), (0.018, 0.068), (0.016, 0.082), (0.018, 0.085),
        (0.012, 0.084), (0.013, 0.066), (0.030, 0.046), (0.035, 0.022),
        (0.034, 0.007), (0.028, 0.004), (0.0, 0.004),
    ]
    lathe(f"{name}_AL_Glass", al_prof, M["glass_boro"], col, al, segs=28)
    # Clear ethanol liquid inside reservoir
    al_liq = [(0.0, 0.0055), (0.027, 0.0055), (0.033, 0.009), (0.0335, 0.024), (0.0295, 0.040), (0.0, 0.039)]
    lathe(f"{name}_AL_Liquid", al_liq, M["liq_clear"], col, al, segs=24)
    # Glazed white ceramic wick holder + braided cotton wick
    cyl(f"{name}_AL_WickHolder", 0.013, 0.014, M["ceramic_white"], col, al, loc=(0, 0, 0.087), segs=20, bevel=0.002)
    tube(f"{name}_AL_Wick", [(0.006, 0.004, 0.012), (0.002, 0.0, 0.048), (0.0, 0.0, 0.102)], 0.0032, M["wick_cotton"], col, al, segs=10)
    # Clear glass snuffer cap sitting cleanly over wick
    cap_prof = [(0.0165, 0.080), (0.016, 0.114), (0.012, 0.120), (0.0, 0.121), (0.0, 0.117), (0.012, 0.115), (0.0135, 0.082)]
    lathe(f"{name}_AL_Cap", cap_prof, M["glass_boro"], col, al, segs=24)

    # 5D. Natural Beechwood 6-Hole Test Tube Rack + 6 Rolled-Lip Round-Bottom Test Tubes
    rk = _empty(f"{name}_Rack", col, parent=root, loc=(0.40, 0.11, 0.0), rot=(0, 0, math.radians(-13)))
    rw, rd = 0.27, 0.070
    box(f"{name}_RK_Base", (rw, rd, 0.018), M["wood_beech"], col, rk, loc=(0, 0, 0.009), bevel=0.003)
    for sx in (-1, 1):
        box(f"{name}_RK_Post_{sx}", (0.016, rd - 0.010, 0.110), M["wood_beech"], col, rk, loc=(sx * (rw / 2 - 0.014), 0, 0.068), bevel=0.002)
    pitch = 0.038
    x0 = -2.5 * pitch
    hr = 0.0125
    rail_d = (rd - 0.008 - 2 * hr) * 0.5
    for sy in (-1, 1):
        box(f"{name}_RK_Rail_{sy}", (rw - 0.012, rail_d, 0.014), M["wood_beech"], col, rk, loc=(0, sy * (hr + rail_d / 2), 0.114), bevel=0.002)
    for i in range(7):
        bx = x0 - pitch * 0.5 + i * pitch
        bw = (pitch - 2 * hr) if 0 < i < 6 else 0.020
        box(f"{name}_RK_Bridge_{i}", (bw, 2 * hr + 0.004, 0.014), M["wood_beech"], col, rk, loc=(bx, 0, 0.114), bevel=0.0015)

    t_mats = [M["liq_amber"], M["liq_blue"], M["liq_clear"], M["liq_teal"], M["liq_blue"], M["liq_clear"]]
    t_hs = [0.066, 0.092, 0.052, 0.078, 0.064, 0.084]
    for i in range(6):
        tx = x0 + i * pitch
        ro, ri, ht, z0 = 0.010, 0.0086, 0.165, 0.016
        prof = [(ro * math.cos(math.radians(-90 + k * 15)), z0 + ro + ro * math.sin(math.radians(-90 + k * 15))) for k in range(7)]
        prof += [(ro, z0 + ht - 0.004), (ro + 0.0022, z0 + ht), (ro + 0.001, z0 + ht + 0.002), (ri, z0 + ht - 0.001), (ri, z0 + ro)]
        prof += [(ri * math.cos(math.radians(-90 + k * 15)), z0 + ro + ri * math.sin(math.radians(-90 + k * 15))) for k in range(6, -1, -1)]
        lathe(f"{name}_Tube_{i+1}", prof, M["glass_boro"], col, rk, loc=(tx, 0, 0), segs=20)
        rl = ri - 0.0013
        lh = t_hs[i]
        lprof = [(rl * math.cos(math.radians(-90 + k * 15)), z0 + ro + rl * math.sin(math.radians(-90 + k * 15))) for k in range(7)]
        lprof += [(rl, z0 + lh), (rl * 0.72, z0 + lh - 0.0014), (0.0, z0 + lh - 0.0020)]
        lathe(f"{name}_TubeLiq_{i+1}", lprof, t_mats[i], col, rk, loc=(tx, 0, 0), segs=18)

    # 5E. 250 mL Graduated Borosilicate Beaker (with Pouring Spout & Forward Graduations!)
    bk = _empty(f"{name}_Beaker250", col, parent=root, loc=(0.24, -0.09, 0.0), rot=(0, 0, math.radians(-22)))
    ro, ri, h, bt = 0.039, 0.0362, 0.104, 0.0038
    bprof = [(0, 0), (ro - 0.004, 0), (ro, 0.004), (ro, h - 0.005), (ro + 0.0032, h), (ro + 0.0016, h + 0.0025), (ri, h - 0.001), (ri, bt + 0.003), (ri - 0.003, bt), (0, bt)]
    bobj = lathe(f"{name}_BK_Glass", bprof, M["glass_boro"], col, bk, segs=36)
    # Sculpt pouring spout on +X rim
    for v in bobj.data.vertices:
        if v.co.z > h - 0.016 and v.co.x > ri * 0.65:
            ang = math.atan2(v.co.y, v.co.x)
            if abs(ang) < 0.34:
                fall = math.cos(ang / 0.34 * math.pi * 0.5) ** 2
                zf = max(0.0, (v.co.z - (h - 0.016)) / 0.018)
                v.co.x += 0.0075 * fall * zf
                v.co.z += 0.0028 * fall * zf
    bobj.data.update()
    # Outward-normal scale cylinder with forward UV (flip_u=True so 250 mL reads forward from outside!)
    lathe(f"{name}_BK_Scale", [(ro + 0.0005, h * 0.84), (ro + 0.0005, h * 0.14)], M["beaker_scale_hd"], col, bk, rot=(0, 0, math.radians(155)), segs=32, uv_cyl=True, flip_u=True)
    # Pale blue solution inside
    rl = ri - 0.0016
    lh = bt + (h - bt) * 0.56
    lathe(f"{name}_BK_Liq", [(0, bt + 0.0015), (rl - 0.002, bt + 0.0015), (rl, bt + 0.004), (rl, lh), (rl * 0.88, lh - 0.0012), (0, lh - 0.0018)], M["liq_blue"], col, bk, segs=30)

    # 5F. 250 mL Conical Flask (Erlenmeyer)
    fl = _empty(f"{name}_ConicalFlask", col, parent=root, loc=(0.56, -0.08, 0.0))
    rb, rn, t, hc, ht = 0.043, 0.0155, 0.0024, 0.096, 0.144
    fprof = [(0, 0), (rb - 0.007, 0), (rb, 0.007), (rb - 0.002, 0.015), (rn, hc), (rn, ht - 0.004), (rn + 0.003, ht), (rn + 0.0015, ht + 0.002), (rn - t, ht - 0.001), (rn - t, hc), (rb - 0.002 - t, 0.015), (rb - t, 0.008), (rb - 0.008, t + 0.001), (0, t + 0.001)]
    lathe(f"{name}_FL_Glass", fprof, M["glass_boro"], col, fl, segs=34)
    lh_f = 0.048
    frac = (lh_f - 0.015) / (hc - 0.015)
    rtop = (rb - 0.002) * (1 - frac) + rn * frac - t - 0.0018
    rbot = rb - t - 0.0020
    lathe(f"{name}_FL_Liq", [(0, t + 0.002), (rbot - 0.005, t + 0.002), (rbot, 0.012), (rtop, lh_f), (rtop * 0.85, lh_f - 0.001), (0, lh_f - 0.0015)], M["liq_teal"], col, fl, segs=28)

    # 5G. Reagent Bottle with Printed Chinese Paper Label
    rg = _empty(f"{name}_Reagent", col, parent=root, loc=(-0.18, 0.18, 0.0), rot=(0, 0, math.radians(-18)))
    rr = 0.029
    lathe(f"{name}_RG_Body", [(0, 0), (rr - 0.003, 0), (rr, 0.004), (rr, 0.088), (0.014, 0.110), (0.014, 0.125), (0, 0.125)], M["reagent_glass_clear"], col, rg, segs=26)
    cyl(f"{name}_RG_Cap", 0.0175, 0.024, M["retort_cast_blue"], col, rg, loc=(0, 0, 0.129), segs=22, bevel=0.002)
    lathe(f"{name}_RG_Label", [(rr + 0.0005, 0.078), (rr + 0.0005, 0.020)], M["reagent_paper"], col, rg, rot=(0, 0, math.radians(150)), segs=26, uv_cyl=True, flip_u=True)

    return root


# =============================================================================
# 6. PHOTOREALISTIC SURROUNDING LAB BAY ENCLOSURE (Zero Void / Authentic Depth)
# Floor tiles, ceiling + flush LED panels, rear glass cabinets with blue bins,
# wall pillar + safety plaque, sunlit pleated curtains + campus window, + 1 neighbor bay!
# =============================================================================
def _pleated_curtain(name, w, h, amp, pleats, mat, col, parent, loc=(0, 0, 0), rot=(0, 0, 0)):
    bm = bmesh.new()
    uv = bm.loops.layers.uv.verify()
    nx, nz = pleats * 8, 10
    grid = []
    for iz in range(nz + 1):
        vz = -h * (iz / nz)
        a = amp * (0.72 + 0.34 * (iz / nz))
        row = []
        for ix in range(nx + 1):
            u = ix / nx
            vx = (u - 0.5) * w
            vy = a * math.sin(u * pleats * 2.0 * math.pi)
            row.append(bm.verts.new((vx, vy, vz)))
        grid.append(row)
    for iz in range(nz):
        for ix in range(nx):
            f = bm.faces.new((grid[iz][ix], grid[iz][ix + 1], grid[iz + 1][ix + 1], grid[iz + 1][ix]))
            u0, u1 = ix / nx, (ix + 1) / nx
            v0, v1 = iz / nz, (iz + 1) / nz
            f.loops[0][uv].uv = (u0, v0)
            f.loops[1][uv].uv = (u1, v0)
            f.loops[2][uv].uv = (u1, v1)
            f.loops[3][uv].uv = (u0, v1)
    return _finish(bm, name, mat, col, parent, loc, rot, smooth=True, box_uv=False)


def build_environment_bay(M, col):
    root = _empty("Bay_Environment", col)
    rx, ry_back, ry_front = 4.20, -3.60, 4.20
    W, L = rx * 2.0, ry_front - ry_back
    ymid = (ry_back + ry_front) * 0.5
    H = 3.22

    # Warm travertine-beige 600x600mm ceramic floor tiles (UV baked!)
    uv_plane("Arch_Floor", W, L, M["floor_tile"], col, root, loc=(0, ymid, 0.0), bake=True)
    # Micro-perforated acoustic aluminum ceiling grid
    uv_plane("Arch_Ceiling", W, L, M["ceiling_grid"], col, root, loc=(0, ymid, H), rot=(math.radians(180), 0, 0), bake=True)

    # Flush-mounted Bright Rectangular LED Light Panels (real light & reflection sources!)
    for lx in (-2.0, 0.25, 2.5):
        for ly in (-1.4, 0.4, 2.2):
            box(f"Arch_LEDFrame_{lx}_{ly}", (1.16, 0.34, 0.022), M["led_frame"], col, root, loc=(lx, ly, H - 0.010), bevel=0.003)
            uv_plane(f"Arch_LEDLight_{lx}_{ly}", 1.10, 0.28, M["led_emissive"], col, root, loc=(lx, ly, H - 0.022), rot=(math.radians(180), 0, 0))

    # Solid Left, Back (-Y), Right walls with baseboard & electrical trunking
    box("Arch_WallLeft", (0.18, L, H), M["wall_latex"], col, root, loc=(-rx - 0.09, ymid, H / 2), bevel=0.0, bake=True)
    box("Arch_WallRight", (0.18, L, H), M["wall_latex"], col, root, loc=(rx + 0.09, ymid, H / 2), bevel=0.0, bake=True)
    box("Arch_WallBack", (W, 0.18, H), M["wall_latex"], col, root, loc=(0, ry_back - 0.09, H / 2), bevel=0.0, bake=True)
    # Baseboards
    box("Arch_BaseL", (0.02, L, 0.11), M["baseboard"], col, root, loc=(-rx + 0.01, ymid, 0.055), bevel=0.002, bake=True)
    box("Arch_BaseR", (0.02, L, 0.11), M["baseboard"], col, root, loc=(rx - 0.01, ymid, 0.055), bevel=0.002, bake=True)
    box("Arch_BaseB", (W, 0.02, 0.11), M["baseboard"], col, root, loc=(0, ry_back + 0.01, 0.055), bevel=0.002, bake=True)

    # Far Front Wall (+Y = 4.20) WITH REAL LARGE WINDOW OPENING (X = -0.60 .. +2.80, Z = 0.85 .. 2.88)
    wz0, wz1 = 0.85, 2.88
    box("Arch_FrontLow", (W, 0.18, wz0), M["wall_latex"], col, root, loc=(0, ry_front + 0.09, wz0 / 2), bevel=0.0, bake=True)
    box("Arch_FrontTop", (W, 0.18, H - wz1), M["wall_latex"], col, root, loc=(0, ry_front + 0.09, (wz1 + H) / 2), bevel=0.0, bake=True)
    box("Arch_FrontPierL", (3.60, 0.18, wz1 - wz0), M["wall_latex"], col, root, loc=(-2.40, ry_front + 0.09, (wz0 + wz1) / 2), bevel=0.0, bake=True)
    box("Arch_FrontPierR", (1.40, 0.18, wz1 - wz0), M["wall_latex"], col, root, loc=(3.50, ry_front + 0.09, (wz0 + wz1) / 2), bevel=0.0, bake=True)

    # Structural Pillar + Blue-Header Lab Safety Plaque (exact visual anchor from real photo!)
    box("Arch_Pillar", (0.48, 0.36, H), M["wall_latex"], col, root, loc=(-0.72, ry_front - 0.16, H / 2), bevel=0.006, bake=True)
    box("Arch_PlaqueBack", (0.40, 0.014, 0.50), M["arm_joint_white"], col, root, loc=(-0.72, ry_front - 0.348, 1.82), bevel=0.003)
    uv_plane("Arch_SafetyPlaque", 0.38, 0.48, M["safety_plaque"], col, root, loc=(-0.72, ry_front - 0.357, 1.82), rot=(math.radians(90), 0, 0))

    # Black Aluminum Window Frame + Mullions + Sunlit Pleated Cream Curtains + Sheer Voile + Photorealistic Campus Backdrop
    wx0, wx1 = -0.60, 2.80
    ww, wcx, wcz = wx1 - wx0, (wx0 + wx1) * 0.5, (wz0 + wz1) * 0.5
    wy = ry_front + 0.06
    box("Arch_WinBot", (ww, 0.07, 0.048), M["win_frame"], col, root, loc=(wcx, wy, wz0 + 0.024), bevel=0.003)
    box("Arch_WinTop", (ww, 0.07, 0.048), M["win_frame"], col, root, loc=(wcx, wy, wz1 - 0.024), bevel=0.003)
    for mx in (wx0 + 0.024, wx0 + ww * 0.33, wx0 + ww * 0.67, wx1 - 0.024):
        box(f"Arch_WinMul_{mx:.2f}", (0.044, 0.065, wz1 - wz0), M["win_frame"], col, root, loc=(mx, wy, wcz), bevel=0.002)
    box("Arch_WinTransom", (ww, 0.055, 0.038), M["win_frame"], col, root, loc=(wcx, wy, wz1 - 0.54), bevel=0.002)

    # Draped Warm-Cream Pleated Curtains + White Sheer Voile (framing the bright sunlit window like the photo!)
    _pleated_curtain("Arch_CurtainL", 1.15, 2.85, 0.048, 9, M["curtain_beige"], col, root, loc=(-0.05, ry_front - 0.14, 3.00))
    _pleated_curtain("Arch_CurtainR", 1.05, 2.85, 0.048, 8, M["curtain_beige"], col, root, loc=(2.32, ry_front - 0.14, 3.00))
    _pleated_curtain("Arch_SheerMid", 1.75, 2.78, 0.024, 12, M["curtain_sheer"], col, root, loc=(1.12, ry_front - 0.07, 2.98))

    # Photorealistic Sunlit Campus Exterior Backdrop outside the window
    uv_plane("Arch_CampusPhoto", 9.6, 5.2, M["campus_view"], col, root, loc=(1.10, ry_front + 2.40, 2.05), rot=(math.radians(90), 0, 0))

    # Rear-Left Tall Glass-Door Lab Instrument Cabinets Filled with Blue Storage Bins (echoing left background of photo!)
    for ci, cx in enumerate((-3.45, -2.50, -1.55)):
        croot = _empty(f"Bg_GlassCabinet_{ci+1}", col, parent=root, loc=(cx, ry_front - 0.30, 0.0))
        cw, cd, ch = 0.90, 0.44, 2.15
        box(f"BgCab_Back_{ci}", (cw, 0.02, ch), M["vent_white"], col, croot, loc=(0, cd / 2 - 0.01, ch / 2), bevel=0.002, bake=True)
        box(f"BgCab_L_{ci}", (0.024, cd, ch), M["cab_alu"], col, croot, loc=(-cw / 2 + 0.012, 0, ch / 2), bevel=0.002, bake=True)
        box(f"BgCab_R_{ci}", (0.024, cd, ch), M["cab_alu"], col, croot, loc=(cw / 2 - 0.012, 0, ch / 2), bevel=0.002, bake=True)
        box(f"BgCab_Top_{ci}", (cw, cd, 0.024), M["cab_alu"], col, croot, loc=(0, 0, ch - 0.012), bevel=0.002, bake=True)
        for sz in (0.48, 0.92, 1.36, 1.76):
            box(f"BgCab_Sh_{ci}_{sz:.2f}", (cw - 0.05, cd - 0.04, 0.018), M["vent_white"], col, croot, loc=(0, 0, sz), bevel=0.001)
        # Signature cobalt-blue plastic storage bins on shelves (just like photo left background!)
        for sz in (0.50, 0.94, 1.38):
            for bx in (-0.22, 0.22):
                if (ci + int(sz * 10) + (1 if bx > 0 else 0)) % 3 != 0:
                    box(f"BgCab_Bin_{ci}_{sz:.1f}_{bx:.1f}", (0.28, 0.32, 0.16), M["cab_bin_blue"], col, croot, loc=(bx, 0.0, sz + 0.085), bevel=0.008)
        uv_plane(f"BgCab_Glass_{ci}", cw - 0.06, ch - 0.08, M["cab_glass"], col, croot, loc=(0, -cd / 2, ch / 2), rot=(math.radians(90), 0, 0))

    # Neighboring Context Bay behind Hero Bay (Y = +1.90 m) so every angle has authentic lab depth!
    build_hero_table("bg_table_2", M, col, loc=(0.26, 1.95, 0.0))
    build_sink_pillar("bg_sink_2", M, col, loc=(-0.73, 1.95, 0.0))
    build_chrome_stool("bg_stool_2a", M, col, loc=(-0.02, 1.88, 0.0), yaw_deg=-12.0)
    build_chrome_stool("bg_stool_2b", M, col, loc=(0.56, 1.84, 0.0), yaw_deg=24.0)
    build_extractor_module("bg_extractor_2", M, col, loc=(0.18, 1.97, 0.0))

    return root


# =============================================================================
# 7. CYCLES 360° INTERIOR HDRI + GI LIGHTMAP + AO BAKING & GLB EXPORT
# =============================================================================
def setup_cycles_lighting(scene, col_lights):
    for obj in list(col_lights.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    # 1. Warm-neutral interior ceiling LED area lights matching the flush panels
    for lx in (-2.0, 0.25, 2.5):
        for ly in (-1.4, 0.4, 2.2):
            ld = bpy.data.lights.new(f"LED_Area_{lx}_{ly}", type="AREA")
            ld.shape = "RECTANGLE"
            ld.size = 1.10
            ld.size_y = 0.28
            ld.energy = 68.0
            ld.color = (1.0, 0.985, 0.955)
            lo = bpy.data.objects.new(ld.name, ld)
            lo.location = (lx, ly, 3.16)
            col_lights.objects.link(lo)

    # 2. Bright natural daylight window portal area light streaming from +Y window!
    wd = bpy.data.lights.new("Window_Daylight", type="AREA")
    wd.shape = "RECTANGLE"
    wd.size = 3.2
    wd.size_y = 1.9
    wd.energy = 260.0
    wd.color = (1.0, 0.975, 0.91)
    wo = bpy.data.objects.new(wd.name, wd)
    wo.location = (1.10, 4.02, 1.88)
    wo.rotation_euler = (math.radians(-85), 0, 0)
    col_lights.objects.link(wo)

    # 3. Soft directional sunlight grazing through window into bay
    sd = bpy.data.lights.new("Window_Sun", type="SUN")
    sd.energy = 2.4
    sd.angle = math.radians(6.0)
    sd.color = (1.0, 0.96, 0.88)
    so = bpy.data.objects.new(sd.name, sd)
    so.rotation_euler = (math.radians(62), math.radians(-18), math.radians(160))
    col_lights.objects.link(so)

    # World soft daylight ambient
    if scene.world is None:
        scene.world = bpy.data.worlds.new("SampleBay_World")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.85, 0.88, 0.90, 1.0)
        bg.inputs["Strength"].default_value = 0.45


def bake_cycles_hdri(scene, col_cam):
    """Render a true 360-degree equirectangular interior HDRI (.hdr) in Cycles for Three.js PMREM IBL."""
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 40
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4

    cdata = bpy.data.cameras.new("Cam_HDRI_Probe")
    cdata.type = "PANO"
    cdata.panorama_type = "EQUIRECTANGULAR"
    cobj = bpy.data.objects.new("Cam_HDRI_Probe", cdata)
    # Position right above hero table center so glass & chrome reflect the exact room + LED ceiling!
    cobj.location = (0.18, -0.15, 1.28)
    cobj.rotation_euler = (math.radians(90), 0, 0)
    col_cam.objects.link(cobj)
    scene.camera = cobj

    scene.render.resolution_x = 1024
    scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "HDR"
    scene.render.filepath = HDRI_PATH
    bpy.ops.render.render(write_still=True, scene=scene.name)

    # Clean up temporary probe camera
    bpy.data.objects.remove(cobj, do_unlink=True)
    return os.path.getsize(HDRI_PATH)


def bake_cycles_lightmaps(scene, win):
    """
    Create unified UVMap_Light (uv1) across all sb_bake meshes, pack cleanly without overlap,
    and bake Cycles Multi-Bounce Diffuse GI Lightmap (lm_bay.png) + Ambient Occlusion (ao_bay.png).
    """
    bake_objs = [o for o in scene.objects if o.type == "MESH" and o.get("sb_bake")]
    if not bake_objs:
        return {"baked_count": 0}

    # Ensure every baked mesh has UVMap (uv0) and UVMap_Light (uv1), and set UVMap_Light active!
    for o in bake_objs:
        uvs = o.data.uv_layers
        if len(uvs) == 0:
            uvs.new(name="UVMap")
        if "UVMap_Light" not in uvs:
            uv_lm = uvs.new(name="UVMap_Light")
        else:
            uv_lm = uvs["UVMap_Light"]
        uvs.active = uv_lm
        uvs.active_index = list(uvs).index(uv_lm)

    # Jointly pack UVMap_Light across all bake objects using Blender Edit Mode lightmap_pack
    override = {"window": win, "scene": scene} if win else {"scene": scene}
    with bpy.context.temp_override(**override):
        bpy.ops.object.select_all(action="DESELECT")
        for o in bake_objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = bake_objs[0]
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.lightmap_pack(
            PREF_CONTEXT="ALL_FACES",
            PREF_PACK_IN_ONE=True,
            PREF_NEW_UVLAYER=False,
            PREF_BOX_DIV=16,
            PREF_MARGIN_DIV=0.18,
        )
        bpy.ops.object.mode_set(mode="OBJECT")

    # Create target bake images (1024x1024)
    lm_img = bpy.data.images.new("Bake_LM_Bay", width=1024, height=1024, alpha=False, float_buffer=True)
    ao_img = bpy.data.images.new("Bake_AO_Bay", width=1024, height=1024, alpha=False, float_buffer=False)

    # Temporarily insert an unconnected Image Texture node pointing to target bake image in each baked object's material
    used_mats = set()
    for o in bake_objs:
        for slot in o.material_slots:
            if slot.material and slot.material.use_nodes:
                used_mats.add(slot.material)

    temp_nodes = []
    for mat in used_mats:
        tn = mat.node_tree.nodes.new("ShaderNodeTexImage")
        tn.name = "__TMP_BAKE_TARGET__"
        tn.image = lm_img
        mat.node_tree.nodes.active = tn
        temp_nodes.append((mat, tn))

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 28
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 3
    scene.render.bake.margin = 8
    scene.render.bake.use_clear = True

    # Bake 1: Pure Multi-Bounce Diffuse Illumination + Contact Shadows (Direct + Indirect, Color=False)
    scene.render.bake.use_pass_direct = True
    scene.render.bake.use_pass_indirect = True
    scene.render.bake.use_pass_color = False
    with bpy.context.temp_override(**override):
        bpy.ops.object.select_all(action="DESELECT")
        for o in bake_objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = bake_objs[0]
        bpy.ops.object.bake(type="DIFFUSE")

    lm_img.filepath_raw = LM_PATH
    lm_img.file_format = "PNG"
    lm_img.save()

    # Bake 2: Ambient Occlusion (crisp crevices & floor contact grounding!)
    for mat, tn in temp_nodes:
        tn.image = ao_img
        mat.node_tree.nodes.active = tn
    scene.cycles.samples = 20
    if scene.world and hasattr(scene.world, "light_settings"):
        try:
            scene.world.light_settings.distance = 0.65
        except Exception:
            pass
    with bpy.context.temp_override(**override):
        bpy.ops.object.select_all(action="DESELECT")
        for o in bake_objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = bake_objs[0]
        bpy.ops.object.bake(type="AO")

    ao_img.filepath_raw = AO_PATH
    ao_img.file_format = "PNG"
    ao_img.save()

    # Clean up temporary bake nodes and restore active UV to UVMap (uv0) for clean glTF export (with uv1 preserved!)
    for mat, tn in temp_nodes:
        mat.node_tree.nodes.remove(tn)
    for o in bake_objs:
        o.data.uv_layers.active = o.data.uv_layers[0]
    bpy.data.images.remove(lm_img)
    bpy.data.images.remove(ao_img)

    return {
        "baked_count": len(bake_objs),
        "lm_bytes": os.path.getsize(LM_PATH),
        "ao_bytes": os.path.getsize(AO_PATH),
    }


def build_and_bake_sample_bay():
    if "SampleBay_Photo" in bpy.data.scenes:
        scene = bpy.data.scenes["SampleBay_Photo"]
    else:
        scene = bpy.data.scenes.new("SampleBay_Photo")

    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = "METERS"

    # Clean collections inside SampleBay_Photo
    def get_col(cname):
        if cname in bpy.data.collections:
            c = bpy.data.collections[cname]
            for o in list(c.objects):
                bpy.data.objects.remove(o, do_unlink=True)
        else:
            c = bpy.data.collections.new(cname)
        if c.name not in scene.collection.children:
            scene.collection.children.link(c)
        return c

    col_env = get_col("SB_Environment")
    col_hero = get_col("SB_HeroBay")
    col_lights = get_col("SB_Lights")
    col_cam = get_col("SB_Cameras")

    M = build_materials()

    # Build Hero Sample Bay (Table + Sink Pillar & Triple Faucet + 2 Chrome Stools + Overhead Extractor + Apparatus)
    build_hero_table("bay_table", M, col_hero, loc=(0.26, 0.0, 0.0))
    build_sink_pillar("bay_sink", M, col_hero, loc=(-0.73, 0.0, 0.0))
    build_chrome_stool("bay_stool_1", M, col_hero, loc=(-0.02, -0.08, 0.0), yaw_deg=17.0)
    build_chrome_stool("bay_stool_2", M, col_hero, loc=(0.60, -0.15, 0.0), yaw_deg=-24.0)
    build_extractor_module("bay_extractor", M, col_hero, loc=(0.18, 0.02, 0.0))
    build_apparatus("bay_apparatus", M, col_hero, z_top=0.780)

    # Build Realistic Lab Enclosure + Neighboring Background Bay
    build_environment_bay(M, col_env)

    # Setup Cycles Realistic Lighting
    setup_cycles_lighting(scene, col_lights)

    # Point live Blender window to SampleBay_Photo if available (without touching default Scene if separate)
    win = None
    for w in bpy.context.window_manager.windows:
        if w.scene.name in ("ChemLab", "SampleBay_Photo"):
            w.scene = scene
            win = w
            break
    if win is None and bpy.context.window_manager.windows:
        win = bpy.context.window_manager.windows[-1]

    # Set hero reference camera matching real photo perspective
    cdata = bpy.data.cameras.new("Cam_HeroPhoto")
    cdata.lens = 36.0
    cobj = bpy.data.objects.new("Cam_HeroPhoto", cdata)
    cobj.location = Vector((1.75, -1.85, 1.56))
    aim = Vector((-0.05, 0.15, 1.02)) - cobj.location
    cobj.rotation_euler = aim.to_track_quat("-Z", "Y").to_euler()
    col_cam.objects.link(cobj)
    scene.camera = cobj

    # 1. Bake Cycles 360° Interior HDRI (.hdr)
    hdri_bytes = bake_cycles_hdri(scene, col_cam)

    # 2. Bake Cycles Multi-Bounce GI Lightmap + AO (.png) on UVMap_Light (uv1)
    bake_info = bake_cycles_lightmaps(scene, win)

    # Restore Hero camera
    scene.camera = cobj

    # 3. Save editable sample_bay.blend + Export optimized sample_bay.glb (preserving uv0 & uv1!)
    os.makedirs(MODELS_DIR, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH, copy=True)

    override = {"window": win, "scene": scene} if win else {"scene": scene}
    with bpy.context.temp_override(**override):
        for o in scene.objects:
            o.select_set(o.type in ("MESH", "EMPTY"))
        bpy.ops.export_scene.gltf(
            filepath=GLB_PATH,
            export_format="GLB",
            use_selection=True,
            export_apply=True,
            export_texcoords=True,
            export_normals=True,
            export_materials="EXPORT",
            export_image_format="AUTO",
            export_yup=True,
        )

    return {
        "objects": len(scene.objects),
        "hdri_bytes": hdri_bytes,
        "bake_info": bake_info,
        "blend_bytes": os.path.getsize(BLEND_PATH),
        "glb_bytes": os.path.getsize(GLB_PATH),
    }
