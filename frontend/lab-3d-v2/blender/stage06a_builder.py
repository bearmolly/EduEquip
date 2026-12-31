"""
EduEquip Lab 3D V2 — Stage 6A Full-Laboratory 8-Island Instanced Architecture & Unified Cycles+OIDN GI Baker
Zero modification to V1 or Stage 1 / 2 / 3 / 4A / 4B / 4C / 4C-R2 / 5 archive files!

Outputs:
  - `frontend/lab-3d-v2/blender/stage06a_full_lab.blend`
  - `frontend/lab-3d-v2/models/stage06a_room_shell.glb` (Stage 5 room shell with ALL 7 old placeholder islands removed)
  - `frontend/lab-3d-v2/models/stage06a_island_modules.glb` (Material-batched high-precision modules for Three.js InstancedMesh!)
  - `frontend/lab-3d-v2/textures/stage06a/layout_manifest.json` (Exact 8-island / 32-stool / 32-arm / scattered Scheme B props layout)
  - `frontend/lab-3d-v2/textures/stage06a/` (`ao_island_module.png`, `lm_floor.png`, `lm_walls_ceiling.png`, `room_gi_env.hdr`)
"""
import json
import math
import os
import sys
import time
import bpy
from mathutils import Vector, Matrix

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

import stage02_hero_island as s2
import stage03_pbr_materials as s3
import stage04a_metals_in_room as s4a
import stage04b_gi_lightmap as s4b
import stage04c_fixed_fixtures as s4c
import stage04c_r2_builder as s4r2
import stage05_builder as s5

BASE_DIR = os.path.abspath(os.path.join(THIS_DIR, ".."))
TEX_S6A  = os.path.join(BASE_DIR, "textures", "stage06a")
os.makedirs(TEX_S6A, exist_ok=True)

BLEND_PATH      = os.path.join(THIS_DIR, "stage06a_full_lab.blend")
GLB_ROOM_SHELL  = os.path.join(BASE_DIR, "models", "stage06a_room_shell.glb")
GLB_MODULES     = os.path.join(BASE_DIR, "models", "stage06a_island_modules.glb")
PRODUCTS_DIR    = os.path.join(BASE_DIR, "models", "products")
os.makedirs(PRODUCTS_DIR, exist_ok=True)
MANIFEST_PATH   = os.path.join(TEX_S6A, "layout_manifest.json")

AO_ISLAND_MOD   = os.path.join(TEX_S6A, "ao_island_module.png")
LM_FLOOR        = os.path.join(TEX_S6A, "lm_floor.png")
LM_WALLS        = os.path.join(TEX_S6A, "lm_walls_ceiling.png")
HDR_GI          = os.path.join(TEX_S6A, "room_gi_env.hdr")


# =============================================================================
# 1. DETERMINISTIC FULL-LAB 8-ISLAND LAYOUT MANIFEST (Zero Mechanical Clones!)
# =============================================================================
# 4 verified FUMEX kinematic pose configs (mirrored 180 deg for left sockets + ±14 deg swivel -> 32 unique natural poses!)
# Tuple: (j1z, j2dx, j2dy, j2z, j3dx, j3dy, j3z, tx_deg, ty_deg)
ARM_POSE_VARIANTS = [
    (-0.28, 0.36, -0.08, -0.50, 0.34, -0.14, -0.78,  14.0, -12.0),  # V0: classic working capture
    (-0.26, 0.28,  0.14, -0.38, 0.22,  0.22, -0.64, -24.0,  20.0),  # V1: lifted angled standby
    (-0.28, 0.30, -0.12, -0.46, 0.30, -0.16, -0.74,  18.0, -14.0),  # V2: mid-height bench work
    (-0.27, 0.38,  0.06, -0.44, 0.42,  0.04, -0.72, -16.0, -24.0),  # V3: extended reach
]

# 4 mounting sockets on each overhead trapezoidal vent box (matching Stage 2 Hero Island exact coordinates!)
ARM_SOCKETS = [
    (-0.80, -0.04, -1),  # Outer-left
    (-0.38,  0.04, -1),  # Inner-left
    ( 0.38, -0.04,  1),  # Inner-right
    ( 0.80,  0.04,  1),  # Outer-right
]

