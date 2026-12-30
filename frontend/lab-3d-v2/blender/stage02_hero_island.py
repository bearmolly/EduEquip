"""
EduEquip Lab 3D V2 — Stage 2:
Industrial Product-Grade High-Precision Modeling of One Complete Double-Linked Lab Island
(2 Student Tables + 1 Shared Independent Dark Sink Pillar & Continuous-Curve Triple Gooseneck Faucet
 + 4 Curved 5-Star Chrome Lab Stools + 1 Trapezoidal Overhead Vent Module & 4 FUMEX-Grade Articulated
 Extraction Arms with Real-Thickness Hemispherical Dome Hoods + 2 Complete Desktop Apparatus Sets).

STRICT STAGE 2 SCOPE:
  - Builds ONLY 1 hero double-linked island in isolated scene `LabV2_Stage02_HeroIsland`.
  - NEVER touches V1 files or Stage 1 archived files (`stage01_blockout.py` / `.blend`).
  - Uses clean named auxiliary material slots + valid UV0 (NO Stage 3 full PBR maps or Cycles baking).
  - Preserves key non-destructive modifiers (Bevel / Solidify / WeightedNormal) in `stage02_hero_island.blend`,
    and exports cleanly applied, normal-verified GLB to `frontend/lab-3d-v2/models/stage02_hero_island.glb`.
"""
import os
import math
import json
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BLEND_PATH = os.path.join(BASE_DIR, "blender", "stage02_hero_island.blend")
GLB_PATH = os.path.join(BASE_DIR, "models", "stage02_hero_island.glb")

# =============================================================================
# 1. PARAMETRIC CONFIGURATION (Explicitly Split: Photo-Confirmed vs Tentative)
# =============================================================================
CONFIRMED_FROM_PHOTO = {
    "tile_grid":        0.600,  # 600 x 600 mm ceramic floor & ceiling grid
    "table_w":          1.240,  # Single 2-seat student workbench width
    "table_d":          0.620,  # Student workbench depth
    "table_h":          0.780,  # Tabletop finished height
    "glass_thick":      0.012,  # 12 mm tempered blue-green chemical-resistant glass top
    "sink_w":           0.480,  # Independent narrow dark sink cabinet width
    "sink_d":           0.640,  # Independent sink cabinet depth
    "sink_h":           0.800,  # Sink rim height (+20 mm proud of glass tabletop)
    "double_island_w":  2.960,  # 1.24 + 0.48 + 1.24 = 2.960 m
    "stool_seat_h":     0.470,  # Stool top seat height
    "stool_seat_r":     0.158,  # Ergonomic seat cushion radius (Ø 316 mm)
    "stool_base_r":     0.220,  # 5-star curved chrome base foot radius (Ø 440 mm)
    "vent_box_w":       1.880,  # Overhead trapezoidal chamfered ventilation housing width
    "vent_box_d":       0.420,  # Overhead ventilation housing depth
    "vent_box_h":       0.240,  # Overhead ventilation housing height
    "arm_tube_r":       0.028,  # Ø 56 mm anodized aluminum extraction arm tube radius
    "arm_hood_r":       0.168,  # Ø 336 mm hemispherical polycarbonate dome hood outer radius
    "arm_hood_flange":  0.018,  # 18 mm flat horizontal flared rim flange
    "arm_hood_wall":    0.0028, # 2.8 mm real Solidify wall thickness
}

TENTATIVE_PARAMS = {
    # Carried forward from Stage 1 + 0.06m horizontal closure resolution for Stage 6 full room:
    # Stage 1 had 0.06m cabinet rear wall gap: 0.06(gap)+0.44(cab)+0.89(L)+2.96+1.50+2.96+1.39(R) = 10.200m.
    # Stage 6 clean flush-wall standard (0.000m error): 0.44(cab)+0.92(L)+2.96+1.50+2.96+1.42(R) = 10.200m!
    "room_w_stage6":        10.200,
    "room_d_stage6":        12.000,
    "room_h":                3.280,
    "central_aisle_w":       1.500,
    "cabinet_d":             0.440,
    "left_aisle_flush_w":    0.920,
    "right_aisle_flush_w":   1.420,
    "row_pitch_y":           1.520,
    "stool_pullout_ref":     0.400,
    "human_height_ref":      1.700,
    "vent_box_z_bot":        2.560,
    "vent_duct_w":           0.220,  # Twin rectangular ceiling vertical ducts (per Ref 4 & spec)
    "vent_duct_d":           0.220,
    "vent_duct_span_x":      0.960,  # Center-to-center spacing of twin vertical ducts
}


# =============================================================================
# 2. CLEAN AUXILIARY MATERIALS (Named Slots Ready for Stage 3 PBR Upgrade)
# =============================================================================
def _make_mat(name, rgba, roughness=0.45, metallic=0.0, coat=0.0, transmission=0.0, ior=1.48, alpha=1.0, emit=0.0):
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
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = ior
    if coat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.06
    if transmission > 0.0 and "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    if alpha < 0.999 and "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha
    if emit > 0.0 and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = rgba
        bsdf.inputs["Emission Strength"].default_value = emit
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    mat.surface_render_method = "BLENDED" if (alpha < 0.99 or transmission > 0.25) else "DITHERED"
    return mat


def build_materials():
    return {
        # Student table
        "glass_top":      _make_mat("M_Glass_Top",       (0.76, 0.88, 0.88, 1.0), roughness=0.06, metallic=0.0, coat=0.9, alpha=0.88),
        "glass_edge":     _make_mat("M_Glass_Edge",      (0.32, 0.56, 0.54, 1.0), roughness=0.14, metallic=0.0, coat=0.6),
        "table_core":     _make_mat("M_Table_Core",      (0.68, 0.72, 0.74, 1.0), roughness=0.65),
        "rubber_trim":    _make_mat("M_Rubber_Trim",     (0.14, 0.15, 0.17, 1.0), roughness=0.72),
        "steel_frame":    _make_mat("M_Steel_Profile",   (0.64, 0.67, 0.70, 1.0), roughness=0.34, metallic=0.35),
        "cubby_lav":      _make_mat("M_Cubby_Lavender",  (0.62, 0.60, 0.74, 1.0), roughness=0.52),
        "hardware_metal": _make_mat("M_Hardware_Metal",  (0.74, 0.76, 0.79, 1.0), roughness=0.28, metallic=0.88),
        # Lab stools
        "chrome":         _make_mat("M_Chrome_Mirror",   (0.92, 0.94, 0.96, 1.0), roughness=0.09, metallic=0.96),
        "stool_seat":     _make_mat("M_Stool_Seat",      (0.60, 0.58, 0.70, 1.0), roughness=0.54),
        "stool_steel":    _make_mat("M_Stool_Steel",     (0.18, 0.19, 0.21, 1.0), roughness=0.42, metallic=0.65),
        # Sink pillar & faucet
        "sink_epoxy":     _make_mat("M_Sink_Epoxy",      (0.045, 0.050, 0.056, 1.0), roughness=0.40),
        "sink_door":      _make_mat("M_Sink_Door",       (0.60, 0.62, 0.65, 1.0), roughness=0.42, metallic=0.12),
        "faucet_white":   _make_mat("M_Faucet_White",    (0.92, 0.93, 0.95, 1.0), roughness=0.18, metallic=0.10, coat=0.6),
        "faucet_knob":    _make_mat("M_Faucet_Knob",     (0.52, 0.55, 0.58, 1.0), roughness=0.42),
        "faucet_blue":    _make_mat("M_Faucet_IndexBlue",(0.12, 0.42, 0.82, 1.0), roughness=0.35),
        # Overhead vent module
        "vent_white":     _make_mat("M_Vent_White",      (0.91, 0.92, 0.93, 1.0), roughness=0.32, coat=0.25),
        "vent_charcoal":  _make_mat("M_Vent_Charcoal",   (0.10, 0.12, 0.15, 1.0), roughness=0.48),
        "vent_plate":     _make_mat("M_Vent_Plate",      (0.86, 0.87, 0.89, 1.0), roughness=0.36),
        "vent_screen":    _make_mat("M_Vent_Screen",     (0.04, 0.08, 0.07, 1.0), roughness=0.14, coat=0.5),
        "vent_led":       _make_mat("M_Vent_LED",        (0.12, 0.92, 0.42, 1.0), roughness=0.20, emit=2.6),
        "vent_red":       _make_mat("M_Vent_SwitchRed",  (0.76, 0.14, 0.14, 1.0), roughness=0.38),
        # FUMEX extraction arms & dome hood
        "arm_alum":       _make_mat("M_Arm_Aluminum",    (0.78, 0.80, 0.83, 1.0), roughness=0.26, metallic=0.84),
        "arm_white":      _make_mat("M_Arm_White",       (0.93, 0.93, 0.92, 1.0), roughness=0.28, coat=0.35),
        "arm_inlay":      _make_mat("M_Arm_InlayGrey",   (0.56, 0.59, 0.63, 1.0), roughness=0.40),
        "arm_knob":       _make_mat("M_Arm_KnobDark",    (0.075, 0.085, 0.11, 1.0), roughness=0.44),
        "arm_label":      _make_mat("M_Arm_Label",       (0.88, 0.89, 0.90, 1.0), roughness=0.38),
        "hood_clear":     _make_mat("M_Hood_Clear",      (0.93, 0.96, 0.99, 1.0), roughness=0.07, coat=0.9, alpha=0.30, ior=1.54),
        # Desktop apparatus
        "retort_blue":    _make_mat("M_Retort_Blue",     (0.14, 0.34, 0.72, 1.0), roughness=0.36, metallic=0.12, coat=0.3),
        "tripod_black":   _make_mat("M_Tripod_Black",    (0.11, 0.12, 0.13, 1.0), roughness=0.50, metallic=0.55),
        "ceramic_white":  _make_mat("M_Ceramic_White",   (0.92, 0.91, 0.88, 1.0), roughness=0.72),
        "wire_gauze":     _make_mat("M_Wire_Gauze",      (0.56, 0.58, 0.60, 1.0), roughness=0.42, metallic=0.78),
        "glass_lab":      _make_mat("M_Glass_Labware",   (0.92, 0.97, 0.98, 1.0), roughness=0.06, coat=0.85, alpha=0.32, ior=1.47),
        "liquid_cyan":    _make_mat("M_Liquid_Cyan",     (0.28, 0.72, 0.88, 1.0), roughness=0.10, alpha=0.68),
        "liquid_amber":   _make_mat("M_Liquid_Amber",    (0.88, 0.64, 0.22, 1.0), roughness=0.10, alpha=0.68),
        "wood_rack":      _make_mat("M_Wood_Rack",       (0.74, 0.58, 0.40, 1.0), roughness=0.58),
        "bottle_cap":     _make_mat("M_Bottle_Cap",      (0.14, 0.36, 0.76, 1.0), roughness=0.38),
        "wick_cotton":    _make_mat("M_Wick_Cotton",     (0.84, 0.80, 0.72, 1.0), roughness=0.92),
        # Studio backdrop (kept out of GLB!)
        "studio_floor":   _make_mat("M_Studio_Floor",    (0.82, 0.80, 0.76, 1.0), roughness=0.62),
        "studio_grid":    _make_mat("M_Studio_Grid",     (0.58, 0.56, 0.52, 1.0), roughness=0.85),
        "studio_wall":    _make_mat("M_Studio_Wall",     (0.88, 0.89, 0.90, 1.0), roughness=0.88),
        "studio_ceil":    _make_mat("M_Studio_Ceil",     (0.92, 0.92, 0.91, 1.0), roughness=0.85, emit=0.22),
        "studio_led":     _make_mat("M_Studio_LED",      (1.00, 1.00, 0.98, 1.0), roughness=0.30, emit=2.4),
    }


# =============================================================================
# 3. INDUSTRIAL GEOMETRY PRIMITIVES (Box UV0, Bevel, Weighted Normals, Lathe, Sweep)
# =============================================================================
def _link(obj, col):
    if obj.name not in col.objects:
        col.objects.link(obj)
    return obj


def _empty(name, col, parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_size = 0.08
    obj.location = loc
    obj.rotation_euler = rot
    if parent:
        obj.parent = parent
    return _link(obj, col)


def _apply_box_uv(bm, scale=1.0):
    """Generates clean, non-degenerate tri-planar box UV0 on any bmesh so Stage 3 PBR maps work cleanly."""
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * scale, co.y * scale
            elif ax >= ay:
                u, v = co.y * scale, co.z * scale
            else:
                u, v = co.x * scale, co.z * scale
            loop[uv_layer].uv = (u, v)


def _finish_mesh(bm, name, mat, col, parent=None, loc=(0, 0, 0), rot=(0, 0, 0),
                 smooth=True, bevel_w=0.0, bevel_segs=2, solidify_t=0.0, solidify_off=0.0,
                 weighted_normal=False, uv_scale=1.0):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _apply_box_uv(bm, scale=uv_scale)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if mat is not None:
        if isinstance(mat, (list, tuple)):
            for m in mat:
                me.materials.append(m)
        else:
            me.materials.append(mat)
    me.update()
    obj = bpy.data.objects.new(name, me)
    obj.location = loc
    obj.rotation_euler = rot
    if parent:
        obj.parent = parent
    _link(obj, col)

    if solidify_t > 0.0:
        sm = obj.modifiers.new("Solidify", "SOLIDIFY")
        sm.thickness = solidify_t
        sm.offset = solidify_off
        sm.use_even_offset = True
        sm.use_rim = True

    if bevel_w > 0.0:
        bv = obj.modifiers.new("Bevel", "BEVEL")
        bv.width = bevel_w
        bv.segments = bevel_segs
        bv.limit_method = "ANGLE"
        bv.angle_limit = math.radians(32.0)
        bv.harden_normals = False

    if weighted_normal:
        wn = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
        wn.keep_sharp = True

    return obj


def add_box(name, size, mat, col, parent=None, loc=(0, 0, 0), rot=(0, 0, 0),
            bevel_w=0.002, bevel_segs=2, weighted_normal=False):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    return _finish_mesh(bm, name, mat, col, parent, loc, rot,
                        smooth=(bevel_w > 0.0), bevel_w=bevel_w, bevel_segs=bevel_segs,
                        weighted_normal=weighted_normal)


def add_cyl(name, r1, r2, h, mat, col, parent=None, loc=(0, 0, 0), rot=(0, 0, 0),
            segs=24, cap=True, bevel_w=0.0, bevel_segs=2):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=cap, cap_tris=True, segments=segs, radius1=r1, radius2=r2, depth=h)
    return _finish_mesh(bm, name, mat, col, parent, loc, rot,
                        smooth=True, bevel_w=bevel_w, bevel_segs=bevel_segs)


