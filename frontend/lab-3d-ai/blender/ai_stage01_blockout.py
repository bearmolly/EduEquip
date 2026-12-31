"""
EduEquip AI Lab 3D Showroom — Stage 1 Spatial Blockout & Proportion Audit
=========================================================================
Blender 5.3 parametric greybox generator (1 unit = 1 meter).
Strictly Stage 1: spatial structure, real-world metric proportions,
aisle clearance verification, 3D sightline audit (columns + 24" monitors),
column diameter comparison (0.60 m vs 0.85 m), GLB export & 8+ camera renders.
NO fine PBR textures, NO final Cycles lightmap baking, NO interactive app logic.
"""

import json
import math
import os
import bpy
import bmesh
from mathutils import Vector, Matrix

# =============================================================================
# 1. CONFIRMED_DECISIONS (Frozen by Boss in Stage 0 + Stage 1 Supplement)
# =============================================================================
CONFIRMED_DECISIONS = {
    # Room interior clear dimensions (meters)
    "room_width_x": 14.00,      # X in [-7.00, +7.00]
    "room_depth_y": 21.00,      # Y in [-10.50, +10.50]; North(Front)=+10.50, South(Entrance)=-10.50
    "room_height_z": 4.20,      # Z in [0.00, 4.20]
    "wall_thickness": 0.30,

    # Locked Left/Right wall division (DO NOT SWAP)
    # Left wall (X = -7.00): floor-to-ceiling windows + Venetian blinds + zigzag piers + low glass cabinets under windows
    # Right wall (X = +7.00): blue-white tech display wall + recessed glass display cabinets
    "left_wall_role": "windows_blinds_low_cabinets",
    "right_wall_role": "tech_display_wall_recessed_cabinets",

    # Entrance double glass door on South wall (Y = -10.50, centered X = 0)
    "entrance_door_width": 2.00,
    "entrance_door_height": 2.40,

    # Front Teaching Wall (Y = +10.50)
    "teaching_screen_width": 5.60,
    "teaching_screen_height": 1.65,
    "podium_width": 2.80,
    "podium_depth": 0.85,
    "podium_height": 0.90,

    # 4 Octagonal Islands x 6 Student Workstations = 24 Seats (columns integrated in front half only)
    "island_count": 4,
    "seats_per_island": 6,
    "total_student_seats": 24,
    "island_table_height": 0.76,

    # Mid-Rear Sandboxes (no columns overhead)
    "sandbox_width_x": 3.60,
    "sandbox_depth_y": 3.00,
    "sandbox_height_z": 0.45,

    # Entrance Left: Dual Robotic Arm Training Bench
    "arm_bench_width_x": 3.20,
    "arm_bench_depth_y": 1.00,
    "arm_bench_height_z": 0.82,

    # Entrance Right: Dual Circular Robot Display Podiums
    "robot_podium_diameter": 1.50,
    "robot_podium_height": 0.28,
    "humanoid_height": 1.65,
    "robot_dog_dims": (0.75, 0.35, 0.58),

    # Ceiling pendant minimum safe headroom
    "pendant_min_bottom_z": 2.65,

    # Scale reference human exact height & seated eye height
    "human_standing_height": 1.70,
    "student_seated_eye_z": 1.18,
    "standing_eye_z": 1.60,
}

# =============================================================================
# 2. TENTATIVE_PARAMS (Adjustable Engineering Parameters for Stage 1 Audit)
# =============================================================================
TENTATIVE_PARAMS = {
    # Recalibrated island flat-to-flat diameter & cabinet depth to achieve >=1.20m main corridors w/ pulled-out chairs
    "island_flat_diameter": 3.00,        # Edge width = 1.243m; gives 1.20m side aisles & 2.10m center aisle @ 0.65m pullout
    "side_cabinet_depth": 0.45,          # Left low glass cabinets & Right recessed tech cabinets
    "left_low_cab_height": 0.86,         # Strictly below 0.95m window sill (zero daylight blockage)
    "window_sill_z": 0.95,
    "window_head_z": 3.85,

    # Raised teaching screen bottom to eliminate 24" monitor occlusion completely
    "teaching_screen_bottom_z": 1.38,    # Range [1.38, 3.03]; 0.20m above 1.18m seated eye
    "front_feature_wall_depth": 0.35,    # Y in [+10.15, +10.50]

    # Exact longitudinal Y layout (sum = 21.000m, error = 0.000m)
    "teacher_rear_clearance": 1.20,      # Y in [+8.95, +10.15] (>= 1.00m spec)
    "podium_center_y": 8.525,            # Y in [+8.10, +8.95]
    "island_col_x": 3.20,                # Left = -3.20, Right = +3.20
    "island_front_y": 5.30,              # Y in [+3.80, +6.80]
    "island_rear_y": 0.35,               # Y in [-1.15, +1.85] -> 1.95m table-to-table, 1.30m net w/ 0.65m chair pullout
    "sandbox_center_x": 3.30,            # Left = -3.30 [-5.10,-1.50], Right = +3.30 [+1.50,+5.10] -> 3.00m center, 1.45m side
    "sandbox_center_y": -4.40,           # Y in [-5.90, -2.90] -> 1.75m north aisle from rear islands
    "arm_bench_center_x": -3.50,         # X in [-5.10, -1.90]
    "arm_bench_center_y": -8.05,         # Y in [-8.55, -7.55] -> 1.65m north to sandbox, 1.95m south to entrance wall
    "robot_podium_1_x": 2.40,            # Humanoid podium X in [+1.65, +3.15]
    "robot_podium_2_x": 4.30,            # Quadruped podium X in [+3.55, +5.05], 0.40m gap, 1.50m to east cabinet
    "robot_podium_y": -8.05,             # Y in [-8.80, -7.30] -> 1.40m north to sandbox, 1.70m south to entrance wall

    # Chair ergonomic dimensions & realistic pullout audit distance
    "chair_seat_z": 0.45,
    "chair_back_top_z": 0.86,
    "chair_pullout_audit": 0.65,         # Backmost chair extent outside octagon flat face
    "chair_pullout_normal": 0.60,

    # Real 24-inch 16:9 monitor dimensions (0.54m x 0.32m) — low-profile tilted stand vs standard tall stand
    "monitor_width": 0.54,
    "monitor_height": 0.32,
    "monitor_low_stand_lift": 0.02,      # Bottom bezel Z = 0.78m
    "monitor_tilt_deg": 22.0,            # Top bezel Z = 0.78 + 0.32*cos(22) = 1.077m (0.10m below 1.18m eye!)
    "monitor_std_top_z": 1.22,           # Reference comparison for standard tall stand (blocks screen!)

    # Two column diameter variants for Stage 1 A/B comparison
    "column_variants": {
        "D060": {
            "shaft_diameter": 0.60,
            "oct_collar_flat": 0.86,
            "collar_top_z": 1.12,
            "flare_start_z": 3.05,
            "flare_end_z": 3.98,
            "flare_top_radius": 0.90,
            "outer_ring_diameter": 2.20,
            "inner_ring_diameter": 1.60,
            "ring_bottom_z": 3.98,
        },
        "D085": {
            "shaft_diameter": 0.85,
            "oct_collar_flat": 1.10,
            "collar_top_z": 1.12,
            "flare_start_z": 2.95,
            "flare_end_z": 3.96,
            "flare_top_radius": 1.10,
            "outer_ring_diameter": 2.60,
            "inner_ring_diameter": 1.90,
            "ring_bottom_z": 3.96,
        },
    },
    # Active default variant (recommended after comparison; both exported in GLB & blend)
    "default_column_variant": "D060",

    # Output paths
    "project_dir": r"C:\Users\Administrator\orca\workspaces\EduEquip\ai-lab-3d\frontend\lab-3d-ai",
    "shots_dir": r"C:\Users\Administrator\AppData\Local\Temp\eduequip-ai-stage01-shots",
}

# =============================================================================
# 3. SCENE & COLLECTION HELPERS
# =============================================================================
COMPASS_DIRS = {
    "N":  (0.0, 1.0),
    "NE": (math.sqrt(0.5), math.sqrt(0.5)),
    "E":  (1.0, 0.0),
    "SE": (math.sqrt(0.5), -math.sqrt(0.5)),
    "S":  (0.0, -1.0),
    "SW": (-math.sqrt(0.5), -math.sqrt(0.5)),
    "W":  (-1.0, 0.0),
    "NW": (-math.sqrt(0.5), math.sqrt(0.5)),
}


def reset_to_clean_scene(scene_name="AILab_Stage01_Blockout"):
    """Create a fresh empty scene in current Blender session without restarting."""
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)
    scene = bpy.context.scene
    scene.name = scene_name
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = 'METERS'
    return scene