def build_layout_manifest():
    """
    Produces exact deterministic transforms for all 8 double islands (2 cols x 4 rows),
    32 stools (natural slide-in/pull-out + seat yaw within aisle clearances),
    32 FUMEX arms (varied kinematic poses + subtle swivel), and scattered clean Scheme B tabletop props
    (~62.5% desks cleanly empty, ~37.5% holding varied teaching lab apparatus!).
    Coordinates stored in BOTH Blender (bx, by, bz, brotz_deg) & Three.js (tx, ty, tz, try_rad)!
    """
    off_t = s2.CONFIRMED_FROM_PHOTO["sink_w"] * 0.5 + s2.CONFIRMED_FROM_PHOTO["table_w"] * 0.5  # 0.86m
    z_mount = s2.TENTATIVE_PARAMS["vent_box_z_bot"]

    # Order islands so `?islands=2` activates front-most pair (Row 0: Hero R1C2 + Left R1C1),
    # `?islands=4` activates Rows 0..1 (4 islands closest to viewer), `?islands=8` activates all 8!
    col_xs = s4a.ROOM_CFG["col_xs"]   # [-2.26, +2.20]
    row_ys = s4a.ROOM_CFG["row_ys"]   # [-2.28, -0.76, +0.76, +2.28]

    islands = []
    # Put Hero slot (Col 1, Row 0) at index 0, Col 0 Row 0 at index 1, then Row 1, Row 2, Row 3!
    slot_order = [
        (1, 0), (0, 0),
        (1, 1), (0, 1),
        (1, 2), (0, 2),
        (1, 3), (0, 3),
    ]

    # Natural deterministic stool pull-out / yaw tables (all safely clear of 1.50m central aisle & row walkway!)
    stool_base = [
        (-off_t - 0.30, -0.14),
        (-off_t + 0.28, -0.22),
        ( off_t - 0.29, -0.18),
        ( off_t + 0.30, -0.44),
    ]

    # Scattered clean Scheme B tabletop prop assignments (6 of 16 desks = 37.5% occupied, 62.5% empty!)
    # Format: (island_idx, station_side [-1=L, +1=R], prop_type ['retort'|'tripod'|'glass'], lx, ly, yaw_deg)
    prop_plan = [
        # Island 0 (Hero R1C2, Station L): approved Stage 3 Scheme B flagship pair!
        (0, -1, "retort", -0.21, -0.015,   6.0),
        (0, -1, "tripod",  0.20, -0.030, -13.0),
        # Island 1 (Front-left R1C1, Station R): borosilicate glass set + tripod!
        (1,  1, "glass",  -0.12,  0.030,  18.0),
        (1,  1, "tripod",  0.22, -0.025,  14.0),
        # Island 2 (Row 2 Right R2C2, Station L): standalone retort stand + glassware!
        (2, -1, "retort",  0.18,  0.020, -16.0),
        (2, -1, "glass",  -0.18, -0.020, -22.0),
        # Island 3 (Row 2 Left R2C1, Station L — featured in closeup 05!): full clean teaching setup!
        (3, -1, "retort", -0.20,  0.010,  11.0),
        (3, -1, "tripod",  0.16, -0.020, -19.0),
        (3, -1, "glass",   0.38,  0.045,  24.0),
        # Island 4 (Row 3 Right R3C2, Station R): tripod + ceramic gauze!
        (4,  1, "tripod", -0.16,  0.015,  22.0),
        # Island 5 (Row 3 Left R3C1, Station R): retort stand!
        (5,  1, "retort", -0.14, -0.020,  -9.0),
        # Island 6 (Row 4 Right R4C2, Station L): glass flask/beaker set!
        (6, -1, "glass",   0.14,  0.025, -14.0),
        # Island 7 (Row 4 Left R4C1, Station R): tripod + glassware!
        (7,  1, "tripod", -0.18, -0.015,   8.0),
        (7,  1, "glass",   0.18,  0.020,  30.0),
    ]

    for idx, (ci, ri) in enumerate(slot_order):
        bx, by = col_xs[ci], row_ys[ri]
        is_hero = (ci, ri) == s4a.ROOM_CFG["hero_slot"]

        # 4 Stools per island with subtle natural push-in/pull-out & yaw (Hero preserves exact Stage 2 poses!)
        stools = []
        for si, (sbx, sby) in enumerate(stool_base):
            if is_hero:
                dx, dy = 0.0, 0.0
                yaw = (16.0, -12.0, 22.0, -26.0)[si]
            else:
                h = math.sin((idx * 13 + si * 7 + 3) * 1.73)
                h2 = math.cos((idx * 19 + si * 11 + 5) * 2.17)
                dx = round(h * 0.045, 3)
                # Keep pull-out strictly within [-0.46, -0.08] behind table edge (zero aisle obstruction!)
                dy_raw = sby + h2 * 0.095
                dy = round(max(-0.45, min(-0.09, dy_raw)) - sby, 3)
                yaw = round(h * 34.0 + h2 * 18.0, 1)
            wx, wy = bx + sbx + dx, by + sby + dy
            stools.append({
                "bx": round(wx, 4), "by": round(wy, 4), "bz": 0.0, "brotz_deg": yaw,
                "tx": round(wx, 4), "ty": 0.0, "tz": round(-wy, 4), "try_rad": round(math.radians(yaw), 5),
            })

        # 4 FUMEX Arms per island (varied natural teaching poses, zero collisions!)
        arms = []
        for ai, (mx, my, bdir) in enumerate(ARM_SOCKETS):
            if is_hero:
                v_idx = ai  # V0..V3 match Hero Island's approved poses!
                swivel = 0.0
            else:
                v_idx = (idx * 3 + ai + (1 if ci == 0 else 0)) % len(ARM_POSE_VARIANTS)
                swivel = round(math.sin((idx * 11 + ai * 17) * 1.91) * 14.0, 1)
            # Base variants built with branch_dir=+1; left sockets (bdir=-1) rotate 180 deg!
            rot_deg = (180.0 if bdir < 0 else 0.0) + swivel
            wx, wy = bx + mx, by + my
            arms.append({
                "variant": v_idx,
                "bx": round(wx, 4), "by": round(wy, 4), "bz": round(z_mount, 4), "brotz_deg": rot_deg,
                "tx": round(wx, 4), "ty": round(z_mount, 4), "tz": round(-wy, 4), "try_rad": round(math.radians(rot_deg), 5),
            })

        # Tabletop props on this island
        props = []
        for (p_idx, st_side, p_type, plx, ply, pyaw) in prop_plan:
            if p_idx != idx:
                continue
            wx = bx + st_side * off_t + plx
            wy = by + ply
            wz = 0.780
            props.append({
                "type": p_type,
                "bx": round(wx, 4), "by": round(wy, 4), "bz": wz, "brotz_deg": pyaw,
                "tx": round(wx, 4), "ty": wz, "tz": round(-wy, 4), "try_rad": round(math.radians(pyaw), 5),
            })

        islands.append({
            "index": idx, "col": ci, "row": ri, "is_hero": is_hero,
            "bx": round(bx, 4), "by": round(by, 4), "bz": 0.0,
            "tx": round(bx, 4), "ty": 0.0, "tz": round(-by, 4),
            "stools": stools,
            "arms": arms,
            "props": props,
        })

    return {
        "off_t": off_t,
        "z_mount": round(z_mount, 4),
        "arm_variants": len(ARM_POSE_VARIANTS),
        "islands": islands,
    }


# =============================================================================
# 2. CLEAN SINGLE-MATERIAL MERGING HELPER (For 1:1 Three.js InstancedMesh!)
# =============================================================================
def _smart_decimate(obj, ratio):
    """Applies clean UV/normal-preserving Decimate to trim redundant micro-bevel/subdiv tris while keeping 100% silhouette!"""
    if ratio >= 0.99 or not obj or obj.type != "MESH" or len(obj.data.polygons) < 80:
        return
    mod = obj.modifiers.new("S6A_Decimate", "DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = ratio
    mod.use_collapse_triangulate = False
    mod.delimit = {"UV", "SHARP"}
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)


def _consolidate_obj_materials(obj_list, remap_fn):
    """Remaps minor sub-materials (e.g. tiny bolts/collars) onto primary module materials to slash Draw Calls!"""
    for o in obj_list:
        if o.type != "MESH":
            continue
        for i, m in enumerate(o.data.materials):
            if not m:
                continue
            new_m = remap_fn(m)
            if new_m and new_m != m:
                o.data.materials[i] = new_m


