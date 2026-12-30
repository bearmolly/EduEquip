"""
EduEquip Lab 3D V2 — Stage 1 Final Calibration:
Full-Room Clay Blockout, Metric Scale Lock-In (1.50m Central Aisle), 32 Varied Extraction Arms
with Automated <1mm Continuity Verification, and 1440x1024 Exact Ref 4 Aspect-Ratio Acceptance Camera.

STRICT STAGE 1 SCOPE ONLY:
  - Pure clay blockout geometry (NO Stage 2 fine bevels/screws/knurling, NO Stage 3 PBR/Cycles baking).
  - V1 files (frontend/index.html, frontend/demo-lab-3d.html, frontend/lab-3d/) are NEVER touched.
"""
import os
import math
import bpy
import bmesh
from mathutils import Vector, Euler

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BLEND_PATH = os.path.join(BASE_DIR, "blender", "stage01_blockout.blend")

# =============================================================================
# 1. PHOTO-CONFIRMED PARAMETERS (Derived Directly From Ref 4 & 600mm Floor Grid)
# =============================================================================
CONFIRMED_FROM_PHOTO = {
    "tile_grid":        0.60,   # 600 x 600 mm ceramic floor & ceiling grid (metric ruler in Ref 4)
    "table_w":          1.24,   # Single 2-seat student table width (~2.05 floor tiles)
    "table_d":          0.62,   # Student table depth (~1.03 floor tiles)
    "table_h":          0.78,   # Standard middle-school chemistry workbench height
    "sink_w":           0.48,   # Independent narrow dark sink pillar width (~0.8 tile)
    "sink_d":           0.64,   # Independent sink pillar depth
    "sink_h":           0.80,   # Sink rim slightly proud of glass tabletop (+20 mm)
    "double_island_w":  2.96,   # Table A (1.24) + Sink Pillar (0.48) + Table B (1.24)
    "stool_seat_h":     0.47,   # Five-star lab stool seat height (tucks cleanly under 0.78m apron)
    "stool_seat_r":     0.158,  # Seat cushion radius (Ø 316 mm)
    "stool_base_r":     0.22,   # Five-star chrome spider base radius (Ø 440 mm)
    "vent_box_w":       1.88,   # Overhead trapezoidal chamfered ventilation housing width
    "vent_box_d":       0.42,   # Overhead housing depth
    "vent_box_h":       0.24,   # Overhead housing height
    "vent_duct_w":      0.38,   # Central rectangular white vertical ceiling duct width
    "vent_duct_d":      0.24,   # Central vertical duct depth
    "arm_pipe_r":       0.025,  # Articulated extraction arm round pipe radius (Ø 50 mm)
    "arm_hood_r":       0.165,  # Wide-mouth transparent dome hood radius (Ø 330 mm)
    "arms_per_island":  4,      # 2 arms serving Table A (-X) + 2 arms serving Table B (+X)
    "cabinet_w":        0.84,   # Single aluminum glass-door cabinet module width (5 units on left rear wall)
    "cabinet_d":        0.44,   # Cabinet depth
    "cabinet_h":        2.06,   # Cabinet height (beige curtains visible above cabinets in Ref 4)
    "ref4_aspect_res":  (1440, 1024),  # Exact 1.40625 aspect match to Ref 4 raw 1080x768 photo
}

# =============================================================================
# 2. TENTATIVE PARAMETERS (Not Directly Measurable From Ref 4 — Easy 1-Click Tune)
# =============================================================================
TENTATIVE_PARAMS = {
    # Room envelope (10.20 m = 17 tiles wide x 12.00 m = 20 tiles deep x 3.28 m tall)
    "room_x_min":       -5.10,  # Left outer window/cabinet wall
    "room_x_max":        5.10,  # Right inner wall (total width = 10.20 m)
    "room_y_min":       -5.40,  # Rear entry wall
    "room_y_max":        6.60,  # Front blackboard/podium wall (total length = 12.00 m)
    "room_height":       3.28,  # Ceiling height (estimated from duct neck + vent box + table height)
    # 2 Columns x 4 Rows = 8 Double-Islands (32 student seats) with ~1.50 m Central Main Aisle!
    "central_aisle_w":   1.50,  # Exact clear width between Col 1 (+X edge -0.75) & Col 2 (-X edge +0.75)
    "col_xs":           [-2.23, 2.23],                 # Derived: ±(central_aisle_w/2 + double_island_w/2)
    "row_pitch_y":       1.52,  # 0.62 m table + 0.90 m clear row gap (leaves 0.50 m net walk with 0.40 m pulled-out stool)
    "row_ys":           [-2.28, -0.76, 0.76, 2.28],    # 4 rows symmetrically spaced along Y
    "stool_pullout_ref": 0.40,  # Reference seated stool pull-out distance for circulation audit (0.35–0.45 m)
    # Overhead ventilation clearance
    "vent_box_z_bot":    2.56,  # Leaves 0.48 m vertical ceiling duct neck to 3.28 m ceiling
    # Left wall window geometry & structural pillar
    "win_z0":            0.88,
    "win_z1":            2.86,
    "pillar_y_span":     (0.05, 0.56),
    # Front teacher podium & sliding blackboard/whiteboard (aligned with Ref 1 full-room teaching logic)
    "teacher_desk_y":    4.79,  # 1.81 m front clearance from Row 4; 1.42 m teacher standing space behind desk
    "teacher_desk_size": (2.40, 0.78, 0.86),
    "blackboard_size":   (4.20, 0.06, 1.32),
    "whiteboard_size":   (2.05, 0.08, 1.20),
    "board_center_z":    1.72,
}

# =============================================================================
# 3. LOCKED ACCEPTANCE & REVIEW CAMERAS (All Parameters Centralized)
# =============================================================================
CAMERAS_CFG = {
    # Fixed Ref 4 Benchmark Camera (1440 x 1024 exact 1.40625 aspect ratio — calibrated to Ref 4 projective framing!)
    "CAM_Ref4_Match": {
        "loc": (4.68, -5.08, 1.56),
        "target": (0.65, 1.35, 0.84),
        "lens": 26.5,
        "res": (1440, 1024),
    },
    # Entry 1.60 m Natural Human-Eye Walkthrough Camera (looking down 1.50 m central aisle toward podium/whiteboard)
    "CAM_Entry_HumanEye": {
        "loc": (0.14, -4.35, 1.60),
        "target": (0.00, 6.60, 1.46),
        "lens": 38.0,
        "res": (1440, 900),
    },
    # Teacher Podium Reverse Viewpoint (1.60 m behind teacher desk looking back across all 4 rows, cabinets & back wall)
    "CAM_Teacher_Reverse": {
        "loc": (0.00, 5.45, 1.60),
        "target": (-0.25, -5.40, 1.34),
        "lens": 32.0,
        "res": (1440, 900),
    },
    # Between-Row / Side Aisle Walkthrough View (1.56 m showing full row gap, pulled-out stool clearance & varied arms)
    "CAM_Aisle_SideWalk": {
        "loc": (-0.55, -1.52, 1.56),
        "target": (3.40, -1.52, 1.06),
        "lens": 30.0,
        "res": (1440, 900),
    },
    # Single Complete Station Preview Camera (isolated view of Row 1 Col 2: strictly inside room, full feet to ceiling duct!)
    "CAM_Single_Station": {
        "loc": (4.82, -5.22, 1.56),
        "target": (2.23, -2.28, 1.34),
        "lens": 25.5,
        "res": (1440, 1024),
    },
    # Top Orthographic Plan Camera (1440 x 1080 — ortho_scale 18.0 fits full 10.2x12.0m room + annotation margins)
    "CAM_Top_Ortho": {
        "loc": (0.0, 0.60, 13.0),
        "target": (0.0, 0.60, 0.0),
        "ortho_scale": 18.0,
        "res": (1440, 1080),
    },
}