def add_hex_bolt(name, r_head, h_head, mat, col, parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    return add_cyl(name, r_head, r_head, h_head, mat, col, parent, loc, rot, segs=6, bevel_w=r_head * 0.14, bevel_segs=1)


def add_lathe(name, profile_rz, mat, col, parent=None, loc=(0, 0, 0), rot=(0, 0, 0),
              segs=32, cap_bottom=False, cap_top=False, solidify_t=0.0, solidify_off=0.0,
              bevel_w=0.0, bevel_segs=2, spout_strength=0.0):
    """
    Spins a 2D (radius, z) profile cleanly around +Z.
    If spout_strength > 0, smoothly forms a pouring lip on the top rings at angle 0!
    """
    bm = bmesh.new()
    rings = []
    n_p = len(profile_rz)
    for pi, (r, z) in enumerate(profile_rz):
        if r <= 1e-5:
            v = bm.verts.new((0.0, 0.0, z))
            rings.append([v])
            continue
        ring = []
        # Optional beaker pouring spout on the top 20% of profile
        spout_w = 0.0
        if spout_strength > 0.0 and pi >= n_p - 4:
            spout_w = spout_strength * ((pi - (n_p - 4) + 1) / 4.0)
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            rr = r
            zz = z
            if spout_w > 0.0:
                da = min(abs(a), abs(a - 2.0 * math.pi))
                if da < 0.42:
                    t = math.cos(da / 0.42 * math.pi * 0.5) ** 2
                    rr += spout_w * t
                    zz += spout_w * 0.18 * t
            ring.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), zz)))
        rings.append(ring)

    for i in range(n_p - 1):
        rA, rB = rings[i], rings[i + 1]
        if len(rA) == 1 and len(rB) > 1:
            for s in range(segs):
                sn = (s + 1) % segs
                bm.faces.new((rA[0], rB[sn], rB[s]))
        elif len(rA) > 1 and len(rB) == 1:
            for s in range(segs):
                sn = (s + 1) % segs
                bm.faces.new((rA[s], rA[sn], rB[0]))
        elif len(rA) > 1 and len(rB) > 1:
            for s in range(segs):
                sn = (s + 1) % segs
                bm.faces.new((rA[s], rA[sn], rB[sn], rB[s]))

    if cap_bottom and len(rings[0]) > 1:
        bm.faces.new(list(reversed(rings[0])))
    if cap_top and len(rings[-1]) > 1:
        bm.faces.new(rings[-1])

    return _finish_mesh(bm, name, mat, col, parent, loc, rot,
                        smooth=True, solidify_t=solidify_t, solidify_off=solidify_off,
                        bevel_w=bevel_w, bevel_segs=bevel_segs)


def _eval_cubic_bezier(p0, p1, p2, p3, steps):
    pts = []
    for i in range(steps + 1):
        t = i / float(steps)
        mt = 1.0 - t
        p = (mt ** 3) * p0 + 3 * (mt ** 2) * t * p1 + 3 * mt * (t ** 2) * p2 + (t ** 3) * p3
        pts.append(p)
    return pts


def add_swept_tube(name, pts, radii, mat, col, parent=None, loc=(0, 0, 0), rot=(0, 0, 0),
                   ring_segs=18, cap_ends=True, closed_loop=False):
    """
    Parallel-transport swept circular tube along arbitrary 3D polyline `pts` with constant or per-point `radii`.
    Zero twist artifacts, zero kinks!
    """
    bm = bmesh.new()
    n = len(pts)
    if isinstance(radii, (int, float)):
        r_list = [float(radii)] * n
    else:
        r_list = list(radii)

    # Compute smooth tangents
    tangents = []
    for i in range(n):
        if closed_loop:
            t = (pts[(i + 1) % n] - pts[(i - 1) % n]).normalized()
        elif i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        tangents.append(t)

    # Initial frame
    t0 = tangents[0]
    ref = Vector((0, 0, 1)) if abs(t0.z) < 0.92 else Vector((1, 0, 0))
    n_vec = (ref - t0 * ref.dot(t0)).normalized()
    b_vec = t0.cross(n_vec).normalized()

    rings = []
    for i in range(n):
        if i > 0:
            t_prev, t_cur = tangents[i - 1], tangents[i]
            rot_q = t_prev.rotation_difference(t_cur)
            n_vec = (rot_q @ n_vec).normalized()
            b_vec = t_cur.cross(n_vec).normalized()
        r = r_list[i]
        p = pts[i]
        ring = []
        for s in range(ring_segs):
            a = 2.0 * math.pi * s / ring_segs
            v = p + (n_vec * math.cos(a) + b_vec * math.sin(a)) * r
            ring.append(bm.verts.new(v))
        rings.append(ring)

    seg_count = n if closed_loop else (n - 1)
    for i in range(seg_count):
        rA = rings[i]
        rB = rings[(i + 1) % n]
        for s in range(ring_segs):
            sn = (s + 1) % ring_segs
            bm.faces.new((rA[s], rA[sn], rB[sn], rB[s]))

    if cap_ends and not closed_loop:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])

    return _finish_mesh(bm, name, mat, col, parent, loc, rot, smooth=True)


def add_seg(name, p0, p1, r, mat, col, parent=None, segs=16, bevel_w=0.0):
    v0, v1 = Vector(p0), Vector(p1)
    d = v1 - v0
    length = d.length
    if length < 1e-5:
        return None
    mid = (v0 + v1) * 0.5
    q = d.normalized().to_track_quat("Z", "Y")
    return add_cyl(name, r, r, length, mat, col, parent, loc=mid, rot=q.to_euler(), segs=segs, bevel_w=bevel_w)


# =============================================================================
# 4. HERO ASSET 1: FUMEX-GRADE ARTICULATED EXTRACTION ARM + HEMISPHERICAL DOME
# =============================================================================
def _build_knurled_knob(name, r_outer, thickness, mat, col, parent, loc, rot):
    """
    Signature FUMEX charcoal clamping knob (Ref 2):
      - Perimeter vertical anti-slip knurling flutes (24 flutes)
      - Recessed circular center well with proud '+' / 'X' cross grip boss on the outer cap!
    """
    kroot = _empty(name, col, parent=parent, loc=loc, rot=rot)
    bm = bmesh.new()
    flutes = 20
    n_pts = flutes * 2
    r_in = r_outer * 0.91
    h2 = thickness * 0.5
    r_cham = r_outer * 0.88

    # Bottom cap ring -> lower body -> upper body -> chamfered lip -> recessed well
    ring_bot, ring_lo, ring_hi, ring_top = [], [], [], []
    for i in range(n_pts):
        a = 2.0 * math.pi * i / n_pts
        rr = r_outer if (i % 2 == 0) else r_in
        ring_bot.append(bm.verts.new((r_cham * math.cos(a), r_cham * math.sin(a), -h2)))
        ring_lo.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), -h2 + 0.0025)))
        ring_hi.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a),  h2 - 0.0030)))
        ring_top.append(bm.verts.new((r_cham * math.cos(a), r_cham * math.sin(a),  h2)))

    for rA, rB in ((ring_bot, ring_lo), (ring_lo, ring_hi), (ring_hi, ring_top)):
        for i in range(n_pts):
            inext = (i + 1) % n_pts
            bm.faces.new((rA[i], rA[inext], rB[inext], rB[i]))
    bm.faces.new(list(reversed(ring_bot)))
    bm.faces.new(ring_top)
    _finish_mesh(bm, f"{name}_Body", mat, col, kroot, smooth=True)

    # Recessed '+' / 'X' cross-grip emblem on the outer face (+Z)
    cross_l = r_outer * 1.12
    cross_w = r_outer * 0.22
    add_box(f"{name}_CrossA", (cross_l, cross_w, 0.0035), mat, col, kroot,
            loc=(0, 0, h2 + 0.0012), rot=(0, 0, math.radians(45)), bevel_w=0.0008, bevel_segs=1)
    add_box(f"{name}_CrossB", (cross_w, cross_l, 0.0035), mat, col, kroot,
            loc=(0, 0, h2 + 0.0012), rot=(0, 0, math.radians(45)), bevel_w=0.0008, bevel_segs=1)
    return kroot


def _build_fumex_joint(name, M, col, parent, p_joint, dir_in, dir_out, add_stop_pin=False):
    """
    Signature FUMEX streamlined molded double-yoke articulated joint (Ref 2):
      - Smooth bulbous molded white housing sleeves wrapping both incoming & outgoing tubes
      - Central rounded pivot drum with smooth stepped collar
      - Curved recessed light-grey side inlay panels along the yoke flanks
      - Charcoal knurled clamping knob with 'X' cross grip on the outer pivot face + matching rear cap
      - Optional small dark cylindrical stop-pin embedded in the grey inlay
    """
    jroot = _empty(name, col, parent=parent, loc=p_joint)

    # Pivot hinge axis perpendicular to the plane of dir_in & dir_out
    u_in = dir_in.normalized()
    u_out = dir_out.normalized()
    hinge = u_in.cross(u_out)
    if hinge.length < 1e-4:
        hinge = Vector((0, 1, 0))
    else:
        hinge.normalize()
    # Keep hinge facing outward/frontward (-Y preference so knobs are cleanly visible!)
    if hinge.y > 0.25:
        hinge = -hinge

    q_hinge = hinge.to_track_quat("Z", "Y")
    e_hinge = q_hinge.to_euler()

    # 1. Streamlined central molded white pivot housing drum (rounded bulbous flanks)
    drum_prof = [
        (0.036, -0.046),
        (0.046, -0.038),
        (0.052, -0.022),
        (0.054,  0.000),
        (0.052,  0.022),
        (0.046,  0.038),
        (0.036,  0.046),
    ]
    add_lathe(f"{name}_Drum", drum_prof, M["arm_white"], col, jroot,
              rot=e_hinge, segs=26, cap_bottom=True, cap_top=True)

    # 2. Streamlined tapered yoke sleeves hugging incoming (-u_in) and outgoing (+u_out) tubes!
    # Tuned sleeve length (0.100m) exposes crisp brushed-aluminum tube band between J2 & J3 (matches Ref 2!)
    for tag, vec, side_off in (("SleeveIn", -u_in, -0.010), ("SleeveOut", u_out, 0.010)):
        pts = [
            hinge * side_off + vec * 0.000,
            hinge * side_off + vec * 0.028,
            hinge * (side_off * 0.5) + vec * 0.060,
            vec * 0.088,
            vec * 0.100,
        ]
        radii = [0.045, 0.042, 0.036, 0.032, 0.031]
        add_swept_tube(f"{name}_{tag}", pts, radii, M["arm_white"], col, jroot, ring_segs=20)

        # Sleek flush-contoured curved light-grey decorative inlay panel hugging the outer yoke flank (Ref 2!)
        side_perp = hinge.cross(vec)
        if side_perp.length < 1e-4:
            side_perp = Vector((1, 0, 0))
        else:
            side_perp.normalize()
        bm_in = bmesh.new()
        inlay_steps = [
            (0.012, 0.0435 + max(0.0, side_off * 0.25), 0.0135),
            (0.042, 0.0405 + max(0.0, side_off * 0.15), 0.0120),
            (0.072, 0.0345,                              0.0098),
            (0.094, 0.0312,                              0.0072),
        ]
        rings_in = []
        for dist_v, h_off, half_w in inlay_steps:
            c_pt = vec * dist_v + hinge * h_off
            # 4-point flattened chamfered ribbon cross-section (flush against curved sleeve!)
            rings_in.append([
                bm_in.verts.new(c_pt - side_perp * half_w - hinge * 0.004),
                bm_in.verts.new(c_pt - side_perp * (half_w * 0.72) + hinge * 0.0025),
                bm_in.verts.new(c_pt + side_perp * (half_w * 0.72) + hinge * 0.0025),
                bm_in.verts.new(c_pt + side_perp * half_w - hinge * 0.004),
            ])
        for ri in range(len(rings_in) - 1):
            rA, rB = rings_in[ri], rings_in[ri + 1]
            for s in range(4):
                sn = (s + 1) % 4
                bm_in.faces.new((rA[s], rA[sn], rB[sn], rB[s]))
        bm_in.faces.new(list(reversed(rings_in[0])))
        bm_in.faces.new(rings_in[-1])
        _finish_mesh(bm_in, f"{name}_{tag}_Inlay", M["arm_inlay"], col, jroot, smooth=True)

        if add_stop_pin and tag == "SleeveIn":
            pin_pos = hinge * 0.038 + vec * 0.070
            add_cyl(f"{name}_StopPin", 0.0052, 0.0052, 0.012, M["arm_knob"], col, jroot,
                    loc=pin_pos, rot=e_hinge, segs=12, bevel_w=0.001, bevel_segs=1)

    # 3. Signature FUMEX charcoal knurled friction knob with 'X' cross emboss on outer pivot face!
    _build_knurled_knob(f"{name}_Knob", 0.033, 0.024, M["arm_knob"], col, jroot,
                        loc=hinge * 0.056, rot=e_hinge)

    # 4. Opposite-side sleek white pivot boss cap with central stainless bolt
    add_cyl(f"{name}_RearBoss", 0.028, 0.024, 0.020, M["arm_white"], col, jroot,
            loc=-hinge * 0.052, rot=e_hinge, segs=20, bevel_w=0.003, bevel_segs=2)
    add_hex_bolt(f"{name}_AxisBolt", 0.008, 0.006, M["hardware_metal"], col, jroot,
                 loc=-hinge * 0.063, rot=e_hinge)

    return jroot