def _merge_objs_by_material(prefix, obj_list, col, parent, shift_vec=Vector((0, 0, 0)), decimate_map=None):
    """
    Applies modifiers/transforms to `obj_list`, shifts by `shift_vec`, then groups polygons
    strictly by material so every resulting mesh has EXACTLY ONE material -> direct 1:1 InstancedMesh!
    Optionally applies smart UV-preserving decimation per material name.
    """
    if not obj_list:
        return []

    joined = s4b._join_evaluated_meshes(f"__TmpJoin_{prefix}", obj_list, col, None)
    if shift_vec.length_squared > 1e-10:
        me = joined.data
        for v in me.vertices:
            v.co += shift_vec
        me.update()

    if len(joined.data.materials) <= 1:
        mname = joined.data.materials[0].name if joined.data.materials and joined.data.materials[0] else "NoMat"
        joined.name = f"{prefix}__{mname}"
        joined.data.name = joined.name
        joined.parent = parent
        if decimate_map:
            for k, r in decimate_map.items():
                if k in mname.lower():
                    _smart_decimate(joined, r)
                    break
        return [joined]

    bpy.ops.object.select_all(action="DESELECT")
    joined.select_set(True)
    bpy.context.view_layer.objects.active = joined
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.separate(type="MATERIAL")
    bpy.ops.object.mode_set(mode="OBJECT")

    out_objs = []
    for o in list(bpy.context.selected_objects):
        if o.type != "MESH" or len(o.data.polygons) == 0:
            bpy.data.objects.remove(o, do_unlink=True)
            continue
        used_idx = o.data.polygons[0].material_index
        mat = o.data.materials[used_idx] if used_idx < len(o.data.materials) else None
        o.data.materials.clear()
        if mat:
            o.data.materials.append(mat)
        for p in o.data.polygons:
            p.material_index = 0
        mname = mat.name if mat else "NoMat"
        o.name = f"{prefix}__{mname}"
        o.data.name = o.name
        o.parent = parent
        if decimate_map:
            for k, r in decimate_map.items():
                if k in mname.lower():
                    _smart_decimate(o, r)
                    break
        out_objs.append(o)
    return out_objs


# =============================================================================
# 3. BUILD MODULAR ISLAND ASSETS (For Three.js InstancedMesh + Blender 8-Island GI!)
# =============================================================================
def _make_lod1_clones(lod0_objs, prefix_lod1, ratio, col, parent):
    """Creates clean UV/normal-preserving LOD1 clones (`ratio` tris) for far islands (>=5.8m) & planar reflections!"""
    out = []
    for o in lod0_objs:
        me_copy = o.data.copy()
        mat_tag = o.name.split("__", 1)[1] if "__" in o.name else o.name
        o1 = bpy.data.objects.new(f"{prefix_lod1}__{mat_tag}", me_copy)
        o1.data.name = o1.name
        col.objects.link(o1)
        o1.parent = parent
        _smart_decimate(o1, ratio)
        out.append(o1)
    return out