# =============================================================================
# CLEAN CLAY MATERIALS (Restrained Matte Blockout Palette)
# =============================================================================
def _clay_mat(name, rgba, roughness=0.84, alpha=1.0, emit=0.0):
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
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha
    if emit > 0.0 and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = rgba
        bsdf.inputs["Emission Strength"].default_value = emit
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    mat.surface_render_method = "BLENDED" if alpha < 0.99 else "DITHERED"
    return mat


def build_clay_materials():
    return {
        "wall":       _clay_mat("Clay_Wall",       (0.89, 0.89, 0.87, 1.0), 0.90),
        "floor":      _clay_mat("Clay_Floor",      (0.84, 0.82, 0.77, 1.0), 0.88),
        "grid_line":  _clay_mat("Clay_GridLine",   (0.56, 0.54, 0.50, 1.0), 0.92),
        "ceiling":    _clay_mat("Clay_Ceiling",    (0.91, 0.91, 0.90, 1.0), 0.90, emit=0.38),
        "ceil_grid":  _clay_mat("Clay_CeilGrid",   (0.72, 0.72, 0.71, 1.0), 0.90, emit=0.18),
        "led_panel":  _clay_mat("Clay_LEDPanel",   (1.00, 1.00, 0.98, 1.0), 0.40, emit=2.40),
        "table_top":  _clay_mat("Clay_TableTop",   (0.72, 0.80, 0.80, 1.0), 0.70),
        "table_trim": _clay_mat("Clay_TableTrim",  (0.32, 0.34, 0.36, 1.0), 0.82),
        "steel":      _clay_mat("Clay_SteelFrame", (0.64, 0.66, 0.69, 1.0), 0.76),
        "cubby":      _clay_mat("Clay_Cubby",      (0.66, 0.64, 0.74, 1.0), 0.82),
        "sink_dark":  _clay_mat("Clay_SinkDark",   (0.13, 0.14, 0.16, 1.0), 0.82),
        "sink_basin": _clay_mat("Clay_SinkBasin",  (0.06, 0.07, 0.08, 1.0), 0.88),
        "sink_door":  _clay_mat("Clay_SinkDoor",   (0.62, 0.64, 0.66, 1.0), 0.80),
        "faucet":     _clay_mat("Clay_Faucet",     (0.91, 0.92, 0.94, 1.0), 0.66),
        "stool_leg":  _clay_mat("Clay_StoolLeg",   (0.60, 0.62, 0.66, 1.0), 0.64),
        "stool_seat": _clay_mat("Clay_StoolSeat",  (0.64, 0.62, 0.70, 1.0), 0.82),
        "vent_white": _clay_mat("Clay_VentWhite",  (0.91, 0.92, 0.93, 1.0), 0.76, emit=0.08),
        "vent_strip": _clay_mat("Clay_VentStrip",  (0.17, 0.19, 0.23, 1.0), 0.82),
        "vent_ctrl":  _clay_mat("Clay_VentCtrl",   (0.86, 0.88, 0.90, 1.0), 0.76),
        "arm_pipe":   _clay_mat("Clay_ArmPipe",    (0.76, 0.78, 0.80, 1.0), 0.74),
        "arm_joint":  _clay_mat("Clay_ArmJoint",   (0.86, 0.87, 0.88, 1.0), 0.76),
        "arm_cap":    _clay_mat("Clay_ArmCap",     (0.20, 0.22, 0.26, 1.0), 0.80),
        "hood":       _clay_mat("Clay_HoodClear",  (0.84, 0.88, 0.90, 1.0), 0.55, alpha=0.42),
        "cab_frame":  _clay_mat("Clay_CabFrame",   (0.72, 0.74, 0.76, 1.0), 0.80),
        "cab_back":   _clay_mat("Clay_CabBack",    (0.80, 0.81, 0.82, 1.0), 0.86),
        "cab_bin":    _clay_mat("Clay_CabBinBlue", (0.24, 0.39, 0.70, 1.0), 0.82),
        "window_blk": _clay_mat("Clay_WinFrame",   (0.16, 0.17, 0.19, 1.0), 0.82),
        "window_sky": _clay_mat("Clay_WinSky",     (0.98, 0.98, 0.94, 1.0), 0.40, emit=1.55),
        "curtain":    _clay_mat("Clay_Curtain",    (0.82, 0.79, 0.72, 1.0), 0.90),
        "board_blk":  _clay_mat("Clay_Blackboard", (0.22, 0.27, 0.25, 1.0), 0.86),
        "board_scr":  _clay_mat("Clay_Whiteboard", (0.72, 0.78, 0.84, 1.0), 0.75),
        "prop_blue":  _clay_mat("Clay_PropBlue",   (0.22, 0.40, 0.74, 1.0), 0.80),
        "prop_dark":  _clay_mat("Clay_PropDark",   (0.20, 0.21, 0.23, 1.0), 0.82),
        "prop_glass": _clay_mat("Clay_PropGlass",  (0.76, 0.84, 0.86, 1.0), 0.65, alpha=0.52),
    }


# =============================================================================
# CLEAN STAGE 1 BLOCKOUT PRIMITIVES
# =============================================================================
def _link(obj, col):
    if obj.name not in col.objects:
        col.objects.link(obj)
    return obj


