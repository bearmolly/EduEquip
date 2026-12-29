"""
High-precision True-Metric BMesh Builders for EduEquip Smart Chemistry Lab.
Units: meters (1 Blender unit = 1 meter).
All builders create clean hierarchy under an Empty parent so glTF nodes preserve
exact instance names (station_01..06, arm_01..06, kit_01..06, desk_01, board_01, cabinet_01..04).
"""
import math
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler


def _link(obj, collection):
    if obj.name not in collection.objects:
        collection.objects.link(obj)
    return obj


def _new_empty(name, collection, parent=None, location=(0, 0, 0), rotation=(0, 0, 0)):
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_type = "PLAIN_AXES"
    obj.empty_display_size = 0.15
    obj.location = location
    obj.rotation_euler = rotation
    if parent:
        obj.parent = parent
    _link(obj, collection)
    return obj


def _finalize_bm(bm, name, mat, collection, parent=None, location=(0, 0, 0), rotation=(0, 0, 0), smooth=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    if mat is not None:
        mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.rotation_euler = rotation
    if parent:
        obj.parent = parent
    _link(obj, collection)
    return obj


def add_bevel_box(name, size, mat, collection, parent=None, location=(0, 0, 0), rotation=(0, 0, 0), bevel=0.008, segments=2):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=bevel,
            offset_type="OFFSET",
            segments=segments,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
    return _finalize_bm(bm, name, mat, collection, parent, location, rotation, smooth=(bevel > 0.0))


def add_cylinder(name, radius, depth, mat, collection, parent=None, location=(0, 0, 0), rotation=(0, 0, 0), segments=24, bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=depth,
    )
    if bevel > 0.0:
        cap_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-4]
        if cap_edges:
            bmesh.ops.bevel(bm, geom=cap_edges, offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    return _finalize_bm(bm, name, mat, collection, parent, location, rotation, smooth=True)


def add_lathe(name, profile_rz, mat, collection, parent=None, location=(0, 0, 0), rotation=(0, 0, 0), segments=32, uv_cyl=False):
    """Build a revolved solid/shell from a list of (radius, z) profile points."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify() if uv_cyl else None
    rings = []
    n_pts = len(profile_rz)
    z_min = min(p[1] for p in profile_rz)
    z_max = max(p[1] for p in profile_rz)
    z_span = max(1e-5, z_max - z_min)

    for r, z in profile_rz:
        if r <= 1e-5:
            v = bm.verts.new((0.0, 0.0, z))
            rings.append([v])
        else:
            ring = []
            for s in range(segments):
                ang = 2.0 * math.pi * s / segments
                ring.append(bm.verts.new((r * math.cos(ang), r * math.sin(ang), z)))
            rings.append(ring)

    for i in range(n_pts - 1):
        r0, r1 = rings[i], rings[i + 1]
        if len(r0) == 1 and len(r1) > 1:
            v0 = r0[0]
            for s in range(segments):
                sn = (s + 1) % segments
                bm.faces.new((v0, r1[sn], r1[s]))
        elif len(r0) > 1 and len(r1) == 1:
            v1 = r1[0]
            for s in range(segments):
                sn = (s + 1) % segments
                bm.faces.new((r0[s], r0[sn], v1))
        elif len(r0) > 1 and len(r1) > 1:
            for s in range(segments):
                sn = (s + 1) % segments
                f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                if uv_cyl:
                    u0 = s / segments
                    u1 = (s + 1) / segments
                    v0 = (profile_rz[i][1] - z_min) / z_span
                    v1 = (profile_rz[i + 1][1] - z_min) / z_span
                    f.loops[0][uv_layer].uv = (u0, v0)
                    f.loops[1][uv_layer].uv = (u1, v0)
                    f.loops[2][uv_layer].uv = (u1, v1)
                    f.loops[3][uv_layer].uv = (u0, v1)

    return _finalize_bm(bm, name, mat, collection, parent, location, rotation, smooth=True)


def add_tube_along_points(name, pts, radius, mat, collection, parent=None, segments=16, cap_ends=True):
    """Sweep a circular cross-section along a polyline of 3D Vectors."""
    bm = bmesh.new()
    rings = []
    vecs = [Vector(p) for p in pts]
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
        ring = []
        for s in range(segments):
            ang = 2.0 * math.pi * s / segments
            pt = p + (u * math.cos(ang) + v * math.sin(ang)) * radius
            ring.append(bm.verts.new(pt))
        rings.append(ring)

    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segments):
            sn = (s + 1) % segments
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
    if cap_ends:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    return _finalize_bm(bm, name, mat, collection, parent, smooth=True)


def add_uv_plane(name, width, height, mat, collection, parent=None, location=(0, 0, 0), rotation=(0, 0, 0)):
    bm = bmesh.new()
    uv = bm.loops.layers.uv.verify()
    hw, hh = width * 0.5, height * 0.5
    v0 = bm.verts.new((-hw, -hh, 0))
    v1 = bm.verts.new((hw, -hh, 0))
    v2 = bm.verts.new((hw, hh, 0))
    v3 = bm.verts.new((-hw, hh, 0))
    f = bm.faces.new((v0, v1, v2, v3))
    f.loops[0][uv].uv = (0, 0)
    f.loops[1][uv].uv = (1, 0)
    f.loops[2][uv].uv = (1, 1)
    f.loops[3][uv].uv = (0, 1)
    return _finalize_bm(bm, name, mat, collection, parent, location, rotation, smooth=False)


# =============================================================================
# 1. STUDENT LAB STATION (station_01 .. station_06)
# True metric: 2.50 m wide (X) x 0.86 m deep (Y) x 0.80 m tall (Z)
# Features: Real cutout tabletop + recessed dark PP sink + gooseneck faucet +
#           steel frame + leveling feet + under-cabinet with seam/handles +
#           2 tucked 5-star lab stools.
# =============================================================================
def _build_cutout_tabletop(name, W, D, top_t, z_bottom, sink_cx, sink_cy, hole_w, hole_d, mat, collection, parent):
    """
    Build a SINGLE continuous seamless tabletop slab with rounded outer corners
    and a guaranteed 100% clean rectangular sink cutout using a 3x3-minus-center
    shared-vertex grid inside one bmesh (zero overlapping faces, zero internal seams!).
    """
    bm = bmesh.new()
    hx, hy = W * 0.5, D * 0.5
    ix0, ix1 = sink_cx - hole_w * 0.5, sink_cx + hole_w * 0.5
    iy0, iy1 = sink_cy - hole_d * 0.5, sink_cy + hole_d * 0.5

    xs = [-hx, ix0, ix1, hx]
    ys = [-hy, iy0, iy1, hy]
    z0, z1 = z_bottom, z_bottom + top_t

    # Create 4x4 vertex grid for bottom (z0) and top (z1)
    vbot = [[bm.verts.new((xs[ix], ys[iy], z0)) for iy in range(4)] for ix in range(4)]
    vtop = [[bm.verts.new((xs[ix], ys[iy], z1)) for iy in range(4)] for ix in range(4)]

    # Create the 8 surrounding cells (skipping center cell ix=1, iy=1 which is the sink hole!)
    for ix in range(3):
        for iy in range(3):
            if ix == 1 and iy == 1:
                continue
            bm.faces.new((vtop[ix][iy], vtop[ix + 1][iy], vtop[ix + 1][iy + 1], vtop[ix][iy + 1]))
            bm.faces.new((vbot[ix][iy], vbot[ix][iy + 1], vbot[ix + 1][iy + 1], vbot[ix + 1][iy]))

    # Outer perimeter side walls
    outer_ring_idx = [
        (0, 0), (1, 0), (2, 0), (3, 0),
        (3, 1), (3, 2), (3, 3),
        (2, 3), (1, 3), (0, 3),
        (0, 2), (0, 1),
    ]
    for k in range(len(outer_ring_idx)):
        a = outer_ring_idx[k]
        b = outer_ring_idx[(k + 1) % len(outer_ring_idx)]
        bm.faces.new((vbot[a[0]][a[1]], vbot[b[0]][b[1]], vtop[b[0]][b[1]], vtop[a[0]][a[1]]))

    # Inner cutout side walls (around center cell ix=1, iy=1)
    inner_ring_idx = [(1, 1), (2, 1), (2, 2), (1, 2)]
    for k in range(4):
        a = inner_ring_idx[k]
        b = inner_ring_idx[(k + 1) % 4]
        bm.faces.new((vbot[b[0]][b[1]], vbot[a[0]][a[1]], vtop[a[0]][a[1]], vtop[b[0]][b[1]]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Round the 4 vertical outer corner edges (R = 0.024 m)
    corner_coords = {(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)}
    vert_corner_edges = [
        e for e in bm.edges
        if abs(e.verts[0].co.z - e.verts[1].co.z) > top_t * 0.5
        and any(abs(e.verts[0].co.x - cx) < 1e-4 and abs(e.verts[0].co.y - cy) < 1e-4 for cx, cy in corner_coords)
    ]
    if vert_corner_edges:
        bmesh.ops.bevel(bm, geom=vert_corner_edges, offset=0.024, segments=4, affect="EDGES", clamp_overlap=True)

    # Subtle 4 mm chamfer along outer top edge
    top_outer_edges = [
        e for e in bm.edges
        if abs(e.verts[0].co.z - z1) < 1e-4 and abs(e.verts[1].co.z - z1) < 1e-4
        and any(abs(abs(v.co.x) - hx) < 0.03 or abs(abs(v.co.y) - hy) < 0.03 for v in e.verts)
        and not (ix0 - 1e-3 <= (e.verts[0].co.x + e.verts[1].co.x) * 0.5 <= ix1 + 1e-3 and iy0 - 1e-3 <= (e.verts[0].co.y + e.verts[1].co.y) * 0.5 <= iy1 + 1e-3)
        and len(e.link_faces) == 2
        and abs(e.link_faces[0].normal.dot(e.link_faces[1].normal)) < 0.5
    ]
    if top_outer_edges:
        bmesh.ops.bevel(bm, geom=top_outer_edges, offset=0.004, segments=2, affect="EDGES", clamp_overlap=True)

    return _finalize_bm(bm, name, mat, collection, parent, smooth=False)


def build_student_station(name, M, collection, location=(0, 0, 0), sink_side=-1):
    """
    sink_side = -1 puts the embedded sink on the -X end (toward central aisle when placed at +X);
    sink_side = +1 puts the embedded sink on the +X end (toward central aisle when placed at -X).
    """
    root = _new_empty(name, collection, location=location)
    W, D, H = 2.50, 0.86, 0.80
    top_t = 0.032
    sink_cx = sink_side * 0.82
    sink_cy = 0.02
    hole_w, hole_d = 0.44, 0.36

    # 1A. Seamless single-piece Tabletop with rounded outer corners & real sink cutout
    _build_cutout_tabletop(
        f"{name}_Tabletop", W, D, top_t, H - top_t, sink_cx, sink_cy, hole_w, hole_d, M["lab_top_blue"], collection, root
    )

    # Slim perimeter edge-banding trim around outer tabletop (subtle white-grey accent like Ref 2)
    edge_h = 0.034
    edge_z = H - edge_h / 2 - 0.003
    add_bevel_box(f"{name}_EdgeFront", (W - 0.03, 0.012, edge_h), M["lab_top_edge"], collection, root, location=(0, D / 2 + 0.003, edge_z), bevel=0.003)
    add_bevel_box(f"{name}_EdgeBack", (W - 0.03, 0.012, edge_h), M["lab_top_edge"], collection, root, location=(0, -D / 2 - 0.003, edge_z), bevel=0.003)
    add_bevel_box(f"{name}_EdgeLeft", (0.012, D - 0.03, edge_h), M["lab_top_edge"], collection, root, location=(-W / 2 - 0.003, 0, edge_z), bevel=0.003)
    add_bevel_box(f"{name}_EdgeRight", (0.012, D - 0.03, edge_h), M["lab_top_edge"], collection, root, location=(W / 2 + 0.003, 0, edge_z), bevel=0.003)

    # 1B. Embedded Dark PP Chemical Sink (lip + 4 deep walls + basin floor + stainless drain)
    sink_depth = 0.22
    lip_w, lip_d = hole_w + 0.045, hole_d + 0.045
    wall_t = 0.016
    # Outer mounting lip (4 strips)
    add_bevel_box(f"{name}_SinkLipF", (lip_w, 0.03, 0.012), M["sink_dark_pp"], collection, root, location=(sink_cx, sink_cy + hole_d / 2 + 0.008, H + 0.003), bevel=0.003)
    add_bevel_box(f"{name}_SinkLipB", (lip_w, 0.03, 0.012), M["sink_dark_pp"], collection, root, location=(sink_cx, sink_cy - hole_d / 2 - 0.008, H + 0.003), bevel=0.003)
    add_bevel_box(f"{name}_SinkLipL", (0.03, lip_d, 0.012), M["sink_dark_pp"], collection, root, location=(sink_cx - hole_w / 2 - 0.008, sink_cy, H + 0.003), bevel=0.003)
    add_bevel_box(f"{name}_SinkLipR", (0.03, lip_d, 0.012), M["sink_dark_pp"], collection, root, location=(sink_cx + hole_w / 2 + 0.008, sink_cy, H + 0.003), bevel=0.003)
    # Recessed basin walls & floor
    add_bevel_box(f"{name}_SinkWallF", (hole_w, wall_t, sink_depth), M["sink_dark_pp"], collection, root, location=(sink_cx, sink_cy + hole_d / 2 - wall_t / 2, H - sink_depth / 2), bevel=0.002)
    add_bevel_box(f"{name}_SinkWallB", (hole_w, wall_t, sink_depth), M["sink_dark_pp"], collection, root, location=(sink_cx, sink_cy - hole_d / 2 + wall_t / 2, H - sink_depth / 2), bevel=0.002)
    add_bevel_box(f"{name}_SinkWallL", (wall_t, hole_d, sink_depth), M["sink_dark_pp"], collection, root, location=(sink_cx - hole_w / 2 + wall_t / 2, sink_cy, H - sink_depth / 2), bevel=0.002)
    add_bevel_box(f"{name}_SinkWallR", (wall_t, hole_d, sink_depth), M["sink_dark_pp"], collection, root, location=(sink_cx + hole_w / 2 - wall_t / 2, sink_cy, H - sink_depth / 2), bevel=0.002)
    add_bevel_box(f"{name}_SinkFloor", (hole_w, hole_d, 0.016), M["sink_dark_pp"], collection, root, location=(sink_cx, sink_cy, H - sink_depth + 0.008), bevel=0.002)
    # Stainless drain strainer & plug ring
    add_cylinder(f"{name}_SinkDrain", 0.036, 0.008, M["chrome"], collection, root, location=(sink_cx, sink_cy, H - sink_depth + 0.019), segments=20)
    add_cylinder(f"{name}_SinkDrainCore", 0.022, 0.010, M["rubber_black"], collection, root, location=(sink_cx, sink_cy, H - sink_depth + 0.020), segments=16)

    # 1C. High Gooseneck Lab Faucet (smooth 28-segment swan arch + twin blue lab tap handles)
    fx = sink_cx
    fy = sink_cy + hole_d / 2 + 0.068
    add_cylinder(f"{name}_FaucetBase", 0.026, 0.022, M["chrome"], collection, root, location=(fx, fy, H + 0.011), segments=24, bevel=0.003)
    add_cylinder(f"{name}_FaucetCol", 0.015, 0.148, M["faucet_white"], collection, root, location=(fx, fy, H + 0.088), segments=20)
    # Twin side valve bodies & ergonomic blue cross-handles
    for sgn in (-1, 1):
        add_cylinder(
            f"{name}_ValveStem_{sgn}",
            0.010,
            0.068,
            M["faucet_white"],
            collection,
            root,
            location=(fx + sgn * 0.040, fy, H + 0.115),
            rotation=(0, math.radians(90), 0),
            segments=16,
        )
        add_cylinder(
            f"{name}_ValveKnob_{sgn}",
            0.014,
            0.020,
            M["valve_blue"],
            collection,
            root,
            location=(fx + sgn * 0.078, fy, H + 0.115),
            rotation=(0, math.radians(90), 0),
            segments=16,
            bevel=0.003,
        )
        add_bevel_box(
            f"{name}_ValveLever_{sgn}",
            (0.010, 0.044, 0.010),
            M["valve_blue"],
            collection,
            root,
            location=(fx + sgn * 0.084, fy, H + 0.115),
            bevel=0.003,
        )
    # Smoothly curved high gooseneck arch
    arch_pts = []
    for i in range(7):
        u = i / 6.0
        arch_pts.append((fx, fy, H + 0.155 + u * 0.145))
    for i in range(1, 21):
        ang = (i / 20.0) * math.pi
        ry, rz = 0.092, 0.092
        arch_pts.append((fx, (fy - ry) + ry * math.cos(ang), (H + 0.300) + rz * math.sin(ang)))
    arch_pts.append((fx, fy - 0.184, H + 0.268))
    add_tube_along_points(f"{name}_FaucetSpout", arch_pts, 0.009, M["faucet_white"], collection, root, segments=18)
    add_cylinder(f"{name}_FaucetNozzle", 0.0105, 0.028, M["chrome"], collection, root, location=(fx, fy - 0.184, H + 0.256), segments=16)

    # 1D. Steel Support Frame, Apron Beams & Leveling Feet
    leg_h = H - top_t - 0.025
    leg_x = W / 2 - 0.09
    leg_y = D / 2 - 0.08
    for sx in (-1, 1):
        for sy in (-1, 1):
            lx, ly = sx * leg_x, sy * leg_y
            add_bevel_box(f"{name}_Leg_{sx}_{sy}", (0.056, 0.044, leg_h), M["frame_steel_light"], collection, root, location=(lx, ly, 0.025 + leg_h / 2), bevel=0.004)
            add_cylinder(f"{name}_FootPad_{sx}_{sy}", 0.024, 0.016, M["rubber_black"], collection, root, location=(lx, ly, 0.008), segments=16, bevel=0.002)
            add_cylinder(f"{name}_FootStem_{sx}_{sy}", 0.008, 0.018, M["chrome"], collection, root, location=(lx, ly, 0.020), segments=10)
        add_bevel_box(f"{name}_SideTie_{sx}", (0.040, D - 0.20, 0.036), M["frame_steel_mid"], collection, root, location=(sx * leg_x, 0, 0.14), bevel=0.003)

    add_bevel_box(f"{name}_ApronF", (W - 0.22, 0.036, 0.068), M["frame_steel_light"], collection, root, location=(0, leg_y, H - top_t - 0.036), bevel=0.004)
    add_bevel_box(f"{name}_ApronB", (W - 0.22, 0.036, 0.068), M["frame_steel_light"], collection, root, location=(0, -leg_y, H - top_t - 0.036), bevel=0.004)
    add_bevel_box(f"{name}_ModestyPanel", (W - 0.88, 0.020, 0.34), M["cabinet_body_white"], collection, root, location=(-sink_side * 0.26, 0.06, H - top_t - 0.21), bevel=0.003)

    # 1E. Under-Sink Open-Top Cabinet (hollow top so deep dark sink basin is NEVER obstructed!)
    cab_w, cab_d, cab_h = 0.64, 0.68, 0.68
    cab_z = 0.06 + cab_h / 2
    pt = 0.022
    # Bottom floor, left side, right side, rear wall (+Y) of cabinet — NO solid lid overlapping sink!
    add_bevel_box(f"{name}_SinkCabBot", (cab_w, cab_d, pt), M["cabinet_body_white"], collection, root, location=(sink_cx, 0.0, 0.06 + pt / 2), bevel=0.002)
    add_bevel_box(f"{name}_SinkCabSideL", (pt, cab_d, cab_h), M["cabinet_body_white"], collection, root, location=(sink_cx - cab_w / 2 + pt / 2, 0.0, cab_z), bevel=0.003)
    add_bevel_box(f"{name}_SinkCabSideR", (pt, cab_d, cab_h), M["cabinet_body_white"], collection, root, location=(sink_cx + cab_w / 2 - pt / 2, 0.0, cab_z), bevel=0.003)
    add_bevel_box(f"{name}_SinkCabBack", (cab_w, pt, cab_h), M["cabinet_body_white"], collection, root, location=(sink_cx, cab_d / 2 - pt / 2, cab_z), bevel=0.003)
    # Recessed black plinth under sink cabinet
    add_bevel_box(f"{name}_SinkCabPlinth", (cab_w - 0.04, cab_d - 0.06, 0.06), M["rubber_black"], collection, root, location=(sink_cx, 0.0, 0.03), bevel=0.002)
    # Double cabinet doors on -Y side (facing students) with visible 4 mm vertical seam & handles
    for ds in (-1, 1):
        dx = sink_cx + ds * (cab_w * 0.25 + 0.002)
        add_bevel_box(
            f"{name}_SinkDoor_{ds}",
            (cab_w * 0.488, 0.020, cab_h - 0.024),
            M["cabinet_door_grey"],
            collection,
            root,
            location=(dx, -cab_d / 2 - 0.009, cab_z),
            bevel=0.003,
        )
        hx = sink_cx + ds * 0.042
        add_bevel_box(
            f"{name}_SinkHandle_{ds}",
            (0.012, 0.024, 0.12),
            M["chrome"],
            collection,
            root,
            location=(hx, -cab_d / 2 - 0.026, cab_z + 0.14),
            bevel=0.003,
        )

    # 1F. Two Tucked 5-Star Lab Stools (under student side -Y, tucked cleanly so aisle is clear!)
    stool_xs = [-sink_side * 0.02, -sink_side * 0.72]
    for idx, sx in enumerate(stool_xs):
        _build_lab_stool(f"{name}_Stool_{idx+1}", M, collection, root, location=(sx, -0.20, 0.0))

    return root


def _build_lab_stool(name, M, collection, parent, location=(0, 0, 0)):
    """Realistic 5-star chrome lab stool tucked under table (height 0.48 m)."""
    sroot = _new_empty(name, collection, parent=parent, location=location)
    # Central pneumatic column
    add_cylinder(f"{name}_ColLower", 0.024, 0.24, M["chrome"], collection, sroot, location=(0, 0, 0.19), segments=16)
    add_cylinder(f"{name}_ColUpper", 0.016, 0.16, M["chrome"], collection, sroot, location=(0, 0, 0.36), segments=14)
    # 5-spoke chrome star legs + rubber floor glides
    for k in range(5):
        ang = k * (2.0 * math.pi / 5.0) + 0.3
        p0 = (0.0, 0.0, 0.095)
        p1 = (0.215 * math.cos(ang), 0.215 * math.sin(ang), 0.042)
        add_tube_along_points(f"{name}_Spoke_{k}", [p0, p1], 0.011, M["chrome"], collection, sroot, segments=10)
        add_cylinder(f"{name}_Glide_{k}", 0.018, 0.036, M["rubber_black"], collection, sroot, location=(p1[0], p1[1], 0.018), segments=12, bevel=0.003)
    # Footrest ring
    ring_pts = [(0.145 * math.cos(2 * math.pi * i / 20), 0.145 * math.sin(2 * math.pi * i / 20), 0.165) for i in range(21)]
    add_tube_along_points(f"{name}_FootRing", ring_pts, 0.007, M["chrome"], collection, sroot, segments=8, cap_ends=False)
    # Contoured cushioned circular seat (lathed profile)
    seat_prof = [
        (0.0, 0.428),
        (0.14, 0.432),
        (0.168, 0.448),
        (0.172, 0.468),
        (0.162, 0.482),
        (0.115, 0.486),
        (0.0, 0.483),
    ]
    add_lathe(f"{name}_Seat", seat_prof, M["stool_seat_blue"], collection, sroot, segments=24)
    return sroot


# =============================================================================
# 2. UNIVERSAL EXTRACTION ARM & OVERHEAD VENTILATION UNIT (arm_01 .. arm_06)
# Closely modeled after Reference Image 1!
# Ceiling height Z = 3.55 m; housing bottom Z = 2.78 m; hood rim Z ~ 1.78-1.90 m
# =============================================================================
def build_extraction_arm(name, M, collection, location=(0, 0, 0), variant=0, side=1):
    """
    location = (x, y, 0.0) floor footprint directly over the station.
    side = -1 for left column, +1 for right column.
    variant = 0..5 gives natural pose variation across the 6 arms.
    """
    root = _new_empty(name, collection, location=location)
    ceil_z = 3.55

    # 2A. Vertical Rectangular Supply/Exhaust Duct from Ceiling to Housing
    duct_h = ceil_z - 3.00
    add_bevel_box(f"{name}_CeilDuct", (0.24, 0.24, duct_h), M["vent_housing_white"], collection, root, location=(0, 0, 3.00 + duct_h / 2), bevel=0.008)
    add_bevel_box(f"{name}_CeilFlange", (0.34, 0.34, 0.025), M["frame_steel_light"], collection, root, location=(0, 0, ceil_z - 0.015), bevel=0.004)

    # 2B. Chamfered Overhead Ventilation Supply/Exhaust Housing (Ref 1 signature!)
    hw, hd, hh = 1.48, 0.38, 0.24
    hz = 2.88
    add_bevel_box(f"{name}_VentBox", (hw, hd, hh), M["vent_housing_white"], collection, root, location=(0, 0, hz), bevel=0.032, segments=2)
    # Dark charcoal fascia strip with control display & sockets on BOTH -Y and +Y faces
    for fdir in (-1, 1):
        add_uv_plane(
            f"{name}_VentFascia_{fdir}",
            hw - 0.14,
            0.135,
            M["vent_fascia"],
            collection,
            root,
            location=(0, fdir * (hd / 2 + 0.002), hz - 0.01),
            rotation=(math.radians(90), 0, 0 if fdir < 0 else math.radians(180)),
        )
    # Bottom reinforcement mounting plate
    add_bevel_box(f"{name}_BottomPlate", (hw - 0.18, hd - 0.08, 0.016), M["frame_steel_light"], collection, root, location=(0, 0, hz - hh / 2 - 0.006), bevel=0.003)

    # 2C. Drop Flange & Articulated 3-Segment Universal Extraction Arm
    # Slight natural variation per station so the 6 arms are never rigid clones!
    pose_table = [
        (0.18, -0.06, 0.30, 0.16, 1.84, 0.05),
        (-0.14, 0.08, -0.26, -0.10, 1.88, -0.04),
        (0.12, 0.10, 0.24, -0.14, 1.80, 0.06),
        (-0.20, -0.05, -0.32, 0.14, 1.86, -0.05),
        (0.16, 0.05, 0.28, 0.08, 1.82, 0.04),
        (-0.12, -0.08, -0.24, -0.12, 1.85, -0.06),
    ]
    elbow_dx, elbow_dy, mid_dx, mid_dy, hood_z, hood_tilt = pose_table[variant % len(pose_table)]
    # Offset mount slightly toward tabletop workspace (away from sink end)
    mx = side * 0.18
    my = 0.0

    # Ceiling drop flange + vertical rigid collar pipe
    p_top = Vector((mx, my, hz - hh / 2 - 0.012))
    p_j1 = Vector((mx, my, 2.50))
    p_j2 = Vector((mx + elbow_dx, my + elbow_dy, 2.22))
    p_j3 = Vector((mx + mid_dx * 0.55, my + mid_dy, hood_z + 0.22))
    p_hood_top = Vector((p_j3.x, p_j3.y, hood_z + 0.06))

    add_cylinder(f"{name}_DropFlange", 0.088, 0.022, M["arm_joint_white"], collection, root, location=(mx, my, p_top.z - 0.011), segments=24, bevel=0.004)
    add_cylinder(f"{name}_DropCollar", 0.052, 0.048, M["arm_joint_black"], collection, root, location=(mx, my, p_top.z - 0.036), segments=20, bevel=0.003)

    # Round articulated duct pipe segments
    add_tube_along_points(f"{name}_PipeSeg0", [p_top, p_j1], 0.038, M["arm_pipe_silver"], collection, root, segments=20)
    add_tube_along_points(f"{name}_PipeSeg1", [p_j1, p_j2], 0.036, M["arm_pipe_silver"], collection, root, segments=20)
    add_tube_along_points(f"{name}_PipeSeg2", [p_j2, p_j3], 0.035, M["arm_pipe_silver"], collection, root, segments=20)
    add_tube_along_points(f"{name}_PipeSeg3", [p_j3, p_hood_top], 0.035, M["arm_joint_white"], collection, root, segments=20)

    # Articulated Swivel Joints (origin strictly at pivot center!)
    for jidx, jp in enumerate((p_j1, p_j2, p_j3)):
        jempty = _new_empty(f"{name}_JointPivot_{jidx+1}", collection, parent=root, location=jp)
        # Main white swivel drum
        add_cylinder(
            f"{name}_JointBody_{jidx+1}",
            0.050,
            0.086,
            M["arm_joint_white"],
            collection,
            jempty,
            rotation=(math.radians(90), 0, 0),
            segments=20,
            bevel=0.006,
        )
        # Black protective end-caps on both sides of pivot
        for sgn in (-1, 1):
            add_cylinder(
                f"{name}_JointCap_{jidx+1}_{sgn}",
                0.044,
                0.014,
                M["arm_joint_black"],
                collection,
                jempty,
                location=(0, sgn * 0.048, 0),
                rotation=(math.radians(90), 0, 0),
                segments=18,
                bevel=0.003,
            )
        # Ergonomic tightening handwheel knob + chrome fastener bolt
        add_cylinder(
            f"{name}_JointKnobStem_{jidx+1}",
            0.010,
            0.034,
            M["chrome"],
            collection,
            jempty,
            location=(0, -0.068, 0),
            rotation=(math.radians(90), 0, 0),
            segments=12,
        )
        add_cylinder(
            f"{name}_JointKnob_{jidx+1}",
            0.026,
            0.022,
            M["arm_joint_black"],
            collection,
            jempty,
            location=(0, -0.084, 0),
            rotation=(math.radians(90), 0, 0),
            segments=12,
            bevel=0.004,
        )

    # 2D. Transparent Flared Polycarbonate Trumpet/Dome Extraction Hood (with real wall thickness!)
    hood_root = _new_empty(
        f"{name}_HoodPivot",
        collection,
        parent=root,
        location=p_hood_top,
        rotation=(hood_tilt, hood_tilt * 0.7, 0),
    )
    # Upper white collar & black damper knob
    add_cylinder(f"{name}_HoodCollar", 0.044, 0.055, M["arm_joint_white"], collection, hood_root, location=(0, 0, -0.02), segments=20, bevel=0.004)
    add_cylinder(f"{name}_HoodDamperKnob", 0.014, 0.026, M["arm_joint_black"], collection, hood_root, location=(0.050, 0, -0.022), rotation=(0, math.radians(90), 0), segments=12)

    # Thin-walled flared clear polycarbonate bell (outer + rolled lip + inner wall!)
    hood_profile = [
        (0.041, -0.042),
        (0.056, -0.068),
        (0.092, -0.105),
        (0.138, -0.145),
        (0.176, -0.184),
        (0.184, -0.194),  # rolled outer rim
        (0.180, -0.200),  # rim bottom
        (0.172, -0.196),  # inner rim
        (0.132, -0.148),
        (0.087, -0.108),
        (0.051, -0.071),
        (0.037, -0.044),
    ]
    add_lathe(f"{name}_HoodBell", hood_profile, M["hood_clear_pc"], collection, hood_root, segments=32)
    # Subtle dark internal baffle ring inside hood throat
    add_cylinder(f"{name}_HoodBaffle", 0.034, 0.005, M["arm_joint_black"], collection, hood_root, location=(0, 0, -0.058), segments=18)

    return root


# =============================================================================
# 3. GLASSWARE INSTRUMENT KIT (kit_01 .. kit_06)
# Placed cleanly on tabletop at Z = 0.80 m; leaves ample student workspace!
# Components: Beechwood 6-hole Test Tube Rack + 6 round-bottom glass test tubes
#             with rolled lips & varied pale liquids + 250 mL & 100 mL Beakers
#             with pouring spouts & graduation scales + 250 mL Conical Flask +
#             Blue-base Iron Retort Stand & Clamp + 2 Labeled Reagent Bottles.
# =============================================================================
def build_test_tube_rack_assembly(name, M, collection, parent=None, location=(0, 0, 0), rotation=(0, 0, 0)):
    """Standalone detailed Test Tube Rack + 6 Round-Bottom Glass Test Tubes."""
    rack_root = _new_empty(name, collection, parent=parent, location=location, rotation=rotation)
    rw, rd = 0.28, 0.072
    # Base plate (beveled beechwood)
    add_bevel_box(f"{name}_RackBase", (rw, rd, 0.018), M["wood_beech"], collection, rack_root, location=(0, 0, 0.009), bevel=0.003)
    # 2 side uprights
    for sx in (-1, 1):
        add_bevel_box(f"{name}_RackPost_{sx}", (0.016, rd - 0.010, 0.112), M["wood_beech"], collection, rack_root, location=(sx * (rw / 2 - 0.014), 0, 0.068), bevel=0.002)

    # Upper bar WITH REAL 6 CIRCULAR HOLES (built cleanly with front/back rails + dividers between holes!)
    n_tubes = 6
    pitch = 0.038
    x_start = -(n_tubes - 1) * pitch * 0.5
    hole_r = 0.0125
    bar_z = 0.114
    bar_t = 0.014
    rail_d = (rd - 0.008 - 2 * hole_r) * 0.5
    # Front and back longitudinal strips of upper bar
    for sy in (-1, 1):
        add_bevel_box(
            f"{name}_UpperRail_{sy}",
            (rw - 0.012, rail_d, bar_t),
            M["wood_beech"],
            collection,
            rack_root,
            location=(0, sy * (hole_r + rail_d / 2), bar_z),
            bevel=0.002,
        )
    # Cross bridges between holes so each test tube sits in an authentic framed hole
    for i in range(n_tubes + 1):
        bx = x_start - pitch * 0.5 + i * pitch
        bw = (pitch - 2 * hole_r) if 0 < i < n_tubes else 0.022
        add_bevel_box(
            f"{name}_HoleBridge_{i}",
            (bw, 2 * hole_r + 0.004, bar_t),
            M["wood_beech"],
            collection,
            rack_root,
            location=(bx, 0, bar_z),
            bevel=0.0015,
        )

    # 6 Round-bottom glass test tubes with rolled lip & varied pale liquids
    liq_mats = [M["liq_amber"], M["liq_blue"], M["liq_teal"], M["liq_amber"], M["liq_blue"], M["liq_clear"]]
    liq_heights = [0.068, 0.095, 0.056, 0.082, 0.074, 0.062]
    for i in range(n_tubes):
        tx = x_start + i * pitch
        r_out = 0.0102
        r_in = 0.0088
        h_tube = 0.168
        z0 = 0.016  # sits nicely on base well
        # Smooth hemispherical round bottom + shaft + flared rolled lip!
        prof = []
        for k in range(7):
            ang = math.radians(-90 + k * 15)
            prof.append((r_out * math.cos(ang), z0 + r_out + r_out * math.sin(ang)))
        prof.extend([
            (r_out, z0 + h_tube - 0.004),
            (r_out + 0.0022, z0 + h_tube),       # rolled lip outer
            (r_out + 0.0010, z0 + h_tube + 0.002),
            (r_in, z0 + h_tube - 0.001),          # inner rim
            (r_in, z0 + r_out),
        ])
        for k in range(6, -1, -1):
            ang = math.radians(-90 + k * 15)
            prof.append((r_in * math.cos(ang), z0 + r_out + r_in * math.sin(ang)))
        add_lathe(f"{name}_Tube_{i+1}", prof, M["glass_boro"], collection, rack_root, location=(tx, 0, 0), segments=20)

        # Recessed liquid inside tube (radius strictly < r_in by 1.3 mm to prevent any z-fighting!)
        r_liq = r_in - 0.0013
        lh = liq_heights[i]
        lprof = []
        for k in range(7):
            ang = math.radians(-90 + k * 15)
            lprof.append((r_liq * math.cos(ang), z0 + r_out + r_liq * math.sin(ang)))
        lprof.extend([
            (r_liq, z0 + lh),
            (r_liq * 0.72, z0 + lh - 0.0015),  # subtle concave meniscus
            (0.0, z0 + lh - 0.0022),
        ])
        add_lathe(f"{name}_TubeLiq_{i+1}", lprof, liq_mats[i], collection, rack_root, location=(tx, 0, 0), segments=18)

    return rack_root


def build_beaker_assembly(name, M, collection, parent=None, location=(0, 0, 0), scale=1.0, liq_mat=None, liq_ratio=0.52):
    """Detailed thin-walled borosilicate beaker with rolled pouring lip, graduation scale & liquid."""
    broot = _new_empty(name, collection, parent=parent, location=location)
    r_out = 0.039 * scale
    r_in = 0.0362 * scale
    h = 0.104 * scale
    base_t = 0.0038 * scale

    # Lathed thin-walled beaker body + rolled rim
    prof = [
        (0.0, 0.0),
        (r_out - 0.004 * scale, 0.0),
        (r_out, 0.004 * scale),
        (r_out, h - 0.005 * scale),
        (r_out + 0.0032 * scale, h),       # rolled rim flare
        (r_out + 0.0018 * scale, h + 0.0025 * scale),
        (r_in, h - 0.001 * scale),
        (r_in, base_t + 0.003 * scale),
        (r_in - 0.003 * scale, base_t),
        (0.0, base_t),
    ]
    bobj = add_lathe(f"{name}_Glass", prof, M["glass_boro"], collection, broot, segments=32)

    # Sculpt a genuine pouring spout at +X rim by gently deforming vertices near angle 0 & z > h - 0.015
    mesh = bobj.data
    for v in mesh.vertices:
        if v.co.z > h - 0.016 * scale and v.co.x > r_in * 0.65:
            ang = math.atan2(v.co.y, v.co.x)
            if abs(ang) < 0.34:
                falloff = math.cos(ang / 0.34 * math.pi * 0.5) ** 2
                z_fac = max(0.0, (v.co.z - (h - 0.016 * scale)) / (0.018 * scale))
                v.co.x += 0.0075 * scale * falloff * z_fac
                v.co.z += 0.0028 * scale * falloff * z_fac
    mesh.update()

    # Graduation markings cylindrical decal sleeve (0.4 mm outside outer glass wall, open cylinder)
    scale_prof = [
        (r_out + 0.0005, h * 0.14),
        (r_out + 0.0005, h * 0.84),
    ]
    add_lathe(f"{name}_Scale", scale_prof, M["beaker_scale"], collection, broot, segments=28, uv_cyl=True)

    # Liquid inside (strictly recessed by 1.6 mm from inner glass wall -> zero z-fighting!)
    if liq_mat is not None and liq_ratio > 0.05:
        r_liq = r_in - 0.0016 * scale
        lh = base_t + (h - base_t) * liq_ratio
        lprof = [
            (0.0, base_t + 0.0015 * scale),
            (r_liq - 0.002 * scale, base_t + 0.0015 * scale),
            (r_liq, base_t + 0.004 * scale),
            (r_liq, lh),
            (r_liq * 0.88, lh - 0.0012 * scale),
            (0.0, lh - 0.0018 * scale),
        ]
        add_lathe(f"{name}_Liquid", lprof, liq_mat, collection, broot, segments=28)

    return broot


def build_conical_flask_assembly(name, M, collection, parent=None, location=(0, 0, 0), scale=1.0, liq_mat=None):
    """Detailed 250 mL Erlenmeyer conical flask with rolled neck lip and teal/amber liquid."""
    froot = _new_empty(name, collection, parent=parent, location=location)
    r_base = 0.044 * scale
    r_neck = 0.0155 * scale
    t = 0.0024 * scale
    h_cone = 0.098 * scale
    h_tot = 0.146 * scale

    prof = [
        (0.0, 0.0),
        (r_base - 0.007 * scale, 0.0),
        (r_base, 0.007 * scale),
        (r_base - 0.002 * scale, 0.015 * scale),
        (r_neck, h_cone),
        (r_neck, h_tot - 0.004 * scale),
        (r_neck + 0.0032 * scale, h_tot),
        (r_neck + 0.0015 * scale, h_tot + 0.0022 * scale),
        (r_neck - t, h_tot - 0.001 * scale),
        (r_neck - t, h_cone),
        (r_base - 0.002 * scale - t, 0.015 * scale),
        (r_base - t, 0.008 * scale),
        (r_base - 0.008 * scale, t + 0.001 * scale),
        (0.0, t + 0.001 * scale),
    ]
    add_lathe(f"{name}_Glass", prof, M["glass_boro"], collection, froot, segments=32)

    if liq_mat is not None:
        lh = 0.050 * scale
        frac = (lh - 0.015 * scale) / (h_cone - 0.015 * scale)
        r_top_liq = (r_base - 0.002 * scale) * (1 - frac) + r_neck * frac - t - 0.0018 * scale
        r_bot_liq = r_base - t - 0.0020 * scale
        lprof = [
            (0.0, t + 0.0022 * scale),
            (r_bot_liq - 0.005 * scale, t + 0.0022 * scale),
            (r_bot_liq, 0.012 * scale),
            (r_top_liq, lh),
            (r_top_liq * 0.85, lh - 0.001 * scale),
            (0.0, lh - 0.0015 * scale),
        ]
        add_lathe(f"{name}_Liquid", lprof, liq_mat, collection, froot, segments=28)

    return froot


def build_retort_stand_assembly(name, M, collection, parent=None, location=(0, 0, 0), rotation=(0, 0, 0)):
    """Authentic Chinese school lab blue-base iron retort stand + stainless rod + bosshead + clamp (Ref 1!)."""
    rroot = _new_empty(name, collection, parent=parent, location=location, rotation=rotation)
    # Chamfered cast-iron blue base
    add_bevel_box(f"{name}_Base", (0.145, 0.215, 0.018), M["retort_blue"], collection, rroot, location=(0, 0, 0.011), bevel=0.004)
    for sx in (-1, 1):
        for sy in (-1, 1):
            add_cylinder(f"{name}_BaseFoot_{sx}_{sy}", 0.008, 0.005, M["rubber_black"], collection, rroot, location=(sx * 0.058, sy * 0.088, 0.0025), segments=10)
    # Threaded boss socket + tall chrome rod
    rod_y = 0.072
    add_cylinder(f"{name}_RodCollar", 0.013, 0.022, M["chrome"], collection, rroot, location=(0, rod_y, 0.026), segments=14)
    add_cylinder(f"{name}_Rod", 0.0055, 0.44, M["chrome"], collection, rroot, location=(0, rod_y, 0.24), segments=14)
    # Bosshead clamp block + thumbscrew
    cz = 0.255
    add_bevel_box(f"{name}_Bosshead", (0.026, 0.036, 0.028), M["arm_joint_black"], collection, rroot, location=(0, rod_y - 0.008, cz), bevel=0.003)
    add_cylinder(f"{name}_ThumbScrew", 0.008, 0.026, M["chrome"], collection, rroot, location=(0, rod_y + 0.018, cz), rotation=(math.radians(90), 0, 0), segments=10)
    # Horizontal clamp arm & 2-jaw utility clamp + ring support
    add_cylinder(f"{name}_ClampArm", 0.0045, 0.11, M["chrome"], collection, rroot, location=(0, rod_y - 0.068, cz), rotation=(math.radians(90), 0, 0), segments=12)
    for sgn in (-1, 1):
        jaw_pts = [
            (0.0, rod_y - 0.118, cz),
            (sgn * 0.018, rod_y - 0.132, cz),
            (sgn * 0.014, rod_y - 0.152, cz),
        ]
        add_tube_along_points(f"{name}_ClampJaw_{sgn}", jaw_pts, 0.004, M["arm_joint_black"], collection, rroot, segments=8)
    # Iron heating ring lower down
    rz = 0.155
    add_bevel_box(f"{name}_RingBoss", (0.022, 0.028, 0.022), M["arm_joint_black"], collection, rroot, location=(0, rod_y - 0.006, rz), bevel=0.002)
    add_cylinder(f"{name}_RingStem", 0.004, 0.065, M["chrome"], collection, rroot, location=(0, rod_y - 0.044, rz), rotation=(math.radians(90), 0, 0), segments=10)
    ring_pts = [(0.036 * math.cos(2 * math.pi * i / 20), rod_y - 0.108 + 0.036 * math.sin(2 * math.pi * i / 20), rz) for i in range(21)]
    add_tube_along_points(f"{name}_IronRing", ring_pts, 0.0038, M["chrome"], collection, rroot, segments=8, cap_ends=False)
    return rroot


def build_reagent_bottle(name, M, collection, parent=None, location=(0, 0, 0), scale=1.0):
    """White lab reagent bottle with ribbed blue cap and Chinese label."""
    broot = _new_empty(name, collection, parent=parent, location=location)
    r = 0.030 * scale
    prof = [
        (0.0, 0.0),
        (r - 0.003 * scale, 0.0),
        (r, 0.004 * scale),
        (r, 0.088 * scale),
        (0.015 * scale, 0.112 * scale),
        (0.015 * scale, 0.126 * scale),
        (0.0, 0.126 * scale),
    ]
    add_lathe(f"{name}_Bottle", prof, M["reagent_white"], collection, broot, segments=24)
    add_cylinder(f"{name}_Cap", 0.0185 * scale, 0.024 * scale, M["reagent_cap_blue"], collection, broot, location=(0, 0, 0.130 * scale), segments=20, bevel=0.002)
    # Label sleeve (rotated so Chinese text faces -Y toward student/camera)
    lprof = [(r + 0.0006, 0.020 * scale), (r + 0.0006, 0.076 * scale)]
    add_lathe(f"{name}_Label", lprof, M["reagent_label"], collection, broot, rotation=(0, 0, math.radians(-115)), segments=24, uv_cyl=True)
    return broot


def build_glassware_kit(name, M, collection, location=(0, 0, 0.80), side=1):
    """
    Complete glassware instrument kit placed cleanly on a student lab tabletop.
    Grouped neatly on the workspace half of the table so front writing space stays open.
    """
    root = _new_empty(name, collection, location=location)
    # Test tube rack (hero centerpiece of kit, slightly angled toward aisle)
    build_test_tube_rack_assembly(
        f"{name}_Rack",
        M,
        collection,
        root,
        location=(0.0, 0.12, 0.0),
        rotation=(0, 0, math.radians(-8 * side)),
    )
    # 250 mL Beaker (pale blue liquid) + 100 mL Beaker (clear/amber)
    build_beaker_assembly(f"{name}_Beaker250", M, collection, root, location=(-0.22 * side, 0.02, 0.0), scale=1.05, liq_mat=M["liq_blue"], liq_ratio=0.55)
    build_beaker_assembly(f"{name}_Beaker100", M, collection, root, location=(-0.12 * side, -0.10, 0.0), scale=0.76, liq_mat=M["liq_amber"], liq_ratio=0.45)
    # 250 mL Conical flask (pale teal)
    build_conical_flask_assembly(f"{name}_ConicalFlask", M, collection, root, location=(0.20 * side, 0.01, 0.0), scale=1.0, liq_mat=M["liq_teal"])
    # Blue-base Iron Retort Stand (Ref 1 authentic!)
    build_retort_stand_assembly(f"{name}_RetortStand", M, collection, root, location=(0.44 * side, 0.10, 0.0), rotation=(0, 0, math.radians(12 * side)))
    # Two Reagent Bottles
    build_reagent_bottle(f"{name}_Reagent1", M, collection, root, location=(-0.34 * side, 0.18, 0.0), scale=1.0)
    build_reagent_bottle(f"{name}_Reagent2", M, collection, root, location=(-0.25 * side, 0.22, 0.0), scale=0.82)
    return root