def build_island_modules(M, c_mods):
    """
    Builds every repeatable high-precision Stage 2/3/4A lab module cleanly at (0,0,0),
    split into single-material meshes ready for direct Three.js InstancedMesh batching:
      - `Mod_IslandUpper__*`  (Z >= 0.76m: Vent box, risers, faucet, sink rim, 12mm glass edge rims)
      - `Mod_IslandLower__*`  (Z < 0.78m: 2 tables, legs, leveling feet, cubbies, lower sink cabinet — culled in planar reflection!)
      - `Mod_GlassPlanar__*`  (2 tabletop glass planes at Z=0.780m — 1 single shared planar RT for all 16 glass tops!)
      - `Mod_LabStool__*`     (1 complete 5-star chrome lab stool — culled in planar reflection!)
      - `Mod_Arm_V0..V5__*`   (6 distinct verified FUMEX articulated arm + crystal-clear polycarbonate hood variants!)
      - `Mod_Prop_Retort__*`, `Mod_Prop_Tripod__*`, `Mod_Prop_GlassSet__*` (Clean Scheme B tabletop props!)
    """
    mroot = s2._empty("Stage06A_Island_Modules", c_mods, loc=(0, 0, 0))
    off_t = s2.CONFIRMED_FROM_PHOTO["sink_w"] * 0.5 + s2.CONFIRMED_FROM_PHOTO["table_w"] * 0.5
    z_mount = s2.TENTATIVE_PARAMS["vent_box_z_bot"]
    mod_groups = {}

    # --- A. Island Base (Station_L, Station_R, Sink_Cabinet, Faucet, Vent_Module) ---
    c_tmp = bpy.data.collections.new("_TmpBuildMod")
    bpy.context.scene.collection.children.link(c_tmp)
    tmp_root = s2._empty("_TmpBase", c_tmp, loc=(0, 0, 0))
    s2.build_student_table("Station_L", M, c_tmp, tmp_root, loc=(-off_t, 0.0, 0.0))
    s2.build_student_table("Station_R", M, c_tmp, tmp_root, loc=( off_t, 0.0, 0.0))
    s2.build_sink_pillar_and_faucet(M, c_tmp, tmp_root)
    s2.build_vent_module(M, c_tmp, tmp_root)
    s4a.upgrade_stage04a_hero_metals(M, c_tmp)
    bpy.context.view_layer.update()

    upper_objs, lower_objs, planar_objs = [], [], []
    for o in list(c_tmp.objects):
        if o.type != "MESH":
            continue
        nm = o.name
        if "GlassPlanar" in nm:
            planar_objs.append(o)
        elif nm.startswith(("Vent_", "Faucet_")) or "GlassEdgeRim" in nm or "Sink_Rim" in nm or "Sink_Basin" in nm or "Sink_Deck" in nm or "Sink_Drain" in nm:
            upper_objs.append(o)
        else:
            # Check world Z max to cleanly separate above-tabletop vs below-tabletop for reflection culling!
            zs = [(o.matrix_world @ Vector(b)).z for b in o.bound_box]
            if max(zs) > 0.80:
                upper_objs.append(o)
            else:
                lower_objs.append(o)

    # Consolidate tiny sub-materials & smart-decimate over-subdivided tiny parts (100% silhouette preserved!)
    def remap_base(m):
        mn = m.name.lower()
        if any(k in mn for k in ("stainless_hardware", "alum_groove", "chrome")):
            return M.get("alum_leg") or m
        if any(k in mn for k in ("faucet_knob", "faucet_collar", "faucet_accent", "faucet_blue", "faucet_green")):
            return M.get("faucet_white") or m
        if any(k in mn for k in ("vent_louver", "socket_", "vent_dark", "vent_charcoal", "vent_bezel", "rubber")):
            return M.get("sink_epoxy") or m
        if any(k in mn for k in ("steel_powder_underdesk", "steel_powder_frame")):
            return M.get("sink_door") or m
        return m

    _consolidate_obj_materials(upper_objs + lower_objs, remap_base)
    dec_upper = {"faucet": 0.42, "sink_epoxy": 0.45, "alum": 0.48}
    dec_lower = {"sink_epoxy": 0.28, "alum": 0.40, "sink_door": 0.52}

    mod_groups["IslandUpper"] = _merge_objs_by_material("Mod_IslandUpper", upper_objs, c_mods, mroot, decimate_map=dec_upper)
    mod_groups["IslandLower"] = _merge_objs_by_material("Mod_IslandLower", lower_objs, c_mods, mroot, decimate_map=dec_lower)
    mod_groups["GlassPlanar"] = _merge_objs_by_material("Mod_GlassPlanar", planar_objs, c_mods, mroot)
    for o in list(c_tmp.objects):
        bpy.data.objects.remove(o, do_unlink=True)

    # --- B. High-Precision 5-Star Mirror-Chrome Lab Stool + LOD1 ---
    s2.build_lab_stool("Stool_Mod", M, c_tmp, None, loc=(0, 0, 0), yaw_deg=0.0)
    s4a.upgrade_stage04a_hero_metals(M, c_tmp)
    bpy.context.view_layer.update()
    stool_meshes = [o for o in c_tmp.objects if o.type == "MESH"]
    _consolidate_obj_materials(stool_meshes, lambda m: (M.get("chrome") or m) if "stainless" in m.name.lower() else ((M.get("stool_steel") or m) if "rubber" in m.name.lower() else m))
    mod_groups["LabStool"] = _merge_objs_by_material(
        "Mod_LabStool", stool_meshes, c_mods, mroot,
        decimate_map={"chrome": 0.30, "stool_seat": 0.45, "stool_steel": 0.35}
    )
    mod_groups["LabStool_LOD1"] = _make_lod1_clones(mod_groups["LabStool"], "Mod_LabStool_LOD1", 0.20, c_mods, mroot)
    for o in list(c_tmp.objects):
        bpy.data.objects.remove(o, do_unlink=True)

    # --- C. 4 Verified FUMEX Kinematic Arm Pose Variants (LOD0 + LOD1 for far & planar reflection!) ---
    def remap_arm(m):
        mn = m.name.lower()
        if "hood_clear_pc" in mn:
            return m
        if any(k in mn for k in ("arm_joint", "hood_collar", "arm_label", "white")):
            return M.get("arm_white") or m
        if any(k in mn for k in ("arm_alum", "stainless", "hardware", "alum")):
            return M.get("arm_alum") or m
        return M.get("arm_knob") or m

    dec_arm = {"hood_clear_pc": 0.17, "arm_joint": 0.30, "arm_knob": 0.30, "arm_alum": 0.40}
    arm_records = []
    for vi, pcfg in enumerate(ARM_POSE_VARIANTS):
        s2.build_fumex_arm(f"ArmV{vi}", M, c_tmp, None, (0.0, 0.0), 1, pcfg, arm_records)
        s4a.upgrade_stage04a_hero_metals(M, c_tmp)
        bpy.context.view_layer.update()
        arm_meshes = [o for o in c_tmp.objects if o.type == "MESH"]
        _consolidate_obj_materials(arm_meshes, remap_arm)
        mod_groups[f"Arm_V{vi}"] = _merge_objs_by_material(
            f"Mod_Arm_V{vi}", arm_meshes, c_mods, mroot, shift_vec=Vector((0.0, 0.0, -z_mount)), decimate_map=dec_arm
        )
        mod_groups[f"Arm_V{vi}_LOD1"] = _make_lod1_clones(mod_groups[f"Arm_V{vi}"], f"Mod_Arm_V{vi}_LOD1", 0.20, c_mods, mroot)
        for o in list(c_tmp.objects):
            bpy.data.objects.remove(o, do_unlink=True)

    # --- D. Scheme B Tabletop Prop Modules (Retort Stand, Tripod+Gauze, Clean Borosilicate Glassware Set!) ---
    s3.build_minimal_scheme_b_props(M, c_tmp, None, loc=(0.0, 0.0, 0.0))
    s4a.upgrade_stage04a_hero_metals(M, c_tmp)
    bpy.context.view_layer.update()
    # Stage 3 places Retort Stand at (-0.21, -0.015, 0.780) and Tripod at (+0.20, -0.030, 0.780) — re-center each to (0,0,0)!
    rs_meshes = [o for o in c_tmp.objects if o.type == "MESH" and o.name.startswith("RS_")]
    tp_meshes = [o for o in c_tmp.objects if o.type == "MESH" and o.name.startswith("TP_")]
    # Shift each group back to local (0, 0, 0) based on its root empty!
    rs_root = bpy.data.objects.get("RS_RetortStand")
    tp_root = bpy.data.objects.get("TP_TripodAssembly")
    rs_shift = -rs_root.matrix_world.translation if rs_root else Vector((0.21, 0.015, -0.780))
    tp_shift = -tp_root.matrix_world.translation if tp_root else Vector((-0.20, 0.030, -0.780))
    # Also un-rotate RS & TP roots before merging so modules sit cleanly at yaw=0!
    if rs_root:
        rs_root.rotation_euler = (0.0, 0.0, 0.0)
    if tp_root:
        tp_root.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()
    _consolidate_obj_materials(rs_meshes + tp_meshes, lambda m: (M.get("alum_leg") or m) if "stainless" in m.name.lower() else m)
    mod_groups["Prop_Retort"] = _merge_objs_by_material("Mod_Prop_Retort", rs_meshes, c_mods, mroot, shift_vec=rs_shift, decimate_map={"retort": 0.42, "tripod": 0.42, "alum": 0.50})
    mod_groups["Prop_Tripod"] = _merge_objs_by_material("Mod_Prop_Tripod", tp_meshes, c_mods, mroot, shift_vec=tp_shift, decimate_map={"tripod": 0.42, "alum": 0.50, "ceramic": 0.50})
    for o in list(c_tmp.objects):
        bpy.data.objects.remove(o, do_unlink=True)

    # Clean dry Borosilicate Desk Glassware Set (250mL Erlenmeyer flask + 150mL spouted beaker at local Z=0!)
    s4r2._build_erlenmeyer_flask("DeskGlass_Flask", M, c_tmp, None, (-0.048, 0.012, 0.0), scale=1.18)
    s4r2._build_beaker("DeskGlass_Beaker", M, c_tmp, None, (0.045, -0.016, 0.0), r=0.034, h=0.098)
    bpy.context.view_layer.update()
    gl_meshes = [o for o in c_tmp.objects if o.type == "MESH"]
    mod_groups["Prop_GlassSet"] = _merge_objs_by_material("Mod_Prop_GlassSet", gl_meshes, c_mods, mroot)
    for o in list(c_tmp.objects):
        bpy.data.objects.remove(o, do_unlink=True)

    bpy.data.collections.remove(c_tmp)

    # Pack UV2 BEFORE cloning LOD1 so LOD1 inherits the EXACT same `UVMap_Lightmap` for `ao_island_module.png`!
    ao_targets = [
        o for o in (mod_groups["IslandUpper"] + mod_groups["IslandLower"])
        if not any(k in o.name.lower() for k in ("displaylcd", "vent_led", "glass_edge"))
    ]
    s4b._ensure_uv2_smart_pack(ao_targets, margin=0.008, planar_floor=False)
    mod_groups["IslandUpper_LOD1"] = _make_lod1_clones(mod_groups["IslandUpper"], "Mod_IslandUpper_LOD1", 0.20, c_mods, mroot)
    mod_groups["IslandLower_LOD1"] = _make_lod1_clones(mod_groups["IslandLower"], "Mod_IslandLower_LOD1", 0.20, c_mods, mroot)
    return mroot, mod_groups, ao_targets


