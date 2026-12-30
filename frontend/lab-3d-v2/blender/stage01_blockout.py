"""
EduEquip Lab 3D V2 — Stage 1: Full-Room Clay Blockout, Metric Scale Lock-In & Fixed Acceptance Cameras.
Round 2 Refined Edition (incorporating all 6 Round 1 visual audit corrections against Ref 4):
  1. Refined CAM_Ref4_Match position/focal length (28.5mm, back-right elevated) so Foreground Table 1B's full
     front-right leg, 2 stools, ~3x3 foreground floor tiles, and top-center chamfered vent box match Ref 4.
  2. Tightened row pitch from 1.65 m to 1.46 m (4 rows) for authentic Ref 4 density & occlusion stacking.
  3. Added trapezoidal chamfered overhead vent box profile (raised z_bot=2.56m, ceiling=3.28m) and slender,
     outward-branching non-crossing extraction arm blockouts (R=0.025m) with white joint hubs.
  4. Hollowed dark sink pillar basin opening + raised slender gooseneck faucet silhouette (Z=1.24m).
  5. Converted left-wall cabinets from solid blocks to open-shelved cabinet carcasses with interior blue bins.
  6. Balanced clay ceiling bounce lighting + 600x600mm ceiling grid lines so ceiling reads crisp bright clay white.
"""
import os
import math
import bpy
import bmesh
from mathutils import Vector

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BLEND_PATH = os.path.join(BASE_DIR, "blender", "stage01_blockout.blend")

# =============================================================================
# MASTER METRIC PARAMETERS (Meters) — Photo-Confirmed vs Provisional
# =============================================================================
ROOM = {
    "x_min": -4.80,   # Left Wall (Glass cabinets + pillar + sunlit windows), W = 9.60 m (16 x 600mm tiles) [Provisional]
    "x_max":  4.80,   # Right Wall [Provisional]
    "y_min": -5.10,   # Rear Wall [Provisional]
    "y_max":  6.30,   # Front Blackboard/Whiteboard Wall, L = 11.40 m (19 x 600mm tiles) [Provisional]
    "height": 3.28,   # Ceiling height (derived from Ref 4 duct neck + box height) [Photo-estimated]
    "tile":   0.60,   # 600 x 600 mm floor & ceiling tile grid [Photo-confirmed]
}

ISLAND = {
    "table_w": 1.24,      # Single 2-seat student table width along X (~2.05 tiles) [Photo-confirmed]
    "table_d": 0.62,      # Table depth along Y [Photo-confirmed]
    "table_h": 0.78,      # Table height [Photo-confirmed]
    "sink_w":  0.48,      # Independent narrow dark sink pillar width [Photo-confirmed]
    "sink_d":  0.64,      # Sink pillar depth [Photo-confirmed]
    "sink_h":  0.80,      # Sink pillar height (proud of table by 20mm) [Photo-confirmed]
    "col_xs": [-2.12, 1.94],               # 2 columns of double-islands (1.10 m central aisle)
    "row_ys": [-2.15, -0.69, 0.77, 2.23],  # 4 rows (1.46 m pitch: 0.62 table + 0.84 clear row gap) [Ref 4 calibrated]
}

VENT = {
    "box_w": 1.88,        # Overhead supply/exhaust chamfered box width along X
    "box_d": 0.42,        # Overhead box depth along Y
    "box_h": 0.24,        # Overhead box height
    "box_z_bot": 2.56,    # Bottom clearance (leaves 0.48 m vertical ceiling duct neck matching Ref 4)
    "duct_w": 0.38,       # Central vertical rectangular ceiling duct width
    "duct_d": 0.24,       # Central vertical duct depth
}

# LOCKED ACCEPTANCE CAMERA PARAMETERS (Reused across Stages 2–6!)
CAM_REF4_CFG = {
    "loc": (3.72, -4.48, 1.62),
    "target": (-0.42, 0.72, 1.15),
    "lens": 28.5,
    "res_x": 1440,
    "res_y": 1080,
}

CAM_EYE_CFG = {
    "loc": (0.10, -3.95, 1.60),
    "target": (-0.08, 6.30, 1.48),
    "lens": 38.0,
    "res_x": 1440,
    "res_y": 900,
}


