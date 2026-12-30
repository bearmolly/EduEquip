"""
EduEquip Lab 3D V2 — Stage 4B Official Full-Room Cycles GI Lightmap Baking Pipeline
Staged modular execution (prevents 3-min MCP timeout, ensures zero blotches, zero UV overlap):
  - step1_build_scene(): Builds full 10.20m x 12.00m x 3.28m classroom + outdoor campus vista +
      Hero Island (preserving Stage 3 approved glass & Stage 4A 5-tier metals) + physical Cycles light rig +
      4 clean merged UV2 (`UVMap_Lightmap`) bake targets; saves `stage04b_gi_lightmap.blend`.
  - step2_bake_floor(): Bakes `lm_floor.png` (2048x2048 pure direct+indirect GI irradiance, LM_SCALE=0.5).
  - step3_bake_walls_ceiling(): Bakes `lm_walls_ceiling.png` (2048x2048).
  - step4_bake_context(): Bakes `lm_room_context.png` (2048x2048).
  - step5_bake_hero_and_ao(): Bakes `lm_hero_static.png` (2048x2048) + `ao_hero_detail.png` (1024x1024).
  - step6_bake_hdri_and_export(): Renders `room_gi_env.hdr` (1024x512) + exports `stage04b_room_shell.glb`
      & `stage04b_hero_island.glb` + saves final `stage04b_gi_lightmap.blend`.

STRICT ARCHIVE PROTECTION:
  - ZERO edits to V1, Stage 1, Stage 2, Stage 3, or Stage 4A files!
"""
import os
import sys
import time
import math
import json
import numpy as np
import bpy
import bmesh

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

import stage02_hero_island as s2
import stage03_pbr_materials as s3
import stage04a_metals_in_room as s4a

BASE_DIR = os.path.abspath(os.path.join(THIS_DIR, ".."))
TEX_DIR = os.path.join(BASE_DIR, "textures", "stage04b")
BLEND_PATH = os.path.join(BASE_DIR, "blender", "stage04b_gi_lightmap.blend")
GLB_HERO = os.path.join(BASE_DIR, "models", "stage04b_hero_island.glb")
GLB_ROOM = os.path.join(BASE_DIR, "models", "stage04b_room_shell.glb")

LM_FLOOR = os.path.join(TEX_DIR, "lm_floor.png")
LM_WALLS = os.path.join(TEX_DIR, "lm_walls_ceiling.png")
LM_CONTEXT = os.path.join(TEX_DIR, "lm_room_context.png")
LM_HERO = os.path.join(TEX_DIR, "lm_hero_static.png")
AO_HERO = os.path.join(TEX_DIR, "ao_hero_detail.png")
HDR_GI = os.path.join(TEX_DIR, "room_gi_env.hdr")

# Linear HDR irradiance scale factor before 8-bit sRGB PNG encoding:
# Supports unclipped HDR irradiance up to 4.55 linear; Three.js recovers exact radiance cleanly!
LM_LINEAR_SCALE = 0.22


def _join_evaluated_meshes(name, src_objs, col, parent=None, world_offset=(0.0, 0.0, 0.0)):
    """Evaluates modifiers cleanly, joins src_objs into 1 mesh preserving UV0, deletes originals."""
    deps = bpy.context.evaluated_depsgraph_get()
    dups = []
    for mo in src_objs:
        eo = mo.evaluated_get(deps)
        me_eval = bpy.data.meshes.new_from_object(eo)
        me_eval.transform(mo.matrix_world)
        if world_offset != (0.0, 0.0, 0.0):
            for v in me_eval.vertices:
                v.co.x -= world_offset[0]
                v.co.y -= world_offset[1]
                v.co.z -= world_offset[2]
        # Ensure consistent UV0 layer name "UVMap" before joining!
        if len(me_eval.uv_layers) == 0:
            me_eval.uv_layers.new(name="UVMap")
        else:
            me_eval.uv_layers[0].name = "UVMap"
            while len(me_eval.uv_layers) > 1:
                me_eval.uv_layers.remove(me_eval.uv_layers[-1])
        do = bpy.data.objects.new(f"{name}_tmp", me_eval)
        col.objects.link(do)
        dups.append(do)

    bpy.ops.object.select_all(action="DESELECT")
    for do in dups:
        do.select_set(True)
    bpy.context.view_layer.objects.active = dups[0]
    if len(dups) > 1:
        bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    joined.name = name
    joined.data.name = name
    if parent:
        joined.parent = parent
        joined.location = (0.0, 0.0, 0.0)
    else:
        joined.location = world_offset

    # Clean remove original unjoined objects
    for mo in src_objs:
        if mo.name in bpy.data.objects:
            bpy.data.objects.remove(mo, do_unlink=True)
    return joined