def _empty(name, col, parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    o = bpy.data.objects.new(name, None)
    o.location = loc
    o.rotation_euler = rot
    if parent:
        o.parent = parent
    return _link(o, col)


def _mesh_obj(bm, name, mat, col, parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m = bpy.data.meshes.new(name)
    bm.to_mesh(m)
    bm.free()
    if mat:
        m.materials.append(mat)
    o = bpy.data.objects.new(name, m)
    o.location = loc
    o.rotation_euler = rot
    if parent:
        o.parent = parent
    return _link(o, col)


def add_box(name, size, mat, col, parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    return _mesh_obj(bm, name, mat, col, parent, loc, rot)


def add_chamfer_vent_box(name, w, d, h, mat, col, parent=None, loc=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(w, d, h), verts=bm.verts)
    long_edges = [e for e in bm.edges if abs(e.verts[0].co.x - e.verts[1].co.x) > w * 0.5]
    bmesh.ops.bevel(bm, geom=long_edges, offset=0.055, segments=1, affect="EDGES", clamp_overlap=True)
    return _mesh_obj(bm, name, mat, col, parent, loc)


def add_cyl(name, r1, r2, depth, mat, col, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), segs=16):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=depth)
    return _mesh_obj(bm, name, mat, col, parent, loc, rot)


def add_seg(name, p0, p1, r, mat, col, parent=None, segs=12):
    v0, v1 = Vector(p0), Vector(p1)
    d = v1 - v0
    length = d.length
    if length < 1e-4:
        return None
    mid = (v0 + v1) * 0.5
    q = d.normalized().to_track_quat("Z", "Y")
    return add_cyl(name, r, r, length, mat, col, parent, loc=mid, rot=q.to_euler(), segs=segs)


# =============================================================================
# 1. ARCHITECTURE SHELL + 600mm FLOOR & CEILING GRIDS + LEFT CABINETS
# =============================================================================
def build_architecture(M, cols):
    x0, x1 = TENTATIVE_PARAMS["room_x_min"], TENTATIVE_PARAMS["room_x_max"]
    y0, y1 = TENTATIVE_PARAMS["room_y_min"], TENTATIVE_PARAMS["room_y_max"]
    W, L, H = x1 - x0, y1 - y0, TENTATIVE_PARAMS["room_height"]
    xm, ym = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    wt = 0.20
    tile = CONFIRMED_FROM_PHOTO["tile_grid"]

    # Floor + 600x600mm grid lines
    c_fl = cols["Arch_Floor"]
    add_box("Floor_Slab", (W, L, 0.08), M["floor"], c_fl, loc=(xm, ym, -0.04))
    bm_g = bmesh.new()
    lw = 0.006
    for i in range(int(round(W / tile)) + 1):
        gx = x0 + i * tile
        m = bmesh.ops.create_cube(bm_g, size=1.0)
        bmesh.ops.scale(bm_g, vec=(lw, L, 0.003), verts=m["verts"])
        bmesh.ops.translate(bm_g, vec=(gx, ym, 0.0015), verts=m["verts"])
    for j in range(int(round(L / tile)) + 1):
        gy = y0 + j * tile
        m = bmesh.ops.create_cube(bm_g, size=1.0)
        bmesh.ops.scale(bm_g, vec=(W, lw, 0.003), verts=m["verts"])
        bmesh.ops.translate(bm_g, vec=(xm, gy, 0.0015), verts=m["verts"])
    _mesh_obj(bm_g, "Floor_TileGrid_600mm", M["grid_line"], c_fl)

    # Ceiling + 600x600mm grid + flush square LED light panels
    c_cl = cols["Arch_Ceiling"]
    add_box("Ceiling_Slab", (W, L, 0.08), M["ceiling"], c_cl, loc=(xm, ym, H + 0.04))
    bm_cg = bmesh.new()
    for i in range(int(round(W / tile)) + 1):
        gx = x0 + i * tile
        m = bmesh.ops.create_cube(bm_cg, size=1.0)
        bmesh.ops.scale(bm_cg, vec=(0.008, L, 0.003), verts=m["verts"])
        bmesh.ops.translate(bm_cg, vec=(gx, ym, H - 0.0015), verts=m["verts"])
    for j in range(int(round(L / tile)) + 1):
        gy = y0 + j * tile
        m = bmesh.ops.create_cube(bm_cg, size=1.0)
        bmesh.ops.scale(bm_cg, vec=(W, 0.008, 0.003), verts=m["verts"])
        bmesh.ops.translate(bm_cg, vec=(xm, gy, H - 0.0015), verts=m["verts"])
    _mesh_obj(bm_cg, "Ceiling_Grid_600mm", M["ceil_grid"], c_cl)
    for lx in (-3.00, 0.0, 3.00):
        for ly in (-3.60, -1.80, 0.00, 1.80, 3.60, 5.40):
            add_box(f"Ceiling_LED_{lx:.1f}_{ly:.1f}", (0.60, 0.60, 0.014), M["led_panel"], c_cl, loc=(lx, ly, H - 0.007))

    # Front Wall (+Y = y1): Sliding Blackboard + Centered Interactive Whiteboard
    c_wf = cols["Arch_WallFront"]
    add_box("Wall_Front", (W + wt * 2, wt, H), M["wall"], c_wf, loc=(xm, y1 + wt / 2, H / 2))
    bb_s = TENTATIVE_PARAMS["blackboard_size"]
    wb_s = TENTATIVE_PARAMS["whiteboard_size"]
    bz = TENTATIVE_PARAMS["board_center_z"]
    add_box("Front_Blackboard", bb_s, M["board_blk"], c_wf, loc=(0.0, y1 - bb_s[1] / 2, bz))
    add_box("Front_Whiteboard_Screen", wb_s, M["board_scr"], c_wf, loc=(0.0, y1 - wb_s[1] / 2 - 0.01, bz))
    add_box("Front_Slogan_Zone", (1.60, 0.015, 0.72), M["cab_frame"], c_wf, loc=(-3.60, y1 - 0.01, 2.12))

    # Back Wall (-Y = y0) with rear doorway & clean architectural closure for teacher reverse view!
    c_wb = cols["Arch_WallBack"]
    add_box("Wall_Back", (W + wt * 2, wt, H), M["wall"], c_wb, loc=(xm, y0 - wt / 2, H / 2))
    # Rear entrance door placeholder on back-right wall (provisional)
    add_box("Back_Door_Frame", (1.06, 0.06, 2.18), M["window_blk"], c_wb, loc=(3.80, y0 + 0.03, 1.09))
    add_box("Back_Door_Leaf", (0.94, 0.04, 2.12), M["cab_frame"], c_wb, loc=(3.80, y0 + 0.035, 1.06))
    # Rear wall subtle baseboard & notice board placeholder
    add_box("Back_NoticeBoard", (2.40, 0.03, 1.10), M["cab_back"], c_wb, loc=(0.0, y0 + 0.02, 1.68))

    # Right Wall (+X = x1) with front door placeholder & clean wall rhythm
    c_wr = cols["Arch_WallRight"]
    add_box("Wall_Right", (wt, L, H), M["wall"], c_wr, loc=(x1 + wt / 2, ym, H / 2))
    add_box("Right_FrontDoor_Frame", (0.06, 1.06, 2.18), M["window_blk"], c_wr, loc=(x1 - 0.03, 5.45, 1.09))
    add_box("Right_FrontDoor_Leaf", (0.04, 0.94, 2.12), M["cab_frame"], c_wr, loc=(x1 - 0.035, 5.45, 1.06))

    # Left Wall (-X = x0): Tall Black-Framed Windows + Curtains + Structural Pillar + Safety Plaque!
    c_wl = cols["Arch_WallLeft"]
    wz0, wz1 = TENTATIVE_PARAMS["win_z0"], TENTATIVE_PARAMS["win_z1"]
    py0, py1 = TENTATIVE_PARAMS["pillar_y_span"]
    add_box("Wall_Left_Low", (wt, L, wz0), M["wall"], c_wl, loc=(x0 - wt / 2, ym, wz0 / 2))
    add_box("Wall_Left_Top", (wt, L, H - wz1), M["wall"], c_wl, loc=(x0 - wt / 2, ym, (wz1 + H) / 2))
    piers = [(y0, -4.45), (py0, py1), (4.65, y1)]
    for idx, (ya, yb) in enumerate(piers):
        add_box(f"Wall_Left_Pier_{idx}", (wt + 0.14, yb - ya, H), M["wall"], c_wl, loc=(x0 - wt / 2 + 0.07, (ya + yb) / 2, H / 2))
    add_box("LeftPillar_SafetyPlaque", (0.02, 0.38, 0.52), M["prop_blue"], c_wl, loc=(x0 + 0.15, (py0 + py1) * 0.5, 1.84))

    for bidx, (ya, yb) in enumerate(((-4.45, py0), (py1, 4.65))):
        bw, by, bh, bz_w = yb - ya, (ya + yb) * 0.5, wz1 - wz0, (wz0 + wz1) * 0.5
        add_box(f"Win_BackGlow_{bidx}", (0.04, bw, bh), M["window_sky"], c_wl, loc=(x0 - 0.12, by, bz_w))
        add_box(f"Win_FrmBot_{bidx}", (0.08, bw, 0.05), M["window_blk"], c_wl, loc=(x0 - 0.04, by, wz0 + 0.025))
        add_box(f"Win_FrmTop_{bidx}", (0.08, bw, 0.05), M["window_blk"], c_wl, loc=(x0 - 0.04, by, wz1 - 0.025))
        add_box(f"Win_Transom_{bidx}", (0.07, bw, 0.04), M["window_blk"], c_wl, loc=(x0 - 0.04, by, wz1 - 0.54))
        for k in range(4):
            my = ya + bw * (k / 3.0)
            add_box(f"Win_Mul_{bidx}_{k}", (0.07, 0.045, bh), M["window_blk"], c_wl, loc=(x0 - 0.04, my, bz_w))
        if bidx == 0:
            # Beige pleated curtain placeholder behind & rising above the 5 rear-left cabinets (matches Ref 4)
            add_box("Curtain_RearBay", (0.06, bw - 0.06, 2.25), M["curtain"], c_wl, loc=(x0 + 0.03, by, 1.88))
        else:
            add_box("Curtain_FrontL", (0.09, 0.72, 2.75), M["curtain"], c_wl, loc=(x0 + 0.05, ya + 0.38, 1.56))
            add_box("Curtain_FrontR", (0.09, 0.72, 2.75), M["curtain"], c_wl, loc=(x0 + 0.05, yb - 0.38, 1.56))

    # Left Wall 5-Unit Open-Shelved Glass-Door Instrument Cabinets with Interior Blue Bins
    c_cab = cols["Equip_Cabinets"]
    cab_w = CONFIRMED_FROM_PHOTO["cabinet_w"]
    cab_d = CONFIRMED_FROM_PHOTO["cabinet_d"]
    cab_h = CONFIRMED_FROM_PHOTO["cabinet_h"]
    t = 0.024
    for ci in range(5):
        cy = -4.15 + ci * (cab_w + 0.015)
        croot = _empty(f"Cabinet_Left_0{ci+1}", c_cab, loc=(x0 + 0.06 + cab_d / 2, cy, 0.0))
        add_box(f"Cab_Back_{ci}", (t, cab_w, cab_h), M["cab_back"], c_cab, croot, loc=(-cab_d / 2 + t / 2, 0, cab_h / 2))
        add_box(f"Cab_SideA_{ci}", (cab_d, t, cab_h), M["cab_frame"], c_cab, croot, loc=(0, -cab_w / 2 + t / 2, cab_h / 2))
        add_box(f"Cab_SideB_{ci}", (cab_d, t, cab_h), M["cab_frame"], c_cab, croot, loc=(0,  cab_w / 2 - t / 2, cab_h / 2))
        add_box(f"Cab_Top_{ci}", (cab_d, cab_w, t), M["cab_frame"], c_cab, croot, loc=(0, 0, cab_h - t / 2))
        add_box(f"Cab_Bot_{ci}", (cab_d, cab_w, 0.08), M["cab_frame"], c_cab, croot, loc=(0, 0, 0.04))
        for sz in (0.48, 0.88, 1.28, 1.66):
            add_box(f"Cab_Sh_{ci}_{sz:.2f}", (cab_d - 0.04, cab_w - 0.04, 0.020), M["cab_frame"], c_cab, croot, loc=(0, 0, sz))
            if sz <= 1.30:
                add_box(f"Cab_BinA_{ci}_{sz:.2f}", (0.30, 0.28, 0.15), M["cab_bin"], c_cab, croot, loc=(0.02, -0.19, sz + 0.085))
                if (ci + int(sz * 10)) % 2 == 0:
                    add_box(f"Cab_BinB_{ci}_{sz:.2f}", (0.30, 0.28, 0.15), M["cab_bin"], c_cab, croot, loc=(0.02, 0.19, sz + 0.085))


# =============================================================================
# 2. DOUBLE-LINKED LAB ISLANDS (2 Cols x 4 Rows = 32 Student Seats)
# =============================================================================
def _build_stool_blockout(name, M, col, parent, loc=(0, 0, 0), yaw_deg=0.0):
    sroot = _empty(name, col, parent=parent, loc=loc, rot=(0, 0, math.radians(yaw_deg)))
    sh = CONFIRMED_FROM_PHOTO["stool_seat_h"]
    sr = CONFIRMED_FROM_PHOTO["stool_seat_r"]
    br = CONFIRMED_FROM_PHOTO["stool_base_r"]
    add_cyl(f"{name}_Col", 0.017, 0.017, sh - 0.07, M["stool_leg"], col, sroot, loc=(0, 0, 0.235), segs=12)
    add_cyl(f"{name}_Seat", sr, sr, 0.038, M["stool_seat"], col, sroot, loc=(0, 0, sh), segs=18)
    for k in range(5):
        ang = k * (2 * math.pi / 5.0)
        add_seg(f"{name}_Leg_{k}", (0, 0, 0.115), (br * math.cos(ang), br * math.sin(ang), 0.018), 0.0085, M["stool_leg"], col, sroot, segs=8)
        add_cyl(f"{name}_Pad_{k}", 0.015, 0.013, 0.018, M["sink_dark"], col, sroot, loc=(br * math.cos(ang), br * math.sin(ang), 0.009), segs=10)
    # Lightweight 5-segment chrome footrest ring polygon (airy open center instead of solid disk)
    r_ring = 0.148
    for k in range(5):
        a0 = k * (2 * math.pi / 5.0)
        a1 = (k + 1) * (2 * math.pi / 5.0)
        add_seg(f"{name}_RingSeg_{k}", (r_ring * math.cos(a0), r_ring * math.sin(a0), 0.155), (r_ring * math.cos(a1), r_ring * math.sin(a1), 0.155), 0.0065, M["stool_leg"], col, sroot, segs=8)


def _build_single_table(name, M, col, parent, loc=(0, 0, 0), stool_pull_idx=0):
    troot = _empty(name, col, parent=parent, loc=loc)
    W = CONFIRMED_FROM_PHOTO["table_w"]
    D = CONFIRMED_FROM_PHOTO["table_d"]
    H = CONFIRMED_FROM_PHOTO["table_h"]

    add_box(f"{name}_Top", (W - 0.02, D - 0.02, 0.024), M["table_top"], col, troot, loc=(0, 0, H - 0.012))
    add_box(f"{name}_Trim", (W, D, 0.030), M["table_trim"], col, troot, loc=(0, 0, H - 0.018))
    lx, ly = W / 2 - 0.052, D / 2 - 0.050
    for sx in (-1, 1):
        for sy in (-1, 1):
            add_box(f"{name}_Leg_{sx}_{sy}", (0.058, 0.042, H - 0.034), M["steel"], col, troot, loc=(sx * lx, sy * ly, (H - 0.034) / 2))
        add_box(f"{name}_Tie_{sx}", (0.034, D - 0.14, 0.032), M["steel"], col, troot, loc=(sx * lx, 0, 0.15))
    add_box(f"{name}_ApronF", (W - 0.14, 0.032, 0.044), M["steel"], col, troot, loc=(0, -ly, H - 0.054))
    add_box(f"{name}_ApronB", (W - 0.14, 0.032, 0.044), M["steel"], col, troot, loc=(0, ly, H - 0.054))
    add_box(f"{name}_Cubby", (W - 0.22, 0.34, 0.095), M["cubby"], col, troot, loc=(0, 0.02, H - 0.125))

    # Two stools: naturally tucked slightly differently; on Row 2 Col 2 Table A demonstrate 1 realistic pulled-out stool (-0.42 m) for circulation verification!
    y_s1 = -0.10 - (0.03 * (stool_pull_idx % 3))
    y_s2 = -0.13 - (0.04 * ((stool_pull_idx + 1) % 3))
    if stool_pull_idx == 7:
        # Row 2 Col 2 Table A right stool pulled out ~0.40 m (table -Y edge = -0.31, stool outer edge at -0.71) for side-walk audit!
        y_s2 = -0.49
    _build_stool_blockout(f"{name}_Stool_1", M, col, troot, loc=(-0.29, y_s1, 0.0), yaw_deg=14 * ((stool_pull_idx % 3) - 1))
    _build_stool_blockout(f"{name}_Stool_2", M, col, troot, loc=( 0.30, y_s2, 0.0), yaw_deg=-18 * (((stool_pull_idx + 1) % 3) - 1))

    # Tabletop apparatus placeholders (Retort stand, Tripod, Alcohol lamp, Beaker)
    add_box(f"{name}_Prop_RSBase", (0.14, 0.21, 0.018), M["prop_blue"], col, troot, loc=(-0.24, -0.04, H + 0.009))
    add_cyl(f"{name}_Prop_RSRod", 0.0055, 0.0055, 0.48, M["steel"], col, troot, loc=(-0.24, 0.04, H + 0.25), segs=10)
    add_cyl(f"{name}_Prop_TripodTop", 0.056, 0.056, 0.008, M["prop_dark"], col, troot, loc=(0.14, -0.06, H + 0.145), segs=14)
    for k in range(3):
        a = k * (2 * math.pi / 3.0) + 0.4
        add_seg(f"{name}_Prop_TPLeg_{k}", (0.14 + 0.05 * math.cos(a), -0.06 + 0.05 * math.sin(a), H + 0.145), (0.14 + 0.10 * math.cos(a), -0.06 + 0.10 * math.sin(a), H), 0.0038, M["prop_dark"], col, troot, segs=6)
    add_cyl(f"{name}_Prop_Lamp", 0.035, 0.020, 0.092, M["prop_glass"], col, troot, loc=(-0.44, -0.08, H + 0.046), segs=12)
    add_cyl(f"{name}_Prop_Beaker", 0.036, 0.036, 0.098, M["prop_glass"], col, troot, loc=(0.38, 0.08, H + 0.049), segs=14)


def _build_sink_pillar(name, M, col, parent, loc=(0, 0, 0)):
    sroot = _empty(name, col, parent=parent, loc=loc)
    W = CONFIRMED_FROM_PHOTO["sink_w"]
    D = CONFIRMED_FROM_PHOTO["sink_d"]
    H = CONFIRMED_FROM_PHOTO["sink_h"]

    add_box(f"{name}_Plinth", (W - 0.03, D - 0.05, 0.07), M["sink_dark"], col, sroot, loc=(0, 0, 0.035))
    rim_h = 0.17
    add_box(f"{name}_Body", (W - 0.02, D - 0.03, H - rim_h - 0.07), M["sink_door"], col, sroot, loc=(0, 0, 0.07 + (H - rim_h - 0.07) / 2))
    rz = H - rim_h / 2
    add_box(f"{name}_RimF", (W, 0.06, rim_h), M["sink_dark"], col, sroot, loc=(0, -D / 2 + 0.03, rz))
    add_box(f"{name}_RimB", (W, 0.16, rim_h), M["sink_dark"], col, sroot, loc=(0,  D / 2 - 0.08, rz))
    add_box(f"{name}_RimL", (0.05, D, rim_h), M["sink_dark"], col, sroot, loc=(-W / 2 + 0.025, 0, rz))
    add_box(f"{name}_RimR", (0.05, D, rim_h), M["sink_dark"], col, sroot, loc=( W / 2 - 0.025, 0, rz))
    add_box(f"{name}_BasinFloor", (W - 0.08, D - 0.18, 0.02), M["sink_basin"], col, sroot, loc=(0, -0.05, H - rim_h + 0.01))

    fy = D / 2 - 0.08
    add_cyl(f"{name}_FaucetStem", 0.014, 0.014, 0.39, M["faucet"], col, sroot, loc=(0, fy, H + 0.195), segs=12)
    add_seg(f"{name}_FaucetArch1", (0, fy, H + 0.39), (0, fy - 0.088, H + 0.46), 0.011, M["faucet"], col, sroot, segs=10)
    add_seg(f"{name}_FaucetArch2", (0, fy - 0.088, H + 0.46), (0, fy - 0.175, H + 0.36), 0.011, M["faucet"], col, sroot, segs=10)
    add_seg(f"{name}_SideSpoutL", (0, fy, H + 0.14), (-0.085, fy - 0.075, H + 0.115), 0.0085, M["faucet"], col, sroot, segs=8)
    add_seg(f"{name}_SideSpoutR", (0, fy, H + 0.14), ( 0.085, fy - 0.075, H + 0.115), 0.0085, M["faucet"], col, sroot, segs=8)


def build_lab_islands(M, col):
    tw = CONFIRMED_FROM_PHOTO["table_w"]
    sw = CONFIRMED_FROM_PHOTO["sink_w"]
    off_t = sw / 2 + tw / 2
    t_counter = 0
    for r_idx, ry in enumerate(TENTATIVE_PARAMS["row_ys"]):
        for c_idx, cx in enumerate(TENTATIVE_PARAMS["col_xs"]):
            iroot = _empty(f"Island_R{r_idx+1}_C{c_idx+1}", col, loc=(cx, ry, 0.0))
            _build_single_table(f"Table_R{r_idx+1}_C{c_idx+1}_A", M, col, iroot, loc=(-off_t, 0, 0), stool_pull_idx=t_counter)
            t_counter += 1
            _build_sink_pillar(f"Sink_R{r_idx+1}_C{c_idx+1}", M, col, iroot, loc=(0, 0, 0))
            _build_single_table(f"Table_R{r_idx+1}_C{c_idx+1}_B", M, col, iroot, loc=( off_t, 0, 0), stool_pull_idx=t_counter)
            t_counter += 1


# =============================================================================
# 3. OVERHEAD VENTILATION MODULES & 32 NATURALLY VARIED EXTRACTION ARMS
#    + AUTOMATED GEOMETRIC CONTINUITY ASSERTION (< 1 mm across every joint!)
# =============================================================================
# 8 Realistic Pose Archetypes: (name, j1_z, j2_dx_mag, j2_dy, j2_z, j3_dx_mag, j3_dy, j3_z, hood_tilt_x_deg, hood_tilt_y_deg)
# Includes natural organic hood tilts (up to 48 deg stowed/side-angled, matching Ref 4's non-uniform real lab poses)
ARM_POSE_ARCHETYPES = [
    ("extended_low",   -0.28, 0.28, -0.14, -0.58, 0.22, -0.18, -0.88,  14.0, -10.0),
    ("working_mid",    -0.25, 0.24,  0.08, -0.52, 0.16,  0.06, -0.76,  -8.0,  12.0),
    ("stowed_high",    -0.20, 0.26,  0.14, -0.34, 0.14,  0.10, -0.48, -34.0,  26.0),
    ("side_swing_out", -0.26, 0.34, -0.06, -0.54, 0.32, -0.08, -0.78,  16.0, -32.0),
    ("high_tilted",    -0.22, 0.24, -0.18, -0.38, 0.18, -0.24, -0.52,  38.0, -24.0),
    ("compact_mid",    -0.24, 0.18,  0.12, -0.48, 0.10,  0.10, -0.72, -12.0,  14.0),
    ("reach_forward",  -0.26, 0.22,  0.20, -0.54, 0.18,  0.24, -0.82, -24.0,  18.0),
    ("angled_hover",   -0.24, 0.30, -0.10, -0.46, 0.24, -0.14, -0.66,  28.0, -28.0),
]

# Deterministic non-repetitive permutation across all 32 arms (8 islands x 4 arms)
ARM_POSE_SCHEDULE = [
    0, 2, 1, 4,   # R1_C1
    1, 4, 0, 3,   # R1_C2 (Hero Foreground Island — iconic mix of low working + high tilted + outward!)
    5, 1, 6, 2,   # R2_C1
    3, 7, 2, 0,   # R2_C2
    6, 4, 5, 1,   # R3_C1
    2, 0, 7, 4,   # R3_C2
    7, 5, 3, 6,   # R4_C1
    4, 6, 1, 2,   # R4_C2
]


def _build_arm_blockout(name, M, col, parent, mount_xy, branch_dir, pose_idx, arm_records):
    z_mount = TENTATIVE_PARAMS["vent_box_z_bot"]
    aroot = _empty(name, col, parent=parent, loc=(mount_xy[0], mount_xy[1], z_mount))

    pose_name, j1z, j2dx, j2dy, j2z, j3dx, j3dy, j3z, tx_deg, ty_deg = ARM_POSE_ARCHETYPES[pose_idx % len(ARM_POSE_ARCHETYPES)]
    r_pipe = CONFIRMED_FROM_PHOTO["arm_pipe_r"]
    r_hood = CONFIRMED_FROM_PHOTO["arm_hood_r"]

    # Ensure outer arm reaches slightly further outward (+0.10m extra X) than inner arm so sibling hoods NEVER collide!
    x_bias = 0.12 if abs(mount_xy[0]) > 0.55 else -0.04
    p0 = Vector((0.0, 0.0, 0.0))
    p1 = Vector((0.0, 0.0, j1z))
    p2 = Vector((branch_dir * (j2dx + x_bias), j2dy, j2z))
    p3 = Vector((branch_dir * (j3dx + x_bias * 1.15), j3dy, j3z))

    # Hood axis direction from p3 (tilted naturally!)
    hood_dir = Vector((0.0, 0.0, -1.0))
    hood_dir.rotate(Euler((math.radians(tx_deg), math.radians(ty_deg * branch_dir), 0.0)))
    hood_dir.normalize()
    neck_len = 0.085
    hood_h = 0.160
    p_neck_end = p3 + hood_dir * neck_len
    p_hood_mid = p_neck_end + hood_dir * (hood_h * 0.5)
    p_hood_rim = p_neck_end + hood_dir * hood_h

    # Ceiling mount flange flush with vent box bottom (Z=0 local)
    flange = add_cyl(f"{name}_Flange", 0.068, 0.068, 0.020, M["arm_pipe"], col, aroot, loc=(0, 0, -0.010), segs=16)
    seg0 = add_seg(f"{name}_Seg0", p0, p1, r_pipe, M["arm_pipe"], col, aroot, segs=12)
    seg1 = add_seg(f"{name}_Seg1", p1, p2, r_pipe * 0.96, M["arm_pipe"], col, aroot, segs=12)
    seg2 = add_seg(f"{name}_Seg2", p2, p3, r_pipe * 0.92, M["arm_pipe"], col, aroot, segs=12)
    neck = add_seg(f"{name}_Neck", p3, p_neck_end, r_pipe * 1.05, M["arm_joint"], col, aroot, segs=12)

    joints = []
    for ji, jp in enumerate((p1, p2, p3)):
        jhub = add_cyl(f"{name}_Joint_{ji}", 0.036, 0.036, 0.066, M["arm_joint"], col, aroot, loc=jp, rot=(math.radians(90), 0, 0), segs=14)
        add_cyl(f"{name}_Cap_{ji}", 0.026, 0.026, 0.076, M["arm_cap"], col, aroot, loc=jp, rot=(math.radians(90), 0, 0), segs=12)
        joints.append(jhub)

    # Flared wide-mouth dome hood aligned strictly along hood_dir starting at p_neck_end!
    # Cone default axis is +Z (radius1 at -Z, radius2 at +Z), so align +Z to (-hood_dir) -> small neck radius2 at p_neck_end, wide radius1 at p_hood_rim!
    q_hood = (-hood_dir).to_track_quat("Z", "Y")
    hood = add_cyl(f"{name}_Hood", r_hood, 0.034, hood_h, M["hood"], col, aroot, loc=p_hood_mid, rot=q_hood.to_euler(), segs=20)

    arm_records.append({
        "name": name,
        "pose": pose_name,
        "aroot": aroot,
        "flange": flange,
        "segs": [(seg0, p0, p1), (seg1, p1, p2), (seg2, p2, p3), (neck, p3, p_neck_end)],
        "joints": [(joints[0], p1), (joints[1], p2), (joints[2], p3)],
        "hood": (hood, p_neck_end, p_hood_rim, hood_h),
    })


def build_overhead_vents(M, col):
    H = TENTATIVE_PARAMS["room_height"]
    bw = CONFIRMED_FROM_PHOTO["vent_box_w"]
    bd = CONFIRMED_FROM_PHOTO["vent_box_d"]
    bh = CONFIRMED_FROM_PHOTO["vent_box_h"]
    z_bot = TENTATIVE_PARAMS["vent_box_z_bot"]
    z_mid = z_bot + bh / 2
    duct_h = H - (z_bot + bh)

    arm_records = []
    arm_idx = 0
    for r_idx, ry in enumerate(TENTATIVE_PARAMS["row_ys"]):
        for c_idx, cx in enumerate(TENTATIVE_PARAMS["col_xs"]):
            vroot = _empty(f"VentUnit_R{r_idx+1}_C{c_idx+1}", col, loc=(cx, ry, 0.0))
            add_box(f"VentDuct_R{r_idx+1}_C{c_idx+1}", (CONFIRMED_FROM_PHOTO["vent_duct_w"], CONFIRMED_FROM_PHOTO["vent_duct_d"], duct_h), M["vent_white"], col, vroot, loc=(0, 0, z_bot + bh + duct_h / 2))
            add_chamfer_vent_box(f"VentBox_R{r_idx+1}_C{c_idx+1}", bw, bd, bh, M["vent_white"], col, vroot, loc=(0, 0, z_mid))
            add_box(f"VentFasciaF_R{r_idx+1}_C{c_idx+1}", (bw - 0.14, 0.014, 0.115), M["vent_strip"], col, vroot, loc=(0, -bd / 2 - 0.004, z_mid - 0.005))
            add_box(f"VentCtrlF_R{r_idx+1}_C{c_idx+1}", (0.34, 0.018, 0.082), M["vent_ctrl"], col, vroot, loc=(0.56, -bd / 2 - 0.006, z_mid - 0.005))
            add_box(f"VentFasciaB_R{r_idx+1}_C{c_idx+1}", (bw - 0.14, 0.014, 0.115), M["vent_strip"], col, vroot, loc=(0,  bd / 2 + 0.004, z_mid - 0.005))

            mounts = [(-0.80, -0.06, -1), (-0.36, 0.06, -1), (0.36, -0.06, 1), (0.80, 0.06, 1)]
            for ai, (mx, my, bdir) in enumerate(mounts):
                pose_idx = ARM_POSE_SCHEDULE[arm_idx % len(ARM_POSE_SCHEDULE)]
                _build_arm_blockout(f"Arm_R{r_idx+1}_C{c_idx+1}_{ai+1}", M, col, vroot, (mx, my), bdir, pose_idx, arm_records)
                arm_idx += 1
    return arm_records


def verify_all_arms_continuity(scene, arm_records):
    """
    Mandatory automated geometric check across all 32 extraction arms:
      1. Evaluates actual world-space endpoint transforms via depsgraph.
      2. Asserts every segment-to-joint / flange-to-box / neck-to-hood connection error < 1.0 mm.
      3. Verifies zero hood-to-tabletop collision and zero sibling-arm intersection.
    """
    bpy.context.view_layer.update()
    max_err_mm = 0.0
    min_hood_z = 999.0
    max_hood_z = -999.0
    pose_counts = {}
    hood_centers_world = []

    for rec in arm_records:
        pose_counts[rec["pose"]] = pose_counts.get(rec["pose"], 0) + 1
        M_arm = rec["aroot"].matrix_world

        # Check flange top sits cleanly on vent_box_z_bot
        flange_top_z = (rec["flange"].matrix_world @ Vector((0, 0, 0.010))).z
        err_flange = abs(flange_top_z - TENTATIVE_PARAMS["vent_box_z_bot"]) * 1000.0
        max_err_mm = max(max_err_mm, err_flange)

        # Check every pipe segment's actual world-space start/end matches its expected local-to-world endpoints!
        for seg_obj, p_start_loc, p_end_loc in rec["segs"]:
            expected_start = M_arm @ p_start_loc
            expected_end = M_arm @ p_end_loc
            half_len = (p_end_loc - p_start_loc).length * 0.5
            actual_start = seg_obj.matrix_world @ Vector((0, 0, -half_len))
            actual_end = seg_obj.matrix_world @ Vector((0, 0, half_len))
            e0 = (actual_start - expected_start).length * 1000.0
            e1 = (actual_end - expected_end).length * 1000.0
            max_err_mm = max(max_err_mm, e0, e1)

        # Check each joint hub center matches expected world joint coordinate
        for j_obj, p_loc in rec["joints"]:
            ej = (j_obj.matrix_world.translation - (M_arm @ p_loc)).length * 1000.0
            max_err_mm = max(max_err_mm, ej)

        # Check hood upper neck ring matches p_neck_end & record hood rim clearance above table
        hood_obj, p_neck_loc, p_rim_loc, hood_h = rec["hood"]
        actual_hood_top = hood_obj.matrix_world @ Vector((0, 0, hood_h * 0.5))
        expected_hood_top = M_arm @ p_neck_loc
        eh = (actual_hood_top - expected_hood_top).length * 1000.0
        max_err_mm = max(max_err_mm, eh)

        rim_w = M_arm @ p_rim_loc
        min_hood_z = min(min_hood_z, rim_w.z)
        max_hood_z = max(max_hood_z, rim_w.z)
        hood_centers_world.append((rec["name"], hood_obj.matrix_world.translation.copy()))

    # Check minimum pairwise distance between hood centers (no interpenetration; Ø=0.33m -> center sep >= 0.33m)
    min_hood_sep = 999.0
    closest_pair = None
    for i in range(len(hood_centers_world)):
        for j in range(i + 1, len(hood_centers_world)):
            d = (hood_centers_world[i][1] - hood_centers_world[j][1]).length
            if d < min_hood_sep:
                min_hood_sep = d
                closest_pair = (hood_centers_world[i][0], hood_centers_world[j][0])

    assert len(arm_records) == 32, f"Expected 32 arms, got {len(arm_records)}"
    assert max_err_mm < 1.0, f"Arm joint continuity error {max_err_mm:.4f} mm >= 1.0 mm!"
    assert min_hood_z > CONFIRMED_FROM_PHOTO["table_h"] + 0.55, f"Hood too low: {min_hood_z:.3f} m"
    assert min_hood_sep > 0.34, f"Hood overlap risk: {closest_pair} sep={min_hood_sep:.3f} m"

    return {
        "total_arms": len(arm_records),
        "max_joint_error_mm": round(max_err_mm, 5),
        "zero_detachment_pass": max_err_mm < 1.0,
        "hood_rim_z_range_m": [round(min_hood_z, 3), round(max_hood_z, 3)],
        "min_hood_center_sep_m": round(min_hood_sep, 3),
        "closest_hood_pair": closest_pair,
        "pose_distribution": pose_counts,
    }


# =============================================================================
# 4. FRONT TEACHER DEMO DESK
# =============================================================================
def build_teacher_desk(M, col):
    tw, td, th = TENTATIVE_PARAMS["teacher_desk_size"]
    ty = TENTATIVE_PARAMS["teacher_desk_y"]
    droot = _empty("Teacher_Desk_Blockout", col, loc=(0.0, ty, 0.0))
    add_box("TeacherDesk_Body", (tw - 0.10, td - 0.06, th - 0.04), M["sink_door"], col, droot, loc=(0, 0, (th - 0.04) / 2))
    add_box("TeacherDesk_Top", (tw, td, 0.04), M["table_top"], col, droot, loc=(0, 0, th - 0.02))


# =============================================================================
# 5. CAMERAS + CLEAN CLAY LIGHTING + SCENE BUILDER
# =============================================================================
def _make_cam(name, col, cfg):
    cd = bpy.data.cameras.new(name)
    if "ortho_scale" in cfg:
        cd.type = "ORTHO"
        cd.ortho_scale = cfg["ortho_scale"]
    else:
        cd.type = "PERSP"
        cd.lens = cfg["lens"]
    cd.clip_start = 0.05
    cd.clip_end = 100.0
    co = bpy.data.objects.new(name, cd)
    co.location = Vector(cfg["loc"])
    direction = Vector(cfg["target"]) - Vector(cfg["loc"])
    co.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return _link(co, col)


def setup_cameras_and_lighting(scene, cols):
    c_cam = cols["V2_Cameras"]
    c_lgt = cols["V2_Lights"]

    for cname, cfg in CAMERAS_CFG.items():
        _make_cam(cname, c_cam, cfg)
    scene.camera = bpy.data.objects["CAM_Ref4_Match"]

    if scene.world is None:
        scene.world = bpy.data.worlds.new("LabV2_ClayWorld")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.93, 0.94, 0.95, 1.0)
        bg.inputs["Strength"].default_value = 0.95

    sd = bpy.data.lights.new("Clay_SunWindow", type="SUN")
    sd.energy = 2.15
    sd.angle = math.radians(14.0)
    sd.color = (1.0, 0.98, 0.94)
    so = bpy.data.objects.new("Clay_SunWindow", sd)
    so.rotation_euler = (math.radians(48), math.radians(-22), math.radians(-68))
    _link(so, c_lgt)

    for ly in (-2.6, 0.6, 3.8):
        ad = bpy.data.lights.new(f"Clay_CeilFill_{ly}", type="AREA")
        ad.shape = "RECTANGLE"
        ad.size = 6.6
        ad.size_y = 3.0
        ad.energy = 145.0
        ad.color = (0.98, 0.99, 1.0)
        ao = bpy.data.objects.new(ad.name, ad)
        ao.location = (0.0, ly, 3.16)
        _link(ao, c_lgt)

    bd = bpy.data.lights.new("Clay_UpBounce", type="AREA")
    bd.shape = "RECTANGLE"
    bd.size = 8.4
    bd.size_y = 9.6
    bd.energy = 190.0
    bd.color = (0.97, 0.96, 0.93)
    bo = bpy.data.objects.new("Clay_UpBounce", bd)
    bo.location = (0.0, 0.4, 0.15)
    bo.rotation_euler = (math.radians(180), 0, 0)
    _link(bo, c_lgt)

    scene.render.engine = "BLENDER_EEVEE"
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 20
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.22