# =============================================================================
# CLEAN CLAY BLOCKOUT MATERIALS (Restrained Matte Shades for Visual Clarity)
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
        "wall":       _clay_mat("Clay_Wall",       (0.86, 0.86, 0.84, 1.0), 0.90),
        "floor":      _clay_mat("Clay_Floor",      (0.79, 0.77, 0.72, 1.0), 0.88),
        "grid_line":  _clay_mat("Clay_GridLine",   (0.50, 0.48, 0.45, 1.0), 0.92),
        "ceiling":    _clay_mat("Clay_Ceiling",    (0.88, 0.88, 0.87, 1.0), 0.90, emit=0.32),
        "ceil_grid":  _clay_mat("Clay_CeilGrid",   (0.68, 0.68, 0.67, 1.0), 0.90, emit=0.16),
        "led_panel":  _clay_mat("Clay_LEDPanel",   (1.00, 1.00, 0.98, 1.0), 0.40, emit=2.20),
        "table_top":  _clay_mat("Clay_TableTop",   (0.68, 0.76, 0.76, 1.0), 0.72),
        "table_trim": _clay_mat("Clay_TableTrim",  (0.32, 0.34, 0.36, 1.0), 0.82),
        "steel":      _clay_mat("Clay_SteelFrame", (0.58, 0.60, 0.63, 1.0), 0.78),
        "cubby":      _clay_mat("Clay_Cubby",      (0.62, 0.60, 0.70, 1.0), 0.82),
        "sink_dark":  _clay_mat("Clay_SinkDark",   (0.13, 0.14, 0.16, 1.0), 0.82),
        "sink_basin": _clay_mat("Clay_SinkBasin",  (0.06, 0.07, 0.08, 1.0), 0.88),
        "sink_door":  _clay_mat("Clay_SinkDoor",   (0.52, 0.54, 0.56, 1.0), 0.82),
        "faucet":     _clay_mat("Clay_Faucet",     (0.82, 0.84, 0.86, 1.0), 0.70),
        "stool_leg":  _clay_mat("Clay_StoolLeg",   (0.54, 0.56, 0.59, 1.0), 0.68),
        "stool_seat": _clay_mat("Clay_StoolSeat",  (0.60, 0.59, 0.66, 1.0), 0.82),
        "vent_white": _clay_mat("Clay_VentWhite",  (0.88, 0.89, 0.90, 1.0), 0.78, emit=0.06),
        "vent_strip": _clay_mat("Clay_VentStrip",  (0.17, 0.19, 0.23, 1.0), 0.82),
        "vent_ctrl":  _clay_mat("Clay_VentCtrl",   (0.86, 0.88, 0.90, 1.0), 0.76),
        "arm_pipe":   _clay_mat("Clay_ArmPipe",    (0.76, 0.78, 0.80, 1.0), 0.74),
        "arm_joint":  _clay_mat("Clay_ArmJoint",   (0.86, 0.87, 0.88, 1.0), 0.76),
        "arm_cap":    _clay_mat("Clay_ArmCap",     (0.20, 0.22, 0.26, 1.0), 0.80),
        "hood":       _clay_mat("Clay_HoodClear",  (0.84, 0.88, 0.90, 1.0), 0.55, alpha=0.40),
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
    """Trapezoidal-chamfered overhead ventilation housing silhouette matching Ref 4."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(w, d, h), verts=bm.verts)
    # Apply large structural chamfer (blockout silhouette only, 1 segment!) to longitudinal edges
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
# 1. ARCHITECTURE SHELL + 600mm FLOOR & CEILING GRIDS + OPEN GLASS CABINETS
# =============================================================================
def build_architecture(M, cols):
    x0, x1 = ROOM["x_min"], ROOM["x_max"]
    y0, y1 = ROOM["y_min"], ROOM["y_max"]
    W, L, H = x1 - x0, y1 - y0, ROOM["height"]
    xm, ym = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    wt = 0.20
    tile = ROOM["tile"]

    # Floor slab + 600x600mm reference grid lines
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

    # Ceiling slab + 600x600mm grid + flush square LED light panels (hidden in Top Ortho!)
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
    for lx in (-2.70, 0.0, 2.70):
        for ly in (-3.30, -1.50, 0.30, 2.10, 3.90):
            add_box(f"Ceiling_LED_{lx:.1f}_{ly:.1f}", (0.60, 0.60, 0.014), M["led_panel"], c_cl, loc=(lx, ly, H - 0.007))

    # Front Wall (+Y = y1): Sliding Blackboard + Centered Interactive Whiteboard (Provisional from Ref 1)
    c_wf = cols["Arch_WallFront"]
    add_box("Wall_Front", (W + wt * 2, wt, H), M["wall"], c_wf, loc=(xm, y1 + wt / 2, H / 2))
    add_box("Front_Blackboard", (4.20, 0.06, 1.32), M["board_blk"], c_wf, loc=(-0.10, y1 - 0.03, 1.72))
    add_box("Front_Whiteboard_Screen", (2.05, 0.08, 1.20), M["board_scr"], c_wf, loc=(-0.10, y1 - 0.04, 1.72))
    # Subtle wall graphic zone on front-left wall (matches Ref 4 far-right white wall with slogan!)
    add_box("Front_Slogan_Zone", (1.60, 0.015, 0.72), M["cab_frame"], c_wf, loc=(-3.40, y1 - 0.01, 2.12))

    # Back Wall (-Y = y0) — hidden during Front Ortho!
    c_wb = cols["Arch_WallBack"]
    add_box("Wall_Back", (W + wt * 2, wt, H), M["wall"], c_wb, loc=(xm, y0 - wt / 2, H / 2))

    # Right Wall (+X = x1) — hidden during Side Ortho!
    c_wr = cols["Arch_WallRight"]
    add_box("Wall_Right", (wt, L, H), M["wall"], c_wr, loc=(x1 + wt / 2, ym, H / 2))

    # Left Wall (-X = x0): Tall Black-Framed Windows + Curtains + Structural Pillar + Safety Plaque!
    c_wl = cols["Arch_WallLeft"]
    wz0, wz1 = 0.88, 2.86
    add_box("Wall_Left_Low", (wt, L, wz0), M["wall"], c_wl, loc=(x0 - wt / 2, ym, wz0 / 2))
    add_box("Wall_Left_Top", (wt, L, H - wz1), M["wall"], c_wl, loc=(x0 - wt / 2, ym, (wz1 + H) / 2))
    piers = [(-5.10, -4.25), (0.05, 0.56), (4.35, 6.30)]
    for idx, (ya, yb) in enumerate(piers):
        add_box(f"Wall_Left_Pier_{idx}", (wt + 0.14, yb - ya, H), M["wall"], c_wl, loc=(x0 - wt / 2 + 0.07, (ya + yb) / 2, H / 2))
    # Blue-header Lab Safety Plaque placeholder on structural pillar (Ref 4 anchor!)
    add_box("LeftPillar_SafetyPlaque", (0.02, 0.38, 0.52), M["prop_blue"], c_wl, loc=(x0 + 0.15, 0.30, 1.84))

    for bidx, (ya, yb) in enumerate(((-4.25, 0.05), (0.56, 4.35))):
        bw, by, bh, bz = yb - ya, (ya + yb) * 0.5, wz1 - wz0, (wz0 + wz1) * 0.5
        add_box(f"Win_BackGlow_{bidx}", (0.04, bw, bh), M["window_sky"], c_wl, loc=(x0 - 0.12, by, bz))
        add_box(f"Win_FrmBot_{bidx}", (0.08, bw, 0.05), M["window_blk"], c_wl, loc=(x0 - 0.04, by, wz0 + 0.025))
        add_box(f"Win_FrmTop_{bidx}", (0.08, bw, 0.05), M["window_blk"], c_wl, loc=(x0 - 0.04, by, wz1 - 0.025))
        add_box(f"Win_Transom_{bidx}", (0.07, bw, 0.04), M["window_blk"], c_wl, loc=(x0 - 0.04, by, wz1 - 0.54))
        for k in range(4):
            my = ya + bw * (k / 3.0)
            add_box(f"Win_Mul_{bidx}_{k}", (0.07, 0.045, bh), M["window_blk"], c_wl, loc=(x0 - 0.04, my, bz))
        if bidx == 0:
            add_box("Curtain_RearBay", (0.07, bw - 0.08, 2.75), M["curtain"], c_wl, loc=(x0 + 0.04, by, 1.56))
        else:
            add_box("Curtain_FrontL", (0.09, 0.72, 2.75), M["curtain"], c_wl, loc=(x0 + 0.05, ya + 0.38, 1.56))
            add_box("Curtain_FrontR", (0.09, 0.72, 2.75), M["curtain"], c_wl, loc=(x0 + 0.05, yb - 0.38, 1.56))

    # Left Wall Open-Shelved Aluminum Glass-Door Instrument Cabinets with Interior Blue Bins (Ref 4 left!)
    c_cab = cols["Equip_Cabinets"]
    cab_w, cab_d, cab_h = 0.84, 0.44, 2.06
    t = 0.024
    for ci in range(5):
        cy = -3.95 + ci * (cab_w + 0.015)
        croot = _empty(f"Cabinet_Left_0{ci+1}", c_cab, loc=(x0 + 0.12 + cab_d / 2, cy, 0.0))
        # Open-front carcass: back, top, bottom, left/right side walls + 4 shelves
        add_box(f"Cab_Back_{ci}", (t, cab_w, cab_h), M["cab_back"], c_cab, croot, loc=(-cab_d / 2 + t / 2, 0, cab_h / 2))
        add_box(f"Cab_SideA_{ci}", (cab_d, t, cab_h), M["cab_frame"], c_cab, croot, loc=(0, -cab_w / 2 + t / 2, cab_h / 2))
        add_box(f"Cab_SideB_{ci}", (cab_d, t, cab_h), M["cab_frame"], c_cab, croot, loc=(0,  cab_w / 2 - t / 2, cab_h / 2))
        add_box(f"Cab_Top_{ci}", (cab_d, cab_w, t), M["cab_frame"], c_cab, croot, loc=(0, 0, cab_h - t / 2))
        add_box(f"Cab_Bot_{ci}", (cab_d, cab_w, 0.08), M["cab_frame"], c_cab, croot, loc=(0, 0, 0.04))
        for sz in (0.48, 0.88, 1.28, 1.66):
            add_box(f"Cab_Sh_{ci}_{sz:.2f}", (cab_d - 0.04, cab_w - 0.04, 0.020), M["cab_frame"], c_cab, croot, loc=(0, 0, sz))
            # Blue plastic storage bins sitting INSIDE the shelves (exact Ref 4 look!)
            if sz <= 1.30:
                add_box(f"Cab_BinA_{ci}_{sz:.2f}", (0.30, 0.28, 0.15), M["cab_bin"], c_cab, croot, loc=(0.02, -0.19, sz + 0.085))
                if (ci + int(sz * 10)) % 2 == 0:
                    add_box(f"Cab_BinB_{ci}_{sz:.2f}", (0.30, 0.28, 0.15), M["cab_bin"], c_cab, croot, loc=(0.02, 0.19, sz + 0.085))


# =============================================================================
# 2. DOUBLE-LINKED LAB ISLANDS (Table A + Hollow Dark Sink Pillar + Table B + 4 Stools)
# =============================================================================
def _build_stool_blockout(name, M, col, parent, loc=(0, 0, 0)):
    sroot = _empty(name, col, parent=parent, loc=loc)
    add_cyl(f"{name}_Col", 0.020, 0.020, 0.42, M["stool_leg"], col, sroot, loc=(0, 0, 0.25), segs=12)
    add_cyl(f"{name}_Seat", 0.158, 0.158, 0.052, M["stool_seat"], col, sroot, loc=(0, 0, 0.47), segs=18)
    for k in range(5):
        ang = k * (2 * math.pi / 5.0)
        add_seg(f"{name}_Leg_{k}", (0, 0, 0.11), (0.22 * math.cos(ang), 0.22 * math.sin(ang), 0.022), 0.010, M["stool_leg"], col, sroot, segs=8)
    add_cyl(f"{name}_Ring", 0.158, 0.158, 0.014, M["stool_leg"], col, sroot, loc=(0, 0, 0.16), segs=18)


def _build_single_table(name, M, col, parent, loc=(0, 0, 0), add_props=False):
    troot = _empty(name, col, parent=parent, loc=loc)
    W, D, H = ISLAND["table_w"], ISLAND["table_d"], ISLAND["table_h"]

    add_box(f"{name}_Top", (W - 0.02, D - 0.02, 0.024), M["table_top"], col, troot, loc=(0, 0, H - 0.012))
    add_box(f"{name}_Trim", (W, D, 0.030), M["table_trim"], col, troot, loc=(0, 0, H - 0.018))
    lx, ly = W / 2 - 0.052, D / 2 - 0.050
    for sx in (-1, 1):
        for sy in (-1, 1):
            add_box(f"{name}_Leg_{sx}_{sy}", (0.058, 0.042, H - 0.034), M["steel"], col, troot, loc=(sx * lx, sy * ly, (H - 0.034) / 2))
        add_box(f"{name}_Tie_{sx}", (0.034, D - 0.14, 0.032), M["steel"], col, troot, loc=(sx * lx, 0, 0.15))
    add_box(f"{name}_ApronF", (W - 0.14, 0.034, 0.052), M["steel"], col, troot, loc=(0, -ly, H - 0.060))
    add_box(f"{name}_ApronB", (W - 0.14, 0.034, 0.052), M["steel"], col, troot, loc=(0, ly, H - 0.060))
    add_box(f"{name}_Cubby", (W - 0.22, 0.36, 0.115), M["cubby"], col, troot, loc=(0, -0.04, H - 0.145))

    _build_stool_blockout(f"{name}_Stool_1", M, col, troot, loc=(-0.29, -0.09, 0.0))
    _build_stool_blockout(f"{name}_Stool_2", M, col, troot, loc=( 0.30, -0.13, 0.0))

    if add_props:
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
    W, D, H = ISLAND["sink_w"], ISLAND["sink_d"], ISLAND["sink_h"]
    # Matte black plinth + grey lower cabinet body + HOLLOW dark sink basin opening!
    add_box(f"{name}_Plinth", (W - 0.03, D - 0.05, 0.07), M["sink_dark"], col, sroot, loc=(0, 0, 0.035))
    add_box(f"{name}_Body", (W - 0.02, D - 0.03, H - 0.28), M["sink_door"], col, sroot, loc=(0, 0, 0.07 + (H - 0.28) / 2))
    # 4-sided hollow black sink surround walls + recessed basin floor (real basin opening!)
    rim_h = 0.21
    rz = H - rim_h / 2
    add_box(f"{name}_RimF", (W, 0.06, rim_h), M["sink_dark"], col, sroot, loc=(0, -D / 2 + 0.03, rz))
    add_box(f"{name}_RimB", (W, 0.16, rim_h), M["sink_dark"], col, sroot, loc=(0,  D / 2 - 0.08, rz))
    add_box(f"{name}_RimL", (0.05, D, rim_h), M["sink_dark"], col, sroot, loc=(-W / 2 + 0.025, 0, rz))
    add_box(f"{name}_RimR", (0.05, D, rim_h), M["sink_dark"], col, sroot, loc=( W / 2 - 0.025, 0, rz))
    add_box(f"{name}_BasinFloor", (W - 0.08, D - 0.18, 0.02), M["sink_basin"], col, sroot, loc=(0, -0.05, H - rim_h + 0.01))

    # Slender high-arch white gooseneck lab faucet blockout (rises to Z = 1.25m, iconic Ref 4 height!)
    fy = D / 2 - 0.08
    add_cyl(f"{name}_FaucetStem", 0.012, 0.012, 0.38, M["faucet"], col, sroot, loc=(0, fy, H + 0.19), segs=12)
    add_seg(f"{name}_FaucetArch1", (0, fy, H + 0.38), (0, fy - 0.085, H + 0.45), 0.009, M["faucet"], col, sroot, segs=10)
    add_seg(f"{name}_FaucetArch2", (0, fy - 0.085, H + 0.45), (0, fy - 0.17, H + 0.35), 0.009, M["faucet"], col, sroot, segs=10)
    add_seg(f"{name}_SideSpoutL", (0, fy, H + 0.13), (-0.08, fy - 0.07, H + 0.11), 0.007, M["faucet"], col, sroot, segs=8)
    add_seg(f"{name}_SideSpoutR", (0, fy, H + 0.13), ( 0.08, fy - 0.07, H + 0.11), 0.007, M["faucet"], col, sroot, segs=8)


def build_lab_islands(M, col):
    tw = ISLAND["table_w"]
    sw = ISLAND["sink_w"]
    off_t = sw / 2 + tw / 2
    for r_idx, ry in enumerate(ISLAND["row_ys"]):
        for c_idx, cx in enumerate(ISLAND["col_xs"]):
            iroot = _empty(f"Island_R{r_idx+1}_C{c_idx+1}", col, loc=(cx, ry, 0.0))
            _build_single_table(f"Table_R{r_idx+1}_C{c_idx+1}_A", M, col, iroot, loc=(-off_t, 0, 0), add_props=True)
            _build_sink_pillar(f"Sink_R{r_idx+1}_C{c_idx+1}", M, col, iroot, loc=(0, 0, 0))
            _build_single_table(f"Table_R{r_idx+1}_C{c_idx+1}_B", M, col, iroot, loc=( off_t, 0, 0), add_props=True)


# =============================================================================
# 3. OVERHEAD CHAMFERED VENTILATION MODULES & NON-CROSSING EXTRACTION ARMS
# =============================================================================
def _build_arm_blockout(name, M, col, parent, mount_xy, branch_dir=1, variant=0):
    """Slender outward-branching universal extraction arm blockout (no awkward X-crossing!)."""
    aroot = _empty(name, col, parent=parent, loc=(mount_xy[0], mount_xy[1], VENT["box_z_bot"]))
    # branch_dir = -1 branches cleanly toward Table A (-X); +1 branches toward Table B (+X)
    dy_var = (-0.12, 0.08, -0.06, 0.12)[variant % 4]
    h_drop = (0.76, 0.68, 0.82, 0.62)[variant % 4]
    p0 = Vector((0, 0, 0))
    p1 = Vector((0, 0, -0.26))
    p2 = Vector((branch_dir * 0.24, dy_var, -0.50))
    p3 = Vector((branch_dir * 0.16, dy_var * 0.7, -h_drop))
    p4 = p3 + Vector((0, 0, -0.07))

    add_cyl(f"{name}_Flange", 0.068, 0.068, 0.020, M["arm_pipe"], col, aroot, loc=(0, 0, -0.010), segs=16)
    add_seg(f"{name}_Seg0", p0, p1, 0.026, M["arm_pipe"], col, aroot, segs=12)
    add_seg(f"{name}_Seg1", p1, p2, 0.025, M["arm_pipe"], col, aroot, segs=12)
    add_seg(f"{name}_Seg2", p2, p3, 0.024, M["arm_pipe"], col, aroot, segs=12)
    for ji, jp in enumerate((p1, p2, p3)):
        # Sleek white swivel hub + small dark end-caps (faithful Ref 4 silhouette!)
        add_cyl(f"{name}_Joint_{ji}", 0.036, 0.036, 0.066, M["arm_joint"], col, aroot, loc=jp, rot=(math.radians(90), 0, 0), segs=14)
        add_cyl(f"{name}_Cap_{ji}", 0.026, 0.026, 0.076, M["arm_cap"], col, aroot, loc=jp, rot=(math.radians(90), 0, 0), segs=12)
    # Flared clear dome/trumpet hood blockout (Ø 33 cm)
    add_cyl(f"{name}_Hood", 0.165, 0.034, 0.165, M["hood"], col, aroot, loc=p4 + Vector((0, 0, -0.075)), segs=20)


def build_overhead_vents(M, col):
    H = ROOM["height"]
    bw, bd, bh = VENT["box_w"], VENT["box_d"], VENT["box_h"]
    z_bot = VENT["box_z_bot"]
    z_mid = z_bot + bh / 2
    duct_h = H - (z_bot + bh)

    for r_idx, ry in enumerate(ISLAND["row_ys"]):
        for c_idx, cx in enumerate(ISLAND["col_xs"]):
            vroot = _empty(f"VentUnit_R{r_idx+1}_C{c_idx+1}", col, loc=(cx, ry, 0.0))
            add_box(f"VentDuct_R{r_idx+1}_C{c_idx+1}", (VENT["duct_w"], VENT["duct_d"], duct_h), M["vent_white"], col, vroot, loc=(0, 0, z_bot + bh + duct_h / 2))
            # Trapezoidal chamfered white housing + charcoal control fascia strip + white digital panel accent!
            add_chamfer_vent_box(f"VentBox_R{r_idx+1}_C{c_idx+1}", bw, bd, bh, M["vent_white"], col, vroot, loc=(0, 0, z_mid))
            add_box(f"VentFasciaF_R{r_idx+1}_C{c_idx+1}", (bw - 0.14, 0.014, 0.115), M["vent_strip"], col, vroot, loc=(0, -bd / 2 - 0.004, z_mid - 0.005))
            add_box(f"VentCtrlF_R{r_idx+1}_C{c_idx+1}", (0.34, 0.018, 0.082), M["vent_ctrl"], col, vroot, loc=(0.56, -bd / 2 - 0.006, z_mid - 0.005))
            add_box(f"VentFasciaB_R{r_idx+1}_C{c_idx+1}", (bw - 0.14, 0.014, 0.115), M["vent_strip"], col, vroot, loc=(0,  bd / 2 + 0.004, z_mid - 0.005))

            # 4 Outward-Branching Arms per Double-Island (2 left -> Table A, 2 right -> Table B)
            mounts = [(-0.70, -0.06, -1), (-0.42, 0.06, -1), (0.42, -0.06, 1), (0.70, 0.06, 1)]
            for ai, (mx, my, bdir) in enumerate(mounts):
                _build_arm_blockout(f"Arm_R{r_idx+1}_C{c_idx+1}_{ai+1}", M, col, vroot, (mx, my), branch_dir=bdir, variant=(r_idx * 3 + c_idx * 2 + ai))


# =============================================================================
# 4. FRONT TEACHER DEMO DESK (Provisional from Ref 1 Layout)
# =============================================================================
def build_teacher_desk(M, col):
    droot = _empty("Teacher_Desk_Blockout", col, loc=(-0.10, 4.65, 0.0))
    add_box("TeacherDesk_Body", (2.30, 0.72, 0.82), M["sink_door"], col, droot, loc=(0, 0, 0.41))
    add_box("TeacherDesk_Top", (2.40, 0.78, 0.04), M["table_top"], col, droot, loc=(0, 0, 0.84))


# =============================================================================
# 5. FIVE LOCKED CAMERAS + BRIGHT CLAY LIGHTING
# =============================================================================
def _make_cam(name, col, loc, target=None, lens=35.0, ortho_scale=None):
    cd = bpy.data.cameras.new(name)
    if ortho_scale is not None:
        cd.type = "ORTHO"
        cd.ortho_scale = ortho_scale
    else:
        cd.type = "PERSP"
        cd.lens = lens
    cd.clip_start = 0.05
    cd.clip_end = 100.0
    co = bpy.data.objects.new(name, cd)
    co.location = Vector(loc)
    if target is not None:
        direction = Vector(target) - Vector(loc)
        co.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return _link(co, col)


def setup_cameras_and_lighting(scene, cols):
    c_cam = cols["V2_Cameras"]
    c_lgt = cols["V2_Lights"]

    cam_ref4 = _make_cam("CAM_Ref4_Match", c_cam, CAM_REF4_CFG["loc"], target=CAM_REF4_CFG["target"], lens=CAM_REF4_CFG["lens"])
    _make_cam("CAM_Human_Eye", c_cam, CAM_EYE_CFG["loc"], target=CAM_EYE_CFG["target"], lens=CAM_EYE_CFG["lens"])
    _make_cam("CAM_Top_Ortho", c_cam, (0.0, 0.60, 12.0), target=(0.0, 0.60, 0.0), ortho_scale=13.0)
    _make_cam("CAM_Front_Ortho", c_cam, (0.0, -10.5, 1.65), target=(0.0, 6.3, 1.65), ortho_scale=11.0)
    _make_cam("CAM_Side_Ortho", c_cam, (11.5, 0.60, 1.65), target=(-4.8, 0.60, 1.65), ortho_scale=12.8)
    scene.camera = cam_ref4

    if scene.world is None:
        scene.world = bpy.data.worlds.new("LabV2_ClayWorld")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.90, 0.91, 0.92, 1.0)
        bg.inputs["Strength"].default_value = 0.85

    # Soft directional sunlight from Left (-X) sunlit windows
    sd = bpy.data.lights.new("Clay_SunWindow", type="SUN")
    sd.energy = 1.9
    sd.angle = math.radians(14.0)
    sd.color = (1.0, 0.98, 0.94)
    so = bpy.data.objects.new("Clay_SunWindow", sd)
    so.rotation_euler = (math.radians(48), math.radians(-22), math.radians(-68))
    _link(so, c_lgt)

    # Gentle overhead downward area fill + soft upward bounce so ceiling & undersides read clean bright clay!
    for ly in (-2.5, 0.6, 3.8):
        ad = bpy.data.lights.new(f"Clay_CeilFill_{ly}", type="AREA")
        ad.shape = "RECTANGLE"
        ad.size = 6.2
        ad.size_y = 2.8
        ad.energy = 105.0
        ad.color = (0.98, 0.99, 1.0)
        ao = bpy.data.objects.new(ad.name, ad)
        ao.location = (0.0, ly, 3.16)
        _link(ao, c_lgt)

    # Upward soft floor bounce light (keeps white ceiling & vent undersides naturally lit!)
    bd = bpy.data.lights.new("Clay_UpBounce", type="AREA")
    bd.shape = "RECTANGLE"
    bd.size = 8.0
    bd.size_y = 9.0
    bd.energy = 140.0
    bd.color = (0.96, 0.95, 0.92)
    bo = bpy.data.objects.new("Clay_UpBounce", bd)
    bo.location = (0.0, 0.4, 0.15)
    bo.rotation_euler = (math.radians(180), 0, 0)
    _link(bo, c_lgt)

    scene.render.engine = "BLENDER_EEVEE"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = -0.10


def build_stage01_scene():
    if "LabV2_Stage01_Blockout" in bpy.data.scenes:
        scene = bpy.data.scenes["LabV2_Stage01_Blockout"]
    else:
        scene = bpy.data.scenes.new("LabV2_Stage01_Blockout")

    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = "METERS"

    col_names = [
        "Arch_Floor",
        "Arch_Ceiling",
        "Arch_WallFront",
        "Arch_WallBack",
        "Arch_WallLeft",
        "Arch_WallRight",
        "Equip_Cabinets",
        "Equip_Islands",
        "Equip_Vents",
        "Equip_Teacher",
        "V2_Cameras",
        "V2_Lights",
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
    build_overhead_vents(M, cols["Equip_Vents"])
    build_teacher_desk(M, cols["Equip_Teacher"])
    setup_cameras_and_lighting(scene, cols)

    if bpy.context.window_manager.windows:
        win = bpy.context.window_manager.windows[-1]
        win.scene = scene
        for area in win.screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.region_3d.view_perspective = "CAMERA"
                break

    os.makedirs(os.path.dirname(BLEND_PATH), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH, copy=True)
    return scene


def render_camera(scene, cam_name, out_path, res_x, res_y, hide_cols=()):
    hidden = []
    for cname in hide_cols:
        col = bpy.data.collections.get(cname)
        if col:
            hidden.append((col, col.hide_render, col.hide_viewport))
            col.hide_render = True
            col.hide_viewport = True
    try:
        scene.camera = bpy.data.objects[cam_name]
        scene.render.resolution_x = res_x
        scene.render.resolution_y = res_y
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.render.filepath = out_path
        bpy.ops.render.render(write_still=True, scene=scene.name)
    finally:
        for col, hr, hv in hidden:
            col.hide_render = hr
            col.hide_viewport = hv
        scene.camera = bpy.data.objects["CAM_Ref4_Match"]
    return out_path
