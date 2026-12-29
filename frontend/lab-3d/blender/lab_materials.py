"""
PBR Material Library for EduEquip Smart Chemistry Lab (Blender 5.3 + glTF 2.0 compatible).
All materials use Principled BSDF with clean, physically plausible roughness/metallic values
and local PNG textures from frontend/lab-3d/textures/.
"""
import os
import bpy

TEX_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "textures"))


def _load_image(filename, colorspace="sRGB"):
    path = os.path.join(TEX_DIR, filename)
    if not os.path.exists(path):
        raise FileNotFoundError(f"Missing texture: {path}")
    for img in bpy.data.images:
        if os.path.abspath(bpy.path.abspath(img.filepath)) == path:
            try:
                img.colorspace_settings.name = colorspace
            except Exception:
                pass
            return img
    img = bpy.data.images.load(path)
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    return img


def make_pbr_mat(
    name,
    base_color=(0.8, 0.8, 0.8, 1.0),
    metallic=0.0,
    roughness=0.5,
    ior=1.45,
    alpha=1.0,
    transmission=0.0,
    coat_weight=0.0,
    coat_roughness=0.1,
    emission_color=None,
    emission_strength=0.0,
    albedo_tex=None,
    normal_tex=None,
    normal_strength=0.6,
    roughness_tex=None,
    uv_scale=(1.0, 1.0),
    alpha_blend=False,
    use_backface_culling=False,
):
    if name in bpy.data.materials:
        mat = bpy.data.materials[name]
        mat.node_tree.nodes.clear()
    else:
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        mat.node_tree.nodes.clear()

    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links

    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (520, 0)

    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (180, 0)
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = ior
    if "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha
    if "Transmission Weight" in bsdf.inputs and transmission > 0.0:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    if "Coat Weight" in bsdf.inputs and coat_weight > 0.0:
        bsdf.inputs["Coat Weight"].default_value = coat_weight
        bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    if emission_color is not None and emission_strength > 0.0:
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = emission_color
            bsdf.inputs["Emission Strength"].default_value = emission_strength

    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    mapping = None
    if any((albedo_tex, normal_tex, roughness_tex)) and uv_scale != (1.0, 1.0):
        tc = nodes.new("ShaderNodeTexCoord")
        tc.location = (-780, 0)
        mapping = nodes.new("ShaderNodeMapping")
        mapping.location = (-580, 0)
        mapping.inputs["Scale"].default_value = (uv_scale[0], uv_scale[1], 1.0)
        links.new(tc.outputs["UV"], mapping.inputs["Vector"])

    if albedo_tex:
        tex = nodes.new("ShaderNodeTexImage")
        tex.location = (-260, 220)
        tex.image = _load_image(albedo_tex, "sRGB")
        if mapping:
            links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
        links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if alpha_blend:
            links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])

    if roughness_tex:
        rtex = nodes.new("ShaderNodeTexImage")
        rtex.location = (-260, -40)
        rtex.image = _load_image(roughness_tex, "Non-Color")
        if mapping:
            links.new(mapping.outputs["Vector"], rtex.inputs["Vector"])
        links.new(rtex.outputs["Color"], bsdf.inputs["Roughness"])

    if normal_tex:
        ntex = nodes.new("ShaderNodeTexImage")
        ntex.location = (-320, -320)
        ntex.image = _load_image(normal_tex, "Non-Color")
        if mapping:
            links.new(mapping.outputs["Vector"], ntex.inputs["Vector"])
        nmap = nodes.new("ShaderNodeNormalMap")
        nmap.location = (-40, -320)
        nmap.inputs["Strength"].default_value = normal_strength
        links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    if alpha_blend or alpha < 0.99:
        mat.surface_render_method = "BLENDED"
    else:
        mat.surface_render_method = "DITHERED"
    mat.use_backface_culling = use_backface_culling
    return mat