def build_stage01_scene():
    if "LabV2_Stage01_Blockout" in bpy.data.scenes:
        scene = bpy.data.scenes["LabV2_Stage01_Blockout"]
    else:
        scene = bpy.data.scenes.new("LabV2_Stage01_Blockout")

    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = "METERS"

    col_names = [
        "Arch_Floor", "Arch_Ceiling", "Arch_WallFront", "Arch_WallBack",
        "Arch_WallLeft", "Arch_WallRight", "Equip_Cabinets", "Equip_Islands",
        "Equip_Vents", "Equip_Teacher", "V2_Cameras", "V2_Lights",
    ]
    cols = {}
    for cname in col_names:
        if cname in bpy.data.collections:
            c = bpy.data.collections[cname]
            for o in list(c.objects):
                bpy.data.objects.remove(o, do_unlink=True)
        else:
            c = bpy.data.collections.new(cname)
        if c.name not in scene.collection.children:
            scene.collection.children.link(c)
        cols[cname] = c

    M = build_clay_materials()
    build_architecture(M, cols)
    build_lab_islands(M, cols["Equip_Islands"])
    arm_records = build_overhead_vents(M, cols["Equip_Vents"])
    build_teacher_desk(M, cols["Equip_Teacher"])
    setup_cameras_and_lighting(scene, cols)

    if bpy.context.window_manager.windows:
        win = bpy.context.window_manager.windows[-1]
        win.scene = scene

    arm_audit = verify_all_arms_continuity(scene, arm_records)

    os.makedirs(os.path.dirname(BLEND_PATH), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH, copy=True)
    return scene, arm_audit