def get_or_create_collection(name, parent=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def link_obj(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj


def make_material(name, rgba, roughness=0.65, metallic=0.0, alpha=1.0, emission_strength=0.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (rgba[0], rgba[1], rgba[2], 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha
    if emission_strength > 0.0 and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (rgba[0], rgba[1], rgba[2], 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    if alpha < 0.99:
        mat.blend_method = 'BLEND' if hasattr(mat, 'blend_method') else 'HASHED'
    return mat


def create_materials():
    """Uniform neutral greybox palette (Stage 1: clear volume distinction, no fine PBR)."""
    return {
        "floor":      make_material("Mat_Floor_MidGrey",     (0.50, 0.52, 0.55), roughness=0.68),
        "wall":       make_material("Mat_Wall_LightGrey",    (0.79, 0.81, 0.84), roughness=0.82),
        "wall_trim":  make_material("Mat_Wall_TechTrim",     (0.68, 0.72, 0.77), roughness=0.72),
        "ceiling":    make_material("Mat_Ceiling_SlateGrey", (0.28, 0.31, 0.37), roughness=0.88),
        "white":      make_material("Mat_Island_PureWhite",  (0.91, 0.92, 0.94), roughness=0.48),
        "dark":       make_material("Mat_DarkGrey_Curb",     (0.24, 0.27, 0.31), roughness=0.60),
        "equip":      make_material("Mat_Equip_PaleBlueGrey",(0.60, 0.69, 0.79), roughness=0.52),
        "equip_alt":  make_material("Mat_Equip_CoolMid",     (0.45, 0.53, 0.63), roughness=0.55),
        "screen":     make_material("Mat_Screen_DarkBlue",   (0.18, 0.25, 0.34), roughness=0.35),
        "light_slot": make_material("Mat_Accent_LightSlot",  (0.94, 0.98, 1.00), roughness=0.25, emission_strength=0.45),
        "glass":      make_material("Mat_Glass_Neutral",     (0.72, 0.82, 0.90), roughness=0.15, alpha=0.26),
        "blinds":     make_material("Mat_Blinds_OffWhite",   (0.86, 0.88, 0.91), roughness=0.75),
        "human":      make_material("Mat_Scale_Human",       (0.62, 0.57, 0.52), roughness=0.65),
    }


def add_box(name, center, size, mat, col, rot_z=0.0, rot_x=0.0, rot_y=0.0, parent=None, bevel=0.0):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=2, affect='EDGES', clamp_overlap=True)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(center)
    obj.rotation_euler = (rot_x, rot_y, rot_z)
    if mat:
        obj.data.materials.append(mat)
    link_obj(obj, col)
    if parent:
        obj.parent = parent
    return obj


def add_cylinder(name, center, radius, depth, mat, col, vertices=32, rot_x=0.0, rot_y=0.0, rot_z=0.0, parent=None):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=vertices,
        radius1=radius, radius2=radius, depth=depth
    )
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(center)
    obj.rotation_euler = (rot_x, rot_y, rot_z)
    if mat:
        obj.data.materials.append(mat)
    if vertices >= 24:
        for p in mesh.polygons:
            p.use_smooth = True
    link_obj(obj, col)
    if parent:
        obj.parent = parent
    return obj


def add_octagon_prism(name, center, flat_diameter, height, mat, col, parent=None):
    """Regular octagon with flat edges aligned to N, NE, E, SE, S, SW, W, NW."""
    a = flat_diameter / 2.0
    R = a / math.cos(math.pi / 8.0)
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    bot_verts = []
    top_verts = []
    hz = height / 2.0
    for i in range(8):
        ang = math.radians(i * 45.0 + 22.5)
        x = R * math.cos(ang)
        y = R * math.sin(ang)
        bot_verts.append(bm.verts.new((x, y, -hz)))
        top_verts.append(bm.verts.new((x, y, +hz)))
    bm.faces.new(list(reversed(bot_verts)))
    bm.faces.new(top_verts)
    for i in range(8):
        j = (i + 1) % 8
        bm.faces.new([bot_verts[i], bot_verts[j], top_verts[j], top_verts[i]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(center)
    if mat:
        obj.data.materials.append(mat)
    link_obj(obj, col)
    if parent:
        obj.parent = parent
    return obj


def add_sphere(name, center, radius, mat, col, segments=24, rings=14, parent=None):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=radius)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(center)
    if mat:
        obj.data.materials.append(mat)
    for p in mesh.polygons:
        p.use_smooth = True
    link_obj(obj, col)
    if parent:
        obj.parent = parent
    return obj


def add_revolved_profile(name, center_xy, profile_rz, mat, col, segments=48, parent=None):
    """Create a smooth surface of revolution from list of (radius, z) points."""
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    rings = []
    for r, z in profile_rz:
        ring = []
        for s in range(segments):
            ang = 2.0 * math.pi * s / segments
            ring.append(bm.verts.new((r * math.cos(ang), r * math.sin(ang), z)))
        rings.append(ring)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segments):
            sn = (s + 1) % segments
            bm.faces.new([r0[s], r0[sn], r1[sn], r1[s]])
    # Cap bottom and top
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector((center_xy[0], center_xy[1], 0.0))
    if mat:
        obj.data.materials.append(mat)
    for p in mesh.polygons:
        p.use_smooth = True
    link_obj(obj, col)
    if parent:
        obj.parent = parent
    return obj


def add_ring_annulus(name, center_xyz, r_inner, r_outer, height, mat, col, segments=48, parent=None):
    """Flat annular cylinder (hollow ring)."""
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    hz = height / 2.0
    bi, bo, ti, to = [], [], [], []
    for s in range(segments):
        ang = 2.0 * math.pi * s / segments
        ca, sa = math.cos(ang), math.sin(ang)
        bi.append(bm.verts.new((r_inner * ca, r_inner * sa, -hz)))
        bo.append(bm.verts.new((r_outer * ca, r_outer * sa, -hz)))
        ti.append(bm.verts.new((r_inner * ca, r_inner * sa, +hz)))
        to.append(bm.verts.new((r_outer * ca, r_outer * sa, +hz)))
    for s in range(segments):
        sn = (s + 1) % segments
        bm.faces.new([bo[s], bo[sn], to[sn], to[s]])  # outer wall
        bm.faces.new([bi[sn], bi[s], ti[s], ti[sn]])  # inner wall
        bm.faces.new([ti[s], to[s], to[sn], ti[sn]])  # top cap
        bm.faces.new([bi[sn], bo[sn], bo[s], bi[s]])  # bottom cap
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(center_xyz)
    if mat:
        obj.data.materials.append(mat)
    for p in mesh.polygons:
        p.use_smooth = True
    link_obj(obj, col)
    if parent:
        obj.parent = parent
    return obj


def add_empty(name, loc, col, parent=None):
    empty = bpy.data.objects.new(name, None)
    empty.location = Vector(loc)
    link_obj(empty, col)
    if parent:
        empty.parent = parent
    return empty


def add_tube_segment(name, p0, p1, radius, mat, col, parent=None):
    v0, v1 = Vector(p0), Vector(p1)
    dv = v1 - v0
    length = dv.length
    if length < 1e-4:
        return None
    mid = (v0 + v1) * 0.5
    quat = dv.normalized().to_track_quat('Z', 'Y')
    obj = add_cylinder(name, mid, radius, length, mat, col, vertices=12, parent=parent)
    obj.rotation_euler = quat.to_euler()
    return obj


# =============================================================================
# 4. ARCHITECTURAL SHELL (14.00 x 21.00 x 4.20 m) — LOCKED LEFT/RIGHT WALLS
# =============================================================================
def build_architecture(mats, cols):
    W = CONFIRMED_DECISIONS["room_width_x"]
    D = CONFIRMED_DECISIONS["room_depth_y"]
    H = CONFIRMED_DECISIONS["room_height_z"]
    T = CONFIRMED_DECISIONS["wall_thickness"]
    hw, hd = W / 2.0, D / 2.0

    col_arch = cols["Architecture"]
    root = add_empty("Architecture_Root", (0, 0, 0), col_arch)

    # Floor slab (Z in [-0.15, 0.00])
    add_box("Floor_Slab", (0, 0, -0.075), (W + 2 * T, D + 2 * T, 0.15), mats["floor"], col_arch, parent=root)

    # Subtle floor zone reference lines (flush strips 2mm thick for clean spatial reading)
    add_box("Floor_AxisStrip_L", (-1.50, 0.0, 0.001), (0.04, D - 1.0, 0.002), mats["wall_trim"], col_arch, parent=root)
    add_box("Floor_AxisStrip_R", (+1.50, 0.0, 0.001), (0.04, D - 1.0, 0.002), mats["wall_trim"], col_arch, parent=root)

    # North wall (solid structural wall, Y in [+10.50, +10.80])
    add_box("Wall_North_Solid", (0, hd + T / 2, H / 2), (W + 2 * T, T, H), mats["wall"], col_arch, parent=root)

    # South Entrance Wall (Y in [-10.80, -10.50]) with centered 2.00 x 2.40m doorway
    dw = CONFIRMED_DECISIONS["entrance_door_width"]
    dh = CONFIRMED_DECISIONS["entrance_door_height"]
    side_span = (W - dw) / 2.0
    add_box("Wall_South_Left", (-hw + side_span / 2 - T / 2, -hd - T / 2, H / 2), (side_span + T, T, H), mats["wall"], col_arch, parent=root)
    add_box("Wall_South_Right", (hw - side_span / 2 + T / 2, -hd - T / 2, H / 2), (side_span + T, T, H), mats["wall"], col_arch, parent=root)
    add_box("Wall_South_Header", (0, -hd - T / 2, dh + (H - dh) / 2), (dw, T, H - dh), mats["wall"], col_arch, parent=root)

    # Entrance double glass door frame & glass leaves (swung slightly inward 38 deg so foyer reads clearly)
    add_box("DoorFrame_L", (-dw / 2 + 0.03, -hd - 0.04, dh / 2), (0.06, 0.14, dh), mats["dark"], col_arch, parent=root)
    add_box("DoorFrame_R", (+dw / 2 - 0.03, -hd - 0.04, dh / 2), (0.06, 0.14, dh), mats["dark"], col_arch, parent=root)
    add_box("DoorFrame_Top", (0, -hd - 0.04, dh - 0.03), (dw, 0.14, 0.06), mats["dark"], col_arch, parent=root)
    leaf_w = dw / 2.0 - 0.05
    for sign, label in [(-1, "L"), (+1, "R")]:
        hinge = add_empty(f"DoorHinge_{label}", (sign * (dw / 2 - 0.04), -hd, 0), col_arch, parent=root)
        hinge.rotation_euler = (0, 0, sign * math.radians(-38.0))
        lx = -sign * (leaf_w / 2)
        add_box(f"DoorLeafGlass_{label}", (lx, 0, dh / 2), (leaf_w - 0.08, 0.02, dh - 0.12), mats["glass"], col_arch, parent=hinge)
        add_box(f"DoorLeafFrameTop_{label}", (lx, 0, dh - 0.05), (leaf_w, 0.045, 0.06), mats["white"], col_arch, parent=hinge)
        add_box(f"DoorLeafFrameBot_{label}", (lx, 0, 0.05), (leaf_w, 0.045, 0.10), mats["white"], col_arch, parent=hinge)
        add_box(f"DoorLeafFrameIn_{label}", (lx - sign * (leaf_w / 2 - 0.025), 0, dh / 2), (0.05, 0.045, dh - 0.06), mats["white"], col_arch, parent=hinge)
        add_box(f"DoorLeafFrameOut_{label}", (lx + sign * (leaf_w / 2 - 0.025), 0, dh / 2), (0.05, 0.045, dh - 0.06), mats["white"], col_arch, parent=hinge)
        add_cylinder(f"DoorHandle_{label}", (lx - sign * (leaf_w / 2 - 0.11), 0.05, 1.05), 0.015, 0.45, mats["dark"], col_arch, parent=hinge)

    # Low south wall dado/bench trim flanking entrance (matches Ref Img 00)
    add_box("SouthWall_Dado_L", (-4.05, -hd + 0.18, 0.24), (5.50, 0.36, 0.48), mats["white"], col_arch, parent=root)
    add_box("SouthWall_Dado_R", (+4.05, -hd + 0.18, 0.24), (5.50, 0.36, 0.48), mats["white"], col_arch, parent=root)

    # -------------------------------------------------------------------------
    # LEFT WALL (X = -7.00): LOCKED — Floor-to-ceiling windows + white blinds +
    # zigzag piers + low glass display cabinets underneath windows!
    # -------------------------------------------------------------------------
    sill_z = TENTATIVE_PARAMS["window_sill_z"]
    head_z = TENTATIVE_PARAMS["window_head_z"]
    win_h = head_z - sill_z
    cab_d = TENTATIVE_PARAMS["side_cabinet_depth"]
    low_h = TENTATIVE_PARAMS["left_low_cab_height"]

    # Window bays along Y (4 wide bays matching lab functional zones)
    win_bays = [
        (5.60, 9.20),
        (0.50, 4.40),
        (-4.80, -0.70),
        (-9.40, -6.00),
    ]
    # Continuous lower spandrel wall below sill & upper lintel beam above window head
    add_box("Wall_Left_Spandrel", (-hw - T / 2, 0, sill_z / 2), (T, D, sill_z), mats["wall"], col_arch, parent=root)
    add_box("Wall_Left_Header", (-hw - T / 2, 0, head_z + (H - head_z) / 2), (T, D, H - head_z), mats["wall"], col_arch, parent=root)

    # Solid wall piers between & beyond window bays
    pier_spans = [(-hd, win_bays[3][0])]
    for i in range(3, 0, -1):
        pier_spans.append((win_bays[i][1], win_bays[i - 1][0]))
    pier_spans.append((win_bays[0][1], hd))

    for idx, (y0, y1) in enumerate(pier_spans):
        yc = (y0 + y1) / 2.0
        yl = y1 - y0
        add_box(f"Wall_Left_Pier_{idx}", (-hw - T / 2, yc, sill_z + win_h / 2), (T, yl, win_h), mats["wall"], col_arch, parent=root)
        # Interior stepped pier pilaster with zigzag decorative groove (Ref Img 01/02)
        if 0 < idx < len(pier_spans) - 1:
            add_box(f"LeftPier_Pilaster_{idx}", (-hw + 0.06, yc, H / 2), (0.12, yl - 0.08, H), mats["white"], col_arch, parent=root)
            # Zigzag decorative vertical tech groove strips (2 lines per pier)
            for s_off in (-0.22, 0.22):
                for seg_i in range(5):
                    z0 = 0.60 + seg_i * 0.68
                    z1 = z0 + 0.50
                    y_shift = s_off + (0.06 if seg_i % 2 == 0 else -0.06)
                    add_box(f"LeftPier_ZigV_{idx}_{s_off:.2f}_{seg_i}", (-hw + 0.125, yc + y_shift, (z0 + z1) / 2), (0.015, 0.028, z1 - z0), mats["light_slot"], col_arch, parent=root)
                    if seg_i < 4:
                        add_box(f"LeftPier_ZigH_{idx}_{s_off:.2f}_{seg_i}", (-hw + 0.125, yc + s_off, z1 + 0.09), (0.015, 0.14, 0.028), mats["light_slot"], col_arch, parent=root)

    # Window glass, mullions, white Venetian blinds, and low glass cabinets under each window bay
    for b_idx, (y0, y1) in enumerate(win_bays):
        yc = (y0 + y1) / 2.0
        yl = y1 - y0
        # Glazing plane
        add_box(f"Window_Glass_{b_idx}", (-hw - 0.08, yc, sill_z + win_h / 2), (0.02, yl - 0.04, win_h - 0.04), mats["glass"], col_arch, parent=root)
        # Perimeter mullions + 2 intermediate vertical mullions
        add_box(f"Window_SillFrame_{b_idx}", (-hw - 0.04, yc, sill_z + 0.03), (0.12, yl, 0.06), mats["wall_trim"], col_arch, parent=root)
        add_box(f"Window_HeadFrame_{b_idx}", (-hw - 0.04, yc, head_z - 0.03), (0.12, yl, 0.06), mats["wall_trim"], col_arch, parent=root)
        for m_frac in (0.0, 0.33, 0.67, 1.0):
            my = y0 + yl * m_frac
            add_box(f"Window_Mullion_{b_idx}_{m_frac:.2f}", (-hw - 0.04, my, sill_z + win_h / 2), (0.08, 0.055, win_h), mats["wall_trim"], col_arch, parent=root)
        # White Venetian blinds placeholder (drawn from top head_z=3.85 down to Z=1.75, leaving bright lower strip!)
        blind_bot = 1.75
        blind_h = head_z - blind_bot
        add_box(f"Window_BlindsHead_{b_idx}", (-hw - 0.01, yc, head_z - 0.06), (0.05, yl - 0.08, 0.05), mats["white"], col_arch, parent=root)
        # Slatted Venetian blind massing (14 horizontal louvers for crisp silhouette)
        n_slats = 14
        for si in range(n_slats):
            sz = blind_bot + (si + 0.5) * (blind_h / n_slats)
            add_box(f"Window_BlindSlat_{b_idx}_{si}", (-hw - 0.01, yc, sz), (0.035, yl - 0.12, 0.025), mats["blinds"], col_arch, parent=root, rot_y=math.radians(18))

        # Low transparent glass display cabinet UNDER window (Z in [0.00, 0.86], strictly below 0.95m sill!)
        cab_len = yl - 0.20
        base_h = 0.50
        glass_h = low_h - base_h
        add_box(f"LeftLowCab_Base_{b_idx}", (-hw + cab_d / 2, yc, base_h / 2), (cab_d, cab_len, base_h), mats["white"], col_arch, parent=root)
        add_box(f"LeftLowCab_Plinth_{b_idx}", (-hw + cab_d / 2 - 0.03, yc, 0.04), (cab_d - 0.06, cab_len - 0.06, 0.08), mats["dark"], col_arch, parent=root)
        # Glass showcase hood (transparent box + slim top/corner frame)
        add_box(f"LeftLowCab_Glass_{b_idx}", (-hw + cab_d / 2, yc, base_h + glass_h / 2), (cab_d - 0.02, cab_len - 0.02, glass_h), mats["glass"], col_arch, parent=root)
        add_box(f"LeftLowCab_TopTrim_{b_idx}", (-hw + cab_d / 2, yc, low_h + 0.01), (cab_d, cab_len, 0.02), mats["white"], col_arch, parent=root)
        # Small greybox exhibit placeholders inside each low showcase (drone / rover / sensor module)
        for ex_i in (-1, 0, 1):
            ey = yc + ex_i * (cab_len * 0.28)
            add_box(f"LeftLowCab_Exhibit_{b_idx}_{ex_i}", (-hw + cab_d / 2, ey, base_h + 0.12), (0.20, 0.26, 0.20), mats["equip"], col_arch, parent=root)

    # -------------------------------------------------------------------------
    # RIGHT WALL (X = +7.00): LOCKED — Blue-white tech display wall +
    # recessed/embedded glass display cabinets!
    # -------------------------------------------------------------------------
    add_box("Wall_Right_Solid", (hw + T / 2, 0, H / 2), (T, D, H), mats["wall"], col_arch, parent=root)

    # Continuous architectural tech display wall feature lining (X in [+6.55, +7.00], depth = 0.45m)
    # Recessed showcase bays cut cleanly into the 0.45m wall lining
    right_cab_bays = [
        (5.60, 8.80),    # Bay 0 (front AI showcase)
        (0.60, 3.80),    # Bay 1 (mid AI hardware showcase)
        (-4.80, -1.60),  # Bay 2 (robotics/autonomous showcase)
        (-9.20, -6.40),  # Bay 3 (entrance showcase)
    ]
    # Wall piers/tech graphic panels between recessed glass cabinets
    r_panels = [(-hd, right_cab_bays[3][0])]
    for i in range(3, 0, -1):
        r_panels.append((right_cab_bays[i][1], right_cab_bays[i - 1][0]))
    r_panels.append((right_cab_bays[0][1], hd))

    # Top cornice fascia & bottom plinth running along Right wall
    add_box("RightWall_TopFascia", (hw - cab_d / 2, 0, H - 0.35), (cab_d, D, 0.70), mats["white"], col_arch, parent=root)
    add_box("RightWall_LightSlot", (hw - cab_d - 0.005, 0, H - 0.70), (0.02, D - 0.40, 0.035), mats["light_slot"], col_arch, parent=root)

    for p_idx, (y0, y1) in enumerate(r_panels):
        yc = (y0 + y1) / 2.0
        yl = y1 - y0
        if yl < 0.2:
            continue
        add_box(f"RightTechPanel_{p_idx}", (hw - cab_d / 2, yc, (H - 0.70) / 2), (cab_d, yl, H - 0.70), mats["white"], col_arch, parent=root)
        # Subtle blue-grey tech graphic display panel relief on front face (X = +6.55)
        if yl > 1.0:
            add_box(f"RightTechGraphic_{p_idx}", (hw - cab_d - 0.015, yc, 2.05), (0.03, yl - 0.35, 1.85), mats["equip"], col_arch, parent=root)
            add_box(f"RightTechLineTop_{p_idx}", (hw - cab_d - 0.02, yc, 3.05), (0.02, yl - 0.20, 0.04), mats["light_slot"], col_arch, parent=root)
            add_box(f"RightTechLineBot_{p_idx}", (hw - cab_d - 0.02, yc, 1.02), (0.02, yl - 0.20, 0.04), mats["light_slot"], col_arch, parent=root)

    # Recessed glass display cabinets (embedded flush into X in [+6.55, +7.00])
    for c_idx, (y0, y1) in enumerate(right_cab_bays):
        yc = (y0 + y1) / 2.0
        yl = y1 - y0
        # Lower solid cabinet storage base (Z in [0.00, 0.75])
        add_box(f"RightCab_Base_{c_idx}", (hw - cab_d / 2, yc, 0.375), (cab_d, yl, 0.75), mats["white"], col_arch, parent=root)
        # Recessed back panel inside niche (X = +6.96)
        add_box(f"RightCab_Back_{c_idx}", (hw - 0.03, yc, 2.12), (0.06, yl, 2.75), mats["wall_trim"], col_arch, parent=root)
        # Glass front door plane flush at X = +6.57
        add_box(f"RightCab_Glass_{c_idx}", (hw - cab_d + 0.02, yc, 2.12), (0.02, yl - 0.08, 2.66), mats["glass"], col_arch, parent=root)
        # 3 interior shelves + greybox exhibits
        for sh_z in (1.30, 1.95, 2.60):
            add_box(f"RightCab_Shelf_{c_idx}_{sh_z:.2f}", (hw - cab_d / 2 + 0.02, yc, sh_z), (cab_d - 0.08, yl - 0.06, 0.03), mats["white"], col_arch, parent=root)
            for ex_i in (-1, 0, 1):
                ey = yc + ex_i * (yl * 0.28)
                add_box(f"RightCab_Prop_{c_idx}_{sh_z:.2f}_{ex_i}", (hw - cab_d / 2 + 0.04, ey, sh_z + 0.16), (0.22, 0.34, 0.26), mats["equip_alt"], col_arch, parent=root)

    return root


# =============================================================================
# 5. FRONT TEACHING WALL & CURVED TEACHER PODIUM (Y = +10.50 -> +8.10)
# =============================================================================
def build_front_teaching_zone(mats, cols):
    col_teach = cols["Teaching_Zone"]
    root = add_empty("Teaching_Zone_Root", (0, 0, 0), col_teach)

    hd = CONFIRMED_DECISIONS["room_depth_y"] / 2.0
    H = CONFIRMED_DECISIONS["room_height_z"]
    fd = TENTATIVE_PARAMS["front_feature_wall_depth"]
    y_front = hd - fd  # +10.15

    # Feature wall backing (leaves 0.35m recess structure)
    add_box("FrontWall_Backing", (0, hd - fd / 2, H / 2), (13.10, fd, H), mats["wall"], col_teach, parent=root)

    # Smart Teaching Screen (5.60m W x 1.65m H, bottom Z = 1.38m -> Z in [1.38, 3.03])
    sw = CONFIRMED_DECISIONS["teaching_screen_width"]
    sh = CONFIRMED_DECISIONS["teaching_screen_height"]
    sb = TENTATIVE_PARAMS["teaching_screen_bottom_z"]
    sc_z = sb + sh / 2.0

    # Recessed outer bezel & active display surface
    add_box("TeachingScreen_Bezel", (0, y_front - 0.01, sc_z), (sw + 0.16, 0.08, sh + 0.16), mats["dark"], col_teach, parent=root)
    add_box("TeachingScreen_Panel", (0, y_front - 0.04, sc_z), (sw, 0.03, sh), mats["screen"], col_teach, parent=root)

    # Concentric pill/oval decorative tech halo rings flanking the teaching screen (Ref Img 00)
    for r_idx, (rw, rh, d_off, mat_k) in enumerate([
        (6.45, 2.06, 0.05, "light_slot"),
        (7.35, 2.50, 0.04, "white"),
    ]):
        # Build pill-shaped horizontal contour (top bar, bottom bar, left/right curved end arcs)
        straight = rw - rh
        arc_r = rh / 2.0
        tube_r = 0.035 if mat_k == "light_slot" else 0.075
        pts = []
        n_arc = 14
        # Right semicircle
        for i in range(n_arc + 1):
            ang = -math.pi / 2 + math.pi * i / n_arc
            pts.append((straight / 2 + arc_r * math.cos(ang), y_front - d_off, sc_z + arc_r * math.sin(ang)))
        # Left semicircle
        for i in range(n_arc + 1):
            ang = math.pi / 2 + math.pi * i / n_arc
            pts.append((-straight / 2 + arc_r * math.cos(ang), y_front - d_off, sc_z + arc_r * math.sin(ang)))
        for i in range(len(pts)):
            p0 = pts[i]
            p1 = pts[(i + 1) % len(pts)]
            add_tube_segment(f"FrontHalo_{r_idx}_{i}", p0, p1, tube_r, mats[mat_k], col_teach, parent=root)

    # Side stepped vertical tech decorative light-strip grooves on front wall (X = +/-4.4, +/-5.2)
    for sign in (-1, +1):
        for gx in (4.35, 5.15):
            add_box(f"FrontWall_Strip_{sign}_{gx:.2f}", (sign * gx, y_front - 0.02, 2.20), (0.04, 0.04, 3.10), mats["light_slot"], col_teach, parent=root)
        # NW / NE corner cabinets (1.05 x 0.55 x 1.05m)
        add_box(f"FrontCornerCab_{sign}", (sign * 6.02, y_front - 0.28, 0.525), (1.05, 0.56, 1.05), mats["white"], col_teach, parent=root)

    # Curved-corner Tech Teacher Podium (2.80 x 0.85 x 0.90m)
    pw = CONFIRMED_DECISIONS["podium_width"]
    pd = CONFIRMED_DECISIONS["podium_depth"]
    ph = CONFIRMED_DECISIONS["podium_height"]
    py = TENTATIVE_PARAMS["podium_center_y"]

    # Main podium body with soft beveled vertical corners + recessed dark kick-base + cantilevered top
    add_box("TeacherPodium_Base", (0, py, 0.06), (pw - 0.20, pd - 0.14, 0.12), mats["dark"], col_teach, parent=root, bevel=0.03)
    add_box("TeacherPodium_Body", (0, py, 0.12 + (ph - 0.20) / 2), (pw - 0.08, pd - 0.06, ph - 0.20), mats["white"], col_teach, parent=root, bevel=0.14)
    add_box("TeacherPodium_Top", (0, py, ph - 0.04), (pw, pd, 0.08), mats["white"], col_teach, parent=root, bevel=0.04)
    add_box("TeacherPodium_LightLine", (0, py - pd / 2 - 0.005, ph - 0.09), (pw - 0.24, 0.02, 0.025), mats["light_slot"], col_teach, parent=root)
    # Teacher podium monitor (low-profile tilted)
    add_box("TeacherPodium_Monitor", (0, py - 0.12, ph + 0.16), (0.56, 0.04, 0.32), mats["screen"], col_teach, rot_x=math.radians(20), parent=root)
    add_box("TeacherPodium_Stand", (0, py - 0.10, ph + 0.04), (0.16, 0.12, 0.08), mats["dark"], col_teach, parent=root)

    # Teacher ergonomic chair behind podium (Y = +9.45)
    build_ergonomic_chair("TeacherChair", (0.0, 9.45), math.pi, mats, col_teach, parent=root)

    return root


# =============================================================================
# 6. ERGONOMIC 5-STAR SWIVEL CHAIR & 24" LOW-PROFILE WORKSTATION HELPERS
# =============================================================================
def build_ergonomic_chair(name, xy, facing_angle_z, mats, col, parent=None):
    """
    Ergonomic 5-star swivel chair blockout:
    - Seat height = 0.45m, backrest top = 0.86m, depth ~0.48m, 5-star wheeled base radius ~0.28m.
    - facing_angle_z: direction chair front faces (0 = +Y, pi/2 = -X, etc.; standard Blender Z-rot where local +Y is front).
    """
    root = add_empty(name, (xy[0], xy[1], 0.0), col, parent=parent)
    root.rotation_euler = (0, 0, facing_angle_z)

    seat_z = TENTATIVE_PARAMS["chair_seat_z"]
    back_z = TENTATIVE_PARAMS["chair_back_top_z"]

    # 5-star legs + caster wheels
    add_cylinder(f"{name}_GasLift", (0, 0, seat_z / 2 + 0.03), 0.026, seat_z - 0.08, mats["dark"], col, vertices=12, parent=root)
    for k in range(5):
        ang = math.radians(k * 72.0)
        ex, ey = 0.27 * math.sin(ang), 0.27 * math.cos(ang)
        add_tube_segment(f"{name}_Leg_{k}", (0, 0, 0.09), (ex, ey, 0.055), 0.015, mats["equip_alt"], col, parent=root)
        add_cylinder(f"{name}_Wheel_{k}", (ex, ey, 0.025), 0.024, 0.028, mats["dark"], col, vertices=10, parent=root)

    # Seat cushion (0.44 x 0.44 x 0.05m)
    add_box(f"{name}_Seat", (0, 0.02, seat_z), (0.44, 0.44, 0.055), mats["white"], col, parent=root, bevel=0.02)

    # Open-frame ergonomic backrest (matches Ref Img 01/02/03 curved cutout silhouette)
    bk_y = -0.20
    add_box(f"{name}_BackSpineL", (-0.17, bk_y, (seat_z + back_z) / 2), (0.06, 0.04, back_z - seat_z), mats["white"], col, rot_x=math.radians(-8), parent=root)
    add_box(f"{name}_BackSpineR", (+0.17, bk_y, (seat_z + back_z) / 2), (0.06, 0.04, back_z - seat_z), mats["white"], col, rot_x=math.radians(-8), parent=root)
    add_box(f"{name}_BackTopBar", (0, bk_y - 0.025, back_z - 0.05), (0.40, 0.045, 0.11), mats["white"], col, rot_x=math.radians(-8), parent=root, bevel=0.015)
    add_box(f"{name}_BackLumbar", (0, bk_y - 0.005, seat_z + 0.11), (0.36, 0.04, 0.09), mats["white"], col, rot_x=math.radians(-6), parent=root)
    return root


# =============================================================================
# 7. 4 OCTAGONAL LAB ISLANDS + 24 WORKSTATIONS + DUAL COLUMN VARIANTS (0.60 vs 0.85)
# =============================================================================
def get_island_specs():
    cx = TENTATIVE_PARAMS["island_col_x"]
    yf = TENTATIVE_PARAMS["island_front_y"]
    yr = TENTATIVE_PARAMS["island_rear_y"]
    # Seat faces strictly exclude the 2 column-shadowed faces behind each column (S & SW on Left; S & SE on Right)
    return [
        {"id": "Front_L", "center": (-cx, yf), "seats": ["NW", "N", "NE", "E", "SE", "W"], "equip_faces": ["S", "SW"]},
        {"id": "Front_R", "center": (+cx, yf), "seats": ["NE", "N", "NW", "W", "SW", "E"], "equip_faces": ["S", "SE"]},
        {"id": "Rear_L",  "center": (-cx, yr), "seats": ["NW", "N", "NE", "E", "SE", "W"], "equip_faces": ["S", "SW"]},
        {"id": "Rear_R",  "center": (+cx, yr), "seats": ["NE", "N", "NW", "W", "SW", "E"], "equip_faces": ["S", "SE"]},
    ]


def build_octagonal_islands(mats, cols):
    col_isl = cols["Lab_Islands"]
    root = add_empty("Lab_Islands_Root", (0, 0, 0), col_isl)

    D_flat = TENTATIVE_PARAMS["island_flat_diameter"]
    a = D_flat / 2.0  # 1.50m
    th = CONFIRMED_DECISIONS["island_table_height"]  # 0.76m
    pullout = TENTATIVE_PARAMS["chair_pullout_audit"]  # 0.65m

    mon_w = TENTATIVE_PARAMS["monitor_width"]
    mon_h = TENTATIVE_PARAMS["monitor_height"]
    mon_lift = TENTATIVE_PARAMS["monitor_low_stand_lift"]
    mon_tilt = math.radians(TENTATIVE_PARAMS["monitor_tilt_deg"])
    mon_vert_h = mon_h * math.cos(mon_tilt)

    for spec in get_island_specs():
        cx, cy = spec["center"]
        iid = spec["id"]
        i_root = add_empty(f"Island_{iid}", (cx, cy, 0.0), col_isl, parent=root)

        # Octagonal tabletop (Z in [0.69, 0.76]) + edge accent recess strip
        add_octagon_prism(f"{iid}_TableTop", (0, 0, th - 0.035), D_flat, 0.07, mats["white"], col_isl, parent=i_root)
        add_octagon_prism(f"{iid}_EdgeLightGroove", (0, 0, th - 0.035), D_flat + 0.008, 0.022, mats["light_slot"], col_isl, parent=i_root)

        # Recessed central octagonal structural pedestal (leaves 0.45m knee clearance all around!)
        add_octagon_prism(f"{iid}_UnderPedestal", (0, 0, (th - 0.07) / 2), D_flat - 0.90, th - 0.07, mats["wall_trim"], col_isl, parent=i_root)

        # Under-desk 3-drawer structural pedestals on 4 alternating corner ribs (matches Ref Img 01/03)
        for d_ang_deg in (22.5, 112.5, 202.5, 292.5):
            rad = math.radians(d_ang_deg)
            dx = (a - 0.34) * math.cos(rad)
            dy = (a - 0.34) * math.sin(rad)
            add_box(f"{iid}_DrawerUnit_{d_ang_deg:.1f}", (dx, dy, (th - 0.07) / 2), (0.42, 0.48, th - 0.08), mats["wall"], col_isl, rot_z=rad, parent=i_root)

        # 6 Student Workstations (pulled-out chair + low-profile tilted 24" monitor + keyboard)
        for face in spec["seats"]:
            nx, ny = COMPASS_DIRS[face]
            # Direction facing INWARD toward island center (-nx, -ny)
            inward_rot = math.atan2(-(-nx), -ny)  # local +Y points along (-nx, -ny)
            # Chair center positioned so backmost edge (0.24m behind chair center) is at a + pullout = 2.15m
            chair_r = a + pullout - 0.24
            build_ergonomic_chair(f"{iid}_Chair_{face}", (nx * chair_r, ny * chair_r), inward_rot, mats, col_isl, parent=i_root)

            # Keyboard at 0.24m inside flat edge
            kb_r = a - 0.24
            add_box(f"{iid}_KB_{face}", (nx * kb_r, ny * kb_r, th + 0.012), (0.44, 0.14, 0.022), mats["dark"], col_isl, rot_z=inward_rot, parent=i_root)

            # Real 24" 16:9 low-profile tilted monitor (0.54 x 0.32m, tilted 22 deg back, top Z = 1.077m!)
            mon_r = a - 0.56
            mon_cz = th + mon_lift + mon_vert_h / 2.0
            # Stand base
            add_box(f"{iid}_MonBase_{face}", (nx * (mon_r - 0.03), ny * (mon_r - 0.03), th + 0.015), (0.22, 0.15, 0.025), mats["dark"], col_isl, rot_z=inward_rot, parent=i_root)
            # Monitor panel (tilted away from student, i.e., local +X rotation)
            mon_empty = add_empty(f"{iid}_MonPivot_{face}", (nx * mon_r, ny * mon_r, mon_cz), col_isl, parent=i_root)
            mon_empty.rotation_euler = (0, 0, inward_rot)
            add_box(f"{iid}_MonBezel_{face}", (0, 0, 0), (mon_w, 0.032, mon_h), mats["equip_alt"], col_isl, rot_x=-mon_tilt, parent=mon_empty)
            add_box(f"{iid}_MonScreen_{face}", (0, -0.017, 0), (mon_w - 0.025, 0.008, mon_h - 0.025), mats["screen"], col_isl, rot_x=-mon_tilt, parent=mon_empty)

        # 2 Equipment Faces (in column shadow: AI Experiment Box + AI Compute All-in-One placeholder!)
        eq_faces = spec["equip_faces"]
        # Face 0: AI Experiment Box (low briefcase-style kit with open lid/display placeholder)
        nx0, ny0 = COMPASS_DIRS[eq_faces[0]]
        rot0 = math.atan2(-(-nx0), -ny0)
        er0 = a - 0.42
        add_box(f"{iid}_AIExpBox_{eq_faces[0]}", (nx0 * er0, ny0 * er0, th + 0.08), (0.50, 0.36, 0.16), mats["equip"], col_isl, rot_z=rot0, parent=i_root)
        add_box(f"{iid}_AIExpPanel_{eq_faces[0]}", (nx0 * (er0 - 0.08), ny0 * (er0 - 0.08), th + 0.18), (0.44, 0.03, 0.18), mats["screen"], col_isl, rot_z=rot0, rot_x=math.radians(20), parent=i_root)

        # Face 1: AI Compute All-in-One Workstation placeholder (compact desktop AI compute tower + status screen)
        nx1, ny1 = COMPASS_DIRS[eq_faces[1]]
        rot1 = math.atan2(-(-nx1), -ny1)
        er1 = a - 0.45
        add_box(f"{iid}_AIComputeUnit_{eq_faces[1]}", (nx1 * er1, ny1 * er1, th + 0.19), (0.28, 0.38, 0.38), mats["equip_alt"], col_isl, rot_z=rot1, parent=i_root)
        add_box(f"{iid}_AIComputeVent_{eq_faces[1]}", (nx1 * (er1 + 0.14), ny1 * (er1 + 0.14), th + 0.24), (0.22, 0.03, 0.20), mats["light_slot"], col_isl, rot_z=rot1, parent=i_root)

    return root


def build_column_variant(variant_key, mats, cols):
    """Build 4 integrated tech columns with octagonal collar, smooth trumpet flare, & double ceiling halo rings."""
    cfg = TENTATIVE_PARAMS["column_variants"][variant_key]
    col_name = f"Columns_{variant_key}"
    col = cols[col_name]
    root = add_empty(f"Columns_{variant_key}_Root", (0, 0, 0), col)

    H = CONFIRMED_DECISIONS["room_height_z"]
    th = CONFIRMED_DECISIONS["island_table_height"]
    r_shaft = cfg["shaft_diameter"] / 2.0
    z_col_bot = cfg["collar_top_z"]
    z_flare0 = cfg["flare_start_z"]
    z_flare1 = cfg["flare_end_z"]
    r_flare1 = cfg["flare_top_radius"]
    r_ring_out = cfg["outer_ring_diameter"] / 2.0
    r_ring_in = cfg["inner_ring_diameter"] / 2.0
    z_ring_bot = cfg["ring_bottom_z"]
    ring_h = H - z_ring_bot

    # Build smooth concave trumpet profile (revolved smooth cubic ease-in curve, NO hard cone!)
    profile = [(r_shaft, 0.0), (r_shaft, z_flare0)]
    n_steps = 16
    for i in range(1, n_steps + 1):
        u = i / n_steps
        # Concave quarter-ellipse / smooth exponential flare matching Ref Img 01/02/03
        # Tangent is vertical at u=0, flares smoothly outward toward horizontal at u=1!
        z = z_flare0 + (z_flare1 - z_flare0) * math.sin(u * math.pi / 2.0)
        r = r_shaft + (r_flare1 - r_shaft) * (1.0 - math.cos(u * math.pi / 2.0)) ** 1.35
        profile.append((r, z))
    profile.append((r_flare1, H))

    for spec in get_island_specs():
        cx, cy = spec["center"]
        iid = spec["id"]
        c_root = add_empty(f"Col_{variant_key}_{iid}", (cx, cy, 0.0), col, parent=root)

        # Octagonal base collar sitting atop the 0.76m tabletop (Z in [0.76, 1.12])
        collar_h = z_col_bot - th
        add_octagon_prism(f"ColCollar_{variant_key}_{iid}", (0, 0, th + collar_h / 2), cfg["oct_collar_flat"], collar_h, mats["white"], col, parent=c_root)
        add_octagon_prism(f"ColCollarRim_{variant_key}_{iid}", (0, 0, z_col_bot - 0.015), cfg["oct_collar_flat"] + 0.016, 0.025, mats["light_slot"], col, parent=c_root)

        # Smooth revolved shaft + concave trumpet capital
        add_revolved_profile(f"ColShaftFlare_{variant_key}_{iid}", (0, 0), profile, mats["white"], col, segments=48, parent=c_root)

        # Double-layer circular halo light ring flush at ceiling Z = 4.20m (Ref Img 01/02/03)
        # Sculpted white outer bezel drum
        add_ring_annulus(f"ColRingOuter_{variant_key}_{iid}", (0, 0, z_ring_bot + ring_h / 2), r_ring_out - 0.14, r_ring_out, ring_h, mats["white"], col, segments=56, parent=c_root)
        # Outer luminous ring groove (visible on underside)
        add_ring_annulus(f"ColLightOuter_{variant_key}_{iid}", (0, 0, z_ring_bot + 0.025), r_ring_out - 0.22, r_ring_out - 0.13, 0.05, mats["light_slot"], col, segments=56, parent=c_root)
        # White mid-soffit ring band between outer and inner light slots
        add_ring_annulus(f"ColRingMidWhite_{variant_key}_{iid}", (0, 0, z_ring_bot + ring_h / 2 + 0.02), r_ring_in + 0.04, r_ring_out - 0.22, ring_h - 0.04, mats["white"], col, segments=56, parent=c_root)
        # Inner luminous ring groove (visible on underside)
        add_ring_annulus(f"ColLightInner_{variant_key}_{iid}", (0, 0, z_ring_bot + 0.025), r_ring_in - 0.04, r_ring_in + 0.04, 0.05, mats["light_slot"], col, segments=48, parent=c_root)
        # Dark slim recessed shadow cove right where trumpet meets inner ring
        add_ring_annulus(f"ColRingCove_{variant_key}_{iid}", (0, 0, H - 0.05), r_flare1 - 0.02, r_ring_in - 0.04, 0.10, mats["dark"], col, segments=48, parent=c_root)

    return root


# =============================================================================
# 8. MID-REAR & ENTRANCE FOUR CORE FUNCTIONAL ZONES (NO COLUMNS OVERHEAD)
# =============================================================================
def build_sandboxes_and_entrance_zones(mats, cols):
    col_fn = cols["Functional_Zones"]
    root = add_empty("Functional_Zones_Root", (0, 0, 0), col_fn)

    sb_w = CONFIRMED_DECISIONS["sandbox_width_x"]
    sb_d = CONFIRMED_DECISIONS["sandbox_depth_y"]
    sb_h = CONFIRMED_DECISIONS["sandbox_height_z"]
    sb_cx = TENTATIVE_PARAMS["sandbox_center_x"]
    sb_cy = TENTATIVE_PARAMS["sandbox_center_y"]

    # -------------------------------------------------------------------------
    # A. Left Mid-Rear: Robotics Competition Sandbox (3.60 x 3.00 x 0.45 m)
    # -------------------------------------------------------------------------
    rc_root = add_empty("Robotics_Competition_Sandbox", (-sb_cx, sb_cy, 0.0), col_fn, parent=root)
    # Recessed dark plinth (Z in [0.00, 0.16]) + floating LED-slot base + arena deck (Z = 0.32m)
    add_box("RC_Plinth", (0, 0, 0.08), (sb_w - 0.34, sb_d - 0.34, 0.16), mats["dark"], col_fn, parent=rc_root)
    add_box("RC_BaseLight", (0, 0, 0.165), (sb_w - 0.30, sb_d - 0.30, 0.02), mats["light_slot"], col_fn, parent=rc_root)
    add_box("RC_Deck", (0, 0, 0.24), (sb_w, sb_d, 0.16), mats["wall"], col_fn, parent=rc_root)
    # Thick beveled perimeter curb walls (Z in [0.32, 0.45])
    curb_t = 0.14
    curb_h = sb_h - 0.32
    add_box("RC_Curb_N", (0, sb_d / 2 - curb_t / 2, 0.32 + curb_h / 2), (sb_w, curb_t, curb_h), mats["dark"], col_fn, parent=rc_root, bevel=0.02)
    add_box("RC_Curb_S", (0, -sb_d / 2 + curb_t / 2, 0.32 + curb_h / 2), (sb_w, curb_t, curb_h), mats["dark"], col_fn, parent=rc_root, bevel=0.02)
    add_box("RC_Curb_W", (-sb_w / 2 + curb_t / 2, 0, 0.32 + curb_h / 2), (curb_t, sb_d - 2 * curb_t, curb_h), mats["dark"], col_fn, parent=rc_root, bevel=0.02)
    add_box("RC_Curb_E", (+sb_w / 2 - curb_t / 2, 0, 0.32 + curb_h / 2), (curb_t, sb_d - 2 * curb_t, curb_h), mats["dark"], col_fn, parent=rc_root, bevel=0.02)

    # Internal labyrinth obstacle walls, ramp, mission tower, and 2 competition rovers (Ref Img 00/02)
    z0 = 0.32
    add_box("RC_Wall_1", (-0.85, 0.40, z0 + 0.14), (0.28, 1.25, 0.28), mats["wall_trim"], col_fn, parent=rc_root)
    add_box("RC_Wall_2", (-0.10, 0.72, z0 + 0.14), (1.35, 0.28, 0.28), mats["wall_trim"], col_fn, parent=rc_root)
    add_box("RC_Wall_3", (+0.75, 0.15, z0 + 0.14), (0.28, 1.15, 0.28), mats["wall_trim"], col_fn, parent=rc_root)
    add_box("RC_Wall_4", (+0.15, -0.68, z0 + 0.13), (1.10, 0.28, 0.26), mats["wall_trim"], col_fn, parent=rc_root)
    # Angled ramp block
    add_box("RC_Ramp", (-0.42, -0.25, z0 + 0.08), (0.65, 0.40, 0.16), mats["equip_alt"], col_fn, rot_y=math.radians(14), parent=rc_root)
    # Mission scoring tower (tapered blockout in SE corner)
    add_box("RC_MissionTowerBase", (+1.15, -0.92, z0 + 0.22), (0.42, 0.42, 0.44), mats["dark"], col_fn, parent=rc_root, bevel=0.04)
    add_box("RC_MissionTowerTop", (+1.15, -0.92, z0 + 0.48), (0.28, 0.28, 0.14), mats["equip"], col_fn, parent=rc_root)
    # 2 Competition rover blockouts
    for r_idx, (rx, ry, rz_rot) in enumerate([(-0.15, -0.18, 0.55), (+0.85, +0.92, -0.65)]):
        add_box(f"RC_RoverBody_{r_idx}", (rx, ry, z0 + 0.11), (0.38, 0.28, 0.14), mats["equip"], col_fn, rot_z=rz_rot, parent=rc_root)
        add_box(f"RC_RoverTurret_{r_idx}", (rx, ry, z0 + 0.22), (0.20, 0.18, 0.10), mats["dark"], col_fn, rot_z=rz_rot, parent=rc_root)

    # -------------------------------------------------------------------------
    # B. Right Mid-Rear: Autonomous Driving Sandbox (3.60 x 3.00 x 0.45 m)
    # -------------------------------------------------------------------------
    ad_root = add_empty("Autonomous_Driving_Sandbox", (+sb_cx, sb_cy, 0.0), col_fn, parent=root)
    add_box("AD_Plinth", (0, 0, 0.08), (sb_w - 0.34, sb_d - 0.34, 0.16), mats["dark"], col_fn, parent=ad_root)
    add_box("AD_BaseLight", (0, 0, 0.165), (sb_w - 0.30, sb_d - 0.30, 0.02), mats["light_slot"], col_fn, parent=ad_root)
    add_box("AD_Deck", (0, 0, 0.25), (sb_w, sb_d, 0.18), mats["white"], col_fn, parent=ad_root)
    # Low perimeter rim (Z in [0.34, 0.45])
    rim_t = 0.10
    rim_h = sb_h - 0.34
    add_box("AD_Rim_N", (0, sb_d / 2 - rim_t / 2, 0.34 + rim_h / 2), (sb_w, rim_t, rim_h), mats["wall_trim"], col_fn, parent=ad_root)
    add_box("AD_Rim_S", (0, -sb_d / 2 + rim_t / 2, 0.34 + rim_h / 2), (sb_w, rim_t, rim_h), mats["wall_trim"], col_fn, parent=ad_root)
    add_box("AD_Rim_W", (-sb_w / 2 + rim_t / 2, 0, 0.34 + rim_h / 2), (rim_t, sb_d - 2 * rim_t, rim_h), mats["wall_trim"], col_fn, parent=ad_root)
    add_box("AD_Rim_E", (+sb_w / 2 - rim_t / 2, 0, 0.34 + rim_h / 2), (rim_t, sb_d - 2 * rim_t, rim_h), mats["wall_trim"], col_fn, parent=ad_root)

    # Dual-lane asphalt road loop (raised slightly at Z = 0.345m)
    z_rd = 0.35
    add_box("AD_RoadOuter", (0, 0, z_rd), (3.10, 2.50, 0.02), mats["dark"], col_fn, parent=ad_root, bevel=0.35)
    add_box("AD_CentralIsland", (0, 0, z_rd + 0.02), (1.75, 1.20, 0.05), mats["wall"], col_fn, parent=ad_root, bevel=0.18)
    # Zebra crosswalk stripes (4 crossings: N, S, E, W)
    for (cx_z, cy_z, horiz) in [(0, 0.92, True), (0, -0.92, True), (-1.20, 0, False), (+1.20, 0, False)]:
        for k in range(-2, 3):
            if horiz:
                add_box(f"AD_Zebra_{cx_z}_{cy_z}_{k}", (cx_z + k * 0.11, cy_z, z_rd + 0.015), (0.05, 0.42, 0.006), mats["white"], col_fn, parent=ad_root)
            else:
                add_box(f"AD_Zebra_{cx_z}_{cy_z}_{k}", (cx_z, cy_z + k * 0.11, z_rd + 0.015), (0.42, 0.05, 0.006), mats["white"], col_fn, parent=ad_root)
    # Central mini city buildings + greenery massing puffs
    add_box("AD_Bldg_1", (-0.35, -0.05, z_rd + 0.22), (0.48, 0.36, 0.36), mats["white"], col_fn, parent=ad_root)
    add_box("AD_Bldg_2", (+0.28, +0.08, z_rd + 0.28), (0.42, 0.42, 0.48), mats["equip"], col_fn, parent=ad_root)
    add_box("AD_Bldg_3", (+0.52, -0.25, z_rd + 0.17), (0.30, 0.30, 0.26), mats["wall_trim"], col_fn, parent=ad_root)
    for gx, gy in [(-0.62, 0.28), (+0.62, 0.32), (-1.52, 1.15), (+1.52, 1.15), (-1.52, -1.15), (+1.52, -1.15)]:
        add_sphere(f"AD_Tree_{gx:.2f}_{gy:.2f}", (gx, gy, z_rd + 0.14), 0.13, mats["wall_trim"], col_fn, segments=12, rings=8, parent=ad_root)
    # 2 AI Autonomous Cars on the loop
    for c_idx, (ax, ay, rotz) in enumerate([(+0.55, +0.92, 0.0), (-0.65, -0.92, math.pi)]):
        add_box(f"AD_CarChassis_{c_idx}", (ax, ay, z_rd + 0.08), (0.46, 0.22, 0.11), mats["white"], col_fn, rot_z=rotz, parent=ad_root, bevel=0.02)
        add_box(f"AD_CarCabin_{c_idx}", (ax - 0.02, ay, z_rd + 0.15), (0.24, 0.18, 0.08), mats["equip"], col_fn, rot_z=rotz, parent=ad_root)
        add_cylinder(f"AD_CarLidar_{c_idx}", (ax, ay, z_rd + 0.21), 0.035, 0.04, mats["dark"], col_fn, vertices=12, parent=ad_root)

    # -------------------------------------------------------------------------
    # C. Entrance Left: Dual Robotic Arm Training Bench (3.20 x 1.00 x 0.82 m)
    # -------------------------------------------------------------------------
    ab_w = CONFIRMED_DECISIONS["arm_bench_width_x"]
    ab_d = CONFIRMED_DECISIONS["arm_bench_depth_y"]
    ab_h = CONFIRMED_DECISIONS["arm_bench_height_z"]
    ab_x = TENTATIVE_PARAMS["arm_bench_center_x"]
    ab_y = TENTATIVE_PARAMS["arm_bench_center_y"]

    ab_root = add_empty("Dual_Robotic_Arm_Bench", (ab_x, ab_y, 0.0), col_fn, parent=root)
    add_box("ArmBench_Plinth", (0, 0, 0.05), (ab_w - 0.18, ab_d - 0.14, 0.10), mats["dark"], col_fn, parent=ab_root)
    add_box("ArmBench_Carcass", (0, 0, 0.10 + (ab_h - 0.16) / 2), (ab_w - 0.06, ab_d - 0.06, ab_h - 0.16), mats["white"], col_fn, parent=ab_root)
    add_box("ArmBench_Top", (0, 0, ab_h - 0.03), (ab_w, ab_d, 0.06), mats["wall"], col_fn, parent=ab_root)
    add_box("ArmBench_LightRim", (0, 0, 0.105), (ab_w - 0.14, ab_d - 0.10, 0.02), mats["light_slot"], col_fn, parent=ab_root)

    # Center HMI control monitor + 3 sorting material trays
    add_box("ArmBench_HMI", (0, 0.22, ab_h + 0.20), (0.48, 0.04, 0.30), mats["screen"], col_fn, rot_x=math.radians(15), parent=ab_root)
    add_box("ArmBench_HMIStand", (0, 0.24, ab_h + 0.08), (0.10, 0.10, 0.16), mats["dark"], col_fn, parent=ab_root)
    for ti, tx in enumerate((-0.44, 0.0, +0.44)):
        add_box(f"ArmBench_Tray_{ti}", (tx, -0.18, ab_h + 0.04), (0.34, 0.28, 0.07), mats["equip"], col_fn, parent=ab_root)

    # 2 Simplified 6-Axis Articulated Robotic Arm Blockouts (left & right ends)
    for s_idx, sign in enumerate((-1, +1)):
        ax = sign * 1.05
        base_z = ab_h
        add_cylinder(f"RobArm_Base_{s_idx}", (ax, 0.05, base_z + 0.08), 0.16, 0.16, mats["dark"], col_fn, vertices=20, parent=ab_root)
        add_cylinder(f"RobArm_Waist_{s_idx}", (ax, 0.05, base_z + 0.24), 0.11, 0.18, mats["equip_alt"], col_fn, vertices=18, parent=ab_root)
        # Shoulder joint -> lower arm -> elbow -> forearm -> wrist gripper reaching toward trays
        p_sh = (ax, 0.05, base_z + 0.34)
        p_el = (ax - sign * 0.18, -0.05, base_z + 0.78)
        p_wr = (ax - sign * 0.56, -0.16, base_z + 0.54)
        p_gr = (ax - sign * 0.60, -0.18, base_z + 0.36)
        add_sphere(f"RobArm_Shoulder_{s_idx}", p_sh, 0.095, mats["dark"], col_fn, segments=14, rings=10, parent=ab_root)
        add_tube_segment(f"RobArm_Upper_{s_idx}", p_sh, p_el, 0.062, mats["equip"], col_fn, parent=ab_root)
        add_sphere(f"RobArm_Elbow_{s_idx}", p_el, 0.078, mats["dark"], col_fn, segments=14, rings=10, parent=ab_root)
        add_tube_segment(f"RobArm_Forearm_{s_idx}", p_el, p_wr, 0.048, mats["equip"], col_fn, parent=ab_root)
        add_sphere(f"RobArm_Wrist_{s_idx}", p_wr, 0.055, mats["dark"], col_fn, segments=12, rings=8, parent=ab_root)
        add_tube_segment(f"RobArm_Gripper_{s_idx}", p_wr, p_gr, 0.028, mats["dark"], col_fn, parent=ab_root)

    # -------------------------------------------------------------------------
    # D. Entrance Right: Dual Circular Robot Display Podiums (2 x Ø1.50 x 0.28m)
    # -------------------------------------------------------------------------
    rp_r = CONFIRMED_DECISIONS["robot_podium_diameter"] / 2.0  # 0.75m
    rp_h = CONFIRMED_DECISIONS["robot_podium_height"]          # 0.28m
    rp_y = TENTATIVE_PARAMS["robot_podium_y"]
    rp1_x = TENTATIVE_PARAMS["robot_podium_1_x"]
    rp2_x = TENTATIVE_PARAMS["robot_podium_2_x"]

    for p_idx, (px, label) in enumerate([(rp1_x, "Humanoid"), (rp2_x, "Quadruped")]):
        p_root = add_empty(f"RobotPodium_{label}", (px, rp_y, 0.0), col_fn, parent=root)
        # Stepped 2-tier circular podium with recessed accent ring
        add_cylinder(f"Podium_{label}_Tier1", (0, 0, 0.05), rp_r, 0.10, mats["white"], col_fn, vertices=48, parent=p_root)
        add_cylinder(f"Podium_{label}_LightRing", (0, 0, 0.11), rp_r - 0.04, 0.02, mats["light_slot"], col_fn, vertices=48, parent=p_root)
        add_cylinder(f"Podium_{label}_Tier2", (0, 0, 0.12 + (rp_h - 0.12) / 2), rp_r - 0.07, rp_h - 0.12, mats["white"], col_fn, vertices=48, parent=p_root)

        if label == "Humanoid":
            # 1.65m tall Humanoid Robot blockout standing on top of 0.28m podium (feet at Z=0.28, crown at Z=1.93m)
            z0 = rp_h
            # Feet & Legs
            for sx in (-0.11, +0.11):
                add_box(f"Humanoid_Foot_{sx:.2f}", (sx, 0.02, z0 + 0.04), (0.10, 0.22, 0.08), mats["dark"], col_fn, parent=p_root)
                add_cylinder(f"Humanoid_Shin_{sx:.2f}", (sx, 0, z0 + 0.26), 0.055, 0.38, mats["white"], col_fn, vertices=16, parent=p_root)
                add_sphere(f"Humanoid_Knee_{sx:.2f}", (sx, 0, z0 + 0.46), 0.058, mats["dark"], col_fn, segments=12, rings=8, parent=p_root)
                add_cylinder(f"Humanoid_Thigh_{sx:.2f}", (sx, 0, z0 + 0.68), 0.068, 0.38, mats["white"], col_fn, vertices=16, parent=p_root)
            # Pelvis + Torso + Chest
            add_box("Humanoid_Pelvis", (0, 0, z0 + 0.89), (0.32, 0.18, 0.12), mats["dark"], col_fn, parent=p_root, bevel=0.02)
            add_box("Humanoid_Torso", (0, 0, z0 + 1.15), (0.38, 0.22, 0.42), mats["white"], col_fn, parent=p_root, bevel=0.04)
            add_box("Humanoid_ChestPanel", (0, -0.115, z0 + 1.18), (0.24, 0.02, 0.22), mats["equip"], col_fn, parent=p_root)
            # Shoulders & Arms
            for sx in (-0.25, +0.25):
                add_sphere(f"Humanoid_Shoulder_{sx:.2f}", (sx, 0, z0 + 1.31), 0.068, mats["dark"], col_fn, segments=12, rings=8, parent=p_root)
                add_cylinder(f"Humanoid_UpperArm_{sx:.2f}", (sx * 1.06, 0, z0 + 1.14), 0.048, 0.28, mats["white"], col_fn, vertices=14, parent=p_root)
                add_cylinder(f"Humanoid_Forearm_{sx:.2f}", (sx * 1.08, -0.04, z0 + 0.86), 0.042, 0.28, mats["equip_alt"], col_fn, vertices=14, parent=p_root)
            # Neck + Head (crown exact at z0 + 1.65m!)
            add_cylinder("Humanoid_Neck", (0, 0, z0 + 1.41), 0.055, 0.10, mats["dark"], col_fn, vertices=14, parent=p_root)
            add_box("Humanoid_Head", (0, 0, z0 + 1.54), (0.19, 0.21, 0.22), mats["white"], col_fn, parent=p_root, bevel=0.05)
            add_box("Humanoid_Visor", (0, -0.105, z0 + 1.55), (0.14, 0.02, 0.07), mats["screen"], col_fn, parent=p_root)
        else:
            # 0.75 x 0.35 x 0.58m Quadruped Robot Dog blockout facing slightly toward entrance-west
            z0 = rp_h
            dog = add_empty("Quadruped_RobotDog", (0, 0, z0), col_fn, parent=p_root)
            dog.rotation_euler = (0, 0, math.radians(-25))
            # Chassis body (length 0.75 along X, width 0.35 along Y, total height 0.58m)
            add_box("Dog_Chassis", (0, 0, 0.42), (0.72, 0.28, 0.16), mats["white"], col_fn, parent=dog, bevel=0.03)
            add_box("Dog_SensorHead", (-0.34, 0, 0.43), (0.10, 0.20, 0.12), mats["dark"], col_fn, parent=dog)
            add_cylinder("Dog_Lidar", (-0.18, 0, 0.54), 0.055, 0.08, mats["equip"], col_fn, vertices=16, parent=dog)
            # 4 articulated two-segment legs
            for lx in (-0.26, +0.26):
                for ly in (-0.15, +0.15):
                    hip = (lx, ly, 0.40)
                    knee = (lx + 0.06, ly, 0.21)
                    paw = (lx - 0.02, ly, 0.03)
                    add_sphere(f"Dog_Hip_{lx:.2f}_{ly:.2f}", hip, 0.045, mats["dark"], col_fn, segments=10, rings=8, parent=dog)
                    add_tube_segment(f"Dog_UpperLeg_{lx:.2f}_{ly:.2f}", hip, knee, 0.028, mats["equip_alt"], col_fn, parent=dog)
                    add_tube_segment(f"Dog_LowerLeg_{lx:.2f}_{ly:.2f}", knee, paw, 0.022, mats["dark"], col_fn, parent=dog)
                    add_sphere(f"Dog_Paw_{lx:.2f}_{ly:.2f}", paw, 0.03, mats["dark"], col_fn, segments=10, rings=6, parent=dog)

    return root


# =============================================================================
# 9. CEILING SYSTEM (Z = 4.20m): TOGGLEABLE SLAB + CONSTELLATION + 20 PLANETS
# =============================================================================
def build_ceiling_system(mats, cols):
    col_ceil = cols["Ceiling_System"]
    root = add_empty("Ceiling_System_Root", (0, 0, 0), col_ceil)

    W = CONFIRMED_DECISIONS["room_width_x"]
    D = CONFIRMED_DECISIONS["room_depth_y"]
    H = CONFIRMED_DECISIONS["room_height_z"]
    T = CONFIRMED_DECISIONS["wall_thickness"]

    # Main ceiling slab placeholder (Z in [4.20, 4.35])
    add_box("Ceiling_Slab", (0, 0, H + 0.075), (W + 2 * T, D + 2 * T, 0.15), mats["ceiling"], col_ceil, parent=root)

    # Geometric white constellation line lights + circular disc nodes (Z = 4.16m)
    # Cleanly placed outside the 4 column halo rings (+/-3.20, +5.30 & +0.35, r <= 1.30m)
    constellations = [
        # Central front-mid dipper along central corridor
        [(-0.70, 7.60), (0.35, 6.80), (0.10, 5.20), (-0.55, 3.60), (0.65, 2.50), (0.05, 1.10)],
        # Rear central axis constellation
        [(-0.85, -1.50), (0.45, -2.40), (-0.30, -3.90), (0.80, -4.80), (0.10, -6.30)],
        # Mid-rear left over Robotics Sandbox (column-free zone!)
        [(-5.20, -2.80), (-3.80, -3.50), (-2.40, -4.60), (-4.10, -5.60), (-5.30, -4.40)],
        # Mid-rear right over Autonomous Driving Sandbox
        [(+5.20, -2.80), (+3.60, -3.60), (+2.50, -4.90), (+4.20, -5.70), (+5.10, -4.50)],
        # Entrance foyer constellation
        [(-2.40, -7.60), (-0.90, -8.30), (0.00, -7.40), (+1.10, -8.50), (+2.60, -7.70)],
        # Front wall flanking accent constellations
        [(-5.60, 8.60), (-4.20, 9.10), (-2.80, 8.40)],
        [(+5.60, 8.60), (+4.20, 9.10), (+2.80, 8.40)],
    ]
    z_con = H - 0.04
    for ci, pts in enumerate(constellations):
        for pi, (px, py) in enumerate(pts):
            add_cylinder(f"ConstNode_{ci}_{pi}", (px, py, z_con), 0.085, 0.035, mats["light_slot"], col_ceil, vertices=18, parent=root)
            if pi + 1 < len(pts):
                qx, qy = pts[pi + 1]
                add_tube_segment(f"ConstBar_{ci}_{pi}", (px, py, z_con), (qx, qy, z_con), 0.018, mats["light_slot"], col_ceil, parent=root)

    # 20 Hanging Planet Pendant Lamps (Ø0.22–0.44m, bottom strictly >= 2.70m > 2.65m headroom rule!)
    # Format: (x, y, diameter, bottom_z)
    planets = [
        # Front central aisle & flanking open spans (avoiding column rings!)
        (-0.85,  7.20, 0.34, 3.05),
        (+0.95,  6.40, 0.28, 3.25),
        (-0.45,  4.40, 0.42, 2.85),
        (+0.75,  3.10, 0.26, 3.15),
        (-0.90,  1.90, 0.36, 2.95),
        (+0.55,  0.50, 0.30, 3.20),
        # Side aisles (near windows and tech wall)
        (-5.65,  6.80, 0.26, 3.10),
        (+5.65,  6.60, 0.28, 3.05),
        (-5.70,  2.80, 0.32, 2.90),
        (+5.70,  2.90, 0.30, 2.95),
        (-5.60, -1.60, 0.24, 3.15),
        (+5.60, -1.80, 0.26, 3.10),
        # Mid-rear sandbox open sky (no columns -> hero planet showcase!)
        (-3.20, -2.50, 0.40, 2.82),
        (+3.20, -2.60, 0.38, 2.88),
        (-0.20, -3.40, 0.44, 2.75),
        (-3.40, -5.10, 0.32, 2.95),
        (+3.40, -5.00, 0.34, 2.92),
        (+0.40, -5.80, 0.28, 3.10),
        # Entrance foyer welcome planets
        (-1.40, -7.80, 0.30, 3.02),
        (+1.50, -7.90, 0.24, 3.18),
    ]

    min_pendant_bottom = 99.0
    for idx, (px, py, diam, z_bot) in enumerate(planets):
        r = diam / 2.0
        zc = z_bot + r
        assert z_bot >= CONFIRMED_DECISIONS["pendant_min_bottom_z"], f"Pendant {idx} violates headroom!"
        min_pendant_bottom = min(min_pendant_bottom, z_bot)
        # Canopy disc at ceiling + thin suspension rod + planet sphere
        add_cylinder(f"PlanetCanopy_{idx}", (px, py, H - 0.015), 0.05, 0.03, mats["white"], col_ceil, vertices=12, parent=root)
        add_tube_segment(f"PlanetRod_{idx}", (px, py, H - 0.02), (px, py, zc + r), 0.006, mats["white"], col_ceil, parent=root)
        p_mat = mats["white"] if idx % 3 == 0 else (mats["equip"] if idx % 3 == 1 else mats["light_slot"])
        add_sphere(f"PlanetSphere_{idx}", (px, py, zc), r, p_mat, col_ceil, segments=20, rings=12, parent=root)

    return root, len(planets), min_pendant_bottom


# =============================================================================
# 10. 1.70m HUMAN SCALE REFERENCE MODELS (Scale_Reference_Humans — Hidden by Default)
# =============================================================================
def build_human_standing(name, xy, rot_z, mats, col, parent=None):
    """Exact 1.700m tall minimalist grey human scale reference (crown at Z = 1.700m)."""
    root = add_empty(name, (xy[0], xy[1], 0.0), col, parent=parent)
    root.rotation_euler = (0, 0, rot_z)
    m = mats["human"]
    # Legs (Z: 0.00 -> 0.86)
    for sx in (-0.095, +0.095):
        add_box(f"{name}_Foot_{sx:.2f}", (sx, 0.04, 0.035), (0.09, 0.24, 0.07), m, col, parent=root)
        add_cylinder(f"{name}_Leg_{sx:.2f}", (sx, 0, 0.46), 0.055, 0.80, m, col, vertices=14, parent=root)
    # Torso (Z: 0.84 -> 1.42)
    add_box(f"{name}_Torso", (0, 0, 1.13), (0.36, 0.20, 0.56), m, col, parent=root, bevel=0.04)
    # Arms (Z: 0.78 -> 1.38)
    for sx in (-0.23, +0.23):
        add_cylinder(f"{name}_Arm_{sx:.2f}", (sx, 0, 1.08), 0.042, 0.60, m, col, vertices=12, parent=root)
    # Neck + Head (exact top at Z = 1.700m: head sphere center 1.595, r = 0.105 -> top = 1.700m!)
    add_cylinder(f"{name}_Neck", (0, 0, 1.455), 0.048, 0.08, m, col, vertices=12, parent=root)
    add_sphere(f"{name}_Head", (0, 0, 1.595), 0.105, m, col, segments=16, rings=12, parent=root)
    return root


def build_human_seated(name, xy, rot_z, mats, col, parent=None):
    """Seated student figure on 0.45m chair with eye height exact at Z = 1.180m (crown ~1.29m)."""
    root = add_empty(name, (xy[0], xy[1], 0.0), col, parent=parent)
    root.rotation_euler = (0, 0, rot_z)
    m = mats["human"]
    # Lower legs vertical (feet on floor -> knee at Z=0.48)
    for sx in (-0.10, +0.10):
        add_cylinder(f"{name}_Shin_{sx:.2f}", (sx, 0.28, 0.24), 0.048, 0.46, m, col, vertices=12, parent=root)
        add_tube_segment(f"{name}_Thigh_{sx:.2f}", (sx, -0.02, 0.48), (sx, 0.28, 0.48), 0.056, m, col, parent=root)
    # Seated torso (Z: 0.47 -> 1.03)
    add_box(f"{name}_Torso", (0, -0.04, 0.76), (0.34, 0.19, 0.54), m, col, parent=root, bevel=0.04)
    # Arms resting toward desk
    for sx in (-0.21, +0.21):
        add_tube_segment(f"{name}_Arm_{sx:.2f}", (sx, -0.02, 0.98), (sx * 0.85, 0.22, 0.78), 0.038, m, col, parent=root)
    # Head (eye height Z = 1.180m -> head center Z = 1.185, r = 0.102 -> crown = 1.287m)
    add_cylinder(f"{name}_Neck", (0, -0.04, 1.06), 0.045, 0.08, m, col, vertices=12, parent=root)
    add_sphere(f"{name}_Head", (0, -0.02, 1.185), 0.102, m, col, segments=16, rings=12, parent=root)
    return root


def build_scale_humans(mats, cols):
    col_h = cols["Scale_Reference_Humans"]
    root = add_empty("Scale_Reference_Humans_Root", (0, 0, 0), col_h)

    # 1. Entrance corridor side standing (1.70m — clear of central vista axis!)
    build_human_standing("Human_170_Entrance", (+1.18, -6.10), math.radians(25), mats, col_h, parent=root)
    # 2. Behind teacher podium standing (1.70m)
    build_human_standing("Human_170_Teacher", (0.72, 9.45), math.radians(170), mats, col_h, parent=root)
    # 3. Beside Robotics Sandbox standing (1.70m)
    build_human_standing("Human_170_Sandbox", (-1.18, -3.55), math.radians(65), mats, col_h, parent=root)
    # 4. Seated student at Front-L E workstation (eye height Z = 1.18m)
    build_human_seated("Human_Seated_FrontL_E", (-3.20 + 1.50 + 0.41, 5.30), math.radians(90), mats, col_h, parent=root)
    return root


# =============================================================================
# 11. LIGHTING & 8 NAMED ACCEPTANCE CAMERAS
# =============================================================================
def setup_greybox_lighting(cols):
    col_lit = cols["Lighting_Cameras"]
    # Clean uniform neutral world light for greybox legibility
    world = bpy.data.worlds.new("Greybox_World")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.72, 0.75, 0.80, 1.0)
        bg.inputs["Strength"].default_value = 0.65

    # Soft studio area lights inside ceiling volume + gentle upward floor bounce so white ceiling rings read crisp!
    light_positions = [
        ("Key_Sun_LeftWindows", 'SUN', (0, 0, 10), (math.radians(52), math.radians(-35), math.radians(18)), 1.4, (0.98, 0.99, 1.0)),
        ("Fill_Area_Front",  'AREA', (0.0,  6.5, 3.85), (0, 0, 0), 320.0, (0.96, 0.98, 1.0)),
        ("Fill_Area_Mid",    'AREA', (0.0,  0.5, 3.85), (0, 0, 0), 340.0, (0.96, 0.98, 1.0)),
        ("Fill_Area_Rear",   'AREA', (0.0, -5.8, 3.85), (0, 0, 0), 320.0, (0.96, 0.98, 1.0)),
        ("Bounce_Up_Front",  'AREA', (0.0,  4.0, 0.45), (math.pi, 0, 0), 180.0, (0.95, 0.97, 1.0)),
        ("Bounce_Up_Rear",   'AREA', (0.0, -3.5, 0.45), (math.pi, 0, 0), 160.0, (0.95, 0.97, 1.0)),
    ]
    for name, ltype, loc, rot, energy, color in light_positions:
        ld = bpy.data.lights.new(name, type=ltype)
        ld.energy = energy
        ld.color = color
        if ltype == 'AREA':
            ld.shape = 'RECTANGLE'
            ld.size = 7.5
            ld.size_y = 5.5
            if name.startswith("Bounce_Up"):
                ld.use_shadow = False
        elif ltype == 'SUN':
            ld.angle = math.radians(8.0)
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector(loc)
        lo.rotation_euler = rot
        link_obj(lo, col_lit)


def add_aimed_camera(name, loc, target, lens_mm, col, ortho=False, ortho_scale=23.5):
    cd = bpy.data.cameras.new(name + "_Data")
    if ortho:
        cd.type = 'ORTHO'
        cd.ortho_scale = ortho_scale
    else:
        cd.type = 'PERSP'
        cd.lens = lens_mm
        cd.sensor_width = 36.0
    cd.clip_start = 0.05
    cd.clip_end = 150.0
    co = bpy.data.objects.new(name, cd)
    co.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    if ortho and abs(direction.x) < 1e-4 and abs(direction.y) < 1e-4:
        # Top-down ortho: +Y up on screen, +X right on screen
        co.rotation_euler = (0.0, 0.0, 0.0)
    else:
        co.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    link_obj(co, col)
    return co


def setup_cameras(cols):
    """Create the 8 locked Stage 1 acceptance cameras."""
    col_cam = cols["Lighting_Cameras"]
    cams = {}
    # 01: Top-down orthographic global plan (ceiling hidden during render)
    cams["Cam_01_TopOrtho"] = add_aimed_camera(
        "Cam_01_TopOrtho", (0.0, 0.0, 26.0), (0.0, 0.0, 0.0), 35.0, col_cam, ortho=True, ortho_scale=23.2
    )
    # 02: 45 deg oblique isometric global view (ceiling hidden during render)
    cams["Cam_02_Iso45"] = add_aimed_camera(
        "Cam_02_Iso45", (-12.5, -16.0, 15.8), (0.0, 0.4, 0.6), 34.0, col_cam
    )
    # 03: Entrance eye height 1.60m looking toward teaching screen
    cams["Cam_03_Entrance160"] = add_aimed_camera(
        "Cam_03_Entrance160", (0.0, -9.60, 1.60), (0.0, 10.15, 1.85), 24.0, col_cam
    )
    # 04: Teacher podium looking back toward entrance
    cams["Cam_04_PodiumBack"] = add_aimed_camera(
        "Cam_04_PodiumBack", (0.0, 9.15, 1.60), (0.0, -10.00, 1.25), 24.0, col_cam
    )
    # 05: Student seated eye height 1.18m looking at teaching screen (shows low-profile 24" monitors + columns!)
    # Positioned at Rear-L E/SE seat facing North-Northeast across Front-L island & monitors directly to 5.60m screen!
    # Wait: let's place Cam_05 at Rear-L N/NW or Rear-L E? Let's place at Rear-L SE (-1.84, -1.01, 1.18) or Rear-L W (-5.12, 0.35, 1.18)!
    # At Rear-L SE (-1.84, -1.01, 1.18) looking straight at screen center (0.0, 10.15, 2.15), the camera looks right over
    # Rear-L monitors AND sees Front-L & Front-R columns framing the 5.60m teaching screen cleanly!
    # Let's ALSO add Cam_05b at Rear-L NW (-4.56, 1.71, 1.18) for the worst-case column sightline check in our comparison!
    cams["Cam_05_StudentSeated"] = add_aimed_camera(
        "Cam_05_StudentSeated", (-1.84, -1.01, 1.18), (0.0, 10.15, 2.05), 28.0, col_cam
    )
    cams["Cam_05b_StudentWorstCol"] = add_aimed_camera(
        "Cam_05b_StudentWorstCol", (-4.56, 1.71, 1.18), (-0.40, 10.15, 2.05), 28.0, col_cam
    )
    # 06: Between two experimental islands (central corridor looking diagonally across islands & aisles)
    cams["Cam_06_BetweenIslands"] = add_aimed_camera(
        "Cam_06_BetweenIslands", (0.0, 2.82, 1.55), (-3.10, 4.95, 1.15), 26.0, col_cam
    )
    # 07: Robotics competition & autonomous driving sandboxes + robot display zone
    cams["Cam_07_Sandboxes"] = add_aimed_camera(
        "Cam_07_Sandboxes", (-0.35, -0.80, 1.75), (0.20, -6.40, 0.65), 24.0, col_cam
    )
    # 08: Upward look at tech columns, smooth trumpet capitals, double light rings, constellations & hanging planets
    cams["Cam_08_UpwardCeiling"] = add_aimed_camera(
        "Cam_08_UpwardCeiling", (0.0, -3.20, 1.50), (0.0, 4.50, 3.85), 22.0, col_cam
    )
    return cams


# =============================================================================
# 12. AUTOMATED DIMENSION, CLEARANCE & 3D SIGHTLINE AUDIT (COLUMNS + MONITORS)
# =============================================================================
def ray_hits_circle_2d(ex, ey, tx, ty, cx, cy, r):
    dx, dy = tx - ex, ty - ey
    fx, fy = ex - cx, ey - cy
    A = dx * dx + dy * dy
    B = 2.0 * (fx * dx + fy * dy)
    C = fx * fx + fy * fy - r * r
    disc = B * B - 4.0 * A * C
    if disc < 0.0:
        return False
    sq = math.sqrt(disc)
    t1 = (-B - sq) / (2.0 * A)
    t2 = (-B + sq) / (2.0 * A)
    return (0.0 < t1 < 1.0) or (0.0 < t2 < 1.0)


def ray_hits_box_3d(p0, p1, bmin, bmax):
    """Slab intersection test for segment p0->p1 against AABB [bmin, bmax]."""
    tmin, tmax = 0.0, 1.0
    for i in range(3):
        d = p1[i] - p0[i]
        if abs(d) < 1e-8:
            if p0[i] < bmin[i] or p0[i] > bmax[i]:
                return False
        else:
            o1 = (bmin[i] - p0[i]) / d
            o2 = (bmax[i] - p0[i]) / d
            if o1 > o2:
                o1, o2 = o2, o1
            tmin = max(tmin, o1)
            tmax = min(tmax, o2)
            if tmin > tmax:
                return False
    return True


def run_engineering_audit(pendant_count, min_pendant_bottom):
    """Compute exact X/Y segment sums, aisle clearances, column sightlines (0.60 vs 0.85), & 24" monitor sightlines."""
    W = CONFIRMED_DECISIONS["room_width_x"]
    D = CONFIRMED_DECISIONS["room_depth_y"]
    cab_d = TENTATIVE_PARAMS["side_cabinet_depth"]
    isl_d = TENTATIVE_PARAMS["island_flat_diameter"]
    a = isl_d / 2.0
    cx = TENTATIVE_PARAMS["island_col_x"]
    yf = TENTATIVE_PARAMS["island_front_y"]
    yr = TENTATIVE_PARAMS["island_rear_y"]
    pull65 = TENTATIVE_PARAMS["chair_pullout_audit"]
    pull60 = TENTATIVE_PARAMS["chair_pullout_normal"]

    # Transverse X segments (sum must equal 14.000 m)
    side_raw = (W / 2.0 - cab_d) - (cx + a)         # 6.55 - 4.70 = 1.85m
    center_raw = 2.0 * (cx - a)                      # 2 * 1.70 = 3.40m
    x_segments = [
        ("Left Wall Low Glass Cabinets", cab_d),
        ("Left Side Aisle (Table to Cabinet)", side_raw),
        ("Left Octagonal Island", isl_d),
        ("Central Main Corridor (Table to Table)", center_raw),
        ("Right Octagonal Island", isl_d),
        ("Right Side Aisle (Table to Cabinet)", side_raw),
        ("Right Tech Wall Recessed Cabinets", cab_d),
    ]
    x_sum = sum(v for _, v in x_segments)

    # Longitudinal Y segments along Left line (sum must equal 21.000 m)
    fd = TENTATIVE_PARAMS["front_feature_wall_depth"]
    tr = TENTATIVE_PARAMS["teacher_rear_clearance"]
    pd = CONFIRMED_DECISIONS["podium_depth"]
    podium_front_y = D / 2.0 - fd - tr - pd
    front_gap = podium_front_y - (yf + a)
    inter_row_raw = (yf - a) - (yr + a)
    sb_d = CONFIRMED_DECISIONS["sandbox_depth_y"]
    sb_cy = TENTATIVE_PARAMS["sandbox_center_y"]
    isl_to_sb = (yr - a) - (sb_cy + sb_d / 2.0)
    ab_d = CONFIRMED_DECISIONS["arm_bench_depth_y"]
    ab_cy = TENTATIVE_PARAMS["arm_bench_center_y"]
    sb_to_ab = (sb_cy - sb_d / 2.0) - (ab_cy + ab_d / 2.0)
    ab_to_south = (ab_cy - ab_d / 2.0) - (-D / 2.0)

    y_segments_left = [
        ("North Feature Teaching Wall", fd),
        ("Teacher Rear Standing Clearance", tr),
        ("Teacher Podium Depth", pd),
        ("Podium to Front Island Y-Gap", front_gap),
        ("Front Row Octagonal Island", isl_d),
        ("Inter-Row Island Aisle (Table to Table)", inter_row_raw),
        ("Rear Row Octagonal Island", isl_d),
        ("Rear Island to Sandbox North Aisle", isl_to_sb),
        ("Mid-Rear Robotics Sandbox Depth", sb_d),
        ("Sandbox to Dual Arm Bench Aisle", sb_to_ab),
        ("Dual Robotic Arm Bench Depth", ab_d),
        ("South Entrance Foyer Clearance (Left)", ab_to_south),
    ]
    y_sum_left = sum(v for _, v in y_segments_left)

    rp_d = CONFIRMED_DECISIONS["robot_podium_diameter"]
    rp_cy = TENTATIVE_PARAMS["robot_podium_y"]
    sb_to_rp = (sb_cy - sb_d / 2.0) - (rp_cy + rp_d / 2.0)
    rp_to_south = (rp_cy - rp_d / 2.0) - (-D / 2.0)
    y_sum_right = fd + tr + pd + front_gap + isl_d + inter_row_raw + isl_d + isl_to_sb + sb_d + sb_to_rp + rp_d + rp_to_south

    # Clearances summary
    sb_cx = TENTATIVE_PARAMS["sandbox_center_x"]
    sb_w = CONFIRMED_DECISIONS["sandbox_width_x"]
    clearances = {
        "central_corridor_raw_m": round(center_raw, 3),
        "central_corridor_chair65_m": round(center_raw - 2 * pull65, 3),
        "central_corridor_chair60_m": round(center_raw - 2 * pull60, 3),
        "side_aisle_raw_m": round(side_raw, 3),
        "side_aisle_chair65_m": round(side_raw - pull65, 3),
        "side_aisle_chair60_m": round(side_raw - pull60, 3),
        "inter_row_raw_m": round(inter_row_raw, 3),
        "inter_row_chair65_m": round(inter_row_raw - pull65, 3),   # Front S has no chair; Rear N pulled out 0.65m
        "inter_row_chair60_m": round(inter_row_raw - pull60, 3),
        "rear_island_to_sandbox_m": round(isl_to_sb, 3),
        "sandbox_center_aisle_m": round(2 * (sb_cx - sb_w / 2.0), 3),
        "sandbox_side_aisle_m": round((W / 2.0 - cab_d) - (sb_cx + sb_w / 2.0), 3),
        "sandbox_to_arm_bench_m": round(sb_to_ab, 3),
        "sandbox_to_robot_podium_m": round(sb_to_rp, 3),
        "arm_bench_to_south_wall_m": round(ab_to_south, 3),
        "robot_podium_to_south_wall_m": round(rp_to_south, 3),
        "entrance_foyer_between_zones_m": round((TENTATIVE_PARAMS["robot_podium_1_x"] - rp_d / 2.0) - (TENTATIVE_PARAMS["arm_bench_center_x"] + CONFIRMED_DECISIONS["arm_bench_width_x"] / 2.0), 3),
        "teacher_rear_clearance_m": round(tr, 3),
        "pendant_min_bottom_z_m": round(min_pendant_bottom, 3),
    }

    # 3D Sightline Raycast Audit (Columns D060 vs D085 + 24" Monitors Low-Profile vs Standard Tall)
    screen_y = D / 2.0 - fd - 0.04
    sx_min = -CONFIRMED_DECISIONS["teaching_screen_width"] / 2.0
    sx_max = +CONFIRMED_DECISIONS["teaching_screen_width"] / 2.0
    sz_bot = TENTATIVE_PARAMS["teaching_screen_bottom_z"]
    sz_top = sz_bot + CONFIRMED_DECISIONS["teaching_screen_height"]
    eye_z = CONFIRMED_DECISIONS["student_seated_eye_z"]
    eye_offset = 0.42
    specs = get_island_specs()
    col_centers = [s["center"] for s in specs]

    # Build 3D monitor AABBs for all 24 seats (both optimized Z_top=1.077m and reference standard tall Z_top=1.22m)
    th = CONFIRMED_DECISIONS["island_table_height"]
    mon_low_top = th + TENTATIVE_PARAMS["monitor_low_stand_lift"] + TENTATIVE_PARAMS["monitor_height"] * math.cos(math.radians(TENTATIVE_PARAMS["monitor_tilt_deg"]))
    mon_std_top = TENTATIVE_PARAMS["monitor_std_top_z"]

    def make_monitor_boxes(top_z):
        boxes = []
        for sp in specs:
            icx, icy = sp["center"]
            for face in sp["seats"]:
                nx, ny = COMPASS_DIRS[face]
                mx = icx + nx * (a - 0.56)
                my = icy + ny * (a - 0.56)
                # Conservative axis-aligned bounding box around rotated 0.54m monitor
                half_xy = 0.27 if abs(nx) < 0.1 or abs(ny) < 0.1 else 0.22
                hx = half_xy if abs(ny) > 0.5 else 0.12
                hy = half_xy if abs(nx) > 0.5 else 0.12
                if abs(nx) > 0.5 and abs(ny) > 0.5:
                    hx = hy = 0.22
                boxes.append(((mx - hx, my - hy, th), (mx + hx, my + hy, top_z)))
        return boxes

    low_mon_boxes = make_monitor_boxes(mon_low_top)
    std_mon_boxes = make_monitor_boxes(mon_std_top)

    sightline_results = {}
    for vkey in ("D060", "D085"):
        col_r = TENTATIVE_PARAMS["column_variants"][vkey]["shaft_diameter"] / 2.0
        per_seat = []
        for sp in specs:
            icx, icy = sp["center"]
            for face in sp["seats"]:
                nx, ny = COMPASS_DIRS[face]
                ex = icx + nx * (a + eye_offset)
                ey = icy + ny * (a + eye_offset)
                eye = (ex, ey, eye_z)
                # Sample 19x5 grid across full 5.60 x 1.65m screen
                nx_s, nz_s = 19, 5
                vis_col_only = 0
                vis_with_low_mon = 0
                vis_with_std_mon = 0
                total_pts = nx_s * nz_s
                for ix in range(nx_s):
                    tx = sx_min + (sx_max - sx_min) * ix / (nx_s - 1)
                    col_blk = any(ray_hits_circle_2d(ex, ey, tx, screen_y, ccx, ccy, col_r) for ccx, ccy in col_centers)
                    for iz in range(nz_s):
                        tz = sz_bot + (sz_top - sz_bot) * iz / (nz_s - 1)
                        tgt = (tx, screen_y, tz)
                        if not col_blk:
                            vis_col_only += 1
                            if not any(ray_hits_box_3d(eye, tgt, b0, b1) for b0, b1 in low_mon_boxes):
                                vis_with_low_mon += 1
                            if not any(ray_hits_box_3d(eye, tgt, b0, b1) for b0, b1 in std_mon_boxes):
                                vis_with_std_mon += 1
                # Key 3-point check (Left/Center/Right at screen mid-height)
                z_mid = (sz_bot + sz_top) / 2.0
                pts3 = []
                for tx in (sx_min, 0.0, sx_max):
                    cb = any(ray_hits_circle_2d(ex, ey, tx, screen_y, ccx, ccy, col_r) for ccx, ccy in col_centers)
                    mb = any(ray_hits_box_3d(eye, (tx, screen_y, z_mid), b0, b1) for b0, b1 in low_mon_boxes)
                    pts3.append(not cb and not mb)
                per_seat.append({
                    "island": sp["id"],
                    "face": face,
                    "eye_xyz": [round(ex, 3), round(ey, 3), eye_z],
                    "vis_col_pct": round(100.0 * vis_col_only / total_pts, 1),
                    "vis_low_mon_pct": round(100.0 * vis_with_low_mon / total_pts, 1),
                    "vis_std_mon_pct": round(100.0 * vis_with_std_mon / total_pts, 1),
                    "lcr_clear": pts3,
                })
        sightline_results[vkey] = {
            "avg_col_pct": round(sum(s["vis_col_pct"] for s in per_seat) / len(per_seat), 1),
            "avg_low_mon_pct": round(sum(s["vis_low_mon_pct"] for s in per_seat) / len(per_seat), 1),
            "avg_std_mon_pct": round(sum(s["vis_std_mon_pct"] for s in per_seat) / len(per_seat), 1),
            "min_low_mon_pct": round(min(s["vis_low_mon_pct"] for s in per_seat), 1),
            "min_std_mon_pct": round(min(s["vis_std_mon_pct"] for s in per_seat), 1),
            "full_100_count": sum(1 for s in per_seat if s["vis_low_mon_pct"] >= 99.9),
            "center_clear_count": sum(1 for s in per_seat if s["lcr_clear"][1]),
            "seats": per_seat,
        }

    # Mesh statistics
    total_objs = len([o for o in bpy.data.objects if o.type == 'MESH'])
    total_tris = sum(len(o.data.polygons) * 2 for o in bpy.data.objects if o.type == 'MESH')

    audit = {
        "room_dims_m": [W, D, CONFIRMED_DECISIONS["room_height_z"]],
        "x_segments": x_segments,
        "x_sum_m": round(x_sum, 4),
        "x_error_m": round(abs(x_sum - W), 6),
        "y_segments_left": y_segments_left,
        "y_sum_left_m": round(y_sum_left, 4),
        "y_sum_right_m": round(y_sum_right, 4),
        "y_error_m": round(max(abs(y_sum_left - D), abs(y_sum_right - D)), 6),
        "clearances": clearances,
        "monitor_low_top_z_m": round(mon_low_top, 3),
        "monitor_std_top_z_m": round(mon_std_top, 3),
        "teaching_screen_z_range_m": [sz_bot, sz_top],
        "pendant_count": pendant_count,
        "sightlines": sightline_results,
        "mesh_objects": total_objs,
        "approx_tris_all_collections": total_tris,
    }
    return audit


# =============================================================================
# 13. RENDERING & EXPORT PIPELINE
# =============================================================================
def set_collection_visibility(col_name, visible):
    col = bpy.data.collections.get(col_name)
    if col:
        col.hide_viewport = not visible
        col.hide_render = not visible


def configure_render_engine(scene, width=1600, height=1000):
    """Fast clean greybox rendering using Blender 5.3 EEVEE Next."""
    # Blender 5.x engine identifier is BLENDER_EEVEE or BLENDER_EEVEE_NEXT
    try:
        scene.render.engine = 'BLENDER_EEVEE_NEXT'
    except Exception:
        scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Base Contrast'
    except Exception:
        pass
    scene.view_settings.exposure = 0.15
    if hasattr(scene, "eevee"):
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = 16
        if hasattr(scene.eevee, "use_gtao"):
            scene.eevee.use_gtao = True


def render_camera(scene, cam_obj, filepath, width=1600, height=1000):
    scene.camera = cam_obj
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.filepath = filepath
    bpy.ops.render.render(write_still=True)


def build_all(render_shots=True, export_glb=True, save_blend=True):
    proj_dir = TENTATIVE_PARAMS["project_dir"]
    shots_dir = TENTATIVE_PARAMS["shots_dir"]
    os.makedirs(os.path.join(proj_dir, "blender"), exist_ok=True)
    os.makedirs(os.path.join(proj_dir, "models"), exist_ok=True)
    os.makedirs(os.path.join(proj_dir, "src"), exist_ok=True)
    os.makedirs(os.path.join(proj_dir, "docs"), exist_ok=True)
    os.makedirs(shots_dir, exist_ok=True)

    scene = reset_to_clean_scene("AILab_Stage01_Blockout")
    mats = create_materials()

    col_names = [
        "Architecture",
        "Teaching_Zone",
        "Lab_Islands",
        "Columns_D060",
        "Columns_D085",
        "Functional_Zones",
        "Ceiling_System",
        "Scale_Reference_Humans",
        "Lighting_Cameras",
    ]
    cols = {n: get_or_create_collection(n) for n in col_names}

    build_architecture(mats, cols)
    build_front_teaching_zone(mats, cols)
    build_octagonal_islands(mats, cols)
    build_column_variant("D060", mats, cols)
    build_column_variant("D085", mats, cols)
    build_sandboxes_and_entrance_zones(mats, cols)
    _, pendant_count, min_pendant_bot = build_ceiling_system(mats, cols)
    build_scale_humans(mats, cols)
    setup_greybox_lighting(cols)
    cams = setup_cameras(cols)

    # Run automated engineering audit
    audit = run_engineering_audit(pendant_count, min_pendant_bot)
    audit_path = os.path.join(shots_dir, "audit_metrics.json")
    with open(audit_path, "w", encoding="utf-8") as f:
        json.dump(audit, f, ensure_ascii=False, indent=2)

    # Configure renderer
    configure_render_engine(scene)
    default_var = TENTATIVE_PARAMS["default_column_variant"]

    # Export GLB with ALL toggleable groups present (Columns_D060, Columns_D085, Ceiling_System, Scale_Reference_Humans)
    # Three.js hides Scale_Reference_Humans and non-default column variant by default at load!
    if export_glb:
        for cn in col_names:
            set_collection_visibility(cn, True)
        # Exclude cameras/lights from GLB
        set_collection_visibility("Lighting_Cameras", False)
        glb_path = os.path.join(proj_dir, "models", "ai_stage01_blockout.glb")
        override_kwargs = {}
        for win in bpy.context.window_manager.windows:
            for area in win.screen.areas:
                if area.type == 'VIEW_3D':
                    region = next((r for r in area.regions if r.type == 'WINDOW'), None)
                    override_kwargs = {"window": win, "screen": win.screen, "area": area, "region": region}
                    break
            if override_kwargs:
                break
        with bpy.context.temp_override(**override_kwargs):
            bpy.ops.export_scene.gltf(
                filepath=glb_path,
                export_format='GLB',
                use_visible=True,
                export_cameras=False,
                export_lights=False,
                export_apply=True,
                export_yup=True,
            )
        audit["glb_path"] = glb_path
        audit["glb_size_kb"] = round(os.path.getsize(glb_path) / 1024.0, 1)

    # Restore Lighting_Cameras visible
    set_collection_visibility("Lighting_Cameras", True)

    # Render all required Stage 1 views + Column Diameter 0.60m vs 0.85m A/B frames
    if render_shots:
        # Helper to set active column variant
        def show_variant(vkey):
            set_collection_visibility("Columns_D060", vkey == "D060")
            set_collection_visibility("Columns_D085", vkey == "D085")

        show_variant(default_var)

        # 01: Top-down Ortho (Ceiling HIDDEN, Humans HIDDEN) — portrait aspect matching 14x21m room!
        set_collection_visibility("Ceiling_System", False)
        set_collection_visibility("Scale_Reference_Humans", False)
        render_camera(scene, cams["Cam_01_TopOrtho"], os.path.join(shots_dir, "01_top_ortho_no_ceiling.png"), width=1200, height=1800)

        # 02: 45 deg Iso global (Ceiling HIDDEN, Humans HIDDEN)
        render_camera(scene, cams["Cam_02_Iso45"], os.path.join(shots_dir, "02_iso45_no_ceiling.png"), width=1600, height=1000)

        # 03: Entrance eye 1.60m to screen (Ceiling VISIBLE, 1.70m Humans VISIBLE for scale verification!)
        set_collection_visibility("Ceiling_System", True)
        set_collection_visibility("Scale_Reference_Humans", True)
        render_camera(scene, cams["Cam_03_Entrance160"], os.path.join(shots_dir, "03_entrance_eye160_to_screen.png"), width=1600, height=1000)

        # 04: Podium back to entrance (Ceiling VISIBLE, Humans VISIBLE)
        render_camera(scene, cams["Cam_04_PodiumBack"], os.path.join(shots_dir, "04_podium_to_entrance.png"), width=1600, height=1000)

        # 05: Student seated eye 1.18m looking at 5.60m teaching screen (monitors + columns sightline check!)
        set_collection_visibility("Scale_Reference_Humans", False)
        render_camera(scene, cams["Cam_05_StudentSeated"], os.path.join(shots_dir, "05_student_seated_to_screen.png"), width=1600, height=1000)

        # 06: Between two experimental islands
        render_camera(scene, cams["Cam_06_BetweenIslands"], os.path.join(shots_dir, "06_between_islands.png"), width=1600, height=1000)

        # 07: Sandboxes & Robot display zone (with 1.70m sandbox human scale!)
        set_collection_visibility("Scale_Reference_Humans", True)
        render_camera(scene, cams["Cam_07_Sandboxes"], os.path.join(shots_dir, "07_sandboxes_zone.png"), width=1600, height=1000)

        # 08: Upward look at tech columns, flared trumpet capitals, double light rings, constellations & planets
        set_collection_visibility("Scale_Reference_Humans", False)
        render_camera(scene, cams["Cam_08_UpwardCeiling"], os.path.join(shots_dir, "08_upward_columns_rings_ceiling.png"), width=1600, height=1000)

        # 10a/b/c/d: Same-camera A/B comparison frames for D060 vs D085 (Entrance Panorama + Seated Sightline)
        set_collection_visibility("Ceiling_System", True)
        set_collection_visibility("Scale_Reference_Humans", True)
        for vkey in ("D060", "D085"):
            show_variant(vkey)
            render_camera(scene, cams["Cam_03_Entrance160"], os.path.join(shots_dir, f"_cmp_entrance_{vkey}.png"), width=1280, height=800)
        set_collection_visibility("Scale_Reference_Humans", False)
        for vkey in ("D060", "D085"):
            show_variant(vkey)
            render_camera(scene, cams["Cam_05b_StudentWorstCol"], os.path.join(shots_dir, f"_cmp_seated_{vkey}.png"), width=1280, height=800)

    # Final saved Blender state: default column variant visible, Ceiling visible, Humans HIDDEN by default!
    set_collection_visibility("Ceiling_System", True)
    set_collection_visibility("Scale_Reference_Humans", False)
    set_collection_visibility("Columns_D060", default_var == "D060")
    set_collection_visibility("Columns_D085", default_var == "D085")
    scene.camera = cams["Cam_03_Entrance160"]

    # Update audit json with GLB size
    with open(audit_path, "w", encoding="utf-8") as f:
        json.dump(audit, f, ensure_ascii=False, indent=2)

    if save_blend:
        blend_path = os.path.join(proj_dir, "blender", "ai_stage01_blockout.blend")
        bpy.ops.wm.save_as_mainfile(filepath=blend_path)
        audit["blend_path"] = blend_path

    return audit


if __name__ == "__main__":
    summary = build_all(render_shots=True, export_glb=True, save_blend=True)
    print("STAGE 1 BUILD COMPLETE:", json.dumps({
        "x_sum_m": summary["x_sum_m"],
        "y_sum_left_m": summary["y_sum_left_m"],
        "y_sum_right_m": summary["y_sum_right_m"],
        "clearances": summary["clearances"],
        "glb_size_kb": summary.get("glb_size_kb"),
        "D060_avg": summary["sightlines"]["D060"]["avg_low_mon_pct"],
        "D085_avg": summary["sightlines"]["D085"]["avg_low_mon_pct"],
    }, ensure_ascii=False))