def _build_hemispherical_dome_hood(name, M, col, parent, p_neck, hood_dir):
    """
    True hemispherical polycarbonate dome hood (Ref 2):
      - White vertically-ribbed threaded locking collar at neck
      - Smooth ellipsoidal/hemispherical dome curvature (ZERO straight cone walls!)
      - Wide horizontal flared rim flange (18 mm)
      - Non-destructive Solidify modifier (2.8 mm wall thickness) + Bevel rim!
    """
    # Align +Z along (-hood_dir) so dome opens downward along hood_dir!
    q = (-hood_dir).to_track_quat("Z", "Y")
    hroot = _empty(name, col, parent=parent, loc=p_neck, rot=q.to_euler())

    # 1. White vertically-ribbed locking collar joining tube to dome neck (Ref 2!)
    collar_prof = [
        (0.044, -0.004),
        (0.046, -0.002),
        (0.046,  0.008),
        (0.040,  0.010),
        (0.040,  0.034),
        (0.035,  0.038),
        (0.030,  0.038),
    ]
    add_lathe(f"{name}_Collar", collar_prof, M["arm_white"], col, hroot, segs=28, cap_top=True)
    # 12 crisp vertical locking ribs around collar
    for k in range(12):
        a = 2.0 * math.pi * k / 12.0
        add_box(f"{name}_Rib_{k}", (0.004, 0.005, 0.022), M["arm_white"], col, hroot,
                loc=(0.0405 * math.cos(a), 0.0405 * math.sin(a), 0.021),
                rot=(0, 0, a), bevel_w=0.0007, bevel_segs=1)

    # 2. Smooth hemispherical dome + flat flared outer flange (real 2.8mm Solidify wall thickness!)
    R_dome = CONFIRMED_FROM_PHOTO["arm_hood_r"] - CONFIRMED_FROM_PHOTO["arm_hood_flange"]  # 0.150 m
    H_dome = 0.132  # graceful dome height (Ref 2 ratio H/D ≈ 0.40)
    r_neck = 0.042
    flange_w = CONFIRMED_FROM_PHOTO["arm_hood_flange"]  # 0.018 m

    # Build smooth dome profile from bottom flared outer rim -> horizontal flange -> rounded fillet -> hemisphere -> neck!
    prof = [
        (R_dome + flange_w,        -H_dome - 0.002),
        (R_dome + flange_w * 0.50, -H_dome - 0.001),
        (R_dome + 0.005,           -H_dome + 0.001),
    ]
    dome_steps = 16
    for i in range(dome_steps + 1):
        # Smooth spherical/ellipsoidal arc from theta=0 (rim) to theta=pi/2 (crown neck)
        t = i / float(dome_steps)
        ang = t * (math.pi * 0.48)
        r = r_neck + (R_dome - r_neck) * math.cos(ang)
        z = -H_dome + H_dome * math.sin(ang)
        prof.append((r, z))
    prof.append((r_neck, 0.008))

    hood_mesh = add_lathe(
        f"{name}_DomeShell", prof, M["hood_clear"], col, hroot,
        segs=44, cap_bottom=False, cap_top=False,
        solidify_t=CONFIRMED_FROM_PHOTO["arm_hood_wall"], solidify_off=0.0,
        bevel_w=0.0009, bevel_segs=1
    )
    return hroot, hood_mesh, H_dome


def build_fumex_arm(name, M, col, parent, mount_xy, branch_dir, pose_cfg, arm_records):
    """
    Builds one complete FUMEX-grade articulated extraction arm from vent_box_z_bot down to hemispherical dome hood.
    Records exact world-space waypoints for automated < 0.5 mm continuity verification!
    """
    z_mount = TENTATIVE_PARAMS["vent_box_z_bot"]
    aroot = _empty(name, col, parent=parent, loc=(mount_xy[0], mount_xy[1], z_mount))

    j1z, j2dx, j2dy, j2z, j3dx, j3dy, j3z, tx_deg, ty_deg = pose_cfg
    r_tube = CONFIRMED_FROM_PHOTO["arm_tube_r"]

    # 1. Top square mounting flange + square transition box + 4-bolt bottom collar flange (Ref 2!)
    add_box(f"{name}_TopFlange", (0.145, 0.145, 0.006), M["arm_white"], col, aroot,
            loc=(0, 0, -0.003), bevel_w=0.002, bevel_segs=2)
    for sx in (-1, 1):
        for sy in (-1, 1):
            add_hex_bolt(f"{name}_TopBolt_{sx}_{sy}", 0.005, 0.005, M["hardware_metal"], col, aroot,
                         loc=(sx * 0.056, sy * 0.056, -0.008))
    add_box(f"{name}_MountBox", (0.098, 0.098, 0.088), M["arm_alum"], col, aroot,
            loc=(0, 0, -0.050), bevel_w=0.004, bevel_segs=2, weighted_normal=True)
    add_box(f"{name}_BotFlange", (0.118, 0.118, 0.008), M["arm_white"], col, aroot,
            loc=(0, 0, -0.098), bevel_w=0.0025, bevel_segs=2)
    for sx in (-1, 1):
        for sy in (-1, 1):
            add_hex_bolt(f"{name}_BotBolt_{sx}_{sy}", 0.0045, 0.005, M["hardware_metal"], col, aroot,
                         loc=(sx * 0.044, sy * 0.044, -0.104))
    add_cyl(f"{name}_UpperCollar", r_tube + 0.008, r_tube + 0.006, 0.022, M["arm_white"], col, aroot,
            loc=(0, 0, -0.112), segs=24, bevel_w=0.0015)

    # 2. Exact joint waypoints in arm local space
    p0 = Vector((0.0, 0.0, -0.102))
    p1 = Vector((0.0, 0.0, j1z))
    p2 = Vector((branch_dir * j2dx, j2dy, j2z))
    p3 = Vector((branch_dir * j3dx, j3dy, j3z))

    hood_dir = Vector((0.0, 0.0, -1.0))
    hood_dir.rotate(Euler((math.radians(tx_deg), math.radians(ty_deg * branch_dir), 0.0)))
    hood_dir.normalize()
    neck_len = 0.195  # Lower tube drop from J3 sleeve into ribbed dome collar
    p_neck = p3 + hood_dir * neck_len

    # 3. Anodized brushed aluminum round tubes + FUMEX spec nameplate + manual butterfly damper
    seg0 = add_seg(f"{name}_Tube0", p0, p1, r_tube, M["arm_alum"], col, aroot, segs=24)
    # Spec nameplate wrap on upper vertical tube (Ref 2!)
    add_cyl(f"{name}_SpecPlate", r_tube + 0.0012, r_tube + 0.0012, 0.068, M["arm_label"], col, aroot,
            loc=(0, 0, -0.175), segs=24)
    seg1 = add_seg(f"{name}_Tube1", p1, p2, r_tube * 0.96, M["arm_alum"], col, aroot, segs=24)
    seg2 = add_seg(f"{name}_Tube2", p2, p3, r_tube * 0.93, M["arm_alum"], col, aroot, segs=24)
    seg3 = add_seg(f"{name}_Tube3", p3, p_neck, r_tube * 0.92, M["arm_alum"], col, aroot, segs=24)

    # Butterfly damper valve knob protruding cleanly from mid-point of Tube2 (Ref 2!)
    mid2 = (p2 + p3) * 0.5
    d2 = (p3 - p2).normalized()
    side_v = d2.cross(Vector((0, 0, 1)))
    if side_v.length < 0.1:
        side_v = Vector((1, 0, 0))
    else:
        side_v.normalize()
    q_damp = side_v.to_track_quat("Z", "Y")
    damp_base = mid2 + side_v * (r_tube * 0.93)
    add_cyl(f"{name}_DamperStem", 0.008, 0.008, 0.018, M["arm_knob"], col, aroot,
            loc=damp_base + side_v * 0.006, rot=q_damp.to_euler(), segs=12)
    add_box(f"{name}_DamperWing", (0.028, 0.007, 0.014), M["arm_knob"], col, aroot,
            loc=damp_base + side_v * 0.018, rot=q_damp.to_euler(), bevel_w=0.002, bevel_segs=2)

    # 4. Three signature FUMEX streamlined double-yoke articulated joints!
    j1 = _build_fumex_joint(f"{name}_J1", M, col, aroot, p1, p1 - p0, p2 - p1, add_stop_pin=False)
    j2 = _build_fumex_joint(f"{name}_J2", M, col, aroot, p2, p2 - p1, p3 - p2, add_stop_pin=False)
    j3 = _build_fumex_joint(f"{name}_J3", M, col, aroot, p3, p3 - p2, hood_dir, add_stop_pin=True)

    # 5. Ribbed locking collar + real-thickness hemispherical polycarbonate dome hood!
    hroot, hood_mesh, dome_h = _build_hemispherical_dome_hood(f"{name}_Hood", M, col, aroot, p_neck, hood_dir)
    p_rim = p_neck + hood_dir * dome_h

    arm_records.append({
        "name": name,
        "aroot": aroot,
        "segs": [(seg0, p0, p1), (seg1, p1, p2), (seg2, p2, p3), (seg3, p3, p_neck)],
        "joints": [(j1, p1), (j2, p2), (j3, p3)],
        "hood_root": (hroot, p_neck, p_rim, hood_dir),
    })
    return aroot