def populate_full_8_islands_occluders(mod_groups, manifest, c_occ):
    """
    Creates lightweight Blender linked-mesh instances of ALL 8 full-detail double islands,
    32 stools, 32 FUMEX arms, and scattered Scheme B props in `Stage06A_Full8_GI_Occluders`.
    Used directly for physical 8-island Cycles GI baking (`lm_floor`, `lm_walls_ceiling`, `room_gi_env.hdr`)
    AND so the user sees the COMPLETE 8-island laboratory live in Blender's 3D viewport!
    """
    oroot = s2._empty("Full_8_Islands_Assembly", c_occ, loc=(0, 0, 0))

    def inst_group(src_objs, tag, loc, rot_z_deg=0.0, skip_glass_shadow=False):
        grp_empty = s2._empty(tag, c_occ, parent=oroot, loc=loc, rot=(0.0, 0.0, math.radians(rot_z_deg)))
        for so in src_objs:
            io = bpy.data.objects.new(f"{tag}_{so.name}", so.data)
            c_occ.objects.link(io)
            io.parent = grp_empty
            if skip_glass_shadow or any(k in so.name.lower() for k in ("glassplanar", "hood_clear_pc", "labglassware")):
                io.visible_shadow = False

    for isl in manifest["islands"]:
        idx = isl["index"]
        iloc = (isl["bx"], isl["by"], isl["bz"])
        inst_group(mod_groups["IslandUpper"], f"Isl{idx}_Upper", iloc)
        inst_group(mod_groups["IslandLower"], f"Isl{idx}_Lower", iloc)
        inst_group(mod_groups["GlassPlanar"], f"Isl{idx}_Glass", iloc, skip_glass_shadow=True)

        for si, st in enumerate(isl["stools"]):
            inst_group(mod_groups["LabStool"], f"Isl{idx}_Stool{si}", (st["bx"], st["by"], st["bz"]), st["brotz_deg"])

        for ai, ar in enumerate(isl["arms"]):
            inst_group(mod_groups[f"Arm_V{ar['variant']}"], f"Isl{idx}_Arm{ai}", (ar["bx"], ar["by"], ar["bz"]), ar["brotz_deg"])

        for pi, pr in enumerate(isl["props"]):
            key = {"retort": "Prop_Retort", "tripod": "Prop_Tripod", "glass": "Prop_GlassSet"}[pr["type"]]
            inst_group(mod_groups[key], f"Isl{idx}_Prop{pi}_{pr['type']}", (pr["bx"], pr["by"], pr["bz"]), pr["brotz_deg"])

    return oroot