def render_camera(scene, cam_name, out_path, hide_cols=(), isolate_single_station=False):
    cfg = CAMERAS_CFG[cam_name]
    hidden_cols = []
    hidden_objs = []
    for cname in hide_cols:
        col = bpy.data.collections.get(cname)
        if col:
            hidden_cols.append((col, col.hide_render, col.hide_viewport))
            col.hide_render = True
            col.hide_viewport = True

    if isolate_single_station:
        # Show ONLY Island_R1_C2 & VentUnit_R1_C2 cleanly on the floor for unobstructed single-station inspection!
        keep_roots = {"Island_R1_C2", "VentUnit_R1_C2"}
        for cname in ("Equip_Islands", "Equip_Vents", "Equip_Teacher", "Equip_Cabinets"):
            col = bpy.data.collections.get(cname)
            if not col:
                continue
            for obj in col.objects:
                # Walk up parent chain to check if under Island_R1_C2 or VentUnit_R1_C2
                cur = obj
                keep = False
                while cur:
                    if cur.name in keep_roots:
                        keep = True
                        break
                    cur = cur.parent
                if not keep:
                    hidden_objs.append((obj, obj.hide_render, obj.hide_viewport))
                    obj.hide_render = True
                    obj.hide_viewport = True

    try:
        scene.camera = bpy.data.objects[cam_name]
        scene.render.resolution_x = cfg["res"][0]
        scene.render.resolution_y = cfg["res"][1]
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True, scene=scene.name)
    finally:
        for col, hr, hv in hidden_cols:
            col.hide_render = hr
            col.hide_viewport = hv
        for obj, hr, hv in hidden_objs:
            obj.hide_render = hr
            obj.hide_viewport = hv
        scene.camera = bpy.data.objects["CAM_Ref4_Match"]
    return out_path