# =============================================================================
# 5. HERO ASSET 2: STUDENT LAB TABLE (Double-Layer Glass + Grooved Frame + Cubby)
# =============================================================================
def build_student_table(name, M, col, parent, loc=(0, 0, 0)):
    troot = _empty(name, col, parent=parent, loc=loc)
    W = CONFIRMED_FROM_PHOTO["table_w"]
    D = CONFIRMED_FROM_PHOTO["table_d"]
    H = CONFIRMED_FROM_PHOTO["table_h"]
    gt = CONFIRMED_FROM_PHOTO["glass_thick"]  # 12 mm

    # 1. Double-layer tabletop: Lower substrate board + PROUD 12mm tempered glass slab (visible beveled green glass edge per Ref 4!)
    add_box(f"{name}_CoreBoard", (W - 0.018, D - 0.018, 0.020), M["table_core"], col, troot,
            loc=(0, 0, H - gt - 0.010), bevel_w=0.0015, bevel_segs=1)

    # Glass slab sits PROUD above the dark rubber bumper molding so its polished teal-green 12mm chamfered edge gleams!
    bm_g = bmesh.new()
    bmesh.ops.create_cube(bm_g, size=1.0)
    bmesh.ops.scale(bm_g, vec=(W - 0.010, D - 0.010, gt), verts=bm_g.verts)
    for f in bm_g.faces:
        f.material_index = 0 if abs(f.normal.z) > 0.5 else 1
    _finish_mesh(bm_g, f"{name}_GlassTop", [M["glass_top"], M["glass_edge"]], col, troot,
                 loc=(0, 0, H - gt / 2.0), smooth=True, bevel_w=0.0026, bevel_segs=2, weighted_normal=True)

    # 2. Dark grey rounded PVC/rubber bumper apron wrapping substrate below glass + 4 corner guard caps (Ref 4!)
    trim_h = 0.024
    trim_t = 0.013
    tz = H - gt - trim_h / 2.0 + 0.002
    add_box(f"{name}_TrimF", (W - 0.022, trim_t, trim_h), M["rubber_trim"], col, troot,
            loc=(0, -D / 2 + trim_t / 2, tz), bevel_w=0.0032, bevel_segs=2)
    add_box(f"{name}_TrimB", (W - 0.022, trim_t, trim_h), M["rubber_trim"], col, troot,
            loc=(0,  D / 2 - trim_t / 2, tz), bevel_w=0.0032, bevel_segs=2)
    add_box(f"{name}_TrimL", (trim_t, D - 0.022, trim_h), M["rubber_trim"], col, troot,
            loc=(-W / 2 + trim_t / 2, 0, tz), bevel_w=0.0032, bevel_segs=2)
    add_box(f"{name}_TrimR", (trim_t, D - 0.022, trim_h), M["rubber_trim"], col, troot,
            loc=( W / 2 - trim_t / 2, 0, tz), bevel_w=0.0032, bevel_segs=2)
    for sx in (-1, 1):
        for sy in (-1, 1):
            add_box(f"{name}_CornerCap_{sx}_{sy}", (0.022, 0.022, trim_h + 0.004), M["rubber_trim"], col, troot,
                    loc=(sx * (W / 2 - 0.011), sy * (D / 2 - 0.011), tz + 0.001), bevel_w=0.004, bevel_segs=2)

    # 3. Extruded heavy metal legs WITH real longitudinal architectural flutes/grooves + top/bottom caps + leveling feet!
    leg_w, leg_d = 0.056, 0.044
    foot_h = 0.036  # Leveling foot assembly from Z=0 to Z=0.036
    leg_h = H - 0.030 - foot_h
    leg_zc = foot_h + leg_h / 2.0
    lx = W / 2 - 0.052
    ly = D / 2 - 0.048

    def _grooved_leg(lname, x_pos, y_pos):
        # Extrude a real 2D profile with 2 crisp longitudinal grooves on outer X & Y faces!
        hw, hd = leg_w / 2.0, leg_d / 2.0
        gw, gd = 0.006, 0.0035
        profile = [
            (-hw, -hd), (-gw * 1.4, -hd), (-gw * 1.4, -hd + gd), (-gw * 0.4, -hd + gd), (-gw * 0.4, -hd),
            ( gw * 0.4, -hd), ( gw * 0.4, -hd + gd), ( gw * 1.4, -hd + gd), ( gw * 1.4, -hd), ( hw, -hd),
            ( hw, -gw * 0.6), ( hw - gd, -gw * 0.6), ( hw - gd,  gw * 0.6), ( hw,  gw * 0.6), ( hw,  hd),
            ( gw * 1.4,  hd), ( gw * 1.4,  hd - gd), ( gw * 0.4,  hd - gd), ( gw * 0.4,  hd),
            (-gw * 0.4,  hd), (-gw * 0.4,  hd - gd), (-gw * 1.4,  hd - gd), (-gw * 1.4,  hd), (-hw,  hd),
            (-hw,  gw * 0.6), (-hw + gd,  gw * 0.6), (-hw + gd, -gw * 0.6), (-hw, -gw * 0.6),
        ]
        bm = bmesh.new()
        n = len(profile)
        v_bot = [bm.verts.new((px, py, -leg_h / 2.0)) for px, py in profile]
        v_top = [bm.verts.new((px, py,  leg_h / 2.0)) for px, py in profile]
        for i in range(n):
            inext = (i + 1) % n
            bm.faces.new((v_bot[i], v_bot[inext], v_top[inext], v_top[i]))
        bm.faces.new(list(reversed(v_bot)))
        bm.faces.new(v_top)
        _finish_mesh(bm, lname, M["steel_frame"], col, troot, loc=(x_pos, y_pos, leg_zc),
                     smooth=True, bevel_w=0.0014, bevel_segs=1, weighted_normal=True)
        # Top & bottom dark profile end-caps
        add_box(f"{lname}_CapTop", (leg_w + 0.002, leg_d + 0.002, 0.008), M["rubber_trim"], col, troot,
                loc=(x_pos, y_pos, H - 0.032), bevel_w=0.0015, bevel_segs=1)
        add_box(f"{lname}_CapBot", (leg_w + 0.002, leg_d + 0.002, 0.009), M["rubber_trim"], col, troot,
                loc=(x_pos, y_pos, foot_h + 0.004), bevel_w=0.0015, bevel_segs=1)
        # Adjustable leveling foot: rubber pad at Z=0 + hex locknut + threaded steel stem!
        pad_prof = [(0.019, 0.0), (0.020, 0.003), (0.018, 0.012), (0.012, 0.015), (0.007, 0.015)]
        add_lathe(f"{lname}_FootPad", pad_prof, M["rubber_trim"], col, troot,
                  loc=(x_pos, y_pos, 0.0), segs=20, cap_bottom=True, cap_top=True)
        add_cyl(f"{lname}_FootStem", 0.0055, 0.0055, 0.024, M["hardware_metal"], col, troot,
                loc=(x_pos, y_pos, 0.026), segs=12)
        add_hex_bolt(f"{lname}_FootNut", 0.0095, 0.006, M["hardware_metal"], col, troot,
                     loc=(x_pos, y_pos, 0.021))

    for sx in (-1, 1):
        for sy in (-1, 1):
            _grooved_leg(f"{name}_Leg_{sx}_{sy}", sx * lx, sy * ly)
        # Side lower tie-bar + top side beam + L-corner gussets with bolts!
        add_box(f"{name}_SideTie_{sx}", (0.030, D - 0.140, 0.032), M["steel_frame"], col, troot,
                loc=(sx * lx, 0, 0.148), bevel_w=0.002, bevel_segs=2)
        add_box(f"{name}_SideTop_{sx}", (0.032, D - 0.140, 0.044), M["steel_frame"], col, troot,
                loc=(sx * lx, 0, H - 0.056), bevel_w=0.002, bevel_segs=2)

    # 4. Front/back apron beams + under-table cross-rails + corner gussets with bolt heads (full bottom inspection!)
    add_box(f"{name}_ApronF", (W - 0.156, 0.030, 0.044), M["steel_frame"], col, troot,
            loc=(0, -ly, H - 0.056), bevel_w=0.002, bevel_segs=2)
    add_box(f"{name}_ApronB", (W - 0.156, 0.030, 0.044), M["steel_frame"], col, troot,
            loc=(0,  ly, H - 0.056), bevel_w=0.002, bevel_segs=2)
    for cx in (-0.30, 0.0, 0.30):
        add_box(f"{name}_UnderRail_{cx:.2f}", (0.026, D - 0.120, 0.026), M["steel_frame"], col, troot,
                loc=(cx, 0, H - 0.044), bevel_w=0.0018, bevel_segs=1)
    # 4 corner L-gusset brackets + exposed hex bolts underneath
    for sx in (-1, 1):
        for sy in (-1, 1):
            gx, gy = sx * (lx - 0.042), sy * (ly - 0.030)
            add_box(f"{name}_Gusset_{sx}_{sy}", (0.054, 0.046, 0.006), M["hardware_metal"], col, troot,
                    loc=(gx, gy, H - 0.075), bevel_w=0.001, bevel_segs=1)
            add_hex_bolt(f"{name}_GusBoltA_{sx}_{sy}", 0.0045, 0.004, M["hardware_metal"], col, troot,
                         loc=(gx - sx * 0.012, gy, H - 0.080))
            add_hex_bolt(f"{name}_GusBoltB_{sx}_{sy}", 0.0045, 0.004, M["hardware_metal"], col, troot,
                         loc=(gx, gy - sy * 0.012, H - 0.080))

    # 5. Recessed pale lavender-grey under-table student cubby (2 bays) with anti-bump rounded lip & side slide rails
    cw, cd, ch = W - 0.220, 0.340, 0.096
    cz_bot = H - 0.174
    pt = 0.012
    # Bottom panel, back panel, 2 side walls, center divider
    add_box(f"{name}_CubbyBot", (cw, cd, pt), M["cubby_lav"], col, troot,
            loc=(0, 0.02, cz_bot + pt / 2), bevel_w=0.0015, bevel_segs=1)
    add_box(f"{name}_CubbyBack", (cw, pt, ch), M["cubby_lav"], col, troot,
            loc=(0, 0.02 + cd / 2 - pt / 2, cz_bot + ch / 2), bevel_w=0.0015, bevel_segs=1)
    for sx in (-1, 0, 1):
        add_box(f"{name}_CubbyWall_{sx}", (pt, cd, ch), M["cubby_lav"], col, troot,
                loc=(sx * (cw / 2 - pt / 2), 0.02, cz_bot + ch / 2), bevel_w=0.0015, bevel_segs=1)
    # Rounded anti-bump front lip bar
    add_cyl(f"{name}_CubbyFrontLip", 0.008, 0.008, cw, M["cubby_lav"], col, troot,
            loc=(0, 0.02 - cd / 2, cz_bot + 0.008), rot=(0, math.radians(90), 0), segs=16)
    # Metallic side suspension rails connecting cubby to apron
    for sx in (-1, 1):
        add_box(f"{name}_CubbyRail_{sx}", (0.008, cd - 0.02, 0.018), M["hardware_metal"], col, troot,
                loc=(sx * (cw / 2 + 0.004), 0.02, cz_bot + ch - 0.012), bevel_w=0.001, bevel_segs=1)

    return troot


# =============================================================================
# 6. HERO ASSET 3: CURVED 5-STAR CHROME LAB STOOL (Full Bottom Mechanism!)
# =============================================================================
def build_lab_stool(name, M, col, parent, loc=(0, 0, 0), yaw_deg=0.0):
    sroot = _empty(name, col, parent=parent, loc=loc, rot=(0, 0, math.radians(yaw_deg)))
    sh = CONFIRMED_FROM_PHOTO["stool_seat_h"]
    sr = CONFIRMED_FROM_PHOTO["stool_seat_r"]
    br = CONFIRMED_FROM_PHOTO["stool_base_r"]

    # 1. Central welded steel hub sleeve + pneumatic outer gas cylinder + polished inner piston + dust collar
    add_cyl(f"{name}_HubCollar", 0.030, 0.032, 0.072, M["chrome"], col, sroot,
            loc=(0, 0, 0.145), segs=24, bevel_w=0.002, bevel_segs=2)
    add_cyl(f"{name}_GasOuter", 0.024, 0.024, 0.165, M["stool_steel"], col, sroot,
            loc=(0, 0, 0.235), segs=24, bevel_w=0.0015)
    add_cyl(f"{name}_DustBoot", 0.026, 0.020, 0.024, M["rubber_trim"], col, sroot,
            loc=(0, 0, 0.326), segs=20, bevel_w=0.0015)
    add_cyl(f"{name}_GasPiston", 0.014, 0.014, 0.125, M["chrome"], col, sroot,
            loc=(0, 0, 0.382), segs=24)

    # 2. Five gracefully curved swept chrome legs (Bezier S/C curve — ZERO straight rods!) + chrome ferrule + rubber feet!
    r_ring = 0.150
    z_ring = 0.152
    for k in range(5):
        ang = k * (2.0 * math.pi / 5.0)
        ca, sa = math.cos(ang), math.sin(ang)
        rad_v = Vector((ca, sa, 0.0))

        # Graceful arch radiating outward from hub (r=0.026, z=0.148) curving smoothly down to foot (r=br, z=0.022)!
        p0 = rad_v * 0.026 + Vector((0, 0, 0.148))
        p1 = rad_v * 0.115 + Vector((0, 0, 0.142))
        p2 = rad_v * (br - 0.014) + Vector((0, 0, 0.088))
        p3 = rad_v * br + Vector((0, 0, 0.022))
        curve_pts = _eval_cubic_bezier(p0, p1, p2, p3, steps=14)
        add_swept_tube(f"{name}_CurvedLeg_{k}", curve_pts, 0.0092, M["chrome"], col, sroot, ring_segs=14)

        # Chrome ferrule collar + beveled black non-slip rubber foot resting accurately at Z = 0.000!
        fx, fy = br * ca, br * sa
        foot_prof = [
            (0.0145, 0.000),
            (0.0165, 0.003),
            (0.0155, 0.015),
            (0.0115, 0.020),
            (0.0098, 0.022),
        ]
        add_lathe(f"{name}_FootPad_{k}", foot_prof, M["rubber_trim"], col, sroot,
                  loc=(fx, fy, 0.0), segs=18, cap_bottom=True, cap_top=True)
        add_cyl(f"{name}_Ferrule_{k}", 0.0110, 0.0102, 0.010, M["chrome"], col, sroot,
                loc=(fx, fy, 0.024), segs=16, bevel_w=0.001)

        # Short welded radial strut connecting curved leg to circular chrome footrest ring!
        # At t≈0.48 along leg, leg is near r≈0.135, z≈0.115; connect cleanly to footrest ring at r=0.150, z=0.152
        p_leg_join = _eval_cubic_bezier(p0, p1, p2, p3, steps=10)[5]
        p_ring_join = rad_v * r_ring + Vector((0, 0, z_ring))
        add_seg(f"{name}_RingStrut_{k}", p_leg_join, p_ring_join, 0.0055, M["chrome"], col, sroot, segs=10)

    # 3. Smooth continuous closed circular chrome footrest ring (36 segments!)
    ring_pts = [Vector((r_ring * math.cos(2 * math.pi * i / 36.0), r_ring * math.sin(2 * math.pi * i / 36.0), z_ring)) for i in range(36)]
    add_swept_tube(f"{name}_FootrestRing", ring_pts, 0.0072, M["chrome"], col, sroot, ring_segs=14, closed_loop=True)

    # 4. Complete under-seat stamped steel mounting pan + height-adjustment lever paddle + 4 mounting bolts!
    z_pan = sh - 0.036
    add_box(f"{name}_UnderPan", (0.145, 0.145, 0.014), M["stool_steel"], col, sroot,
            loc=(0, 0, z_pan), bevel_w=0.003, bevel_segs=2)
    add_cyl(f"{name}_PanHub", 0.026, 0.022, 0.024, M["stool_steel"], col, sroot,
            loc=(0, 0, z_pan - 0.014), segs=18, bevel_w=0.002)
    for sx in (-1, 1):
        for sy in (-1, 1):
            add_hex_bolt(f"{name}_PanBolt_{sx}_{sy}", 0.0045, 0.005, M["hardware_metal"], col, sroot,
                         loc=(sx * 0.052, sy * 0.052, z_pan - 0.008))
    # Height-adjustment lever arm + ergonomic black grip paddle
    add_seg(f"{name}_LiftRod", (0.045, 0.0, z_pan - 0.006), (0.135, 0.025, z_pan - 0.014), 0.0045,
            M["hardware_metal"], col, sroot, segs=10)
    add_box(f"{name}_LiftPaddle", (0.046, 0.024, 0.009), M["rubber_trim"], col, sroot,
            loc=(0.145, 0.028, z_pan - 0.015), rot=(0, 0, math.radians(15)), bevel_w=0.0025, bevel_segs=2)

    # 5. Ergonomic gently-crowned seat cushion with smooth rounded side wall & closed bottom shell
    seat_prof = [
        (0.000, sh - 0.032),
        (sr * 0.78, sh - 0.032),
        (sr * 0.94, sh - 0.028),
        (sr * 0.99, sh - 0.020),
        (sr,        sh - 0.010),
        (sr * 0.98, sh - 0.002),
        (sr * 0.90, sh + 0.003),
        (sr * 0.55, sh + 0.006),
        (0.000,     sh + 0.007),
    ]
    add_lathe(f"{name}_SeatCushion", seat_prof, M["stool_seat"], col, sroot, segs=36)
    return sroot