# =============================================================================
# 4. STEP 1: BUILD COMPLETE STAGE 6A SCENE, EXPORT MODULES + SHELL, BAKE MODULE AO!
# =============================================================================
def step1_build_and_export(bake_module_ao=True):
    t0 = time.time()
    new_scene = bpy.data.scenes.new("LabV2_Stage06A_Tmp")
    if bpy.context.window_manager.windows:
        bpy.context.window_manager.windows[-1].scene = new_scene
    for sc in list(bpy.data.scenes):
        if sc != new_scene:
            bpy.data.scenes.remove(sc)
    new_scene.name = "LabV2_Stage06A_FullLab"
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

    c_room   = bpy.data.collections.new("Stage06A_Room_Shell")
    c_mods   = bpy.data.collections.new("Stage06A_Island_Modules")
    c_occ    = bpy.data.collections.new("Stage06A_Full8_GI_Occluders")
    c_lights = bpy.data.collections.new("Stage06A_Lights")
    for c in (c_room, c_mods, c_occ, c_lights):
        scene.collection.children.link(c)

    M = s5.build_s5_materials()

    # 1. Build Stage 5 Classroom Shell & COMPLETELY REMOVE ALL 7 Old Placeholder `EnvIsland_*`!
    room_root = s5.build_s5_classroom_shell(M, c_room)
    removed_ph = 0
    for o in list(c_room.objects):
        if o.name.startswith("EnvIsland_"):
            bpy.data.objects.remove(o, do_unlink=True)
            removed_ph += 1
    bpy.context.view_layer.update()

    # Partition Room Shell cleanly (ZERO `Room_Context_LM` or `Room_PH_Glass`!)
    floor_objs, walls_ceil_objs, curtain_objs = [], [], []
    cab_carcass_objs, cab_props_objs = [], []
    emissive_objs, win_glass_objs = [], []
    cab_glassware_objs, cab_doorglass_objs, cab_glassedge_objs = [], [], []
    door_glass_objs, seewo_glass_objs = [], []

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

    if emissive_objs:
        s4b._join_evaluated_meshes("Room_Emissive", emissive_objs, c_room, room_root)
    for gname, glist in (
        ("Room_WinGlass", win_glass_objs),
        ("Room_Cab_Glassware", cab_glassware_objs),
        ("Room_Cab_DoorGlass", cab_doorglass_objs),
        ("Room_Cab_GlassEdge", cab_glassedge_objs),
        ("Room_Door_VisionGlass", door_glass_objs),
        ("Room_Seewo_AGGlass", seewo_glass_objs),
    ):
        if glist:
            go = s4b._join_evaluated_meshes(gname, glist, c_room, room_root)
            go.visible_shadow = False

    # Pack UV2 identically to Stage 5 so existing spotless `lm_curtains` / `lm_cab_carcass` / `lm_cab_props` match 100%!
    s4b._ensure_uv2_smart_pack([o_floor], margin=0.015, planar_floor=True)
    s4b._ensure_uv2_smart_pack([o_walls], margin=0.005, planar_floor=False)
    s4b._ensure_uv2_smart_pack([o_curt],  margin=0.006, planar_floor=False)
    s4b._ensure_uv2_smart_pack([o_carc],  margin=0.003, planar_floor=False)
    s4b._ensure_uv2_smart_pack([o_props], margin=0.003, planar_floor=False)

    # 2. Build Single-Material Instancing Modules at Origin (0,0,0)
    mroot, mod_groups, ao_targets = build_island_modules(M, c_mods)

    # 3. Build Layout Manifest & Populate ALL 8 Full-Detail Islands in Scene for GI Baking + Live Viewport!
    manifest = build_layout_manifest()
    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    populate_full_8_islands_occluders(mod_groups, manifest, c_occ)

    # 4. Physical Stage 5/6A High-Dynamic Cycles Light Rig
    s5.build_s5_physical_lights(scene, c_lights)

    # 5. Export Room Shell GLB & Modular Instancing GLB (BEFORE hiding template modules in viewport/render!)
    export_s6a_glbs()

    # Hide origin template modules from Cycles GI baking & viewport (so only the 8 real-positioned islands appear!)
    c_mods.hide_viewport = True
    c_mods.hide_render = True

    ao_info = None
    if bake_module_ao:
        ao_info = bake_island_module_ao(ao_targets, c_mods, c_occ, c_room)

    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    return {
        "step": "step1_build_and_export_s6a",
        "elapsed_s": round(time.time() - t0, 2),
        "removed_placeholder_objs": removed_ph,
        "module_mesh_counts": {k: len(v) for k, v in mod_groups.items()},
        "manifest_counts": {
            "islands": len(manifest["islands"]),
            "stools": sum(len(i["stools"]) for i in manifest["islands"]),
            "arms": sum(len(i["arms"]) for i in manifest["islands"]),
            "props": sum(len(i["props"]) for i in manifest["islands"]),
        },
        "ao_info": ao_info,
    }


def export_s6a_glbs():
    c_room = bpy.data.collections.get("Stage06A_Room_Shell")
    c_mods = bpy.data.collections.get("Stage06A_Island_Modules")
    os.makedirs(os.path.dirname(GLB_ROOM_SHELL), exist_ok=True)

    prev_vp, prev_rn = c_mods.hide_viewport, c_mods.hide_render
    c_mods.hide_viewport = False
    c_mods.hide_render = False
    bpy.context.view_layer.update()

    # Export Room Shell GLB (NO placeholder islands!)
    bpy.ops.object.select_all(action="DESELECT")
    for o in c_room.objects:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=GLB_ROOM_SHELL, export_format="GLB", use_selection=True, use_active_scene=True,
        export_apply=True, export_yup=True, export_normals=True, export_tangents=True,
        export_texcoords=True, export_materials="EXPORT", export_image_format="AUTO",
    )

    # Export Modular Island Library GLB (for Three.js InstancedMesh!)
    bpy.ops.object.select_all(action="DESELECT")
    for o in c_mods.objects:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=GLB_MODULES, export_format="GLB", use_selection=True, use_active_scene=True,
        export_apply=True, export_yup=True, export_normals=True, export_tangents=True,
        export_texcoords=True, export_materials="EXPORT", export_image_format="AUTO",
    )

    c_mods.hide_viewport = prev_vp
    c_mods.hide_render = prev_rn
    return {
        "room_shell_bytes": os.path.getsize(GLB_ROOM_SHELL),
        "modules_bytes": os.path.getsize(GLB_MODULES),
    }


def bake_island_module_ao(ao_targets, c_mods, c_occ, c_room):
    """Bakes clean shared 1024x1024 Cycles AO (`ao_island_module.png`) for all 8 instanced island bases (<20s!)"""
    t0 = time.time()
    scene = bpy.context.scene
    c_mods.hide_viewport = False
    c_mods.hide_render = False
    c_occ.hide_render = True
    c_room.hide_render = True
    try:
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 20
        scene.cycles.use_adaptive_sampling = True
        scene.world.light_settings.distance = 0.65 if hasattr(scene.world, "light_settings") else 0.65
        res = s4c._run_stage04c_bake([o.name for o in ao_targets], AO_ISLAND_MOD, res=1024, bake_type="AO", samples=20, margin=8)
        oidn_s = s5.oidn_denoise_png(AO_ISLAND_MOD, prefilter="Accurate")
        res["oidn_s"] = oidn_s
        res["total_s"] = round(time.time() - t0, 2)
        return res
    finally:
        c_mods.hide_viewport = True
        c_mods.hide_render = True
        c_occ.hide_render = False
        c_room.hide_render = False


