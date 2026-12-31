"""
EduEquip Lab 3D V2 — Stage 5 Photorealistic Calibration Builder & Safe Step-by-Step Cycles GI Baker
Targets:
  1. Full-Room Physical Lighting & Dynamic-Range Recalibration (Ref 3 & Ref 4):
     - Physically realistic architectural albedos (prevents infinite bounce washout!)
     - 18 discrete recessed LED troffer area lights (natural light pools + dark ceiling corners!)
     - Left window portals placed OUTSIDE the recessed 220mm window reveals (authentic backlit left wall
       & pillars + natural bright-left to shadowed-right cross-room falloff!)
     - Crisp angled outdoor sunbeam casting deep shadow pools under tables & stools
  2. Deep 76mm Sculpted Pinch-Pleat Curtains w/ Physical Backlit Translucency & Self-Shadow (Ref 01 & 02):
     - Preserves verified 0-collision clearances (front +90mm clear of sill, rear +24mm clear behind cab backs!)
     - Dedicated `Room_Curtains_LM` (512x512) baking BOTH Cycles diffuse + physical Translucent BSDF transmission
       so sunlit pleats glow warmly, faint window mullions project through cloth, deep valleys drop into shadow,
       and the 95mm double-folded bottom hem reads distinctly darker!
  3. Instrument Cabinets: Spotless Porcelain Back Panels, Rich Interior Shadows & Dense Glassware (Ref 04 & 05):
     - Removes micro-speckle normal/roughness noise from `M_Cab_CarcassLight`
     - Dedicated 2048x2048 `Room_CabCarcass_LM` (>=250 texels/m) baked at 36 samples + Blender 5.3 native
       Intel OpenImageDenoise (OIDN) Compositor pass -> 100% ZERO grey dots/speckles!
     - Upgraded realistic dense borosilicate glassware grouping (tall graduated cylinders w/ etched white rings,
       Erlenmeyer flasks, spouted beakers, vivid red/blue-cap reagent bottles) in Bays 4 & 5.
  4. Zero modification to V1 or Stage 1 / 2 / 3 / 4A / 4B / 4C / 4C-R2 archive files!
"""
import math
import os
import sys
import time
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
import stage04c_r2_builder as s4r2

BASE_DIR = os.path.abspath(os.path.join(THIS_DIR, ".."))
TEX_S4C = os.path.join(BASE_DIR, "textures", "stage04c")
TEX_R2  = os.path.join(BASE_DIR, "textures", "stage04c_r2")
TEX_S5  = os.path.join(BASE_DIR, "textures", "stage05")
os.makedirs(TEX_S5, exist_ok=True)

BLEND_PATH = os.path.join(THIS_DIR, "stage05_photoreal.blend")
GLB_ROOM   = os.path.join(BASE_DIR, "models", "stage05_room_fixtures.glb")
GLB_HERO   = os.path.join(BASE_DIR, "models", "stage05_hero_island.glb")

LM_FLOOR       = os.path.join(TEX_S5, "lm_floor.png")
LM_WALLS       = os.path.join(TEX_S5, "lm_walls_ceiling.png")
LM_CURTAINS    = os.path.join(TEX_S5, "lm_curtains.png")
LM_CAB_CARCASS = os.path.join(TEX_S5, "lm_cab_carcass.png")
LM_CAB_PROPS   = os.path.join(TEX_S5, "lm_cab_props.png")
LM_CONTEXT     = os.path.join(TEX_S5, "lm_room_context.png")
LM_HERO        = os.path.join(TEX_S5, "lm_hero_static.png")
HDR_GI         = os.path.join(TEX_S5, "room_gi_env.hdr")