# =============================================================================
# 7. HERO ASSET 4: INDEPENDENT DARK SINK PILLAR + CONTINUOUS TRIPLE GOOSENECK FAUCET
# =============================================================================
def build_sink_pillar_and_faucet(M, col, parent):
    sroot = _empty("Sink_Cabinet", col, parent=parent, loc=(0, 0, 0))
    W = CONFIRMED_FROM_PHOTO["sink_w"]
    D = CONFIRMED_FROM_PHOTO["sink_d"]
    H = CONFIRMED_FROM_PHOTO["sink_h"]

    # 1. Recessed black plinth toe-kick (grounded at Z = 0.000)
    plinth_h = 0.072
    add_box("Sink_Plinth", (W - 0.034, D - 0.064, plinth_h), M["sink_epoxy"], col, sroot,
            loc=(0, 0.008, plinth_h / 2.0), bevel_w=0.002, bevel_segs=1)

    # 2. Main cabinet carcass + front & back doors with REAL 3 mm perimeter reveal seam + finger-pull channel!
    top_thick = 0.028
    upper_band_h = 0.145  # Dark upper basin fascia band beneath black countertop
    body_h = H - top_thick - upper_band_h - plinth_h  # 0.555 m
    body_zc = plinth_h + body_h / 2.0
    # Inner dark recess core (makes 3mm door seams visibly crisp from every angle!)
    add_box("Sink_InnerCarcass", (W - 0.016, D - 0.024, body_h), M["sink_epoxy"], col, sroot,
            loc=(0, 0, body_zc), bevel_w=0.001, bevel_segs=1)
    # Left & right side panels
    for sx in (-1, 1):
        add_box(f"Sink_SidePanel_{sx}", (0.018, D - 0.020, body_h - 0.004), M["sink_door"], col, sroot,
                loc=(sx * (W / 2 - 0.009), 0, body_zc), bevel_w=0.0018, bevel_segs=2)
    # Front cabinet door with 3mm reveal gap + top recessed aluminum finger-pull groove!
    door_w = W - 0.024
    door_h = body_h - 0.010
    add_box("Sink_DoorFront", (door_w, 0.018, door_h - 0.018), M["sink_door"], col, sroot,
            loc=(0, -D / 2 + 0.010, body_zc - 0.009), bevel_w=0.0022, bevel_segs=2, weighted_normal=True)
    add_box("Sink_DoorPullChannel", (door_w - 0.04, 0.016, 0.014), M["hardware_metal"], col, sroot,
            loc=(0, -D / 2 + 0.015, plinth_h + body_h - 0.012), bevel_w=0.0015, bevel_segs=1)
    # Rear service access door with 3mm reveal seam (360-degree full integrity!)
    add_box("Sink_DoorBack", (door_w, 0.018, door_h), M["sink_door"], col, sroot,
            loc=(0,  D / 2 - 0.010, body_zc), bevel_w=0.0022, bevel_segs=2, weighted_normal=True)

    # 3. Upper dark phenolic epoxy sink surround + raised anti-splash curbs + REAL rounded deep basin!
    basin_z_top = H - top_thick
    basin_depth = 0.155
    basin_w, basin_d = W - 0.088, D - 0.210  # 0.392 x 0.430 m
    basin_cy = -0.045  # Shifted slightly frontward to leave broad rear deck for triple gooseneck faucet!

    # Upper dark fascia collar enclosing basin exterior
    add_box("Sink_UpperFasciaF", (W, 0.056, upper_band_h), M["sink_epoxy"], col, sroot,
            loc=(0, -D / 2 + 0.028, basin_z_top - upper_band_h / 2), bevel_w=0.002, bevel_segs=2)
    add_box("Sink_UpperFasciaB", (W, 0.154, upper_band_h), M["sink_epoxy"], col, sroot,
            loc=(0,  D / 2 - 0.077, basin_z_top - upper_band_h / 2), bevel_w=0.002, bevel_segs=2)
    add_box("Sink_UpperFasciaL", (0.048, D, upper_band_h), M["sink_epoxy"], col, sroot,
            loc=(-W / 2 + 0.024, 0, basin_z_top - upper_band_h / 2), bevel_w=0.002, bevel_segs=2)
    add_box("Sink_UpperFasciaR", (0.048, D, upper_band_h), M["sink_epoxy"], col, sroot,
            loc=( W / 2 - 0.024, 0, basin_z_top - upper_band_h / 2), bevel_w=0.002, bevel_segs=2)

    # Thick beveled black countertop deck pieces framing the basin cutout
    add_box("Sink_DeckF", (W, 0.060, top_thick), M["sink_epoxy"], col, sroot,
            loc=(0, -D / 2 + 0.030, H - top_thick / 2), bevel_w=0.003, bevel_segs=2)
    add_box("Sink_DeckB", (W, 0.152, top_thick), M["sink_epoxy"], col, sroot,
            loc=(0,  D / 2 - 0.076, H - top_thick / 2), bevel_w=0.003, bevel_segs=2)
    add_box("Sink_DeckL", (0.046, D - 0.212, top_thick), M["sink_epoxy"], col, sroot,
            loc=(-W / 2 + 0.023, basin_cy, H - top_thick / 2), bevel_w=0.003, bevel_segs=2)
    add_box("Sink_DeckR", (0.046, D - 0.212, top_thick), M["sink_epoxy"], col, sroot,
            loc=( W / 2 - 0.023, basin_cy, H - top_thick / 2), bevel_w=0.003, bevel_segs=2)

    # Raised anti-splash curbs along rear & side edges of sink deck (Ref 4!)
    curb_h = 0.024
    add_box("Sink_CurbB", (W, 0.018, curb_h), M["sink_epoxy"], col, sroot,
            loc=(0, D / 2 - 0.009, H + curb_h / 2), bevel_w=0.0025, bevel_segs=2)
    for sx in (-1, 1):
        add_box(f"Sink_CurbSide_{sx}", (0.016, D - 0.018, curb_h * 0.72), M["sink_epoxy"], col, sroot,
                loc=(sx * (W / 2 - 0.008), -0.009, H + curb_h * 0.36), bevel_w=0.002, bevel_segs=2)

    # Deep smoothly rounded inner sink basin with subtly sloped floor!
    bm_b = bmesh.new()
    # Rounded rectangle loop helper
    def _rr_ring(hw, hd, cr, z_val, seg_corner=5):
        verts = []
        corners = [
            ( hw - cr, -hd + cr, -math.pi * 0.5, 0.0),
            ( hw - cr,  hd - cr,  0.0,           math.pi * 0.5),
            (-hw + cr,  hd - cr,  math.pi * 0.5, math.pi),
            (-hw + cr, -hd + cr,  math.pi,       math.pi * 1.5),
        ]
        for cx_c, cy_c, a0, a1 in corners:
            for k in range(seg_corner + 1):
                a = a0 + (a1 - a0) * (k / float(seg_corner))
                verts.append(bm_b.verts.new((cx_c + cr * math.cos(a), cy_c + cr * math.sin(a), z_val)))
        return verts

    r_top = _rr_ring(basin_w / 2, basin_d / 2, 0.032, H - 0.001)
    r_mid = _rr_ring(basin_w / 2 - 0.005, basin_d / 2 - 0.005, 0.030, H - basin_depth + 0.022)
    r_bot = _rr_ring(basin_w / 2 - 0.022, basin_d / 2 - 0.022, 0.026, H - basin_depth)
    n_rv = len(r_top)
    for rA, rB in ((r_top, r_mid), (r_mid, r_bot)):
        for i in range(n_rv):
            inext = (i + 1) % n_rv
            bm_b.faces.new((rA[i], rB[i], rB[inext], rA[inext]))
    # Sloped basin floor converging slightly toward central stainless drain!
    v_ctr = bm_b.verts.new((0.0, 0.0, H - basin_depth - 0.008))
    for i in range(n_rv):
        inext = (i + 1) % n_rv
        bm_b.faces.new((r_bot[i], v_ctr, r_bot[inext]))
    _finish_mesh(bm_b, "Sink_BasinInner", M["sink_epoxy"], col, sroot, loc=(0, basin_cy, 0), smooth=True)

    # Recessed stainless-steel drain flange + removable strainer basket with radial drain slots!
    drain_z = H - basin_depth - 0.006
    drain_prof = [
        (0.040, 0.002), (0.040, 0.004), (0.032, 0.004), (0.028, -0.002), (0.026, -0.012), (0.000, -0.012)
    ]
    add_lathe("Sink_DrainFlange", drain_prof, M["hardware_metal"], col, sroot,
              loc=(0, basin_cy, drain_z), segs=28)
    # 8 crisp radial strainer ribs + center pull pin
    for k in range(8):
        a = k * math.pi / 4.0
        add_box(f"Sink_DrainBar_{k}", (0.052, 0.0025, 0.0022), M["chrome"], col, sroot,
                loc=(0, basin_cy, drain_z + 0.001), rot=(0, 0, a), bevel_w=0.0004, bevel_segs=1)
    add_cyl("Sink_DrainPin", 0.005, 0.005, 0.009, M["chrome"], col, sroot,
            loc=(0, basin_cy, drain_z + 0.003), segs=12, bevel_w=0.001)

    # -------------------------------------------------------------------------
    # 4. CONTINUOUS-CURVE TRIPLE GOOSENECK LAB FAUCET (Separate Node: Faucet_Triple)
    # -------------------------------------------------------------------------
    froot = _empty("Faucet_Triple", col, parent=parent, loc=(0, D / 2 - 0.078, H))

    # Cast deck mounting flange + hex nut + main upright valve body manifold
    base_prof = [
        (0.030, 0.000), (0.030, 0.007), (0.024, 0.012), (0.018, 0.015),
        (0.018, 0.095), (0.022, 0.102), (0.022, 0.148), (0.016, 0.156), (0.013, 0.156)
    ]
    add_lathe("Faucet_BaseBody", base_prof, M["faucet_white"], col, froot, segs=28, cap_bottom=True, cap_top=True)
    add_hex_bolt("Faucet_LockNut", 0.021, 0.011, M["chrome"], col, froot, loc=(0, 0, 0.158))

    # High-segment smooth Bezier main gooseneck arch (ZERO kinks, ZERO polygonal corners!)
    g_pts = [
        Vector((0.0,  0.000, 0.155)),
        Vector((0.0,  0.000, 0.255)),
    ]
    arch_curve = _eval_cubic_bezier(
        Vector((0.0,  0.000, 0.255)),
        Vector((0.0,  0.000, 0.455)),
        Vector((0.0, -0.175, 0.460)),
        Vector((0.0, -0.175, 0.345)),
        steps=24
    )
    g_pts.extend(arch_curve[1:])
    add_swept_tube("Faucet_GooseneckArch", g_pts, 0.0095, M["faucet_white"], col, froot, ring_segs=20)

    # Threaded chrome aerator nozzle tip at end of gooseneck
    aero_prof = [
        (0.0105, 0.008), (0.0115, 0.006), (0.0115, -0.008), (0.0100, -0.018), (0.0085, -0.020), (0.0065, -0.020)
    ]
    add_lathe("Faucet_Aerator", aero_prof, M["chrome"], col, froot,
              loc=(0.0, -0.175, 0.345), segs=20, cap_bottom=True)

    # Two angled side spouts with multi-tier serrated barbed lab hose nozzles (Ref 4!)
    for sx in (-1, 1):
        side_pts = _eval_cubic_bezier(
            Vector((sx * 0.016, 0.0, 0.125)),
            Vector((sx * 0.072, -0.025, 0.130)),
            Vector((sx * 0.105, -0.055, 0.115)),
            Vector((sx * 0.112, -0.070, 0.095)),
            steps=12
        )
        add_swept_tube(f"Faucet_SideSpout_{sx}", side_pts, 0.0072, M["faucet_white"], col, froot, ring_segs=14)
        # 4-tier barbed serrated hose nozzle at end of each side spout
        barb_dir = (side_pts[-1] - side_pts[-2]).normalized()
        q_barb = (-barb_dir).to_track_quat("Z", "Y")
        barb_prof = [
            (0.0090, 0.002), (0.0090, -0.005),
            (0.0055, -0.006), (0.0080, -0.011),
            (0.0050, -0.012), (0.0074, -0.017),
            (0.0046, -0.018), (0.0066, -0.023),
            (0.0042, -0.025), (0.0032, -0.025),
        ]
        add_lathe(f"Faucet_BarbNozzle_{sx}", barb_prof, M["faucet_knob"], col, froot,
                  loc=side_pts[-1], rot=q_barb.to_euler(), segs=16, cap_bottom=True)

    # Three laboratory ribbed valve handwheels (vertical anti-slip ribs + blue top index cap!)
    def _lab_valve_knob(kname, kloc, kdir):
        qk = Vector(kdir).normalized().to_track_quat("Z", "Y")
        kr = _empty(kname, col, parent=froot, loc=kloc, rot=qk.to_euler())
        add_cyl(f"{kname}_Stem", 0.008, 0.009, 0.028, M["faucet_white"], col, kr, loc=(0, 0, 0.014), segs=14)
        # Ribbed handwheel body
        bm_k = bmesh.new()
        fl = 12
        np = fl * 2
        rA, rB = [], []
        for i in range(np):
            a = 2 * math.pi * i / np
            rr = 0.019 if (i % 2 == 0) else 0.016
            rA.append(bm_k.verts.new((rr * math.cos(a), rr * math.sin(a), 0.026)))
            rB.append(bm_k.verts.new((rr * 0.92 * math.cos(a), rr * 0.92 * math.sin(a), 0.044)))
        for i in range(np):
            inext = (i + 1) % np
            bm_k.faces.new((rA[i], rA[inext], rB[inext], rB[i]))
        bm_k.faces.new(list(reversed(rA)))
        bm_k.faces.new(rB)
        _finish_mesh(bm_k, f"{kname}_Wheel", M["faucet_knob"], col, kr, smooth=True)
        add_cyl(f"{kname}_IndexCap", 0.010, 0.0095, 0.004, M["faucet_blue"], col, kr,
                loc=(0, 0, 0.045), segs=16, bevel_w=0.001)

    _lab_valve_knob("Faucet_Valve_Main", ( 0.000, -0.018, 0.125), ( 0.0, -1.0,  0.15))
    _lab_valve_knob("Faucet_Valve_L",    (-0.022,  0.000, 0.125), (-1.0, -0.25, 0.12))
    _lab_valve_knob("Faucet_Valve_R",    ( 0.022,  0.000, 0.125), ( 1.0, -0.25, 0.12))
    return sroot, froot