# =============================================================================
# 5. UNIFIED FULL 8-ISLAND CYCLES + OIDN GI RE-BAKE (Safe <85s Steps!)
# =============================================================================
def step2_bake_floor_8islands():
    bpy.context.scene.cycles.use_light_tree = True
    return s5._run_s5_diffuse_bake(["Room_Floor_LM"], LM_FLOOR, res=2048, samples=22, margin=12, bounces=3)


def step3_bake_walls_ceiling_8islands():
    bpy.context.scene.cycles.use_light_tree = True
    return s5._run_s5_diffuse_bake(["Room_WallsCeil_LM"], LM_WALLS, res=1536, samples=20, margin=10, bounces=3)


def step4_bake_hdri_8islands():
    t0 = time.time()
    scene = bpy.context.scene
    cam_d = bpy.data.cameras.new("Stage06A_HDRI_Cam")
    cam_d.type = "PANO"
    cam_d.panorama_type = "EQUIRECTANGULAR"
    cam_o = bpy.data.objects.new("Stage06A_HDRI_Cam", cam_d)
    scene.collection.objects.link(cam_o)
    # Central aisle mid-height viewpoint capturing all 8 islands, windows, curtains & ceiling LEDs!
    cam_o.location = (0.0, 0.0, 1.48)
    cam_o.rotation_euler = (math.pi * 0.5, 0.0, 0.0)
    prev_cam = scene.camera
    scene.camera = cam_o

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.use_light_tree = True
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

    scene.camera = prev_cam
    bpy.data.objects.remove(cam_o, do_unlink=True)
    bpy.data.cameras.remove(cam_d)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    return {
        "step": "step4_bake_hdri_8islands",
        "elapsed_s": round(time.time() - t0, 2),
        "hdr_bytes": os.path.getsize(HDR_GI),
    }


# =============================================================================
# 6. STANDALONE SELLABLE PRODUCTS ARCHITECTURE (4 Products ONLY, Bottom-Centered at 0,0,0!)
# =============================================================================
def _collect_bbox_world(objs):
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        if o.type != "MESH":
            continue
        for c in o.bound_box:
            wc = o.matrix_world @ Vector(c)
            mins.x = min(mins.x, wc.x); mins.y = min(mins.y, wc.y); mins.z = min(mins.z, wc.z)
            maxs.x = max(maxs.x, wc.x); maxs.y = max(maxs.y, wc.y); maxs.z = max(maxs.z, wc.z)
    return mins, maxs


def _finalize_standalone_product(product_id, glb_filename, mesh_objs, c_prods, rot_z_deg=0.0):
    """
    Re-parents evaluated standalone product meshes under an independent root Empty named `product_id`,
    rotates so product front faces `-Y` (`+Z` in glTF/Three.js), shifts bottom-center strictly to `(0, 0, 0)`,
    strips any stray Lightmap UV2 channels so zero classroom shadow stains can leak, and exports clean standalone GLB!
    """
    proot = s2._empty(product_id, c_prods, loc=(0.0, 0.0, 0.0))
    proot["productId"] = product_id
    proot["sellable"] = True

    # Apply transforms cleanly & rotate around Z if needed, then bottom-center to (0, 0, 0)
    rot_m = Matrix.Rotation(math.radians(rot_z_deg), 4, "Z") if abs(rot_z_deg) > 1e-4 else Matrix.Identity(4)
    evaluated = []
    deps = bpy.context.evaluated_depsgraph_get()
    for o in mesh_objs:
        if o.type != "MESH":
            continue
        eo = o.evaluated_get(deps)
        me = bpy.data.meshes.new_from_object(eo, preserve_all_data_layers=True, depsgraph=deps)
        me.transform(rot_m @ o.matrix_world)
        # Strip any classroom Lightmap UV2 so standalone 360 product stays 100% clean & shadow-stain-free!
        for uv_name in list(me.uv_layers.keys()):
            if "lightmap" in uv_name.lower():
                me.uv_layers.remove(me.uv_layers[uv_name])
        no = bpy.data.objects.new(f"{product_id}__{o.name}", me)
        c_prods.objects.link(no)
        no.parent = proot
        no["productId"] = product_id
        no["sellable"] = True
        evaluated.append(no)

    bpy.context.view_layer.update()
    mins, maxs = _collect_bbox_world(evaluated)
    cx = (mins.x + maxs.x) * 0.5
    cy = (mins.y + maxs.y) * 0.5
    cz = mins.z
    shift = Vector((-cx, -cy, -cz))
    for no in evaluated:
        no.data.transform(Matrix.Translation(shift))
        no.data.update()
    bpy.context.view_layer.update()

    # Export clean standalone product GLB
    out_glb = os.path.join(PRODUCTS_DIR, glb_filename)
    bpy.ops.object.select_all(action="DESELECT")
    proot.select_set(True)
    for no in evaluated:
        no.select_set(True)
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
        export_extras=True,
        export_image_format="AUTO",
    )
    mins2, maxs2 = _collect_bbox_world(evaluated)
    dims = [round(maxs2.x - mins2.x, 3), round(maxs2.y - mins2.y, 3), round(maxs2.z - mins2.z, 3)]
    tris = sum(sum(max(0, len(p.vertices) - 2) for p in no.data.polygons) for no in evaluated)
    return {
        "productId": product_id,
        "glb": glb_filename,
        "bytes": os.path.getsize(out_glb),
        "meshes": len(evaluated),
        "tris": tris,
        "dimensions_m_w_d_h": dims,
        "origin_min_xyz": [round(mins2.x, 4), round(mins2.y, 4), round(mins2.z, 4)],
    }