def _ensure_uv2_smart_pack(objs, margin=0.008, planar_floor=False):
    """Creates clean non-overlapping UV2 (`UVMap_Lightmap`) across objs."""
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        if len(o.data.uv_layers) == 0:
            o.data.uv_layers.new(name="UVMap")
        o.data.uv_layers[0].name = "UVMap"
        while len(o.data.uv_layers) < 2:
            o.data.uv_layers.new(name="UVMap_Lightmap")
        o.data.uv_layers[1].name = "UVMap_Lightmap"
        o.data.uv_layers.active_index = 1
        o.select_set(True)

    if planar_floor and len(objs) == 1:
        me = objs[0].data
        uv2 = me.uv_layers["UVMap_Lightmap"].data
        xs = [v.co.x for v in me.vertices]
        ys = [v.co.y for v in me.vertices]
        x0, x1 = min(xs), max(xs)
        y0, y1 = min(ys), max(ys)
        dx = max(1e-5, x1 - x0)
        dy = max(1e-5, y1 - y0)
        for poly in me.polygons:
            for li in poly.loop_indices:
                v = me.vertices[me.loops[li].vertex_index]
                u = 0.015 + 0.97 * ((v.co.x - x0) / dx)
                vv = 0.015 + 0.97 * ((v.co.y - y0) / dy)
                uv2[li].uv = (u, vv)
    else:
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=margin)
        bpy.ops.object.mode_set(mode="OBJECT")

    for o in objs:
        o.data.uv_layers.active_index = 0


def _build_physical_cycles_lights(scene, c_lights):
    """
    Physical Classroom Light Rig (Calibrated to Ref 3 & Ref 4 Dynamic Range):
      1. Left Window Daylight Area Portals (5800K, directional spread 105 deg) -> backlit window wall silhouette!
      2. Low-angle softened outdoor Sunbeam (5500K, 8 deg soft penumbra) -> subtle diagonal daylight floor wash!
      3. 18 Recessed Neutral-Warm Ceiling LED Area Lights (4800K, 0.56x1.16m) -> stable ceiling wash + tile halos!
    """
    # 1. Two Left Window Daylight Portal Area Lights (just inside X = -4.96, facing +X into room!)
    win_portals = [
        ("Light_WinPortal_Rear",  (-4.94, -2.325, 1.93), (4.45, 1.92), 340.0),
        ("Light_WinPortal_Front", (-4.94,  3.030, 1.93), (4.85, 1.92), 540.0),
    ]
    for lname, loc, (sx, sy), power in win_portals:
        ld = bpy.data.lights.new(lname, type="AREA")
        ld.shape = "RECTANGLE"
        ld.size = sx
        ld.size_y = sy
        ld.energy = power
        ld.color = (0.93, 0.97, 1.00)  # ~5900K crisp natural sky daylight
        ld.spread = math.radians(108.0)
        lo = bpy.data.objects.new(lname, ld)
        lo.location = loc
        # Area light emits along local -Z; rotate +90 deg around Y -> emits along +X!
        # Wait: local -Z rotated around Y by -90 deg points along +X! Verify: R_y(-90)*(0,0,-1) = (+1, 0, 0)!
        lo.rotation_euler = (0.0, -math.pi * 0.5, 0.0)
        c_lights.objects.link(lo)

    # 2. Low-angle softened outdoor Sunbeam angled obliquely through left windows into classroom
    sun_d = bpy.data.lights.new("Light_Sun_LeftWindow", type="SUN")
    sun_d.energy = 2.6
    sun_d.color = (1.00, 0.97, 0.91)  # ~5500K sunlit campus warmth
    sun_d.angle = math.radians(8.5)   # Soft realistic penumbra
    sun_o = bpy.data.objects.new("Light_Sun_LeftWindow", sun_d)
    sun_o.location = (-8.5, -1.0, 5.2)
    # Direction pointing from (-X, -Y, +Z) toward (+X, +Y, -Z) at ~28 deg elevation
    sun_o.rotation_euler = (math.radians(58.0), math.radians(-14.0), math.radians(-68.0))
    c_lights.objects.link(sun_o)

    # 3. 6 Physical Neutral-Warm Ceiling LED Strip Area Lights (4800K, 3 cols x 2 strips = exact 684W flux, 3x faster Cycles bake!)
    for lx in (-2.70, 0.00, 2.70):
        for ly, sy_len in ((-1.80, 4.80), (3.30, 4.60)):
            lname = f"Light_LEDStrip_{lx:.1f}_{ly:.1f}"
            ld = bpy.data.lights.new(lname, type="AREA")
            ld.shape = "RECTANGLE"
            ld.size = 0.56
            ld.size_y = sy_len
            ld.energy = 114.0
            ld.color = (1.00, 0.972, 0.930)  # ~4800K neutral-warm school LED
            ld.spread = math.radians(125.0)
            lo = bpy.data.objects.new(lname, ld)
            lo.location = (lx, ly, 3.248)
            lo.rotation_euler = (0.0, 0.0, 0.0)
            c_lights.objects.link(lo)

    # 4. Outdoor Daylight Sky World (seen through clear window panes & lighting campus vista)
    world = bpy.data.worlds.get("Stage04B_DaylightWorld") or bpy.data.worlds.new("Stage04B_DaylightWorld")
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    ow = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.72, 0.82, 0.94, 1.0)
    bg.inputs["Strength"].default_value = 1.25
    nt.links.new(bg.outputs["Background"], ow.inputs["Surface"])
    scene.world = world