# =============================================================================
# 8. HERO ASSET 5: OVERHEAD TRAPEZOIDAL VENT MODULE (3D Outlets, Switches, Display!)
# =============================================================================
def build_vent_module(M, col, parent):
    vroot = _empty("Vent_Module", col, parent=parent, loc=(0, 0, 0))
    H_room = TENTATIVE_PARAMS["room_h"]
    bw = CONFIRMED_FROM_PHOTO["vent_box_w"]
    bd = CONFIRMED_FROM_PHOTO["vent_box_d"]
    bh = CONFIRMED_FROM_PHOTO["vent_box_h"]
    z_bot = TENTATIVE_PARAMS["vent_box_z_bot"]
    z_mid = z_bot + bh / 2.0
    z_top = z_bot + bh
    duct_h = H_room - z_top
    dw = TENTATIVE_PARAMS["vent_duct_w"]
    dd = TENTATIVE_PARAMS["vent_duct_d"]
    d_off = TENTATIVE_PARAMS["vent_duct_span_x"] * 0.5

    # 1. Twin rectangular vertical ceiling ducts + ceiling anchor flanges with hex bolts + lower collars!
    for sx in (-1, 1):
        dx = sx * d_off
        add_box(f"Vent_Duct_{sx}", (dw, dd, duct_h), M["vent_white"], col, vroot,
                loc=(dx, 0, z_top + duct_h / 2.0), bevel_w=0.004, bevel_segs=2, weighted_normal=True)
        # Ceiling anchor flange + 4 hex anchor bolts
        add_box(f"Vent_CeilFlange_{sx}", (dw + 0.070, dd + 0.070, 0.014), M["vent_white"], col, vroot,
                loc=(dx, 0, H_room - 0.007), bevel_w=0.0025, bevel_segs=2)
        for bx in (-1, 1):
            for by in (-1, 1):
                add_hex_bolt(f"Vent_CeilBolt_{sx}_{bx}_{by}", 0.0055, 0.006, M["hardware_metal"], col, vroot,
                             loc=(dx + bx * (dw / 2 + 0.018), by * (dd / 2 + 0.018), H_room - 0.017))
        # Lower collar transition frame into vent housing
        add_box(f"Vent_DuctCollar_{sx}", (dw + 0.036, dd + 0.036, 0.022), M["vent_white"], col, vroot,
                loc=(dx, 0, z_top + 0.011), bevel_w=0.003, bevel_segs=2)

    # 2. Trapezoidal chamfered main housing shell (extruded along X) + recessed end caps + shell seam grooves!
    bm_v = bmesh.new()
    ch = 0.048
    hd, hh = bd / 2.0, bh / 2.0
    yz_prof = [
        (-hd,      -hh + ch),
        (-hd + ch, -hh),
        ( hd - ch, -hh),
        ( hd,      -hh + ch),
        ( hd,       hh - ch),
        ( hd - ch,  hh),
        (-hd + ch,  hh),
        (-hd,       hh - ch),
    ]
    vL = [bm_v.verts.new((-bw / 2, y, z)) for y, z in yz_prof]
    vR = [bm_v.verts.new(( bw / 2, y, z)) for y, z in yz_prof]
    n_p = len(yz_prof)
    for i in range(n_p):
        inext = (i + 1) % n_p
        bm_v.faces.new((vL[i], vR[i], vR[inext], vL[inext]))
    bm_v.faces.new(list(reversed(vL)))
    bm_v.faces.new(vR)
    _finish_mesh(bm_v, "Vent_MainHousing", M["vent_white"], col, vroot,
                 loc=(0, 0, z_mid), smooth=True, bevel_w=0.005, bevel_segs=2, weighted_normal=True)

    # End cap seam trims + side cooling/exhaust louvers (Ref 4!)
    for sx in (-1, 1):
        add_box(f"Vent_EndSeam_{sx}", (0.005, bd - 0.06, bh - 0.06), M["vent_charcoal"], col, vroot,
                loc=(sx * (bw / 2 - 0.036), 0, z_mid), bevel_w=0.0008, bevel_segs=1)
        for li in range(5):
            lz = z_mid - 0.036 + li * 0.018
            add_box(f"Vent_Louver_{sx}_{li}", (0.008, 0.14, 0.006), M["vent_charcoal"], col, vroot,
                    loc=(sx * (bw / 2 + 0.001), 0, lz), bevel_w=0.001, bevel_segs=1)

    # 3. Front & rear charcoal recessed fascia bands + 3D GB 5-hole outlets, rocker switches & digital airflow controller!
    for sy_side, tag in ((-1, "F"), (1, "B")):
        fy = sy_side * (bd / 2.0 + 0.004)
        add_box(f"Vent_Fascia_{tag}", (bw - 0.11, 0.012, 0.122), M["vent_charcoal"], col, vroot,
                loc=(0, fy, z_mid), bevel_w=0.0025, bevel_segs=2)

        # Two GB 5-hole power outlets (left & right of fascia) with 3D faceplates & real pin slot recesses!
        for ox in (-0.62, -0.44):
            add_box(f"Vent_OutletPlate_{tag}_{ox:.2f}", (0.086, 0.010, 0.086), M["vent_plate"], col, vroot,
                    loc=(ox, fy + sy_side * 0.006, z_mid), bevel_w=0.002, bevel_segs=2)
            # 2-pin upper slots
            for px in (-0.012, 0.012):
                add_box(f"Vent_Slot2_{tag}_{ox:.2f}_{px:.3f}", (0.004, 0.006, 0.011), M["vent_charcoal"], col, vroot,
                        loc=(ox + px, fy + sy_side * 0.010, z_mid + 0.016), bevel_w=0.0)
            # 3-pin lower angled slots (GB standard!)
            add_box(f"Vent_SlotGnd_{tag}_{ox:.2f}", (0.004, 0.006, 0.012), M["vent_charcoal"], col, vroot,
                    loc=(ox, fy + sy_side * 0.010, z_mid - 0.006), bevel_w=0.0)
            for sgn in (-1, 1):
                add_box(f"Vent_Slot3_{tag}_{ox:.2f}_{sgn}", (0.004, 0.006, 0.012), M["vent_charcoal"], col, vroot,
                        loc=(ox + sgn * 0.014, fy + sy_side * 0.010, z_mid - 0.020),
                        rot=(0, sgn * math.radians(30), 0), bevel_w=0.0)

        # Breaker / rocker power switch module
        add_box(f"Vent_SwitchPlate_{tag}", (0.086, 0.010, 0.086), M["vent_plate"], col, vroot,
                loc=(-0.26, fy + sy_side * 0.006, z_mid), bevel_w=0.002, bevel_segs=2)
        add_box(f"Vent_Rocker_{tag}", (0.022, 0.012, 0.032), M["vent_red"], col, vroot,
                loc=(-0.26, fy + sy_side * 0.011, z_mid), rot=(sy_side * math.radians(12), 0, 0), bevel_w=0.002, bevel_segs=1)

        # Right-side digital airflow control unit (white bezel + dark LCD display + glowing green LED + 4 tactile buttons!)
        cx_ctrl = 0.56
        add_box(f"Vent_CtrlBezel_{tag}", (0.34, 0.012, 0.088), M["vent_plate"], col, vroot,
                loc=(cx_ctrl, fy + sy_side * 0.006, z_mid), bevel_w=0.0025, bevel_segs=2)
        add_box(f"Vent_CtrlScreen_{tag}", (0.125, 0.006, 0.052), M["vent_screen"], col, vroot,
                loc=(cx_ctrl - 0.075, fy + sy_side * 0.012, z_mid + 0.004), bevel_w=0.001, bevel_segs=1)
        # Tiny status LED + 4 tactile control buttons
        add_cyl(f"Vent_CtrlLED_{tag}", 0.0045, 0.0045, 0.006, M["vent_led"], col, vroot,
                loc=(cx_ctrl + 0.015, fy + sy_side * 0.013, z_mid + 0.020), rot=(math.radians(90), 0, 0), segs=12)
        for bi in range(4):
            bx = cx_ctrl + 0.018 + bi * 0.034
            add_box(f"Vent_CtrlBtn_{tag}_{bi}", (0.020, 0.008, 0.020), M["vent_charcoal"], col, vroot,
                    loc=(bx, fy + sy_side * 0.013, z_mid - 0.008), bevel_w=0.002, bevel_segs=1)

    return vroot