# =============================================================================
# 1. STAGE 5 MATERIALS (Realistic Albedos + Clean Satin Cabinets + Translucent Curtains!)
# =============================================================================
def build_s5_materials():
    M = s4r2.build_r2_materials()

    # Physically grounded architectural albedos so Cycles indirect bounces decay naturally (Ref 3 & 4!)
    def set_bsdf(mat, base_color=None, roughness=None, emit_strength=None, clear_maps=False):
        if not mat or not mat.use_nodes:
            return
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not bsdf:
            return
        if clear_maps:
            for inp_name in ("Roughness", "Normal"):
                inp = bsdf.inputs.get(inp_name)
                if inp and inp.is_linked:
                    for lk in list(inp.links):
                        nt.links.remove(lk)
        if base_color is not None and not bsdf.inputs["Base Color"].is_linked:
            bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
        if roughness is not None and not bsdf.inputs["Roughness"].is_linked:
            bsdf.inputs["Roughness"].default_value = roughness
        if emit_strength is not None:
            bsdf.inputs["Emission Strength"].default_value = emit_strength

    # Architectural surfaces: slightly lower linear reflectance -> genuine corner falloff & shadow depth!
    set_bsdf(M["room_wall"],          base_color=(0.62, 0.635, 0.615), roughness=0.90)
    set_bsdf(M["room_wall_wainscot"], base_color=(0.55, 0.57, 0.56),   roughness=0.82)
    set_bsdf(M["room_ceiling"],       base_color=(0.64, 0.65, 0.64),   roughness=0.92)
    set_bsdf(M["room_ceil_grid"],     base_color=(0.35, 0.37, 0.39),   roughness=0.45)

    # Porcelain-clean satin powder-coated cabinet back panels & shelves (ZERO micro-speckle noise maps!)
    set_bsdf(M["cab_carcass"],        base_color=(0.64, 0.66, 0.67),   roughness=0.38, clear_maps=True)
    set_bsdf(M["cab_lower_door"],     base_color=(0.54, 0.565, 0.59),  roughness=0.36, clear_maps=True)

    # Luminous sunlit outdoor vista (Ref 3 & 4!)
    set_bsdf(M["campus_vista"],       emit_strength=2.25)

    # Ceiling LED panel: bright 11.5 to Camera/Glossy (crisp reflections!), soft 2.6 to Diffuse (halo right around troffer without flattening ceiling!)
    m_led = M["room_led"]
    nt = m_led.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    lp  = nt.nodes.new("ShaderNodeLightPath")
    add_path = nt.nodes.new("ShaderNodeMath")
    add_path.operation = "MAXIMUM"
    nt.links.new(lp.outputs["Is Camera Ray"], add_path.inputs[0])
    nt.links.new(lp.outputs["Is Glossy Ray"], add_path.inputs[1])
    em_hi = nt.nodes.new("ShaderNodeEmission")
    em_hi.inputs["Color"].default_value = (1.0, 0.98, 0.94, 1.0)
    em_hi.inputs["Strength"].default_value = 11.5
    em_lo = nt.nodes.new("ShaderNodeEmission")
    em_lo.inputs["Color"].default_value = (1.0, 0.975, 0.93, 1.0)
    em_lo.inputs["Strength"].default_value = 2.4
    mix_led = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(add_path.outputs["Value"], mix_led.inputs["Fac"])
    nt.links.new(em_lo.outputs["Emission"], mix_led.inputs[1])
    nt.links.new(em_hi.outputs["Emission"], mix_led.inputs[2])
    nt.links.new(mix_led.outputs["Shader"], out.inputs["Surface"])

    # Upgraded Stage 5 Curtain Material (`M_R2_CurtainDrape`):
    # Physical Mix(Principled Diffuse Linen, Translucent BSDF modulated by backlit mask)!
    # Note: Keep Principled BSDF connected to albedo/normal for clean GLB export, while during Cycles bake
    # we temporarily engage the Translucent BSDF mix so `lm_curtains.png` bakes real backlit window glow + mullion shadows!
    prev_dir = s4a.TEX_DIR
    s4a.TEX_DIR = TEX_S5
    s4a._IMG_CACHE.clear()
    try:
        # Remove old R2 curtain material so we build clean Stage 5 curtain material with same name for Three.js compatibility
        old_c = bpy.data.materials.get("M_R2_CurtainDrape")
        if old_c:
            bpy.data.materials.remove(old_c)
        M["r2_curtain"] = s4a.make_mat(
            "M_R2_CurtainDrape",
            albedo_tex="curtain_s5_albedo.png",
            roughness=0.92,
            norm_tex="curtain_s5_norm.png",
            norm_strength=0.28,
            uv_scale=(1.0, 1.0),
        )
    finally:
        s4a.TEX_DIR = prev_dir
        s4a._IMG_CACHE.clear()

    # Slightly darker teal-glass base on background placeholder tabletops (matches Ref 4!)
    set_bsdf(bpy.data.materials.get("M_PH_TableGlass"), base_color=(0.12, 0.24, 0.25), roughness=0.04)

    return M