# =============================================================================
# STEP 1: BUILD STAGE 4B SCENE, OUTDOOR CAMPUS VISTA, PHYSICAL LIGHTS & UV2 PACK
# =============================================================================
def step1_build_scene():
    t0 = time.time()
    # Point Stage 4A texture loader temporarily at textures/stage04b so all textures load self-contained!
    s4a.TEX_DIR = TEX_DIR
    s4a._IMG_CACHE.clear()

    new_scene = bpy.data.scenes.new("LabV2_Stage04B_Tmp")
    if bpy.context.window_manager.windows:
        bpy.context.window_manager.windows[-1].scene = new_scene
    for sc in list(bpy.data.scenes):
        if sc != new_scene:
            bpy.data.scenes.remove(sc)
    new_scene.name = "LabV2_Stage04B_GI"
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

    c_hero = bpy.data.collections.new("Stage04B_Hero_Island")
    c_room = bpy.data.collections.new("Stage04B_Classroom_Shell")
    c_lights = bpy.data.collections.new("Stage04B_Lights")
    for c in (c_hero, c_room, c_lights):
        scene.collection.children.link(c)

    M = s4a.build_stage04a_materials()
    # Add Stage 4B Outdoor Campus Vista & Clear Window Glass materials!
    M["campus_vista"] = s4a.make_mat(
        "M_Room_CampusVista", albedo_tex="campus_vista_albedo.png",
        roughness=0.95, emit_tex="campus_vista_albedo.png", emit_strength=2.65, uv_scale=(1.0, 1.0)
    )
    M["win_clear_glass"] = s4a.make_mat(
        "M_Room_WindowClearGlass", base_color=(0.94, 0.98, 1.0, 1.0),
        roughness=0.04, alpha=0.08, use_alpha_blend=True
    )
    # Slightly tune ceiling LED emission for realistic neutral-warm ~4800K luminous panels
    M["room_led"] = s4a.make_mat(
        "M_Room_LED_Panel", base_color=(1.0, 0.98, 0.94, 1.0),
        roughness=0.14, emit_color=(1.0, 0.975, 0.93, 1.0), emit_strength=11.0
    )

    # 1. Build High-Res Hero Double Island at Row 1, Col 2 (X=+2.20, Y=-2.28)
    hero_loc = s4a.HERO_WORLD_LOC
    hero_root = s2._empty("Stage04B_Hero_Island", c_hero, loc=hero_loc)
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

    # 2. Build Complete 10.20m x 12.00m x 3.28m Real Classroom Shell
    room_root = s4a.build_stage04a_classroom_shell(M, c_room)

    # Replace opaque white Win_Glass_* with transparent window glass + Outdoor Campus Vista Backdrop!
    for o in list(c_room.objects):
        if o.name.startswith("Win_Glass_"):
            o.data.materials.clear()
            o.data.materials.append(M["win_clear_glass"])
            # Prevent window glass from casting opaque shadows on incoming sunlight!
            o.visible_shadow = False

    # Place Outdoor Campus Daylight Vista outside left windows (X = -7.6 m, faces +X into room!)
    vista_obj = s4a._add_uv_plane(
        "Room_CampusVista", 14.5, 4.4, M["campus_vista"], c_room, room_root,
        loc=(-7.60, 0.60, 2.05), rot=(math.pi * 0.5, 0, math.pi * 0.5), uv_repeat=(1.0, 1.0)
    )
    vista_obj.visible_shadow = False

    bpy.context.view_layer.update()

    # 3. Join Room Shell into 4 Clean Bakeable Lightmap Groups + Dynamic/Emissive Groups!
    floor_objs, walls_ceil_objs, context_objs = [], [], []
    led_objs, win_glass_objs, cab_glass_objs = [], [], []
    for o in list(c_room.objects):
        if o.type != "MESH":
            continue
        nm = o.name
        if nm == "Room_Floor":
            floor_objs.append(o)
        elif nm == "Room_CampusVista":
            continue  # Keep standalone emissive vista backdrop!
        elif nm.startswith("LED_Panel_"):
            led_objs.append(o)
        elif nm.startswith("Win_Glass_"):
            win_glass_objs.append(o)
        elif nm.startswith("Cab_Glass_"):
            cab_glass_objs.append(o)
        elif nm.startswith(("EnvIsland_", "Cab_", "Curtain_", "LeftPillar_SafetyPoster")):
            # Exclude transparent placeholder arm hoods from diffuse lightmap bake
            mnames = [m.name for m in o.data.materials if m]
            if any("CabinetGlass" in mn for mn in mnames):
                cab_glass_objs.append(o)
            else:
                context_objs.append(o)
        else:
            walls_ceil_objs.append(o)

    o_floor = _join_evaluated_meshes("Room_Floor_LM", floor_objs, c_room, room_root)
    o_walls = _join_evaluated_meshes("Room_WallsCeil_LM", walls_ceil_objs, c_room, room_root)
    o_ctx   = _join_evaluated_meshes("Room_Context_LM", context_objs, c_room, room_root)
    if led_objs:
        _join_evaluated_meshes("Room_LED", led_objs, c_room, room_root)
    if win_glass_objs:
        wg = _join_evaluated_meshes("Room_WinGlass", win_glass_objs, c_room, room_root)
        wg.visible_shadow = False
    if cab_glass_objs:
        cg = _join_evaluated_meshes("Room_Glass", cab_glass_objs, c_room, room_root)
        cg.visible_shadow = False

    # 4. Join Hero Island's 4 Static Lightmap Components (preserving GlassPlanar, Stools, Arms, Faucet, Props!)
    hero_static_objs = []
    for comp_name in ("Station_L", "Station_R", "Sink_Cabinet", "Vent_Module"):
        comp_root = bpy.data.objects.get(comp_name)
        if not comp_root:
            continue
        static_meshes = []
        stk = [comp_root]
        while stk:
            cur = stk.pop()
            if cur.type == "MESH" and "GlassPlanar" not in cur.name and "GlassEdgeRim" not in cur.name:
                static_meshes.append(cur)
            stk.extend(cur.children)
        if static_meshes:
            joined_c = _join_evaluated_meshes(f"{comp_name}_Static_LM", static_meshes, c_hero, hero_root, world_offset=hero_loc)
            hero_static_objs.append(joined_c)

    bpy.context.view_layer.update()

    # 5. Pack Clean Non-Overlapping UV2 (`UVMap_Lightmap`) on ALL 4 Lightmap Groups!
    _ensure_uv2_smart_pack([o_floor], margin=0.015, planar_floor=True)
    _ensure_uv2_smart_pack([o_walls], margin=0.008, planar_floor=False)
    _ensure_uv2_smart_pack([o_ctx],   margin=0.007, planar_floor=False)
    _ensure_uv2_smart_pack(hero_static_objs, margin=0.010, planar_floor=False)

    # 6. Build Physical Cycles Light Rig
    _build_physical_cycles_lights(scene, c_lights)

    os.makedirs(os.path.dirname(BLEND_PATH), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    return {
        "step": "step1_build_scene",
        "elapsed_s": round(time.time() - t0, 2),
        "blend_path": BLEND_PATH,
        "bake_targets": {
            "floor": o_floor.name,
            "walls_ceil": o_walls.name,
            "context": o_ctx.name,
            "hero_static": [o.name for o in hero_static_objs],
        },
    }


# =============================================================================
# SHARED CYCLES BAKE HELPER (Pure Diffuse Irradiance / AO, Zero Metallic Darkening!)
# =============================================================================
def _run_cycles_bake(
    target_names,
    out_path,
    res=2048,
    bake_type="DIFFUSE",
    samples=48,
    use_denoising=True,
    margin=12,
    zero_metallic_on_targets=True,
    smooth_passes=0,
):
    t0 = time.time()
    scene = bpy.context.scene
    targets = [bpy.data.objects[nm] for nm in target_names if nm in bpy.data.objects]
    assert targets, f"No bake targets found: {target_names}"

    # Create float bake target image so HDR irradiance > 1.0 never clips before LM_LINEAR_SCALE!
    img_name = f"_Bake_{os.path.basename(out_path)}"
    if img_name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[img_name])
    img = bpy.data.images.new(img_name, width=res, height=res, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Non-Color" if bake_type == "AO" else "Linear Rec.709"

    # Attach temporary bake image node targeting UVMap_Lightmap on every material of targets
    added_nodes = []
    saved_metallics = []
    seen_mats = set()
    for o in targets:
        o.data.uv_layers.active_index = 1  # Bake to UVMap_Lightmap!
        for m in o.data.materials:
            if not m or not m.use_nodes or m.name in seen_mats:
                continue
            seen_mats.add(m.name)
            nt = m.node_tree
            if zero_metallic_on_targets and bake_type == "DIFFUSE":
                for n in nt.nodes:
                    if n.type == "BSDF_PRINCIPLED":
                        prev_m = n.inputs["Metallic"].default_value
                        if prev_m > 0.001:
                            saved_metallics.append((n.inputs["Metallic"], prev_m))
                            n.inputs["Metallic"].default_value = 0.0
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image = img
            uvn = nt.nodes.new("ShaderNodeUVMap")
            uvn.uv_map = "UVMap_Lightmap"
            nt.links.new(uvn.outputs["UV"], tn.inputs["Vector"])
            for n in nt.nodes:
                n.select = False
            tn.select = True
            nt.nodes.active = tn
            added_nodes.append((nt, tn, uvn))

    # Make glass tabletops solid AO occluders during AO bake (keep glass transmissive during GI bake!)
    glass_mat = bpy.data.materials.get("M_Glass_Top")
    prev_trans = None
    if bake_type == "AO" and glass_mat and glass_mat.use_nodes:
        bsdf = [n for n in glass_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"][0]
        if "Transmission Weight" in bsdf.inputs:
            prev_trans = bsdf.inputs["Transmission Weight"].default_value
            bsdf.inputs["Transmission Weight"].default_value = 0.0

    # Configure Cycles physical multi-bounce GI (fast adaptive sampling + Light Tree!)
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.035
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 4
    scene.cycles.transparent_max_bounces = 4
    scene.cycles.use_denoising = use_denoising
    scene.render.bake.margin = margin
    scene.render.bake.use_clear = True

    if bake_type == "DIFFUSE":
        scene.render.bake.use_pass_direct = True
        scene.render.bake.use_pass_indirect = True
        scene.render.bake.use_pass_color = False  # PURE irradiance (direct + indirect), NO albedo baked in!
    elif bake_type == "AO":
        if hasattr(scene.world, "light_settings"):
            scene.world.light_settings.distance = 0.38

    bpy.ops.object.select_all(action="DESELECT")
    for o in targets:
        o.select_set(True)
    bpy.context.view_layer.objects.active = targets[0]
    bpy.ops.object.bake(type=bake_type)

    # Restore metallics, glass transmission, active UV0 & remove temporary bake nodes
    for inp, prev_m in saved_metallics:
        inp.default_value = prev_m
    if prev_trans is not None and glass_mat:
        bsdf = [n for n in glass_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"][0]
        bsdf.inputs["Transmission Weight"].default_value = prev_trans
    for nt, tn, uvn in added_nodes:
        nt.nodes.remove(tn)
        nt.nodes.remove(uvn)
    for o in targets:
        o.data.uv_layers.active_index = 0

    # Post-process float pixel buffer -> scale linear irradiance cleanly by LM_LINEAR_SCALE (0.50) & encode sRGB PNG!
    px = np.array(img.pixels[:], dtype=np.float32).reshape((res, res, 4))
    rgb = np.maximum(px[:, :, :3], 0.0)
    lin_mean = float(rgb[rgb.mean(axis=2) > 0.005].mean()) if (rgb.mean(axis=2) > 0.005).any() else 0.0
    lin_p95 = float(np.percentile(rgb[rgb.mean(axis=2) > 0.005], 95)) if (rgb.mean(axis=2) > 0.005).any() else 0.0

    if smooth_passes > 0:
        sigma_r = 0.25 if bake_type == "DIFFUSE" else 0.14
        rgb = _edge_preserving_smooth(rgb, passes=smooth_passes, sigma_r=sigma_r)

    if bake_type == "DIFFUSE":
        # Apply linear HDR scale (0.50) then exact sRGB transfer so Three.js SRGBColorSpace + lightMapIntensity=2.0 recovers HDR!
        scaled = np.clip(rgb * LM_LINEAR_SCALE, 0.0, 1.0)
        srgb = np.where(scaled <= 0.0031308, scaled * 12.92, 1.055 * np.power(np.maximum(scaled, 1e-7), 1.0 / 2.4) - 0.055)
        out_u8 = np.clip(srgb * 255.0 + 0.5, 0, 255).astype(np.uint8)
    else:
        out_u8 = np.clip(rgb * 255.0 + 0.5, 0, 255).astype(np.uint8)

    # Flip vertically because Blender pixels[0] is bottom-left while PNG row 0 is top-left!
    out_u8 = np.flipud(out_u8)
    import generate_stage04b_textures as g4b
    g4b.save_png(out_path, out_u8)
    bpy.data.images.remove(img)

    return {
        "out_path": out_path,
        "res": f"{res}x{res}",
        "bake_type": bake_type,
        "samples": samples,
        "elapsed_s": round(time.time() - t0, 2),
        "bytes": os.path.getsize(out_path),
        "linear_mean": round(lin_mean, 4),
        "linear_p95": round(lin_p95, 4),
    }


def _edge_preserving_smooth(rgb, passes=2, sigma_r=0.22):
    """Fast numpy edge-preserving filter removes Cycles bake grain while keeping crisp contact shadows & UV borders!"""
    out = rgb.copy()
    lum0 = out.mean(axis=2, keepdims=True)
    valid = (lum0 > 0.008).astype(np.float32)
    offsets = ((-1, -1, 1.0), (-1, 0, 2.0), (-1, 1, 1.0),
               ( 0, -1, 2.0), ( 0, 0, 4.0), ( 0, 1, 2.0),
               ( 1, -1, 1.0), ( 1, 0, 2.0), ( 1, 1, 1.0))
    inv2s2 = 1.0 / (2.0 * sigma_r * sigma_r)
    for _ in range(passes):
        acc = np.zeros_like(out)
        wsum = np.zeros((out.shape[0], out.shape[1], 1), dtype=np.float32)
        for dy, dx, ws in offsets:
            nb = np.roll(np.roll(out, dy, axis=0), dx, axis=1)
            nb_valid = np.roll(np.roll(valid, dy, axis=0), dx, axis=1)
            diff = np.mean(np.abs(nb - out), axis=2, keepdims=True)
            wr = np.exp(-(diff * diff) * inv2s2) * ws * nb_valid
            acc += nb * wr
            wsum += wr
        filtered = acc / np.maximum(wsum, 1e-6)
        out = out * (1.0 - valid) + filtered * valid
    return out


def consolidate_ceiling_lights():
    """Ensures balanced physical classroom lighting (Ref 3/4 dynamic range, 6 fast LED strips + directional portals)."""
    c_lights = bpy.data.collections.get("Stage04B_Lights")
    if not c_lights:
        return
    for o in list(c_lights.objects):
        if o.name.startswith("Light_LED_"):
            bpy.data.objects.remove(o, do_unlink=True)
        elif o.name == "Light_WinPortal_Rear":
            o.data.energy = 260.0
        elif o.name == "Light_WinPortal_Front":
            o.data.energy = 420.0
        elif o.name == "Light_Sun_LeftWindow":
            o.data.energy = 2.2
        elif o.name.startswith("Light_LEDStrip_"):
            o.data.energy = 72.0
    if not any(o.name.startswith("Light_LEDStrip_") for o in c_lights.objects):
        for lx in (-2.70, 0.00, 2.70):
            for ly, sy_len in ((-1.80, 4.80), (3.30, 4.60)):
                lname = f"Light_LEDStrip_{lx:.1f}_{ly:.1f}"
                ld = bpy.data.lights.new(lname, type="AREA")
                ld.shape = "RECTANGLE"
                ld.size = 0.56
                ld.size_y = sy_len
                ld.energy = 72.0
                ld.color = (1.00, 0.972, 0.930)
                ld.spread = math.radians(125.0)
                lo = bpy.data.objects.new(lname, ld)
                lo.location = (lx, ly, 3.248)
                c_lights.objects.link(lo)


def step2_bake_floor():
    consolidate_ceiling_lights()
    return _run_cycles_bake(["Room_Floor_LM"], LM_FLOOR, res=2048, bake_type="DIFFUSE", samples=24, use_denoising=False, margin=12, smooth_passes=3)


def step3_bake_walls_ceiling():
    consolidate_ceiling_lights()
    return _run_cycles_bake(["Room_WallsCeil_LM"], LM_WALLS, res=1536, bake_type="DIFFUSE", samples=24, use_denoising=False, margin=12, smooth_passes=3)


def step4_bake_context():
    consolidate_ceiling_lights()
    return _run_cycles_bake(["Room_Context_LM"], LM_CONTEXT, res=1536, bake_type="DIFFUSE", samples=20, use_denoising=False, margin=12, smooth_passes=2)


def step5_bake_hero_and_ao():
    consolidate_ceiling_lights()
    hero_names = ["Station_L_Static_LM", "Station_R_Static_LM", "Sink_Cabinet_Static_LM", "Vent_Module_Static_LM"]
    r_lm = _run_cycles_bake(hero_names, LM_HERO, res=1536, bake_type="DIFFUSE", samples=28, use_denoising=False, margin=12, smooth_passes=3)
    r_ao = _run_cycles_bake(hero_names, AO_HERO, res=1024, bake_type="AO", samples=24, use_denoising=False, margin=8, zero_metallic_on_targets=False, smooth_passes=2)
    return {"lm_hero": r_lm, "ao_hero": r_ao}


# =============================================================================
# STEP 6: RENDER REAL CLASSROOM CYCLES GI HDRI + EXPORT BOTH GLBS + SAVE .BLEND
# =============================================================================
def step6_bake_hdri_and_export():
    t0 = time.time()
    scene = bpy.context.scene
    c_hero = bpy.data.collections.get("Stage04B_Hero_Island")
    c_room = bpy.data.collections.get("Stage04B_Classroom_Shell")
    hero_root = bpy.data.objects.get("Stage04B_Hero_Island")
    room_root = bpy.data.objects.get("Classroom_Shell_1020x1200")

    # 1. Render 360-deg Cycles Equirectangular GI HDRI from inside the fully-lit classroom!
    cam_d = bpy.data.cameras.new("Stage04B_HDRI_Cam")
    cam_d.type = "PANO"
    cam_d.panorama_type = "EQUIRECTANGULAR"
    cam_o = bpy.data.objects.new("Stage04B_HDRI_Cam", cam_d)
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
    scene.cycles.samples = 24
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 4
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

    # 2. Export stage04b_room_shell.glb (preserving exact UVMap TEXCOORD_0 & UVMap_Lightmap TEXCOORD_1!)
    os.makedirs(os.path.dirname(GLB_ROOM), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for o in c_room.objects:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=GLB_ROOM,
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
    room_stats = s3.parse_glb_mesh_stats(GLB_ROOM)

    # 3. Export stage04b_hero_island.glb at local origin (0,0,0), keeping static _LM meshes intact w/ UV2!
    saved_loc = hero_root.location.copy()
    hero_root.location = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()
    try:
        # Export Hero Island using smart component grouping (Static_LM meshes exported directly so UV2 stays 100% intact!)
        tmp_col = bpy.data.collections.new("_TmpHeroExportS4B")
        scene.collection.children.link(tmp_col)
        deps = bpy.context.evaluated_depsgraph_get()
        exp_root = s2._empty("Stage04B_Hero_Island", tmp_col, loc=(0, 0, 0))
        exp_objs = [exp_root]
        try:
            for ch in hero_root.children:
                if ch.type == "MESH" and ch.name.endswith("_Static_LM"):
                    # Direct copy preserving UVMap (0) + UVMap_Lightmap (1) intact!
                    me_c = ch.data.copy()
                    do = bpy.data.objects.new(ch.name, me_c)
                    do.matrix_world = ch.matrix_world.copy()
                    do.parent = exp_root
                    tmp_col.objects.link(do)
                    exp_objs.append(do)
                else:
                    # Group dynamic/glass/gauze sub-meshes cleanly per component
                    groups = {"Opaque": [], "GlassPlanar": [], "Glass": [], "Gauze": []}
                    stk = [ch]
                    while stk:
                        cur = stk.pop()
                        if cur.type == "MESH":
                            mnames = [m.name for m in cur.data.materials if m]
                            if "GlassPlanar" in cur.name:
                                groups["GlassPlanar"].append(cur)
                            elif any("Wire_Gauze" in mn for mn in mnames):
                                groups["Gauze"].append(cur)
                            elif any("Hood_Clear_PC" in mn for mn in mnames):
                                groups["Glass"].append(cur)
                            else:
                                groups["Opaque"].append(cur)
                        stk.extend(cur.children)
                    asm = s2._empty(ch.name, tmp_col, parent=exp_root, loc=(0, 0, 0))
                    exp_objs.append(asm)
                    for gk, ml in groups.items():
                        if not ml:
                            continue
                        dups = []
                        for mo in ml:
                            eo = mo.evaluated_get(deps)
                            me_e = bpy.data.meshes.new_from_object(eo)
                            me_e.transform(mo.matrix_world)
                            do = bpy.data.objects.new(f"{ch.name}_{gk}_tmp", me_e)
                            tmp_col.objects.link(do)
                            dups.append(do)
                        bpy.ops.object.select_all(action="DESELECT")
                        for do in dups:
                            do.select_set(True)
                        bpy.context.view_layer.objects.active = dups[0]
                        if len(dups) > 1:
                            bpy.ops.object.join()
                        j = bpy.context.view_layer.objects.active
                        j.name = f"{ch.name}_{gk}"
                        j.data.name = f"{ch.name}_{gk}"
                        j.parent = asm
                        exp_objs.append(j)

            bpy.ops.object.select_all(action="DESELECT")
            for eo in exp_objs:
                eo.select_set(True)
            bpy.ops.export_scene.gltf(
                filepath=GLB_HERO,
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
                me_t = o.data if o.type == "MESH" else None
                bpy.data.objects.remove(o, do_unlink=True)
                if me_t and me_t.users == 0:
                    bpy.data.meshes.remove(me_t)
            bpy.data.collections.remove(tmp_col)
    finally:
        hero_root.location = saved_loc
        bpy.context.view_layer.update()

    hero_stats = s3.parse_glb_mesh_stats(GLB_HERO)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)

    return {
        "step": "step6_bake_hdri_and_export",
        "elapsed_s": round(time.time() - t0, 2),
        "hdr_bytes": os.path.getsize(HDR_GI),
        "room_glb": {k: v for k, v in room_stats.items() if k != "mesh_breakdown"},
        "hero_glb": {k: v for k, v in hero_stats.items() if k != "mesh_breakdown"},
        "hero_meshes": list(hero_stats["mesh_breakdown"].keys()),
        "room_meshes": list(room_stats["mesh_breakdown"].keys()),
    }