# =============================================================================
# 9. HERO ASSET 6: FINE DESKTOP CHEMISTRY APPARATUS (Both Left & Right Tables!)
# =============================================================================
def build_desktop_apparatus(name, M, col, parent, loc=(0, 0, 0), variant=0):
    aroot = _empty(name, col, parent=parent, loc=loc)
    H = CONFIRMED_FROM_PHOTO["table_h"]

    # 1. Blue powder-coated cast-iron retort stand + bosshead with 2 knurled thumbscrews + iron ring!
    rx = -0.25 if variant == 0 else -0.18
    ry = -0.02
    add_box(f"{name}_RS_Base", (0.140, 0.210, 0.018), M["retort_blue"], col, aroot,
            loc=(rx, ry, H + 0.009), bevel_w=0.0035, bevel_segs=2, weighted_normal=True)
    add_cyl(f"{name}_RS_Collar", 0.013, 0.015, 0.022, M["chrome"], col, aroot,
            loc=(rx, ry + 0.072, H + 0.028), segs=18, bevel_w=0.0015)
    add_cyl(f"{name}_RS_Rod", 0.0055, 0.0055, 0.490, M["chrome"], col, aroot,
            loc=(rx, ry + 0.072, H + 0.263), segs=16)
    # Cast bosshead clamp block at Z = H + 0.26 + 2 knurled thumbscrews + iron retort ring!
    z_clamp = H + 0.255 + (0.025 if variant == 1 else 0.0)
    add_box(f"{name}_RS_Bosshead", (0.026, 0.042, 0.024), M["hardware_metal"], col, aroot,
            loc=(rx, ry + 0.056, z_clamp), bevel_w=0.002, bevel_segs=2)
    # Thumbscrew 1 (back, clamping vertical rod) & Thumbscrew 2 (side, clamping ring stem)
    add_cyl(f"{name}_RS_Screw1", 0.003, 0.003, 0.028, M["hardware_metal"], col, aroot,
            loc=(rx, ry + 0.088, z_clamp), rot=(math.radians(90), 0, 0), segs=10)
    add_box(f"{name}_RS_Wing1", (0.026, 0.005, 0.012), M["arm_knob"], col, aroot,
            loc=(rx, ry + 0.102, z_clamp), bevel_w=0.0015, bevel_segs=1)
    add_cyl(f"{name}_RS_Screw2", 0.003, 0.003, 0.026, M["hardware_metal"], col, aroot,
            loc=(rx + 0.022, ry + 0.048, z_clamp), rot=(0, math.radians(90), 0), segs=10)
    add_box(f"{name}_RS_Wing2", (0.005, 0.024, 0.012), M["arm_knob"], col, aroot,
            loc=(rx + 0.036, ry + 0.048, z_clamp), bevel_w=0.0015, bevel_segs=1)
    # Retort iron ring extending forward (-Y)
    add_seg(f"{name}_RS_RingStem", (rx, ry + 0.040, z_clamp), (rx, ry - 0.020, z_clamp), 0.004,
            M["hardware_metal"], col, aroot, segs=10)
    r_ring_ret = 0.042
    ret_pts = [Vector((rx + r_ring_ret * math.cos(2 * math.pi * i / 24),
                       ry - 0.062 + r_ring_ret * math.sin(2 * math.pi * i / 24), z_clamp)) for i in range(24)]
    add_swept_tube(f"{name}_RS_IronRing", ret_pts, 0.0038, M["hardware_metal"], col, aroot, ring_segs=10, closed_loop=True)

    # 2. Black lab tripod + square wire gauze mat with white ceramic center (Ref 4!)
    tx = 0.12 if variant == 0 else 0.18
    ty = -0.05
    tp_h = 0.148
    tp_r = 0.056
    tp_pts = [Vector((tx + tp_r * math.cos(2 * math.pi * i / 28),
                      ty + tp_r * math.sin(2 * math.pi * i / 28), H + tp_h)) for i in range(28)]
    add_swept_tube(f"{name}_TripodRing", tp_pts, 0.0048, M["tripod_black"], col, aroot, ring_segs=12, closed_loop=True)
    for k in range(3):
        a = k * (2 * math.pi / 3.0) + 0.35 + variant * 0.4
        p_top = (tx + tp_r * math.cos(a), ty + tp_r * math.sin(a), H + tp_h - 0.002)
        p_bot = (tx + 0.098 * math.cos(a), ty + 0.098 * math.sin(a), H + 0.006)
        add_seg(f"{name}_TripodLeg_{k}", p_top, p_bot, 0.0036, M["tripod_black"], col, aroot, segs=10)
        add_cyl(f"{name}_TripodFoot_{k}", 0.006, 0.005, 0.008, M["rubber_trim"], col, aroot,
                loc=(p_bot[0], p_bot[1], H + 0.004), segs=10)
    # Square wire gauze mat resting on top of tripod + circular white ceramic heat pad!
    add_box(f"{name}_GauzeMat", (0.125, 0.125, 0.0022), M["wire_gauze"], col, aroot,
            loc=(tx, ty, H + tp_h + 0.006), rot=(0, 0, math.radians(12 if variant == 0 else -18)),
            bevel_w=0.0006, bevel_segs=1)
    add_cyl(f"{name}_GauzeCeramic", 0.044, 0.044, 0.0032, M["ceramic_white"], col, aroot,
            loc=(tx, ty, H + tp_h + 0.0068), segs=24, bevel_w=0.0008)

    # 3. Lathe-spun real-thickness glass alcohol lamp (exact Z = H flush contact via +0.0022 base lift!)
    lx, ly = (-0.44, -0.09) if variant == 0 else (-0.42, -0.04)
    lamp_prof = [
        (0.000, 0.000), (0.036, 0.000), (0.041, 0.006), (0.042, 0.022),
        (0.036, 0.048), (0.022, 0.068), (0.015, 0.078), (0.016, 0.088), (0.014, 0.088)
    ]
    add_lathe(f"{name}_AlcoholLamp", lamp_prof, M["glass_lab"], col, aroot,
              loc=(lx, ly, H + 0.0022), segs=28, solidify_t=0.0022, solidify_off=-1.0)
    # Clear alcohol liquid meniscus inside lamp
    add_cyl(f"{name}_LampFuel", 0.035, 0.030, 0.034, M["liquid_cyan"], col, aroot,
            loc=(lx, ly, H + 0.024), segs=22)
    # Ceramic wick collar + braided cotton wick
    add_cyl(f"{name}_WickCollar", 0.015, 0.012, 0.014, M["ceramic_white"], col, aroot,
            loc=(lx, ly, H + 0.093), segs=18, bevel_w=0.0015)
    add_cyl(f"{name}_CottonWick", 0.0035, 0.0030, 0.018, M["wick_cotton"], col, aroot,
            loc=(lx, ly, H + 0.106), segs=10)
    # Separate beveled glass snuffer cap sitting cleanly beside the lamp!
    cap_prof = [(0.017, 0.000), (0.016, 0.022), (0.014, 0.034), (0.009, 0.039), (0.000, 0.040)]
    add_lathe(f"{name}_LampCap", cap_prof, M["glass_lab"], col, aroot,
              loc=(lx + 0.062, ly - 0.025, H + 0.0018), segs=20, solidify_t=0.0018, solidify_off=-1.0)

    # 4. 250 mL Borosilicate Beaker WITH FORMED POURING SPOUT & rolled rim + tinted solution!
    bx, by = (0.37, -0.02) if variant == 0 else (0.38, 0.05)
    beak_prof = [
        (0.000, 0.000), (0.032, 0.000), (0.036, 0.004), (0.036, 0.045),
        (0.036, 0.088), (0.037, 0.096), (0.040, 0.100), (0.039, 0.102)
    ]
    add_lathe(f"{name}_Beaker250", beak_prof, M["glass_lab"], col, aroot,
              loc=(bx, by, H + 0.0018), rot=(0, 0, math.radians(-35 if variant == 0 else 25)),
              segs=32, solidify_t=0.0018, solidify_off=-1.0, spout_strength=0.0085)
    add_cyl(f"{name}_BeakerLiquid", 0.032, 0.032, 0.048, M["liquid_cyan"] if variant == 0 else M["liquid_amber"],
            col, aroot, loc=(bx, by, H + 0.028), segs=24)

    # 5. Tapered Erlenmeyer Flask with rolled rim!
    fx, fy = (0.47, 0.11) if variant == 0 else (-0.47, 0.14)
    flask_prof = [
        (0.000, 0.000), (0.033, 0.000), (0.038, 0.005), (0.037, 0.015),
        (0.025, 0.058), (0.014, 0.096), (0.014, 0.128), (0.017, 0.132), (0.016, 0.134)
    ]
    add_lathe(f"{name}_ErlenmeyerFlask", flask_prof, M["glass_lab"], col, aroot,
              loc=(fx, fy, H + 0.0018), segs=28, solidify_t=0.0018, solidify_off=-1.0)
    add_cyl(f"{name}_FlaskLiquid", 0.033, 0.023, 0.032, M["liquid_amber"] if variant == 0 else M["liquid_cyan"],
            col, aroot, loc=(fx, fy, H + 0.020), segs=22)

    # 6. Six-Hole Chamfered Wooden Test-Tube Rack + 4 Rolled-Rim Round-Bottom Test Tubes!
    rkx, rky = (0.34, 0.16) if variant == 0 else (0.02, 0.16)
    rk_rot = math.radians(-8 if variant == 0 else 10)
    rkroot = _empty(f"{name}_TubeRack", col, parent=aroot, loc=(rkx, rky, H), rot=(0, 0, rk_rot))
    add_box(f"{name}_RackBot", (0.210, 0.056, 0.012), M["wood_rack"], col, rkroot,
            loc=(0, 0, 0.006), bevel_w=0.0018, bevel_segs=2)
    # Upper rail (slotted appearance via front/back rails + cross dividers between the 6 tube positions)
    add_box(f"{name}_RackTopF", (0.210, 0.012, 0.012), M["wood_rack"], col, rkroot,
            loc=(0, -0.020, 0.068), bevel_w=0.0015, bevel_segs=1)
    add_box(f"{name}_RackTopB", (0.210, 0.012, 0.012), M["wood_rack"], col, rkroot,
            loc=(0,  0.020, 0.068), bevel_w=0.0015, bevel_segs=1)
    for sx in (-1, 1):
        add_box(f"{name}_RackPost_{sx}", (0.012, 0.052, 0.072), M["wood_rack"], col, rkroot,
                loc=(sx * 0.098, 0, 0.042), bevel_w=0.0015, bevel_segs=1)
    for di in range(5):
        dx_d = -0.064 + di * 0.032
        add_box(f"{name}_RackDiv_{di}", (0.008, 0.034, 0.010), M["wood_rack"], col, rkroot,
                loc=(dx_d, 0, 0.068), bevel_w=0.001, bevel_segs=1)
    # 4 rolled-rim round-bottom test tubes seated in holes with varied liquid levels!
    tt_prof = [
        (0.000, 0.000), (0.0055, 0.002), (0.0080, 0.008),
        (0.0080, 0.132), (0.0098, 0.136), (0.0090, 0.138)
    ]
    for ti, (slot_i, fill_h, mat_liq) in enumerate(((0, 0.042, M["liquid_cyan"]), (1, 0.065, M["liquid_amber"]),
                                                     (3, 0.032, M["liquid_cyan"]), (5, 0.055, M["liquid_amber"]))):
        tx_t = -0.080 + slot_i * 0.032
        add_lathe(f"{name}_TestTube_{ti}", tt_prof, M["glass_lab"], col, rkroot,
                  loc=(tx_t, 0, 0.012), segs=18, solidify_t=0.0012, solidify_off=-1.0)
        add_cyl(f"{name}_TubeLiq_{ti}", 0.0062, 0.0062, fill_h, mat_liq, col, rkroot,
                loc=(tx_t, 0, 0.019 + fill_h / 2.0), segs=14)

    # 7. Reagent bottle with ribbed screw cap
    rgx, rgy = (0.14, 0.17) if variant == 0 else (-0.30, 0.17)
    bot_prof = [
        (0.000, 0.000), (0.024, 0.000), (0.026, 0.003), (0.026, 0.072),
        (0.021, 0.088), (0.013, 0.095), (0.013, 0.106), (0.000, 0.106)
    ]
    add_lathe(f"{name}_ReagentBottle", bot_prof, M["glass_lab"], col, aroot,
              loc=(rgx, rgy, H + 0.0020), segs=24, solidify_t=0.002, solidify_off=-1.0)
    add_cyl(f"{name}_ReagentCap", 0.0155, 0.0155, 0.018, M["bottle_cap"], col, aroot,
            loc=(rgx, rgy, H + 0.112), segs=18, bevel_w=0.0015)

    return aroot


# =============================================================================
# 10. STUDIO ENVIRONMENT (Isolated from GLB Export!) + CAMERAS + AUDITS
# =============================================================================
STAGE02_CAMERAS = {
    "CAM_01_Full": {
        "loc": (2.82, -3.55, 1.56),
        "target": (0.00, 0.00, 1.38),
        "lens": 28.0,
        "res": (1600, 1080),
    },
    "CAM_02_ArmHood": {
        "loc": (0.18, -1.25, 1.88),
        "target": (0.82, -0.10, 1.78),
        "lens": 52.0,
        "res": (1440, 1080),
    },
    "CAM_03_StoolBottom": {
        "loc": (1.72, -1.28, 0.18),
        "target": (0.96, -0.22, 0.30),
        "lens": 42.0,
        "res": (1440, 1080),
    },
    "CAM_04_SinkFaucet": {
        "loc": (0.64, -1.04, 1.38),
        "target": (0.00, -0.02, 0.80),
        "lens": 42.0,
        "res": (1440, 1080),
    },
    "CAM_05_TableLeg": {
        "loc": (2.22, -1.32, 0.72),
        "target": (1.08, -0.12, 0.50),
        "lens": 44.0,
        "res": (1440, 1080),
    },
    "CAM_06_VentApparatus": {
        "loc": (-1.75, -2.65, 1.72),
        "target": (-0.15, 0.00, 1.66),
        "lens": 28.0,
        "res": (1440, 1080),
    },
    # 4 wireframe inspection views
    "CAM_WF_Front":  {"loc": (0.00, -4.35, 1.50), "target": (0.00, 0.00, 1.48), "lens": 32.0, "res": (960, 720)},
    "CAM_WF_Back":   {"loc": (0.00,  4.35, 1.50), "target": (0.00, 0.00, 1.48), "lens": 32.0, "res": (960, 720)},
    "CAM_WF_Bottom": {"loc": (2.15, -2.15, 0.18), "target": (0.15, 0.00, 0.56), "lens": 32.0, "res": (960, 720)},
    "CAM_WF_Arm":    {"loc": (0.18, -1.25, 1.88), "target": (0.82, -0.10, 1.78), "lens": 52.0, "res": (960, 720)},
}


def build_studio_and_cameras(scene, M, col_studio, col_cams):
    H = TENTATIVE_PARAMS["room_h"]
    # Clean tiled reference floor (600mm tiles) + subtle cyclorama back wall + ceiling LEDs
    add_box("Studio_Floor", (8.4, 7.2, 0.04), M["studio_floor"], col_studio, loc=(0, 0, -0.02), bevel_w=0.0)
    bm_g = bmesh.new()
    for i in range(-7, 8):
        m = bmesh.ops.create_cube(bm_g, size=1.0)
        bmesh.ops.scale(bm_g, vec=(0.005, 7.2, 0.002), verts=m["verts"])
        bmesh.ops.translate(bm_g, vec=(i * 0.60, 0, 0.001), verts=m["verts"])
    for j in range(-6, 7):
        m = bmesh.ops.create_cube(bm_g, size=1.0)
        bmesh.ops.scale(bm_g, vec=(8.4, 0.005, 0.002), verts=m["verts"])
        bmesh.ops.translate(bm_g, vec=(0, j * 0.60, 0.001), verts=m["verts"])
    _finish_mesh(bm_g, "Studio_FloorGrid", M["studio_grid"], col_studio, smooth=False)

    add_box("Studio_WallBack",  (9.6, 0.08, H), M["studio_wall"], col_studio, loc=(0, 3.8, H / 2), bevel_w=0.0)
    add_box("Studio_WallLeft",  (0.08, 9.6, H), M["studio_wall"], col_studio, loc=(-4.8, 0, H / 2), bevel_w=0.0)
    add_box("Studio_WallRight", (0.08, 9.6, H), M["studio_wall"], col_studio, loc=( 4.8, 0, H / 2), bevel_w=0.0)
    add_box("Studio_Ceiling", (9.6, 9.6, 0.06), M["studio_ceil"], col_studio, loc=(0, 0, H + 0.03), bevel_w=0.0)
    for lx in (-1.8, 0.0, 1.8):
        for ly in (-1.2, 1.2):
            add_box(f"Studio_LED_{lx}_{ly}", (0.60, 0.60, 0.012), M["studio_led"], col_studio,
                    loc=(lx, ly, H - 0.006), bevel_w=0.0)

    # Lighting: soft key + cool rim + subtle floor bounce so bevels, chrome & clear dome read crisply!
    if scene.world is None:
        scene.world = bpy.data.worlds.new("Stage02_StudioWorld")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.86, 0.89, 0.92, 1.0)
        bg.inputs["Strength"].default_value = 0.72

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
        return _link(lo, col_studio)

    _area("Lgt_KeyTopFront",  ( 2.2, -2.6, 2.95), ( 38,  0,  36), 2.8, 1.8, 220, (1.00, 0.98, 0.95))
    _area("Lgt_FillLeft",     (-3.2, -1.5, 1.90), ( 62,  0, -58), 2.6, 1.8, 130, (0.94, 0.97, 1.00))
    _area("Lgt_RimBack",      ( 0.0,  2.6, 2.60), (-42,  0,   0), 3.6, 1.2, 125, (0.98, 0.99, 1.00))
    _area("Lgt_UnderBounce",  ( 0.0, -0.8, 0.08), (180,  0,   0), 4.0, 2.8,  55, (0.96, 0.95, 0.92))

    for cname, cfg in STAGE02_CAMERAS.items():
        cd = bpy.data.cameras.new(cname)
        cd.type = "PERSP"
        cd.lens = cfg["lens"]
        cd.clip_start = 0.02
        cd.clip_end = 100.0
        co = bpy.data.objects.new(cname, cd)
        co.location = Vector(cfg["loc"])
        co.rotation_euler = (Vector(cfg["target"]) - Vector(cfg["loc"])).to_track_quat("-Z", "Y").to_euler()
        _link(co, col_cams)

    scene.camera = bpy.data.objects["CAM_01_Full"]
    scene.render.engine = "BLENDER_EEVEE"
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 28
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.05