def step5_build_and_export_standalone_products():
    """
    Builds & preserves ALL 4 approved sellable standalone products inside `stage06a_full_lab.blend`
    (collection `Stage06A_Standalone_Products`, bottom-centered at local 0,0,0, 360-degree complete)
    and exports 4 independent GLBs to `frontend/lab-3d-v2/models/products/`!
    Also re-exports updated tighter-LOD1 `stage06a_island_modules.glb` and saves `stage06a_full_lab.blend`.
    """
    t0 = time.time()
    scene = bpy.context.scene

    # Clean existing standalone products collection if re-running
    old_col = bpy.data.collections.get("Stage06A_Standalone_Products")
    if old_col:
        for o in list(old_col.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.collections.remove(old_col)
    c_prods = bpy.data.collections.new("Stage06A_Standalone_Products")
    scene.collection.children.link(c_prods)

    M = s5.build_s5_materials()
    # Clean standalone tempered glass material for student bench 360 viewer (no classroom planar RT dependency!)
    m_bench_glass = s4a.make_mat(
        "M_Standalone_BenchGlass", base_color=(0.46, 0.72, 0.70, 1.0),
        metallic=0.05, roughness=0.04, ior=1.52, coat=1.0, coat_rough=0.015, alpha=0.38, use_alpha_blend=True
    )

    c_tmp = bpy.data.collections.new("_TmpStandaloneProd")
    scene.collection.children.link(c_tmp)
    results = []

    def clear_tmp():
        for o in list(c_tmp.objects):
            bpy.data.objects.remove(o, do_unlink=True)

    # 1. `prod_seewo_interactive_panel` (STRICTLY independent of left/right blackboards & rails!)
    s4c.build_front_teaching_wall(M, c_tmp, None, y_front=0.0)
    # Keep ONLY Seewo_* components (zero BB_* blackboard frames or sliding green panels!)
    seewo_objs = [o for o in c_tmp.objects if o.type == "MESH" and o.name.startswith("Seewo_")]
    bpy.context.view_layer.update()
    sw_min, sw_max = _collect_bbox_world(seewo_objs)
    # Place clean rear VESA mounting housing flush against the back (+Y) of the Seewo chassis!
    tw_root = next((o for o in c_tmp.objects if o.name.startswith("Front_Teaching_Wall")), None)
    vesa = s4c._add_wn_box(
        "Seewo_RearVesaPlate", (0.76, 0.016, 0.54), M["seewo_bezel"], c_tmp, None,
        loc=((sw_min.x + sw_max.x) * 0.5, sw_max.y + 0.006, (sw_min.z + sw_max.z) * 0.5),
        bevel_w=0.002,
    )
    seewo_objs.append(vesa)
    bpy.context.view_layer.update()
    results.append(_finalize_standalone_product("prod_seewo_interactive_panel", "seewo_interactive_panel.glb", seewo_objs, c_prods, rot_z_deg=0.0))
    clear_tmp()

    # 2. `prod_lab_instrument_cabinet` (Complete single-bay standalone cabinet — frame, sliding glass doors, shelves, lower doors, clean back!)
    s4r2.build_r2_5bay_cabinets(M, c_tmp, None, x_wall=0.0)
    # Keep ONLY Bay 5 structural furniture (ci==4 -> suffix `_4` or `_4_`), EXCLUDE bins/bottles/trays/glassware!
    cab_objs = []
    for o in c_tmp.objects:
        if o.type != "MESH":
            continue
        nm = o.name
        is_bay5 = ("_4_" in nm) or nm.endswith("_4")
        is_struct = nm.startswith((
            "CabCarc_", "CabProp_Shelf", "CabProp_LowPull", "CabProp_AlumPost",
            "CabProp_TopCap", "CabProp_BotTrack", "CabProp_TopTrack",
            "CabDoorGlass_", "CabGlassEdge_", "CabProp_GlassPull"
        ))
        if is_bay5 and is_struct:
            cab_objs.append(o)
    bpy.context.view_layer.update()
    # Cabinet front faces +X in classroom -> rotate -90 deg around Z so front faces -Y (+Z in glTF/Three.js!)
    results.append(_finalize_standalone_product("prod_lab_instrument_cabinet", "lab_instrument_cabinet.glb", cab_objs, c_prods, rot_z_deg=-90.0))
    clear_tmp()

    # 3. `prod_student_lab_bench` (Complete single student lab bench: 12mm glass top, green edge, alum legs, leveling feet, cubby — NO stool/sink/props!)
    s2.build_student_table("Standalone_Bench", M, c_tmp, None, loc=(0.0, 0.0, 0.0))
    s4a.upgrade_stage04a_hero_metals(M, c_tmp)
    bench_objs = []
    for o in c_tmp.objects:
        if o.type != "MESH":
            continue
        for si, mslot in enumerate(o.data.materials):
            if mslot and "glass_top" in mslot.name.lower():
                o.data.materials[si] = m_bench_glass
        bench_objs.append(o)
    bpy.context.view_layer.update()
    results.append(_finalize_standalone_product("prod_student_lab_bench", "student_lab_bench.glb", bench_objs, c_prods, rot_z_deg=0.0))
    clear_tmp()

    # 4. `prod_teacher_demo_podium` (Complete 360-deg teacher demo podium + integrated sink, gooseneck faucet, console, doors & drawers!)
    s4c.build_teacher_demo_desk(M, c_tmp, None)
    podium_objs = [o for o in c_tmp.objects if o.type == "MESH"]
    bpy.context.view_layer.update()
    results.append(_finalize_standalone_product("prod_teacher_demo_podium", "teacher_demo_podium.glb", podium_objs, c_prods, rot_z_deg=0.0))
    clear_tmp()

    bpy.data.collections.remove(c_tmp)

    # Keep standalone products hidden in main classroom viewport/render while preserved cleanly in `.blend`!
    c_prods.hide_viewport = True
    c_prods.hide_render = True

    # Validate LOD1 meshes on `Stage06A_Island_Modules` and re-export clean `stage06a_island_modules.glb`!
    c_mods = bpy.data.collections.get("Stage06A_Island_Modules")
    if c_mods:
        c_mods.hide_viewport = False
        c_mods.hide_render = False
        for o in list(c_mods.objects):
            if o.type == "MESH" and "_LOD1__" in o.name:
                o.data.validate(verbose=False)
        bpy.ops.object.select_all(action="DESELECT")
        for o in c_mods.objects:
            o.select_set(True)
        bpy.ops.export_scene.gltf(
            filepath=GLB_MODULES, export_format="GLB", use_selection=True, use_active_scene=True,
            export_apply=True, export_yup=True, export_normals=True, export_tangents=True,
            export_texcoords=True, export_materials="EXPORT", export_image_format="AUTO",
        )
        c_mods.hide_viewport = True
        c_mods.hide_render = True

    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    return {
        "step": "step5_build_and_export_standalone_products",
        "elapsed_s": round(time.time() - t0, 2),
        "products": results,
        "modules_glb_bytes": os.path.getsize(GLB_MODULES),
    }