def build_all_materials():
    """Create and return dict of all lab PBR materials."""
    M = {}

    # --- Architecture ---
    M["wall_white"] = make_pbr_mat(
        "Mat_WallWhite", base_color=(0.91, 0.92, 0.935, 1.0), roughness=0.82
    )
    M["wall_wainscot"] = make_pbr_mat(
        "Mat_WallWainscot", base_color=(0.82, 0.84, 0.87, 1.0), roughness=0.68
    )
    M["baseboard"] = make_pbr_mat(
        "Mat_Baseboard", base_color=(0.70, 0.73, 0.77, 1.0), roughness=0.52
    )
    M["floor_tile"] = make_pbr_mat(
        "Mat_FloorTile",
        base_color=(0.85, 0.84, 0.80, 1.0),
        roughness=0.52,
        albedo_tex="floor_tile_albedo.png",
        normal_tex="floor_tile_normal.png",
        normal_strength=0.35,
        roughness_tex="floor_tile_roughness.png",
        uv_scale=(8.0, 10.0),
    )
    M["ceiling_perf"] = make_pbr_mat(
        "Mat_CeilingPerf",
        base_color=(0.93, 0.94, 0.96, 1.0),
        roughness=0.72,
        albedo_tex="ceiling_perf_albedo.png",
        normal_tex="ceiling_perf_normal.png",
        normal_strength=0.45,
        uv_scale=(8.0, 10.0),
    )
    M["ceiling_soffit"] = make_pbr_mat(
        "Mat_CeilingSoffit", base_color=(0.94, 0.95, 0.97, 1.0), roughness=0.78
    )
    M["led_panel"] = make_pbr_mat(
        "Mat_LEDPanel",
        base_color=(0.98, 0.99, 1.0, 1.0),
        roughness=0.25,
        emission_color=(0.97, 0.985, 1.0, 1.0),
        emission_strength=1.55,
    )
    M["led_strip"] = make_pbr_mat(
        "Mat_LEDStrip",
        base_color=(0.96, 0.98, 1.0, 1.0),
        roughness=0.2,
        emission_color=(0.94, 0.97, 1.0, 1.0),
        emission_strength=1.35,
    )
    M["window_frame"] = make_pbr_mat(
        "Mat_WindowFrameBlack", base_color=(0.06, 0.068, 0.078, 1.0), metallic=0.55, roughness=0.38
    )
    M["window_sill"] = make_pbr_mat(
        "Mat_WindowSill", base_color=(0.88, 0.89, 0.91, 1.0), roughness=0.35
    )
    M["window_glass"] = make_pbr_mat(
        "Mat_WindowGlass", base_color=(0.88, 0.95, 1.0, 1.0), roughness=0.06, alpha=0.14, ior=1.5, alpha_blend=True
    )
    M["curtain_blue"] = make_pbr_mat(
        "Mat_CurtainBlue", base_color=(0.09, 0.33, 0.66, 1.0), roughness=0.88
    )
    M["curtain_sheer"] = make_pbr_mat(
        "Mat_CurtainSheer", base_color=(0.96, 0.97, 0.99, 1.0), roughness=0.9, alpha=0.42, alpha_blend=True
    )
    M["door_frame"] = make_pbr_mat(
        "Mat_DoorFrame", base_color=(0.24, 0.27, 0.31, 1.0), metallic=0.2, roughness=0.45
    )
    M["campus_backdrop"] = make_pbr_mat(
        "Mat_CampusBackdrop",
        base_color=(1.0, 1.0, 1.0, 1.0),
        roughness=0.95,
        albedo_tex="campus_exterior.png",
        emission_color=(0.92, 0.96, 1.0, 1.0),
        emission_strength=0.18,
    )

    # --- Back Wall Architectural Trim (Restrained Ref 2 Blue) ---
    M["accent_blue_trim"] = make_pbr_mat(
        "Mat_AccentBlueTrim", base_color=(0.18, 0.44, 0.74, 1.0), roughness=0.42
    )
    M["accent_blue_soft_glow"] = make_pbr_mat(
        "Mat_AccentBlueSoftGlow",
        base_color=(0.45, 0.72, 0.95, 1.0),
        roughness=0.3,
        emission_color=(0.38, 0.68, 0.96, 1.0),
        emission_strength=0.55,
    )
    M["back_slogan"] = make_pbr_mat(
        "Mat_BackSlogan",
        base_color=(1.0, 1.0, 1.0, 1.0),
        roughness=0.4,
        albedo_tex="back_wall_slogan.png",
        alpha_blend=True,
    )

    # --- Student Lab Station & Furniture ---
    M["lab_top_blue"] = make_pbr_mat(
        "Mat_LabTopPaleBlue",
        base_color=(0.42, 0.68, 0.84, 1.0),
        roughness=0.28,
        coat_weight=0.22,
        coat_roughness=0.20,
    )
    M["lab_top_edge"] = make_pbr_mat(
        "Mat_LabTopEdge", base_color=(0.82, 0.85, 0.89, 1.0), roughness=0.35
    )
    M["frame_steel_light"] = make_pbr_mat(
        "Mat_FrameSteelLight", base_color=(0.76, 0.79, 0.83, 1.0), metallic=0.35, roughness=0.38
    )
    M["frame_steel_mid"] = make_pbr_mat(
        "Mat_FrameSteelMid", base_color=(0.56, 0.60, 0.65, 1.0), metallic=0.42, roughness=0.36
    )
    M["cabinet_body_white"] = make_pbr_mat(
        "Mat_CabinetWhite", base_color=(0.89, 0.91, 0.93, 1.0), roughness=0.45
    )
    M["cabinet_door_grey"] = make_pbr_mat(
        "Mat_CabinetDoorGrey", base_color=(0.74, 0.78, 0.82, 1.0), roughness=0.44
    )
    M["cabinet_dark_back"] = make_pbr_mat(
        "Mat_CabinetDarkBack", base_color=(0.52, 0.57, 0.63, 1.0), roughness=0.62
    )
    M["sink_dark_pp"] = make_pbr_mat(
        "Mat_SinkDarkPP", base_color=(0.055, 0.065, 0.08, 1.0), roughness=0.32
    )
    M["chrome"] = make_pbr_mat(
        "Mat_Chrome", base_color=(0.86, 0.88, 0.90, 1.0), metallic=0.92, roughness=0.14
    )
    M["faucet_white"] = make_pbr_mat(
        "Mat_FaucetWhite", base_color=(0.90, 0.92, 0.94, 1.0), metallic=0.15, roughness=0.22
    )
    M["valve_blue"] = make_pbr_mat(
        "Mat_ValveBlue", base_color=(0.14, 0.44, 0.82, 1.0), roughness=0.32
    )
    M["rubber_black"] = make_pbr_mat(
        "Mat_RubberBlack", base_color=(0.06, 0.065, 0.075, 1.0), roughness=0.65
    )
    M["stool_seat_blue"] = make_pbr_mat(
        "Mat_StoolSeatBlue", base_color=(0.46, 0.68, 0.86, 1.0), roughness=0.48
    )

    # --- Overhead Ventilation & Extraction Arm (Ref 1) ---
    M["vent_housing_white"] = make_pbr_mat(
        "Mat_VentHousingWhite", base_color=(0.91, 0.92, 0.94, 1.0), metallic=0.08, roughness=0.34
    )
    M["vent_fascia"] = make_pbr_mat(
        "Mat_VentFascia",
        base_color=(1.0, 1.0, 1.0, 1.0),
        roughness=0.35,
        albedo_tex="vent_panel_fascia.png",
    )
    M["arm_pipe_silver"] = make_pbr_mat(
        "Mat_ArmPipeSilver", base_color=(0.82, 0.84, 0.86, 1.0), metallic=0.52, roughness=0.28
    )
    M["arm_joint_white"] = make_pbr_mat(
        "Mat_ArmJointWhite", base_color=(0.92, 0.93, 0.94, 1.0), roughness=0.32
    )
    M["arm_joint_black"] = make_pbr_mat(
        "Mat_ArmJointBlack", base_color=(0.07, 0.08, 0.095, 1.0), roughness=0.38
    )
    M["hood_clear_pc"] = make_pbr_mat(
        "Mat_HoodClearPC",
        base_color=(0.86, 0.93, 0.97, 1.0),
        roughness=0.10,
        alpha=0.28,
        ior=1.52,
        coat_weight=0.4,
        alpha_blend=True,
    )

    # --- Glassware Kit & Instruments ---
    M["wood_beech"] = make_pbr_mat(
        "Mat_WoodBeech", base_color=(0.56, 0.35, 0.17, 1.0), roughness=0.56
    )
    M["glass_boro"] = make_pbr_mat(
        "Mat_GlassBoro",
        base_color=(0.82, 0.94, 0.99, 1.0),
        roughness=0.06,
        alpha=0.28,
        ior=1.47,
        coat_weight=0.55,
        alpha_blend=True,
    )
    M["beaker_scale"] = make_pbr_mat(
        "Mat_BeakerScale",
        base_color=(1.0, 1.0, 1.0, 1.0),
        roughness=0.4,
        albedo_tex="beaker_scale.png",
        alpha_blend=True,
    )
    M["liq_blue"] = make_pbr_mat(
        "Mat_LiqBlue", base_color=(0.14, 0.56, 0.86, 1.0), roughness=0.08, alpha=0.78, alpha_blend=True
    )
    M["liq_amber"] = make_pbr_mat(
        "Mat_LiqAmber", base_color=(0.88, 0.54, 0.12, 1.0), roughness=0.08, alpha=0.80, alpha_blend=True
    )
    M["liq_teal"] = make_pbr_mat(
        "Mat_LiqTeal", base_color=(0.12, 0.66, 0.56, 1.0), roughness=0.08, alpha=0.78, alpha_blend=True
    )
    M["liq_clear"] = make_pbr_mat(
        "Mat_LiqClear", base_color=(0.78, 0.90, 0.96, 1.0), roughness=0.06, alpha=0.48, alpha_blend=True
    )
    M["retort_blue"] = make_pbr_mat(
        "Mat_RetortBlue", base_color=(0.11, 0.36, 0.74, 1.0), metallic=0.25, roughness=0.35
    )
    M["reagent_white"] = make_pbr_mat(
        "Mat_ReagentWhite", base_color=(0.94, 0.95, 0.96, 1.0), roughness=0.32
    )
    M["reagent_cap_blue"] = make_pbr_mat(
        "Mat_ReagentCapBlue", base_color=(0.15, 0.38, 0.76, 1.0), roughness=0.38
    )
    M["reagent_label"] = make_pbr_mat(
        "Mat_ReagentLabel",
        base_color=(1.0, 1.0, 1.0, 1.0),
        roughness=0.48,
        albedo_tex="reagent_label.png",
    )

    # --- Teacher Demo Desk & Seewo Whiteboard ---
    M["desk_top_white"] = make_pbr_mat(
        "Mat_DeskTopWhite", base_color=(0.92, 0.94, 0.96, 1.0), roughness=0.28, coat_weight=0.2
    )
    M["desk_accent_grey"] = make_pbr_mat(
        "Mat_DeskAccentGrey", base_color=(0.30, 0.36, 0.44, 1.0), roughness=0.42
    )
    M["board_bezel"] = make_pbr_mat(
        "Mat_BoardBezel", base_color=(0.055, 0.06, 0.07, 1.0), metallic=0.45, roughness=0.30
    )
    M["board_tray"] = make_pbr_mat(
        "Mat_BoardTray", base_color=(0.16, 0.18, 0.21, 1.0), metallic=0.55, roughness=0.32
    )
    M["board_screen"] = make_pbr_mat(
        "Mat_BoardScreen",
        base_color=(1.0, 1.0, 1.0, 1.0),
        roughness=0.16,
        albedo_tex="board_slide_1.png",
        emission_color=(1.0, 1.0, 1.0, 1.0),
        emission_strength=0.0,
    )
    # Link slide texture to Emission Color as well so whiteboard stays crisp & legible
    nt = M["board_screen"].node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tex = next(n for n in nt.nodes if n.type == "TEX_IMAGE")
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 0.42

    M["board_side_panel"] = make_pbr_mat(
        "Mat_BoardSidePanel", base_color=(0.94, 0.95, 0.97, 1.0), roughness=0.35
    )

    # --- Cabinet Props (Storage Bins, Books) ---
    M["bin_blue"] = make_pbr_mat(
        "Mat_BinBlue", base_color=(0.15, 0.40, 0.78, 1.0), roughness=0.42
    )
    M["book_red"] = make_pbr_mat("Mat_BookRed", base_color=(0.76, 0.26, 0.24, 1.0), roughness=0.72)
    M["book_blue"] = make_pbr_mat("Mat_BookBlue", base_color=(0.22, 0.48, 0.78, 1.0), roughness=0.72)
    M["book_green"] = make_pbr_mat("Mat_BookGreen", base_color=(0.24, 0.62, 0.44, 1.0), roughness=0.72)
    M["book_amber"] = make_pbr_mat("Mat_BookAmber", base_color=(0.86, 0.64, 0.24, 1.0), roughness=0.72)
    M["book_white"] = make_pbr_mat("Mat_BookWhite", base_color=(0.90, 0.90, 0.88, 1.0), roughness=0.76)

    return M