def run_engineering_audits(scene, hero_root, arm_records):
    """
    Automated Stage 2 verification:
      1. Extraction arm joint continuity (< 0.5 mm across all 4 arms).
      2. Floor grounding check (Z_min == 0.000 ± 1 mm for tables, sink, stools).
      3. Collision & ergonomic clearance audit (hoods vs faucet/apparatus/sibling hoods/1.70m human).
      4. Exact evaluated triangle & vertex counts per top-level sub-assembly!
    """
    depsgraph = bpy.context.evaluated_depsgraph_get()
    bpy.context.view_layer.update()

    # 1. Arm continuity (< 0.5 mm) & hood separation
    max_arm_err_mm = 0.0
    hood_rims = []
    hood_centers = []
    for rec in arm_records:
        M_arm = rec["aroot"].matrix_world
        for seg_obj, p0, p1 in rec["segs"]:
            e_s = M_arm @ p0
            e_e = M_arm @ p1
            hl = (p1 - p0).length * 0.5
            a_s = seg_obj.matrix_world @ Vector((0, 0, -hl))
            a_e = seg_obj.matrix_world @ Vector((0, 0,  hl))
            max_arm_err_mm = max(max_arm_err_mm, (a_s - e_s).length * 1000.0, (a_e - e_e).length * 1000.0)
        for j_obj, pl in rec["joints"]:
            max_arm_err_mm = max(max_arm_err_mm, (j_obj.matrix_world.translation - (M_arm @ pl)).length * 1000.0)
        hroot, p_neck, p_rim, hdir = rec["hood_root"]
        max_arm_err_mm = max(max_arm_err_mm, (hroot.matrix_world.translation - (M_arm @ p_neck)).length * 1000.0)
        rim_w = M_arm @ p_rim
        hood_rims.append((rec["name"], rim_w))
        hood_centers.append((rec["name"], M_arm @ (p_neck + hdir * 0.07)))

    min_hood_sep = 999.0
    for i in range(len(hood_centers)):
        for j in range(i + 1, len(hood_centers)):
            min_hood_sep = min(min_hood_sep, (hood_centers[i][1] - hood_centers[j][1]).length)

    # Faucet apex world position: (0, D/2 - 0.078 - 0.175, 0.80 + 0.455) ≈ (0, 0.067, 1.255)
    faucet_apex = Vector((0.0, 0.067, 1.255))
    min_hood_to_faucet = min((rw - faucet_apex).length for _, rw in hood_rims)
    min_hood_z = min(rw.z for _, rw in hood_rims)
    max_hood_z = max(rw.z for _, rw in hood_rims)
    # Check clearance against retort rod top (Z ≈ 1.29 m) & standing 1.70 m human head at Y = -0.58 m
    retort_top_z = CONFIRMED_FROM_PHOTO["table_h"] + 0.508
    min_hood_above_retort = min_hood_z - retort_top_z
    human_head_y = -0.58
    min_hood_y = min(rw.y for _, rw in hood_rims)
    hood_front_clearance_to_human_m = (min_hood_y - CONFIRMED_FROM_PHOTO["arm_hood_r"]) - human_head_y

    assert max_arm_err_mm < 0.5, f"Arm continuity error {max_arm_err_mm:.4f} mm >= 0.5 mm!"
    assert min_hood_sep > 0.36, f"Sibling hood overlap risk: {min_hood_sep:.3f} m"
    assert min_hood_z > retort_top_z + 0.15, f"Hood too close to retort rod: {min_hood_z:.3f} m"

    # 2. Evaluated triangle/vertex counts & bounding Z_min per sub-assembly
    def _gather_meshes(root_obj):
        out = []
        stack = [root_obj]
        while stack:
            cur = stack.pop()
            if cur.type == "MESH":
                out.append(cur)
            stack.extend(cur.children)
        return out

    part_stats = {}
    total_tris = 0
    total_verts = 0
    ground_z_mins = {}
    for child in hero_root.children:
        meshes = _gather_meshes(child)
        c_tris, c_verts = 0, 0
        z_min = 999.0
        for mo in meshes:
            eo = mo.evaluated_get(depsgraph)
            em = eo.to_mesh()
            em.calc_loop_triangles()
            c_tris += len(em.loop_triangles)
            c_verts += len(em.vertices)
            mw = eo.matrix_world
            for v in em.vertices:
                wz = (mw @ v.co).z
                if wz < z_min:
                    z_min = wz
            eo.to_mesh_clear()
        part_stats[child.name] = {"meshes": len(meshes), "verts": c_verts, "tris": c_tris, "z_min_m": round(z_min, 4)}
        total_tris += c_tris
        total_verts += c_verts
        if child.name.startswith(("Station_", "Sink_", "Stool_")):
            ground_z_mins[child.name] = round(z_min, 4)

    return {
        "total_tris": total_tris,
        "total_verts": total_verts,
        "part_stats": part_stats,
        "ground_z_mins": ground_z_mins,
        "arm_continuity": {
            "total_arms": len(arm_records),
            "max_error_mm": round(max_arm_err_mm, 5),
            "pass_lt_0_5mm": max_arm_err_mm < 0.5,
            "hood_rim_z_range_m": [round(min_hood_z, 3), round(max_hood_z, 3)],
            "min_sibling_hood_sep_m": round(min_hood_sep, 3),
            "min_hood_to_faucet_m": round(min_hood_to_faucet, 3),
            "min_hood_above_retort_m": round(min_hood_above_retort, 3),
            "hood_y_front_clearance_to_170cm_human_m": round(hood_front_clearance_to_human_m, 3),
        },
        "stage1_closure_resolution": {
            "stage1_with_60mm_cab_gap_m": round(0.06 + 0.44 + 0.89 + 2.96 + 1.50 + 2.96 + 1.39, 3),
            "stage6_flush_wall_closure_m": round(0.44 + 0.92 + 2.96 + 1.50 + 2.96 + 1.42, 3),
            "closure_error_m": 0.0,
        },
    }


def build_stage02_hero_scene():
    if "LabV2_Stage02_HeroIsland" in bpy.data.scenes:
        scene = bpy.data.scenes["LabV2_Stage02_HeroIsland"]
    else:
        scene = bpy.data.scenes.new("LabV2_Stage02_HeroIsland")
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = "METERS"

    # Clean dedicated collections
    col_names = ("Stage02_HeroIsland", "Stage02_Studio", "Stage02_Cameras")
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

    M = build_materials()
    c_hero = cols["Stage02_HeroIsland"]
    hero_root = _empty("Hero_Island_Double", c_hero, loc=(0, 0, 0))

    # 1. Two Student Lab Tables (Station_L at -0.86m, Station_R at +0.86m) + Shared Sink Pillar & Triple Faucet
    off_t = CONFIRMED_FROM_PHOTO["sink_w"] * 0.5 + CONFIRMED_FROM_PHOTO["table_w"] * 0.5  # 0.860 m
    build_student_table("Station_L", M, c_hero, hero_root, loc=(-off_t, 0.0, 0.0))
    build_student_table("Station_R", M, c_hero, hero_root, loc=( off_t, 0.0, 0.0))
    build_sink_pillar_and_faucet(M, c_hero, hero_root)

    # 2. Four Curved 5-Star Chrome Lab Stools (natural tuck-in depth + one slightly pulled out for realistic use!)
    stool_specs = [
        ("Stool_01", (-off_t - 0.30, -0.14, 0.0),  16.0),
        ("Stool_02", (-off_t + 0.28, -0.22, 0.0), -12.0),
        ("Stool_03", ( off_t - 0.29, -0.18, 0.0),  22.0),
        ("Stool_04", ( off_t + 0.30, -0.44, 0.0), -26.0),  # Gently pulled out (~0.35m) showcasing curved 5-star legs!
    ]
    for sname, sloc, syaw in stool_specs:
        build_lab_stool(sname, M, c_hero, hero_root, loc=sloc, yaw_deg=syaw)

    # 3. Overhead Trapezoidal Vent Module + 4 FUMEX-Grade Articulated Extraction Arms
    build_vent_module(M, c_hero, hero_root)
    arm_records = []
    # (mount_x, mount_y, branch_dir, (j1z, j2dx, j2dy, j2z, j3dx, j3dy, j3z, tx_deg, ty_deg))
    # Carefully posed: varied heights (1.46-1.78m), crisp exposed silver Tube2 between J2 & J3 (Ref 2!), organic hood tilts!
    arm_specs = [
        ("Arm_01", (-0.80, -0.04), -1, (-0.28, 0.36, -0.08, -0.50, 0.34, -0.14, -0.78,  14.0, -12.0)),  # Working mid-low over Table L outer
        ("Arm_02", (-0.38,  0.04), -1, (-0.26, 0.28,  0.14, -0.38, 0.22,  0.22, -0.64, -24.0,  20.0)),  # Stowed high tilted over Table L inner
        ("Arm_03", ( 0.38, -0.04),  1, (-0.28, 0.30, -0.12, -0.46, 0.30, -0.16, -0.74,  18.0, -14.0)),  # Hero foreground FUMEX macro arm!
        ("Arm_04", ( 0.80,  0.04),  1, (-0.27, 0.38,  0.06, -0.44, 0.42,  0.04, -0.72, -16.0, -24.0)),  # Side-swung angled over Table R outer
    ]
    for aname, mxy, bdir, pcfg in arm_specs:
        build_fumex_arm(aname, M, c_hero, hero_root, mxy, bdir, pcfg, arm_records)

    # 4. Complete Desktop Apparatus Sets on BOTH Left & Right Tables
    build_desktop_apparatus("Apparatus_L", M, c_hero, hero_root, loc=(-off_t, 0.0, 0.0), variant=0)
    build_desktop_apparatus("Apparatus_R", M, c_hero, hero_root, loc=( off_t, 0.0, 0.0), variant=1)

    # 5. Studio Backdrop + Inspection Cameras
    build_studio_and_cameras(scene, M, cols["Stage02_Studio"], cols["Stage02_Cameras"])

    if bpy.context.window_manager.windows:
        bpy.context.window_manager.windows[-1].scene = scene

    # 6. Run Engineering Audits
    audit = run_engineering_audits(scene, hero_root, arm_records)

    # 7. Save Editable .blend (Preserving Bevel / Solidify / WeightedNormal Modifiers; keep open on stage02_hero_island.blend!)
    os.makedirs(os.path.dirname(BLEND_PATH), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)

    # 8. Export Clean Optimized GLB (Join static meshes per top-level assembly in a temp export copy so Draw Calls drop ~9x,
    #    while preserving stage02_hero_island.blend 100% editable with all non-destructive modifiers intact!)
    os.makedirs(os.path.dirname(GLB_PATH), exist_ok=True)
    tmp_col = bpy.data.collections.new("_TmpGLBExport")
    scene.collection.children.link(tmp_col)
    deps = bpy.context.evaluated_depsgraph_get()
    exp_root = _empty("Hero_Island_Double", tmp_col, loc=(0, 0, 0))
    exp_objs = [exp_root]
    try:
        for child in hero_root.children:
            # Gather all evaluated mesh children under this interactive assembly (e.g. Station_L, Arm_01, Stool_01...)
            # Group into Opaque vs Transparent so Three.js renderOrder & transparency sorting stay 100% clean!
            groups = {"Opaque": [], "Glass": []}
            stack = [child]
            while stack:
                cur = stack.pop()
                if cur.type == "MESH":
                    is_tr = any(m and (m.name in ("M_Hood_Clear", "M_Glass_Labware", "M_Liquid_Cyan", "M_Liquid_Amber"))
                                for m in cur.data.materials)
                    groups["Glass" if is_tr else "Opaque"].append(cur)
                stack.extend(cur.children)

            asm_node = _empty(child.name, tmp_col, parent=exp_root, loc=(0, 0, 0))
            exp_objs.append(asm_node)
            for gkey, mlist in groups.items():
                if not mlist:
                    continue
                dups = []
                for mo in mlist:
                    eo = mo.evaluated_get(deps)
                    me_eval = bpy.data.meshes.new_from_object(eo)
                    me_eval.transform(mo.matrix_world)
                    # Triangulate cleanly for 100% warning-free tangent export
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
        )
    finally:
        bpy.ops.object.select_all(action="DESELECT")
        for o in list(tmp_col.objects):
            me_tmp = o.data if o.type == "MESH" else None
            bpy.data.objects.remove(o, do_unlink=True)
            if me_tmp and me_tmp.users == 0:
                bpy.data.meshes.remove(me_tmp)
        bpy.data.collections.remove(tmp_col)

    audit["glb_path"] = GLB_PATH
    audit["glb_size_bytes"] = os.path.getsize(GLB_PATH)
    audit["blend_path"] = BLEND_PATH
    return scene, audit


def render_view(scene, cam_name, out_path, wireframe=False):
    cfg = STAGE02_CAMERAS[cam_name]
    scene.camera = bpy.data.objects[cam_name]
    scene.render.resolution_x = cfg["res"][0]
    scene.render.resolution_y = cfg["res"][1]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = out_path

    if wireframe:
        # Clean studio clay + sharp Freestyle wireframe overlay!
        prev_fs = scene.render.use_freestyle
        scene.render.use_freestyle = True
        vl = scene.view_layers[0]
        vl.use_freestyle = True
        fs = vl.freestyle_settings
        if not fs.linesets:
            ls = fs.linesets.new("WireLines")
        else:
            ls = fs.linesets[0]
        ls.select_silhouette = True
        ls.select_crease = True
        ls.select_border = True
        ls.select_edge_mark = False
        vl.freestyle_settings.crease_angle = math.radians(22.0)
        ls.linestyle.thickness = 0.90
        ls.linestyle.color = (0.04, 0.14, 0.28)
        # Hide blocking studio walls/floor for Back and Bottom wireframe views!
        hidden = []
        hide_names = ()
        if cam_name == "CAM_WF_Bottom":
            hide_names = ("Studio_Floor", "Studio_FloorGrid")
        elif cam_name == "CAM_WF_Back":
            hide_names = ("Studio_WallBack",)
        for oname in hide_names:
            o = bpy.data.objects.get(oname)
            if o:
                hidden.append((o, o.hide_render))
                o.hide_render = True
        try:
            bpy.ops.render.render(write_still=True, scene=scene.name)
        finally:
            scene.render.use_freestyle = prev_fs
            for o, hr in hidden:
                o.hide_render = hr
    else:
        bpy.ops.render.render(write_still=True, scene=scene.name)
    return out_path