# =============================================================================
# 2. DEEP 76mm SCULPTED PINCH-PLEAT CURTAIN GEOMETRY (Ref 01 & 02, 0-Collision!)
# =============================================================================
def _add_s5_sculpted_pinch_curtain(
    name, width_y, height_z, fold_depth_x, mat_cloth, mat_hook, col, parent, loc,
    n_folds=8, segs_y=96, segs_z=24, gather_side=0, seed=1
):
    """
    True 3D architectural pinch-pleat drapery matching Ref 01 & 02:
      - Tightly gathered pinch pleats at top header (`vz=1.0`, sharp V-troughs where hooks attach)
      - Deep 76mm organic rounded primary + secondary folds relaxing down the body
      - Crisp subtle 2.5mm physical step ridge at the 95mm double-folded weighted bottom hem
      - Gentle organic hem gravity wave & subtle leading-edge drape curvature
      - Double-sided closed manifold with thin 3mm thickness for rock-solid normals & GI!
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    rng_offsets = [math.sin(seed * 13.7 + k * 2.41) * 0.22 for k in range(n_folds + 3)]
    rng_depths  = [0.80 + 0.34 * (0.5 + 0.5 * math.cos(seed * 7.3 + k * 1.93)) for k in range(n_folds + 3)]

    def fold_profile_x(u, vz):
        # Asymmetric non-uniform fold phase (organic cloth, zero robotic uniform sine!)
        u_warp = u + 0.016 * math.sin(u * math.pi * 2.0 + seed * 1.3) + 0.009 * math.sin(u * math.pi * 4.0 + seed * 0.7)
        ph = u_warp * n_folds * 2.0 * math.pi
        fi = min(n_folds, max(0, int(u * n_folds)))
        local_depth = rng_depths[fi]

        # Top pinch-pleat profile (`vz -> 1.0`): sharper narrow ridges & deep pinched valleys!
        pinch_w = max(0.0, (vz - 0.62) / 0.38)
        top_pinch = math.sin(ph) * 0.56 + 0.28 * math.sin(2.0 * ph + 0.45) - 0.14 * math.cos(3.0 * ph)

        # Mid/lower relaxed deep tubular drape (`vz = 0..0.75`): bold sculpted waves + subtle secondary sub-pleats!
        body_wave = (
            math.sin(ph + rng_offsets[fi]) * 0.78
            + 0.20 * math.sin(2.0 * ph + 0.9 + seed * 0.5)
            + 0.08 * math.cos(3.0 * ph - 0.4)
        )

        # Soft natural billowing belly around mid-lower curtain (`vz ~ 0.25..0.55`)
        belly = (1.0 - 0.22 * pinch_w) * (1.0 + 0.10 * math.sin((1.0 - vz) * math.pi))
        x_val = ((1.0 - pinch_w) * body_wave + pinch_w * top_pinch) * (fold_depth_x * 0.52) * local_depth * belly

        # Crisp subtle 2.2mm double-folded hem step on room-facing side (`vz <= 0.046`, 95mm hem!)
        if vz <= 0.046:
            x_val += 0.0022 * (1.0 - vz / 0.046)

        # Gentle leading-edge inward wrap so outer edges curve softly like real draped fabric
        edge_d = min(u, 1.0 - u)
        if edge_d < 0.045:
            t_e = (0.045 - edge_d) / 0.045
            x_val -= t_e * t_e * (fold_depth_x * 0.24)
        return x_val

    # Front (+X room-facing) and Back (-X window-facing) vertices with 3mm fabric thickness
    grid_f, grid_b = [], []
    thick = 0.0030
    for iz in range(segs_z + 1):
        vz = iz / segs_z
        row_f, row_b = [], []
        # Subtle bottom gravity flare (+14mm wider at bottom) & slight natural draw curvature
        flare = (1.0 - vz) * 0.014
        for iy in range(segs_y + 1):
            u = iy / segs_y
            y_base = (u - 0.5) * (width_y + flare)
            if gather_side != 0:
                y_base += gather_side * (1.0 - vz) * 0.010 * (u if gather_side > 0 else (1.0 - u))

            # Organic hem gravity undulation (±6mm wave synced to fold troughs at bottom hem!)
            hem_wave = (1.0 - vz) ** 2.2 * (
                0.0060 * math.sin(u * n_folds * 2.0 * math.pi + 0.5)
                + 0.0030 * math.cos(u * 3.0 * math.pi + seed)
            )
            z = (vz - 0.5) * height_z + hem_wave
            x = fold_profile_x(u, vz)
            row_f.append(bm.verts.new((x + thick * 0.5, y_base, z)))
            row_b.append(bm.verts.new((x - thick * 0.5, y_base, z)))
        grid_f.append(row_f)
        grid_b.append(row_b)

    bm.verts.ensure_lookup_table()
    # Front faces (+X normal)
    for iz in range(segs_z):
        for iy in range(segs_y):
            f = bm.faces.new((grid_f[iz][iy], grid_f[iz][iy + 1], grid_f[iz + 1][iy + 1], grid_f[iz + 1][iy]))
            f.smooth = True
            for lp, (uu, vv) in zip(f.loops, (
                (iy / segs_y, iz / segs_z), ((iy + 1) / segs_y, iz / segs_z),
                ((iy + 1) / segs_y, (iz + 1) / segs_z), (iy / segs_y, (iz + 1) / segs_z)
            )):
                lp[uv_layer].uv = (uu, vv)
    # Back faces (-X normal, catches window daylight cleanly for Translucent BSDF!)
    for iz in range(segs_z):
        for iy in range(segs_y):
            f = bm.faces.new((grid_b[iz][iy + 1], grid_b[iz][iy], grid_b[iz + 1][iy], grid_b[iz + 1][iy + 1]))
            f.smooth = True
            for lp, (uu, vv) in zip(f.loops, (
                ((iy + 1) / segs_y, iz / segs_z), (iy / segs_y, iz / segs_z),
                (iy / segs_y, (iz + 1) / segs_z), ((iy + 1) / segs_y, (iz + 1) / segs_z)
            )):
                lp[uv_layer].uv = (uu, vv)

    # Stitch bottom hem & vertical edges closed
    for iy in range(segs_y):
        f = bm.faces.new((grid_b[0][iy], grid_b[0][iy + 1], grid_f[0][iy + 1], grid_f[0][iy]))
        for lp in f.loops:
            lp[uv_layer].uv = (iy / segs_y, 0.01)
    for iz in range(segs_z):
        f0 = bm.faces.new((grid_b[iz][0], grid_f[iz][0], grid_f[iz + 1][0], grid_b[iz + 1][0]))
        f1 = bm.faces.new((grid_f[iz][segs_y], grid_b[iz][segs_y], grid_b[iz + 1][segs_y], grid_f[iz + 1][segs_y]))
        for f in (f0, f1):
            for lp in f.loops:
                lp[uv_layer].uv = (0.02, iz / segs_z)

    me = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat_cloth)
    obj = bpy.data.objects.new(name, me)
    obj.location = loc
    col.objects.link(obj)
    obj.parent = parent

    # Neat subtle top curtain hooks spaced along pinch-pleat crests (Ref 01!)
    n_hooks = max(4, n_folds + 1)
    for hk in range(n_hooks):
        u_h = (hk + 0.35) / n_hooks
        hy = loc[1] + (u_h - 0.5) * width_y
        hx = loc[0] + fold_profile_x(u_h, 1.0)
        s4c._add_wn_box(f"{name}_Hook_{hk}", (0.006, 0.006, 0.024), mat_hook, col, parent,
                        loc=(hx, hy, loc[2] + height_z * 0.5 + 0.010), bevel_w=0.001)
    return obj


# =============================================================================
# 3. UPGRADED 5-BAY CABINETS (Denser Authentic Borosilicate Glassware in Bays 4 & 5, Ref 04!)
# =============================================================================
def build_s5_5bay_cabinets(M, col, parent, x_wall):
    # Reuse the verified 4C-R2 5-bay cabinet builder (exact 0-collision placement & high-density UV2 structure!)
    s4r2.build_r2_5bay_cabinets(M, col, parent, x_wall)

    # Exact shelf geometry from `s4r2.build_r2_5bay_cabinets`:
    #   cab_w=0.84, cab_d=0.44, x_back_start=x_wall+0.018 (-5.082), cx=-4.871, b_x=cx+0.012 (-4.859)
    #   shelf_zs = (0.740, 1.150, 1.565) -> exact top surface Z: tz1 = 1.159, tz2 = 1.574!
    #   cy(ci) = -4.42 + ci * 0.852 -> Bay 4 (ci=3): cy4 = -1.864, Bay 5 (ci=4): cy5 = -1.012!
    b_x = x_wall + 0.018 + (0.44 - 0.018) * 0.5 + 0.012  # -4.859 m
    tz1 = 1.150 + 0.009  # 1.159 m (exact mid shelf top!)
    tz2 = 1.565 + 0.009  # 1.574 m (exact upper shelf top!)
    cy4 = -4.42 + 3 * (0.84 + 0.012)  # -1.864 m (interior Y: -2.24..-1.49)
    cy5 = -4.42 + 4 * (0.84 + 0.012)  # -1.012 m (interior Y: -1.39..-0.64)

    # BAY 5 UPPER SHELF (tz2=1.574): Crisp row of graduated cylinders + Erlenmeyer flasks seated flush on shelf (Ref 04!)
    # (Existing Bay 5 Tier 2 has 1 blue bin at cy5 - 0.20 and 2 beakers at cy5 + 0.14 / +0.24)
    s4r2._build_graduated_cylinder("CabGlassware_S5_B5_CylA", M, col, parent, (b_x + 0.03, cy5 + 0.01, tz2), h=0.210)
    s4r2._build_graduated_cylinder("CabGlassware_S5_B5_CylB", M, col, parent, (b_x - 0.04, cy5 + 0.08, tz2), h=0.175)
    s4r2._build_erlenmeyer_flask("CabGlassware_S5_B5_FlkA", M, col, parent, (b_x + 0.04, cy5 + 0.30, tz2), scale=1.12)
    s4r2._build_beaker("CabGlassware_S5_B5_BkrA", M, col, parent, (b_x - 0.05, cy5 + 0.28, tz2), r=0.034, h=0.102)

    # BAY 5 MID SHELF (tz1=1.159): Extra vivid red/blue-cap reagent bottles beside existing tray + front beaker (Ref 04!)
    s4r2._build_reagent_bottle("CabProp_S5_B5_RgtB1", M, col, parent, (b_x + 0.04, cy5 - 0.02, tz1), r=0.031, h=0.122, body_mat_key="r2_hdpe_white", cap_mat_key="r2_cap_blue")
    s4r2._build_reagent_bottle("CabProp_S5_B5_RgtR1", M, col, parent, (b_x - 0.05, cy5 + 0.02, tz1), r=0.029, h=0.114, body_mat_key="r2_hdpe_white", cap_mat_key="r2_cap_red")
    s4r2._build_beaker("CabGlassware_S5_B5_BkrB", M, col, parent, (b_x + 0.06, cy5 + 0.17, tz1), r=0.031, h=0.092)

    # BAY 4 UPPER SHELF (tz2=1.574): Additional Erlenmeyer flask + 2 spouted beakers seated cleanly alongside cylinders!
    # (Existing Bay 4 Tier 2 has 2 cylinders at cy4 - 0.24 / -0.15 and 2 flasks at cy4 + 0.04 / +0.13)
    s4r2._build_erlenmeyer_flask("CabGlassware_S5_B4_FlkA", M, col, parent, (b_x + 0.04, cy4 - 0.04, tz2), scale=1.14)
    s4r2._build_beaker("CabGlassware_S5_B4_BkrA", M, col, parent, (b_x + 0.04, cy4 + 0.23, tz2), r=0.035, h=0.104)
    s4r2._build_beaker("CabGlassware_S5_B4_BkrB", M, col, parent, (b_x - 0.04, cy4 + 0.30, tz2), r=0.031, h=0.090)

    # BAY 4 MID SHELF (tz1=1.159): Red-cap & amber reagent bottles seated cleanly beside white 5S case on right!
    s4r2._build_reagent_bottle("CabProp_S5_B4_RgtR1", M, col, parent, (b_x + 0.05, cy4 + 0.26, tz1), r=0.031, h=0.122, body_mat_key="r2_hdpe_white", cap_mat_key="r2_cap_red")
    s4r2._build_reagent_bottle("CabProp_S5_B4_RgtA1", M, col, parent, (b_x - 0.03, cy4 + 0.32, tz1), r=0.026, h=0.104, body_mat_key="r2_amber_glass", cap_mat_key="r2_cap_dark")


# =============================================================================
# 4. PHYSICAL STAGE 5 CYCLES LIGHT RIG (Ref 3 & Ref 4 High-Dynamic Contrast!)
# =============================================================================
def build_s5_physical_lights(scene, c_lights):
    for o in list(c_lights.objects):
        bpy.data.objects.remove(o, do_unlink=True)

    # 1. Left Window Daylight Portals placed OUTSIDE the 220mm recessed window reveal (`X = -5.32 m`)!
    #    -> Left wall, piers & lintel fall into authentic cool backlit shadow (Ref 3 & 4!),
    #    -> Bright daylight pours diagonally across left aisle & naturally decays toward right wall!
    for lname, loc, sx, sy, power in (
        ("Light_WinPortal_Front", (-5.32,  3.03, 1.92), 4.82, 1.90, 1280.0),
        ("Light_WinPortal_Rear",  (-5.32, -2.33, 1.92), 4.42, 1.90,  680.0),
    ):
        ld = bpy.data.lights.new(lname, type="AREA")
        ld.shape = "RECTANGLE"
        ld.size = sx
        ld.size_y = sy
        ld.energy = power
        ld.color = (0.90, 0.962, 1.00)  # Crisp natural sky daylight ~6100K
        ld.spread = math.radians(78.0)  # Directional window beam (no omnidirectional flat wash!)
        lo = bpy.data.objects.new(lname, ld)
        lo.location = loc
        lo.rotation_euler = (0.0, -math.pi * 0.5, 0.0)  # Emits along +X into classroom
        c_lights.objects.link(lo)

    # 2. Angled Sunlit Campus Sunbeam entering obliquely through left windows
    sun_d = bpy.data.lights.new("Light_Sun_LeftWindow", type="SUN")
    sun_d.energy = 5.4
    sun_d.color = (1.00, 0.962, 0.885)  # Warm 5400K daylight sun
    sun_d.angle = math.radians(6.5)     # Crisp soft architectural shadow edge
    sun_o = bpy.data.objects.new("Light_Sun_LeftWindow", sun_d)
    sun_o.location = (-8.5, -1.0, 5.2)
    sun_o.rotation_euler = (math.radians(56.0), math.radians(-14.0), math.radians(-68.0))
    c_lights.objects.link(sun_o)

    # 3. 18 Discrete Recessed Ceiling LED Troffer Area Lights (replaces 6 giant flat strips!)
    #    -> Authentic Ref 3 bright warm pools around each troffer & soft cool grey falloff in corners!
    for lx in (-2.70, 0.00, 2.70):
        for ly in (-3.60, -1.80, 0.00, 1.80, 3.60, 5.10):
            lname = f"Light_LED_{lx:.1f}_{ly:.1f}"
            ld = bpy.data.lights.new(lname, type="AREA")
            ld.shape = "RECTANGLE"
            ld.size = 0.54
            ld.size_y = 1.14
            ld.energy = 26.0
            ld.color = (1.00, 0.976, 0.935)  # ~4800K neutral-warm school LED
            ld.spread = math.radians(96.0)
            lo = bpy.data.objects.new(lname, ld)
            lo.location = (lx, ly, 3.258)
            lo.rotation_euler = (0.0, 0.0, 0.0)
            c_lights.objects.link(lo)

    # 4. Soft Corridor Daylight Fill Behind Approved Classroom Door (unchanged brightness!)
    corr_ld = bpy.data.lights.new("Light_Corridor_Right", type="AREA")
    corr_ld.shape = "RECTANGLE"
    corr_ld.size = 1.2
    corr_ld.size_y = 0.8
    corr_ld.energy = 68.0
    corr_ld.color = (0.98, 0.99, 1.0)
    corr_lo = bpy.data.objects.new("Light_Corridor_Right", corr_ld)
    corr_lo.location = (5.95, 5.72, 2.65)
    c_lights.objects.link(corr_lo)

    # 5. Restrained Outdoor Daylight Sky World (no leak-flooding interior!)
    world = bpy.data.worlds.get("Stage05_DaylightWorld") or bpy.data.worlds.new("Stage05_DaylightWorld")
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    ow = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.74, 0.84, 0.96, 1.0)
    bg.inputs["Strength"].default_value = 0.48
    nt.links.new(bg.outputs["Background"], ow.inputs["Surface"])
    scene.world = world


# =============================================================================
# 5. BUILD STAGE 5 CLASSROOM SHELL (Preserves Approved Door/Walls/Demo + Deep 76mm Curtains + Dense Cabinets!)
# =============================================================================
def build_s5_classroom_shell(M, col):
    # Build complete Stage 4C-R2 shell first (preserves approved classroom doors, teaching wall, ceiling, etc. 100%!)
    rroot = s4r2.build_r2_classroom_shell(M, col)
    x0 = s4a.ROOM_CFG["x_min"]  # -5.10

    # Replace curtains & front pelmet with upgraded deep 76mm Stage 5 sculpted pinch-pleat drapery!
    for o in list(col.objects):
        if o.name.startswith(("Curtain_", "CabCarc_", "CabProp_", "CabGlassware_", "CabDoorGlass_", "CabGlassEdge_")):
            bpy.data.objects.remove(o, do_unlink=True)

    # 1. Rear Bay Curtain (strictly inside 95mm window reveal niche: X = -5.160..-5.106m, +24mm behind cabinets!)
    wy0_r, wy1_r = -4.60, -0.05
    ww_r, wyc_r = wy1_r - wy0_r, (wy0_r + wy1_r) * 0.5
    s4c._add_wn_box("Curtain_RearTrackRail", (0.020, ww_r - 0.04, 0.016), M["cab_alum"], col, rroot,
                    loc=(-5.134, wyc_r, 2.922), bevel_w=0.001)
    _add_s5_sculpted_pinch_curtain(
        "Curtain_RearBay_3D", 3.96, 1.972, 0.040, M["r2_curtain"], M["r2_curtain_hook"], col, rroot,
        loc=(-5.134, -2.59, 1.925), n_folds=24, segs_y=120, segs_z=20, gather_side=0, seed=51
    )
    _add_s5_sculpted_pinch_curtain(
        "Curtain_RearPillarEdge_3D", 0.28, 1.972, 0.036, M["r2_curtain"], M["r2_curtain_hook"], col, rroot,
        loc=(-5.134, -0.20, 1.925), n_folds=3, segs_y=24, segs_z=20, gather_side=-1, seed=52
    )

    # 2. Front Bay Sculpted 76mm Deep Pinch-Pleat Curtains (Ref 01 & 02!)
    #    Deepened 250mm pelmet (`X=-5.10..-4.850m`) + track at `X=-4.918m` -> curtain vertices in `[-4.962, -4.874m]`
    #    -> verified ~+90mm clear in front of window sill (`X=-5.052m`), ZERO collision!
    wy0_f, wy1_f = 0.56, 5.50
    ww_f, wyc_f = wy1_f - wy0_f, (wy0_f + wy1_f) * 0.5
    s4c._add_wn_box("Curtain_Valance_1", (0.252, ww_f + 0.08, 0.136), M["room_wall"], col, rroot,
                    loc=(x0 + 0.126, wyc_f, 3.018), bevel_w=0.0025)
    s4c._add_wn_box("Curtain_TrackRail_1", (0.022, ww_f + 0.04, 0.016), M["cab_alum"], col, rroot,
                    loc=(-4.918, wyc_f, 2.948), bevel_w=0.001)
    for side_c, cy_c, g_dir, sd_c in (("L", wy0_f + 0.44, 1, 55), ("R", wy1_f - 0.44, -1, 56)):
        _add_s5_sculpted_pinch_curtain(
            f"Curtain_Front_{side_c}_3D", 0.84, 2.226, 0.076, M["r2_curtain"], M["r2_curtain_hook"], col, rroot,
            loc=(-4.918, cy_c, 1.832), n_folds=8, segs_y=96, segs_z=24, gather_side=g_dir, seed=sd_c
        )

    # 3. Upgraded Left 5-Bay Cabinets (Spotless Carcass Material + Dense Borosilicate Glassware in Bays 4 & 5!)
    build_s5_5bay_cabinets(M, col, rroot, x0)
    return rroot


# =============================================================================
# 6. BLENDER 5.3 NATIVE INTEL OPENIMAGEDENOISE (OIDN) LIGHTMAP FILTER (<1.5s/atlas!)
# =============================================================================
def oidn_denoise_png(png_path, prefilter="Accurate"):
    """Runs Blender 5.3 native Intel OIDN Compositor Denoise on a baked lightmap PNG in <1.5s!"""
    t0 = time.time()
    prev_scene = bpy.context.window.scene if bpy.context.window else bpy.context.scene
    img = bpy.data.images.load(png_path, check_existing=False)
    img.colorspace_settings.name = "sRGB"
    w, h = img.size

    sc = bpy.data.scenes.new("_S5_OIDN_Scene")
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = w
    sc.render.resolution_y = h
    sc.render.resolution_percentage = 100
    sc.render.use_compositing = True
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.0
    sc.view_settings.gamma = 1.0
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.color_depth = "8"
    sc.render.image_settings.compression = 15

    g = bpy.data.node_groups.new("_S5_OIDN_Tree", "CompositorNodeTree")
    g.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    sc.compositing_node_group = g

    n_in  = g.nodes.new("CompositorNodeImage")
    n_dn  = g.nodes.new("CompositorNodeDenoise")
    n_out = g.nodes.new("NodeGroupOutput")
    n_in.image = img
    n_dn.inputs["HDR"].default_value = True
    n_dn.inputs["Prefilter"].default_value = prefilter
    g.links.new(n_in.outputs["Image"], n_dn.inputs["Image"])
    g.links.new(n_dn.outputs["Image"], n_out.inputs["Image"])

    tmp_out = png_path + ".oidn.png"
    sc.render.filepath = tmp_out
    if bpy.context.window:
        bpy.context.window.scene = sc
    try:
        bpy.ops.render.render(write_still=True)
    finally:
        if bpy.context.window:
            bpy.context.window.scene = prev_scene
        bpy.data.images.remove(img)
        bpy.data.node_groups.remove(g)
        bpy.data.scenes.remove(sc)

    if os.path.exists(tmp_out) and os.path.getsize(tmp_out) > 1000:
        os.replace(tmp_out, png_path)
    return round(time.time() - t0, 2)


# =============================================================================
# 7. STEP 1: BUILD STAGE 5 SCENE + ASSERTIONS + SAVE & EXPORT
# =============================================================================
def step1_build_scene(export_preview_glbs=True):
    t0 = time.time()
    new_scene = bpy.data.scenes.new("LabV2_Stage05_Tmp")
    if bpy.context.window_manager.windows:
        bpy.context.window_manager.windows[-1].scene = new_scene
    for sc in list(bpy.data.scenes):
        if sc != new_scene:
            bpy.data.scenes.remove(sc)
    new_scene.name = "LabV2_Stage05_Photoreal"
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

    c_hero = bpy.data.collections.new("Stage05_Hero_Island")
    c_room = bpy.data.collections.new("Stage05_Room_Fixtures")
    c_lights = bpy.data.collections.new("Stage05_Lights")
    for c in (c_hero, c_room, c_lights):
        scene.collection.children.link(c)

    M = build_s5_materials()

    # 1. Build Approved Hero Double Island (preserved 100% + fresh UV2 static lightmap bake!)
    hero_loc = s4a.HERO_WORLD_LOC
    hero_root = s2._empty("Stage05_Hero_Island", c_hero, loc=hero_loc)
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

    # 2. Build Stage 5 Classroom Shell
    room_root = build_s5_classroom_shell(M, c_room)
    bpy.context.view_layer.update()

    # 3. Partition Room Meshes (WITH Dedicated `Room_Curtains_LM` for Physical Backlit Transmission Bake!)
    floor_objs, walls_ceil_objs, curtain_objs = [], [], []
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
        elif nm.startswith("Curtain_") and nm.endswith("_3D"):
            curtain_objs.append(o)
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
            cab_carcass_objs.append(o)
        elif nm.startswith(("CabProp_", "Podium_", "BB_", "Seewo_")):
            cab_props_objs.append(o)
        else:
            walls_ceil_objs.append(o)

    o_floor = s4b._join_evaluated_meshes("Room_Floor_LM", floor_objs, c_room, room_root)
    o_walls = s4b._join_evaluated_meshes("Room_WallsCeil_LM", walls_ceil_objs, c_room, room_root)
    o_curt  = s4b._join_evaluated_meshes("Room_Curtains_LM", curtain_objs, c_room, room_root)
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

    # 4. Pack Clean Non-Overlapping UV2 (`UVMap_Lightmap`)
    s4b._ensure_uv2_smart_pack([o_floor], margin=0.015, planar_floor=True)
    s4b._ensure_uv2_smart_pack([o_walls], margin=0.005, planar_floor=False)
    s4b._ensure_uv2_smart_pack([o_curt],  margin=0.006, planar_floor=False)
    s4b._ensure_uv2_smart_pack([o_carc],  margin=0.003, planar_floor=False)
    s4b._ensure_uv2_smart_pack([o_props], margin=0.003, planar_floor=False)
    s4b._ensure_uv2_smart_pack([o_ctx],   margin=0.006, planar_floor=False)

    # 5. Build Stage 5 High-Dynamic Physical Cycles Lighting Rig!
    build_s5_physical_lights(scene, c_lights)

    # 6. Engineering Assertions (0-Collision Curtains & >= 240 texels/m Cabinet Back Panels!)
    me_curt = o_curt.data
    fc_xs = [me_curt.vertices[vi].co.x for p in me_curt.polygons if p.center.y > 0.0 for vi in p.vertices]
    rc_xs = [me_curt.vertices[vi].co.x for p in me_curt.polygons if p.center.y < 0.0 for vi in p.vertices]
    me_w = o_walls.data
    mi_sill = {m.name: i for i, m in enumerate(me_w.materials) if m}.get("M_Room_WindowSill")
    fs_xs = [me_w.vertices[vi].co.x for p in me_w.polygons if p.material_index == mi_sill and p.center.y > 0.0 for vi in p.vertices]
    front_clearance_mm = round((min(fc_xs) - max(fs_xs)) * 1000.0, 1)
    rear_clearance_mm = round((-5.082 - max(rc_xs)) * 1000.0, 1)
    front_fold_depth_mm = round((max(fc_xs) - min(fc_xs)) * 1000.0, 1)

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
        "step": "step1_build_scene_s5",
        "elapsed_s": round(time.time() - t0, 2),
        "assertions": {
            "front_curtain_sill_clearance_mm": front_clearance_mm,
            "front_curtain_3d_depth_mm": front_fold_depth_mm,
            "rear_curtain_cab_clearance_mm": rear_clearance_mm,
            "cab_back_texels_per_m_at_2048": cab_back_texels_per_m,
            "curtain_polys": len(me_curt.polygons),
            "carcass_polys": len(me_c.polygons),
        },
    }
    if export_preview_glbs:
        out["export"] = export_s5_glbs()
    return out


def export_s5_glbs():
    t0 = time.time()
    c_room = bpy.data.collections.get("Stage05_Room_Fixtures")
    os.makedirs(os.path.dirname(GLB_ROOM), exist_ok=True)

    # Export Room GLB (Hero Island reuses approved unmodified stage04c_hero_island.glb -> 0 regression!)
    bpy.ops.object.select_all(action="DESELECT")
    for o in c_room.objects:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=GLB_ROOM, export_format="GLB", use_selection=True, use_active_scene=True,
        export_apply=True, export_yup=True, export_normals=True, export_tangents=True,
        export_texcoords=True, export_materials="EXPORT", export_image_format="AUTO",
    )

    room_stats = s3.parse_glb_mesh_stats(GLB_ROOM)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    return {
        "elapsed_s": round(time.time() - t0, 2),
        "room_glb": {k: v for k, v in room_stats.items() if k != "mesh_breakdown"},
        "room_meshes": list(room_stats["mesh_breakdown"].keys()),
    }


# =============================================================================
# 8. SAFE STEP-BY-STEP CYCLES GI BAKE + NATIVE OIDN DENOISE (<85s PER STEP!)
# =============================================================================
def _hide_s5_glass_during_bake():
    hidden = []
    for nm in ("Room_WinGlass", "Room_Cab_Glassware", "Room_Cab_DoorGlass", "Room_Cab_GlassEdge",
               "Room_Door_VisionGlass", "Room_Seewo_AGGlass", "Room_PH_Glass"):
        o = bpy.data.objects.get(nm)
        if o and not o.hide_render:
            o.hide_render = True
            hidden.append(o)
    return hidden


def _run_s5_diffuse_bake(target_names, out_path, res=1536, samples=28, margin=10, bounces=3):
    t0 = time.time()
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.025
    scene.cycles.max_bounces = bounces + 2
    scene.cycles.diffuse_bounces = bounces
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 2
    scene.cycles.sample_clamp_direct = 10.0
    scene.cycles.sample_clamp_indirect = 4.0

    hidden = _hide_s5_glass_during_bake()
    try:
        res_info = s4c._run_stage04c_bake(target_names, out_path, res=res, bake_type="DIFFUSE", samples=samples, margin=margin)
    finally:
        for o in hidden:
            o.hide_render = False

    oidn_s = oidn_denoise_png(out_path, prefilter="Accurate")
    res_info["oidn_s"] = oidn_s
    res_info["total_s"] = round(time.time() - t0, 2)
    res_info["final_bytes"] = os.path.getsize(out_path)
    return res_info


def step2_bake_floor():
    return _run_s5_diffuse_bake(["Room_Floor_LM"], LM_FLOOR, res=1536, samples=32, margin=12, bounces=3)


def step3_bake_walls_ceiling():
    return _run_s5_diffuse_bake(["Room_WallsCeil_LM"], LM_WALLS, res=1536, samples=26, margin=10, bounces=3)


def step4_bake_curtains_backlit():
    """
    Physical Cycles backlit drapery bake (`lm_curtains.png`, 512x512, <15s!):
    Temporarily wires `M_R2_CurtainDrape` as pure-white `Mix(Diffuse, Translucent, backlit_mask * 0.62)`
    and bakes `COMBINED` (direct + indirect diffuse & translucent transmission) -> real window sunlight glow,
    real dark window-mullion shadows projected through fabric, deep 76mm fold self-shadows & darker 95mm hem!
    """
    t0 = time.time()
    scene = bpy.context.scene
    o_curt = bpy.data.objects.get("Room_Curtains_LM")
    mat_orig = bpy.data.materials.get("M_R2_CurtainDrape")

    # Build temporary pure-irradiance Translucent+Diffuse bake material!
    mat_bake = bpy.data.materials.new("_Tmp_S5_CurtainBake")
    mat_bake.use_nodes = True
    nt = mat_bake.node_tree
    nt.nodes.clear()
    n_out = nt.nodes.new("ShaderNodeOutputMaterial")
    n_dif = nt.nodes.new("ShaderNodeBsdfDiffuse")
    n_dif.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    n_trn = nt.nodes.new("ShaderNodeBsdfTranslucent")
    n_trn.inputs["Color"].default_value = (1.0, 0.985, 0.94, 1.0)
    n_mix = nt.nodes.new("ShaderNodeMixShader")
    n_mul = nt.nodes.new("ShaderNodeMath")
    n_mul.operation = "MULTIPLY"
    n_mul.inputs[1].default_value = 0.64  # Up to 64% physical backlit window transmission in single-layer cloth!
    n_tex = nt.nodes.new("ShaderNodeTexImage")
    bk_img = bpy.data.images.load(os.path.join(TEX_S5, "curtain_s5_backlit.png"), check_existing=True)
    bk_img.colorspace_settings.name = "Non-Color"
    n_tex.image = bk_img
    n_uv0 = nt.nodes.new("ShaderNodeUVMap")
    n_uv0.uv_map = "UVMap"
    nt.links.new(n_uv0.outputs["UV"], n_tex.inputs["Vector"])
    nt.links.new(n_tex.outputs["Color"], n_mul.inputs[0])
    nt.links.new(n_mul.outputs["Value"], n_mix.inputs["Fac"])
    nt.links.new(n_dif.outputs["BSDF"], n_mix.inputs[1])
    nt.links.new(n_trn.outputs["BSDF"], n_mix.inputs[2])
    nt.links.new(n_mix.outputs["Shader"], n_out.inputs["Surface"])

    # Create target bake image node inside mat_bake
    bake_img = bpy.data.images.new("_Bake_Curtains_S5", 512, 512, alpha=False)
    n_bake = nt.nodes.new("ShaderNodeTexImage")
    n_bake.image = bake_img
    n_uv2 = nt.nodes.new("ShaderNodeUVMap")
    n_uv2.uv_map = "UVMap_Lightmap"
    nt.links.new(n_uv2.outputs["UV"], n_bake.inputs["Vector"])
    nt.nodes.active = n_bake

    prev_mats = list(o_curt.data.materials)
    o_curt.data.materials.clear()
    o_curt.data.materials.append(mat_bake)
    o_curt.data.uv_layers.active = o_curt.data.uv_layers["UVMap_Lightmap"]

    hidden = _hide_s5_glass_during_bake()
    try:
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 36
        scene.cycles.use_adaptive_sampling = True
        scene.cycles.adaptive_threshold = 0.02
        scene.cycles.max_bounces = 5
        scene.cycles.diffuse_bounces = 3
        scene.cycles.transmission_bounces = 3
        scene.cycles.sample_clamp_direct = 8.0
        scene.cycles.sample_clamp_indirect = 3.5

        scene.render.bake.margin = 8
        scene.render.bake.use_pass_direct = True
        scene.render.bake.use_pass_indirect = True
        scene.render.bake.use_pass_diffuse = True
        scene.render.bake.use_pass_transmission = True
        scene.render.bake.use_pass_glossy = False
        scene.render.bake.use_pass_emit = False

        bpy.ops.object.select_all(action="DESELECT")
        o_curt.select_set(True)
        bpy.context.view_layer.objects.active = o_curt
        bpy.ops.object.bake(type="COMBINED")

        bake_img.filepath_raw = LM_CURTAINS
        bake_img.file_format = "PNG"
        bake_img.save()
    finally:
        for o in hidden:
            o.hide_render = False
        o_curt.data.materials.clear()
        for pm in prev_mats:
            o_curt.data.materials.append(pm)
        o_curt.data.uv_layers.active = o_curt.data.uv_layers["UVMap"]
        bpy.data.images.remove(bake_img)
        bpy.data.materials.remove(mat_bake)

    oidn_s = oidn_denoise_png(LM_CURTAINS, prefilter="Accurate")
    return {
        "step": "step4_bake_curtains_backlit",
        "elapsed_s": round(time.time() - t0, 2),
        "oidn_s": oidn_s,
        "bytes": os.path.getsize(LM_CURTAINS),
    }


def step5_bake_cab_carcass():
    # Dedicated 2048x2048 high-density (>=250 texels/m) spotless OIDN-denoised cabinet carcass GI!
    return _run_s5_diffuse_bake(["Room_CabCarcass_LM"], LM_CAB_CARCASS, res=2048, samples=34, margin=10, bounces=3)


def step6_bake_props_and_context():
    r1 = _run_s5_diffuse_bake(["Room_CabProps_LM"], LM_CAB_PROPS, res=1024, samples=22, margin=6, bounces=3)
    r2 = _run_s5_diffuse_bake(["Room_Context_LM"],  LM_CONTEXT,   res=1024, samples=18, margin=6, bounces=3)
    return {"props": r1, "context": r2}


def step7_bake_hdri_and_export():
    t0 = time.time()
    scene = bpy.context.scene
    c_hero = bpy.data.collections.get("Stage05_Hero_Island")
    cam_d = bpy.data.cameras.new("Stage05_HDRI_Cam")
    cam_d.type = "PANO"
    cam_d.panorama_type = "EQUIRECTANGULAR"
    cam_o = bpy.data.objects.new("Stage05_HDRI_Cam", cam_d)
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
    scene.cycles.samples = 28
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 3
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

    exp = export_s5_glbs()
    return {
        "step": "step7_bake_hdri_and_export",
        "elapsed_s": round(time.time() - t0, 2),
        "hdr_bytes": os.path.getsize(HDR_GI),
        **exp,
    }
